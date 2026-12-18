"""Local job store. Only fixed, cost-free operations are executable."""
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from scripts.job_orchestrator import _new_job_record

CAP = {"project_status":"codex", "review":"git", "inventory":"inventory",
       "diagnose":"planner", "supply_plan":"planner", "accept":"review",
       "check_backup":"backup", "repair_plan":"planner"}
DONE = {"FAILED","CANCELLED","COMPLETED"}
TTL = 90
SCHEMA = """
CREATE TABLE IF NOT EXISTS devices(
 name TEXT PRIMARY KEY, roles TEXT, slots INTEGER, seen REAL, simulated INTEGER);
CREATE TABLE IF NOT EXISTS jobs(
 id TEXT PRIMARY KEY, kind TEXT, source TEXT, request TEXT, priority INTEGER,
 state TEXT, approval TEXT, device TEXT, lease TEXT, expires REAL, timeout INTEGER,
 tries INTEGER DEFAULT 0, retries INTEGER, due REAL DEFAULT 0, checkpoint TEXT DEFAULT '{}',
 progress INTEGER DEFAULT 0, cost INTEGER DEFAULT 0, result TEXT, verdict TEXT,
 parent TEXT, created REAL, UNIQUE(source,request));
CREATE TABLE IF NOT EXISTS deps(job TEXT, prerequisite TEXT, PRIMARY KEY(job,prerequisite));
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, t REAL, job TEXT, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS controls(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS model_usage(t REAL, job TEXT, provider TEXT, allowed INTEGER, cost INTEGER);
CREATE INDEX IF NOT EXISTS pending_jobs ON jobs(state,priority);
"""


def validate(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", value):
        raise ValueError("invalid identifier")
    return value


def open_store(directory):
    path = Path(directory).expanduser().absolute()
    if path.resolve() != path:
        raise PermissionError("no aliases")
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise PermissionError("private directory required")
    db = path / "operations.sqlite"
    if db.is_symlink() or db.exists() and (db.stat().st_uid != os.getuid() or db.stat().st_nlink != 1):
        raise PermissionError("invalid store")
    return Store(db)


class Store:
    def __init__(self, path, clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(path, isolation_level=None, timeout=4)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)

    @classmethod
    def reader(cls, db):
        view = cls.__new__(cls)
        view.db = db
        view.clock = time.time
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        return view

    @contextmanager
    def change(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def log(self, job, action, detail=""):
        self.db.execute("INSERT INTO events(t,job,action,detail) VALUES(?,?,?,?)",
                        (self.clock(),job,action,detail))

    def stopped(self):
        return bool(self.db.execute("SELECT 1 FROM controls WHERE k='stop' AND v='1'").fetchone())

    def _job(self, job):
        result = self.db.execute("SELECT * FROM jobs WHERE id=?", (validate(job),)).fetchone()
        if not result:
            raise ValueError("unknown task")
        return dict(result)

    def get(self, job, result=False):
        row = self._job(job)
        for k in ("lease","request","checkpoint"):
            row.pop(k)
        data = row.pop("result")
        if result:
            row["result"] = json.loads(data) if data else None
        return row

    def register(self, name, roles, slots=1, simulated=False):
        validate(name)
        if not roles or set(roles)-set(CAP.values()) or not 1 <= slots <= 4:
            raise ValueError("bad capabilities")
        with self.change():
            self.db.execute("INSERT OR REPLACE INTO devices VALUES(?,?,?,?,?)",
                (name,json.dumps(sorted(set(roles))),slots,self.clock(),int(simulated)))
            self.log(None,"heartbeat",name)

    def _create(self, kind, source, request, priority=50, deps=(), parent=None,
                approval=False, retries=2, timeout=30):
        if kind not in CAP or source not in ("local","mcp","planner","mobile"):
            raise PermissionError("not authorized")
        validate(request)
        if any(type(v) is not int for v in (priority,retries,timeout)) or not (
            0 <= priority <= 100 and 0 <= retries <= 3 and 1 <= timeout <= 300):
            raise ValueError("limits")
        record = _new_job_record(uuid.uuid4().hex, kind, priority=priority, metadata={},
            depends_on=list(deps),max_retries=retries,timeout_seconds=timeout)
        job = record["job_id"]
        previous = self.db.execute("SELECT id,kind FROM jobs WHERE source=? AND request=?",
                                   (source,request)).fetchone()
        if previous:
            if previous["kind"] != kind:
                raise ValueError("request conflict")
            return previous["id"]
        if parent:
            self._job(parent)
        for d in deps:
            self._job(d)
        gate = approval or kind in ("supply_plan","repair_plan")
        self.db.execute("""INSERT INTO jobs(id,kind,source,request,priority,state,approval,
             retries,timeout,parent,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
             (job,kind,source,request,priority,"WAITING_APPROVAL" if gate else "PENDING",
              "REQUESTED" if gate else "NOT_REQUIRED",retries,timeout,parent,self.clock()))
        self.db.executemany("INSERT INTO deps VALUES(?,?)", [(job,d) for d in deps])
        self.log(job,"created",source)
        return job

    def submit(self,*args,**kw):
        with self.change():
            if self.stopped():
                raise PermissionError("stopped")
            return self._create(*args,**kw)

    def control(self,action,job=None):
        with self.change():
            if action in ("stop","resume"):
                self.db.execute("INSERT OR REPLACE INTO controls VALUES('stop',?)",
                                ('1' if action=='stop' else '0',))
                if action=="stop":
                    self.db.execute("""UPDATE jobs SET state='BLOCKED',lease=NULL,expires=NULL
                                     WHERE state='RUNNING'""")
                self.log(None,action)
                return
            row = self._job(job)
            if action=="rollback" and row["state"]=="COMPLETED":
                self.log(job,"rollback","read_only_no_side_effect")
                return
            if row["state"] in DONE:
                raise ValueError("terminal")
            if action=="cancel":
                new,ap = "CANCELLED",row["approval"]
            elif action=="request" and row["state"]!="RUNNING":
                new,ap = "WAITING_APPROVAL","REQUESTED"
            elif action in ("approve","deny") and row["state"]=="WAITING_APPROVAL":
                new,ap = ("PENDING","APPROVED") if action=="approve" else ("CANCELLED","DENIED")
            else:
                raise ValueError("invalid control")
            self.db.execute("UPDATE jobs SET state=?,approval=?,lease=NULL,expires=NULL WHERE id=?",
                            (new,ap,job))
            self.log(job,action)

    def _failure(self, row, reason):
        retry = row["tries"] <= row["retries"]
        self.db.execute("""UPDATE jobs SET state=?,due=?,lease=NULL,expires=NULL,
                          verdict=? WHERE id=?""",
             ("RETRYING" if retry else "FAILED", self.clock()+2**row["tries"],reason,row["id"]))
        self.log(row["id"],"failure",reason)
        if not retry and row["kind"]!="repair_plan":
            self._create("repair_plan","planner","repair-"+row["id"],parent=row["id"])

    def _recover(self):
        now = self.clock()
        expired = self.db.execute("""SELECT j.* FROM jobs j JOIN devices d ON d.name=j.device
            WHERE j.state='RUNNING' AND (j.expires<=? OR d.seen<=?)""",(now,now-TTL)).fetchall()
        for row in expired:
            self._failure(row,"TIMEOUT" if row["expires"]<=now else "OFFLINE")
        for row in self.db.execute("""SELECT * FROM jobs WHERE state IN
                  ('PENDING','READY','BLOCKED','RETRYING') AND due<=?""",(now,)).fetchall():
            blocked = self.db.execute("""SELECT 1 FROM deps d JOIN jobs j ON d.prerequisite=j.id
                  WHERE d.job=? AND j.state!='COMPLETED'""",(row["id"],)).fetchone()
            state = "BLOCKED" if blocked else "READY"
            if state != row["state"]:
                self.db.execute("UPDATE jobs SET state=? WHERE id=?",(state,row["id"]))
                self.log(row["id"],state)

    def claim(self, name, only=None):
        with self.change():
            if self.stopped():
                return
            self._recover()
            d = self.db.execute("SELECT * FROM devices WHERE name=?",(name,)).fetchone()
            if not d or d["seen"] <= self.clock()-TTL:
                return
            n = self.db.execute("SELECT count(*) FROM jobs WHERE device=? AND state='RUNNING'",
                                (name,)).fetchone()[0]
            if n>=d["slots"]:
                return
            for row in self.db.execute("""SELECT * FROM jobs WHERE state='READY'
                 AND (? IS NULL OR id=?) ORDER BY priority DESC,created,id""",(only,only)):
                if CAP[row["kind"]] not in json.loads(d["roles"]):
                    continue
                if d["simulated"] and row["source"]!="local":
                    continue
                token = uuid.uuid4().hex
                self.db.execute("""UPDATE jobs SET state='RUNNING', device=?,lease=?,
                       expires=?,tries=tries+1 WHERE id=?""",
                       (name,token,self.clock()+row["timeout"],row["id"]))
                self.log(row["id"],"claimed",name)
                return self._job(row["id"])

    def _owned(self, row):
        current = self._job(row["id"])
        if not (current["state"]=="RUNNING" and current["lease"]==row["lease"]
                and current["expires"]>self.clock() and not self.stopped()):
            raise PermissionError("stale lease")
        return current

    def checkpoint(self,row,step):
        with self.change():
            self._owned(row)
            self.db.execute("UPDATE jobs SET progress=?,checkpoint=? WHERE id=?",
               (step,json.dumps({"step":step}),row["id"]))
            self.log(row["id"],"checkpoint",str(step))

    def finish(self,row,result,passed=True):
        with self.change():
            current = self._owned(row)
            if not passed:
                self._failure(current,"REVIEW_FAILED")
                return
            self.db.execute("""UPDATE jobs SET state='COMPLETED',progress=100,lease=NULL,
                   expires=NULL,verdict='PASS',result=? WHERE id=?""",
                   (json.dumps(result,ensure_ascii=False,allow_nan=False),row["id"]))
            self.log(row["id"],"accepted",row["kind"])

    def device_status(self):
        return [dict(name=r["name"],roles=json.loads(r["roles"]),slots=r["slots"],
                     simulated=bool(r["simulated"]),online=self.clock()-r["seen"]<TTL)
                for r in self.db.execute("SELECT * FROM devices")]

    def jobs(self):
        return [self.get(r[0]) for r in self.db.execute("SELECT id FROM jobs ORDER BY created DESC LIMIT 100")]

    def logs(self, job):
        self._job(job)
        return [dict(r) for r in self.db.execute(
            "SELECT seq,t,action,detail FROM events WHERE job=? ORDER BY seq DESC LIMIT 50",(job,))]
