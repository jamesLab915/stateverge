"""Local App Server transport. No account, chat turn or external model is required."""
import base64
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import tempfile
import time

from .operations import CAP

ROOT = Path(__file__).resolve().parents[2]
STATUS = ROOT / "docs/PROJECT_STATUS.md"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex")


def project_status(cancelled=lambda:False):
    """Only this fixed document can be requested. Do not accept paths or shell input."""
    if STATUS.resolve(strict=True) != STATUS or STATUS.stat().st_size > 16384:
        raise PermissionError("invalid document")
    with tempfile.TemporaryDirectory() as raw:
        home = Path(raw).resolve()
        (home/"codex").mkdir(mode=0o700)
        proc = subprocess.Popen([str(CODEX),"app-server","--listen","stdio://"],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            cwd=home,bufsize=0,env={"HOME":str(home),"CODEX_HOME":str(home/"codex"),
                                     "TMPDIR":str(home),"PATH":"/usr/bin:/bin"})
        try:
            deadline = time.monotonic()+15
            pending = b""
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout,selectors.EVENT_READ)
                def rpc(number,method,params):
                    nonlocal pending
                    body = {"method":method,"params":params}
                    if number:
                        body["id"] = number
                    proc.stdin.write(json.dumps(body).encode()+b"\n")
                    if not number:
                        return
                    while time.monotonic()<deadline and not cancelled():
                        if b"\n" not in pending:
                            if not selector.select(.15):
                                continue
                            data = os.read(proc.stdout.fileno(),65536)
                            if not data or len(pending)>1048576:
                                raise RuntimeError("transport")
                            pending += data
                            continue
                        line,pending = pending.split(b"\n",1)
                        reply = json.loads(line)
                        if "method" in reply:
                            if "id" in reply:
                                raise PermissionError("unexpected request")
                            continue
                        if reply.get("id")==number:
                            return reply["result"]
                    raise TimeoutError("interrupted or timed out")
                rpc(1,"initialize",{"clientInfo":{"name":"stateverge","version":"1.0"}})
                rpc(None,"initialized",{})
                result = rpc(2,"fs/readFile",{"path":str(STATUS)})
            data = base64.b64decode(result["dataBase64"],validate=True)
            if data!=STATUS.read_bytes():
                raise ValueError("changed")
            # Export only explicitly public summary fields, never arbitrary file contents.
            fields = {}
            for line in data.decode().splitlines():
                for key in ("阶段","进度","下一步","限制"):
                    if line.startswith(key+"｜"):
                        fields[key] = line.split("｜",1)[1][:180]
            return {"executor":"codex app-server","operation":"fs/readFile",
                    "summary":fields,"sha256":hashlib.sha256(data).hexdigest()}
        finally:
            proc.stdin.close()
            proc.stdout.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def changes():
    def git(*args):
        return subprocess.check_output(["/usr/bin/git","--no-optional-locks","-c",
                "core.fsmonitor=false","-c","core.hooksPath=/dev/null",*args],
                cwd=ROOT,env={"PATH":"/usr/bin:/bin","GIT_CONFIG_NOSYSTEM":"1",
                               "GIT_CONFIG_GLOBAL":"/dev/null"},timeout=5).decode().strip()
    return {"head":git("rev-parse","HEAD"),"summary":git("diff","--no-ext-diff","--no-textconv",
            "--shortstat","1a3c2f13bb5bd90927439a53dda380ee4735ba45"),
            "pending_files":len(git("status","--porcelain","-unormal").splitlines())}


def facts(queue):
    return {r["k"]:json.loads(r["v"]) for r in queue.db.execute(
        "SELECT * FROM controls WHERE k IN ('inventory','backup','observed')")}


def overview(queue):
    snapshot = facts(queue)
    jobs = queue.jobs()
    alerts = []
    inventory = snapshot.get("inventory",{})
    if inventory.get("low"):
        alerts.append("LOW_STOCK")
    if inventory.get("path_warning"):
        alerts.append("PATH_MISSING")
    if not snapshot.get("backup",{}).get("verified"):
        alerts.append("BACKUP_UNVERIFIED")
    devices = queue.device_status()
    if any(not d["online"] for d in devices):
        alerts.append("DEVICE_OFFLINE")
    if queue.stopped():
        alerts.append("STOPPED")
    failed = queue.db.execute("SELECT count(*) FROM jobs WHERE state='FAILED'").fetchone()[0]
    if failed:
        alerts.append("TASK_FAILED")
    models = queue.db.execute("SELECT count(*),coalesce(sum(allowed),0),coalesce(sum(cost),0) FROM model_usage").fetchone()
    total,complete,spent = queue.db.execute("""SELECT count(*),coalesce(sum(state='COMPLETED'),0),
                                           coalesce(sum(cost),0) FROM jobs""").fetchone()
    return dict(snapshot, jobs=jobs,devices=devices,alerts=alerts, stopped=queue.stopped(),
           agents=[{"name":name,"tasks":sum(CAP[j["kind"]]==name for j in jobs)}
                   for name in sorted(set(CAP.values()))],
           models={"requests":models[0],"calls":models[1],"budget_cents":0},
           cost_cents=spent+models[2],total=total,completed=complete,failed=failed)


def model_gate(queue, job, provider, estimated_cents):
    """No provider, even a 'free' one, is authorized in this release."""
    if type(estimated_cents) is not int or estimated_cents < 0:
        raise ValueError("cost")
    with queue.change():
        queue._job(job)
        reason = "BUDGET_DENIED" if estimated_cents>0 else "PROVIDER_DISABLED"
        queue.db.execute("INSERT INTO model_usage VALUES(?,?,?,?,?)",
                         (queue.clock(),job,"local" if provider=="local" else "external",0,0))
        queue.log(job,"security_gate",reason)
    return False


def plan(queue,row):
    """Decompose a diagnostic into verifiable work, not production actions."""
    parent = row["id"]
    goals = ROOT/"docs/MASTER_PLAN.md"
    if not goals.is_file() or goals.is_symlink():
        raise ValueError("no plan")
    requested = [s[3:] for s in goals.read_text().splitlines() if s.startswith("P0 ")]
    if not requested or set(requested)-{"project_status","inventory","review","check_backup"}:
        raise ValueError("unsupported goal")
    alerts = overview(queue)["alerts"]
    with queue.change():
        queue._owned(row)
        ids = [queue._create(k,"planner",k+"-"+parent,parent=parent,deps=[parent]) for k in requested]
        review = queue._create("accept","planner","accept-"+parent,deps=ids,parent=parent)
        if "LOW_STOCK" in alerts:
            ids.append(queue._create("supply_plan","planner","supply-"+parent,parent=parent))
        if any(a in alerts for a in ("PATH_MISSING","TASK_FAILED","BACKUP_UNVERIFIED")):
            ids.append(queue._create("repair_plan","planner","repair-"+parent,parent=parent))
    return {"children":ids,"quality_gate":review,"alerts":alerts}


def execute(queue,row):
    job,kind = row["id"],row["kind"]
    def cancelled():
        return queue.stopped() or queue._job(job)["lease"]!=row["lease"]
    try:
        if not json.loads(row["checkpoint"]).get("step"):
            queue.checkpoint(row,20)
        snapshot = facts(queue)
        if kind=="project_status":
            answer = project_status(cancelled)
        elif kind=="review":
            answer = changes()
        elif kind=="diagnose":
            answer = plan(queue,row)
        elif kind=="inventory":
            answer = snapshot.get("inventory")
        elif kind=="check_backup":
            answer = snapshot.get("backup")
        elif kind=="supply_plan":
            inv = snapshot["inventory"]
            answer = {"suggested":inv["replenish_clips"],"actions":inv["tasks"]}
        elif kind=="repair_plan":
            answer = {"issues":overview(queue)["alerts"],"action":"inspect_evidence",
                      "failed_step":queue._job(row["parent"])["verdict"] if row["parent"] else None}
        elif kind=="accept":
            answer = {"dependencies_verified":True,"deployment":False}
        else:
            raise PermissionError("rejected")
        queue.checkpoint(row,80)
        passed = bool(answer) and (kind!="project_status" or bool(answer.get("summary")))
        if kind=="check_backup":
            passed = bool(answer and answer.get("verified"))
        queue.finish(row,answer,passed)
    except Exception:
        if not cancelled():
            with queue.change():
                current = queue._job(job)
                if current["lease"]==row["lease"]:
                    queue._failure(current,"EXECUTOR_ERROR")
    return queue.get(job,True)
