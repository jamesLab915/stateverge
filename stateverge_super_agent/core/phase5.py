"""Isolated task gateway. No provider, shell, uploader or production executor."""
import hashlib
import json
import time
from pathlib import Path
from . import bridge, ged_materials, local_executor as executor
from .operations import CAP, DONE, open_store, validate

MODES = ('MANUAL', 'GOAL', 'AUTONOMOUS', 'PAUSED')
SAFE = ('project_status', 'review')
HIGH = ('deploy', 'spend', 'publish', 'account_change', 'sensitive_data', 'irreversible')
READ = {'get_project_status','get_system_status','get_device_status','get_task_status',
        'get_task_result','get_execution_logs','review_changes','list_tasks','get_autonomous_status',
        'list_ged_materials','read_ged_material','search_ged_materials','checksum_ged_material',
        'get_ged_task_progress','report_ged_error'}
OPERATOR = READ | {'submit_task','cancel_task','pause_task','resume_task','request_approval',
                   'set_project_goal','set_autonomous_mode','emergency_stop',
                   'collect_ged_resource','write_ged_material','collect_ged_video',
                   'download_ged_resource','classify_ged_material','engage_ged_stop','clear_ged_stop'}
REVIEWER = READ | {'approve_task','reject_task','emergency_stop'}
ROLES = {'reader':READ,'operator':OPERATOR,'reviewer':REVIEWER}
GED = {'list_ged_materials','read_ged_material','collect_ged_resource','write_ged_material','collect_ged_video',
       'search_ged_materials','download_ged_resource','classify_ged_material','checksum_ged_material',
       'get_ged_task_progress','report_ged_error','engage_ged_stop','clear_ged_stop'}
DESCRIPTIONS = {
 'submit_task':'Queue an isolated check. Use project_status for a Codex read and automatic verification. Reuse request_id for retries.',
 'pause_task':'Pause an isolated task and invalidate its lease.',
 'resume_task':'Resume a paused isolated task. Cannot override emergency stop.',
 'approve_task':'Separate reviewer only. Approve a proposal for human review, never execute a high-risk action.',
 'reject_task':'Separate reviewer only. Reject a pending proposal.',
 'set_project_goal':'Set an idempotent project verification goal.',
 'get_autonomous_status':'Read modes, goals, heartbeat, capacity and outstanding decisions.',
 'set_autonomous_mode':'Select scheduling policy in this sandbox only.',
 'emergency_stop':'Stop this sandbox queue. Only a local operator can unlock it.',
 'request_approval':'Request independent review of a proposal or an existing safe task. Supply one of risk or job_id.',
 'list_ged_materials':'List files in the allowlisted GED teaching-materials directory.',
 'read_ged_material':'Read one allowlisted GED teaching-material file by name.',
 'collect_ged_resource':'Copy one authorized local GED source into the teaching-materials directory.',
 'write_ged_material':'Write one file inside the GED teaching-materials directory.',
 'collect_ged_video':'Copy one authorized local GED sample video into the teaching-materials video directory.',
 'search_ged_materials':'Search the allowlisted Academy GED catalog and local files.',
 'download_ged_resource':'Download the one authorized public GED resource into the Academy GED directory.',
 'classify_ged_material':'Classify one GED file and store the category locally.',
 'checksum_ged_material':'Return SHA-256 and byte size for one GED file.',
 'get_ged_task_progress':'Read the current GED task progress record.',
 'report_ged_error':'Return recent denied or failed GED audit entries.',
 'engage_ged_stop':'Engage emergency stop for GED downloads and writes.',
 'clear_ged_stop':'Clear the GED emergency stop.'}
SCHEMA = """
CREATE TABLE IF NOT EXISTS sandbox_settings(k TEXT PRIMARY KEY,v TEXT);
CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY, creator TEXT, risk TEXT,
  state TEXT, reviewer TEXT, created REAL, decided REAL);
CREATE TABLE IF NOT EXISTS goals(id TEXT PRIMARY KEY, goal TEXT, job TEXT, created REAL);
CREATE TABLE IF NOT EXISTS memory(section TEXT, digest TEXT, body TEXT, observed REAL,
 PRIMARY KEY(section,digest));
CREATE TABLE IF NOT EXISTS checks(job TEXT PRIMARY KEY, followup TEXT UNIQUE, verdict TEXT);
"""
def connect(path):
    if Path(path).name!='phase5-sandbox':
        raise PermissionError('dedicated sandbox required')
    q=open_store(path)
    q.db.executescript(SCHEMA)
    return q

def remember(q):
    with q.change():
        for name in ('MASTER_PLAN','SYSTEM_ARCHITECTURE','PROJECT_STATUS','AUTHORIZATION_POLICY','DECISION_LOG'):
            path=executor.ROOT/'docs'/(name+'.md')
            if path.resolve()!=path or path.stat().st_size>131072:
                raise ValueError
            raw=path.read_bytes()
            q.db.execute('INSERT OR IGNORE INTO memory VALUES(?,?,?,?)',
                         (name,hashlib.sha256(raw).hexdigest(),raw.decode(),q.clock()))

def schema(name):
    if name in bridge.TOOLS and name not in ('submit_task','request_approval'):
        return bridge.schema(name)
    fields={}
    if name in ('approve_task','reject_task','pause_task','resume_task','request_approval'):
        fields['job_id']=bridge.ID
    if name in ('submit_task','set_project_goal','request_approval'):
        fields['request_id']=bridge.ID
    if name=='submit_task':
        fields.update(kind={'type':'string','enum':list(SAFE)},priority={'type':'integer','minimum':0,'maximum':100})
    if name=='request_approval':
        fields['risk']={'type':'string','enum':list(HIGH)}
    if name=='set_project_goal':
        fields['goal']={'type':'string','enum':['verify_project','review_changes']}
    if name=='set_autonomous_mode':
        fields['mode']={'type':'string','enum':list(MODES)}
    if name=='read_ged_material':
        fields['name']={'type':'string','pattern':ged_materials.NAME}
    if name=='write_ged_material':
        fields['name']={'type':'string','pattern':ged_materials.NAME}
        fields['text']={'type':'string','minLength':1,'maxLength':ged_materials.MAX_BYTES}
    if name in ('collect_ged_resource','collect_ged_video','download_ged_resource'):
        fields['source_id']={'type':'string','pattern':r'^[a-zA-Z0-9_-]{1,48}$'}
        if name!='download_ged_resource':
            fields['dest_name']={'type':'string','pattern':ged_materials.NAME}
    if name in ('checksum_ged_material','classify_ged_material'):
        fields['name']={'type':'string','pattern':ged_materials.NAME}
    if name=='classify_ged_material':
        fields['category']={'type':'string','pattern':r'^[A-Za-z0-9_-]{1,48}$'}
    if name=='search_ged_materials':
        fields['query']={'type':'string','pattern':r'^[A-Za-z0-9 ._:-]{0,64}$'}
    required=[k for k in fields if k not in ('priority','dest_name','category','query') and not (name=='request_approval' and k in ('job_id','risk'))]
    return dict(name=name,description=DESCRIPTIONS[name],inputSchema=dict(type='object',properties=fields,
                required=required,additionalProperties=False),annotations=dict(readOnlyHint=name in READ,
                destructiveHint=name in ('reject_task','emergency_stop'),openWorldHint=False))

def mode(q):
    if q.stopped():return 'EMERGENCY_STOP'
    row=q.db.execute("SELECT v FROM sandbox_settings WHERE k='mode'").fetchone()
    return row[0] if row else 'MANUAL'

def status(q):
    return dict(mode=mode(q),budget_cents=0,devices=q.device_status(),
        goals=[dict(r) for r in q.db.execute('SELECT * FROM goals ORDER BY created DESC LIMIT 20')],
        pending=[dict(r) for r in q.db.execute("SELECT id,risk,state FROM decisions WHERE state='WAITING_APPROVAL' LIMIT 50")],
        memory_versions=q.db.execute('SELECT count(*) FROM memory').fetchone()[0],
        checks=[dict(r) for r in q.db.execute('SELECT * FROM checks ORDER BY rowid DESC LIMIT 20')],
        queue={r[0]:r[1] for r in q.db.execute('SELECT state,count(*) FROM jobs GROUP BY state')})

def dispatch(q,role,actor,name,args):
    safe=name if isinstance(name,str) and name in OPERATOR|REVIEWER else 'unknown'
    try:
        if not actor or name not in ROLES.get(role,()) or type(args)!=dict:raise PermissionError
        spec=schema(name)['inputSchema']
        if set(args)-spec['properties'].keys() or set(spec['required'])-args.keys():raise ValueError
        for k,v in args.items():
            f=spec['properties'][k]
            if k=='priority':
                if type(v)!=int or not 0<=v<=100:raise ValueError
            elif 'enum' in f:
                if v not in f['enum']:raise ValueError
            elif name in GED:
                if not isinstance(v,str) or not v or len(v)>ged_materials.MAX_BYTES:raise ValueError
                if k!='text' and ('/' in v or '\\' in v or '..' in v):raise ValueError
            else:validate(v)
        result=apply(q,actor,name,args)
    except Exception:
        q.log(None,'denied',safe)
        raise
    q.log(args.get('job_id'),'allowed',role+'_'+safe)
    return result

def apply(q,actor,name,args):
    j=args.get('job_id')
    request=args.get('request_id')
    if name=='get_autonomous_status':return status(q)
    if name=='list_ged_materials':return ged_materials.list_materials()
    if name=='read_ged_material':return ged_materials.read_material(args['name'])
    if name=='search_ged_materials':return ged_materials.search_materials(args.get('query',''))
    if name=='checksum_ged_material':return ged_materials.checksum_material(args['name'])
    if name=='get_ged_task_progress':return ged_materials.task_progress()
    if name=='report_ged_error':return ged_materials.error_report()
    if name in READ:
        if name=='get_execution_logs':q._job(j)
        data=bridge.invoke(q,name,args,False)
        if name=='get_task_result':
            check=q.db.execute('SELECT * FROM checks WHERE job=?',(j,)).fetchone()
            data['acceptance']=dict(check) if check else None
        return data
    if name=='emergency_stop':
        q.control('stop')
        return status(q)
    if q.stopped():raise PermissionError
    if name=='cancel_task':
        if q._job(j)['source']!='mcp':raise PermissionError
        q.control('cancel',j)
        return q.get(j)
    with q.change():
        if q.stopped():raise PermissionError
        if name=='collect_ged_resource':
            return ged_materials.collect_local(args['source_id'],args.get('dest_name'),allow_write=True)
        if name=='write_ged_material':
            return ged_materials.write_material(args['name'],args['text'],allow_write=True)
        if name=='collect_ged_video':
            return ged_materials.collect_video(args['source_id'],args.get('dest_name'),allow_write=True)
        if name=='download_ged_resource':
            return ged_materials.download_public(args['source_id'],allow_write=True)
        if name=='classify_ged_material':
            return ged_materials.classify_material(args['name'],args.get('category'),allow_write=True)
        if name=='engage_ged_stop':
            return ged_materials.engage_stop()
        if name=='clear_ged_stop':
            return ged_materials.clear_stop()
        if name=='set_autonomous_mode':
            m=args['mode']
            q.db.execute("INSERT OR REPLACE INTO sandbox_settings VALUES('mode',?)",(m,))
            if m=='PAUSED':
                q.db.execute("UPDATE jobs SET state='PENDING',lease=NULL,expires=NULL WHERE state='RUNNING'")
            q.log(None,'mode',m)
            return {'mode':m}
        if name in ('submit_task','set_project_goal'):
            if name=='set_project_goal':
                goal=args['goal']
                row=q.db.execute('SELECT * FROM goals WHERE id=?',(request,)).fetchone()
                if row and row['goal']!=goal:raise ValueError
                q.db.execute('INSERT OR IGNORE INTO goals VALUES(?,?,NULL,?)',(request,goal,q.clock()))
                return {'goal_id':request,'goal':goal}
            job=q._create(args['kind'],'mcp',request,args.get('priority',50))
            return q.get(job)
        if name in ('pause_task','resume_task'):
            row=q._job(j)
            if row['source']!='mcp' or row['state'] in DONE|{'WAITING_APPROVAL'}:raise PermissionError
            if (row['state']=='PAUSED')!=(name=='resume_task'):raise ValueError
            state='PAUSED' if name=='pause_task' else 'PENDING'
            q.db.execute('UPDATE jobs SET state=?,lease=NULL,expires=NULL WHERE id=?',(state,j))
            return q.get(j)
        if name=='request_approval':
            risk=args.get('risk')
            if bool(j)==bool(risk):raise ValueError
            if j:
                row=q._job(j)
                if row['source']!='mcp' or row['state'] not in ('PENDING','READY','PAUSED'):raise PermissionError
                q.db.execute("UPDATE jobs SET state='WAITING_APPROVAL',approval='REQUESTED' WHERE id=?",(j,))
            else:j='risk_'+hashlib.sha256(request.encode()).hexdigest()[:32]
            q.db.execute("INSERT INTO decisions VALUES(?,?,?,'WAITING_APPROVAL',NULL,?,NULL)",
                         (j,actor,risk or 'safe_check',q.clock()))
            q.log(j,'review_requested',risk or 'safe_check')
            return {'job_id':j,'state':'WAITING_APPROVAL','executable':not risk}
        if name not in ('approve_task','reject_task'):raise PermissionError
        row=q.db.execute('SELECT * FROM decisions WHERE id=?',(j,)).fetchone()
        if not row or row['state']!='WAITING_APPROVAL' or actor==row['creator']:raise PermissionError
        yes=name=='approve_task'
        outcome='REJECTED'
        if row['risk']=='safe_check':
            if q._job(j)['state']!='WAITING_APPROVAL':raise ValueError
            if yes:outcome='APPROVED'
            q.db.execute('UPDATE jobs SET state=?,approval=? WHERE id=?',
                         ('PENDING' if yes else 'CANCELLED',outcome,j))
        elif yes:outcome='REQUIRES_EXTERNAL_AUTHORIZATION'
        q.db.execute('UPDATE decisions SET state=?,reviewer=?,decided=? WHERE id=?',(outcome,actor,q.clock(),j))
        return {'state':outcome,'executed':False}

def reconcile(q):
    with q.change():
        m=mode(q)
        q.db.execute("UPDATE decisions SET state='CANCELLED' WHERE state='WAITING_APPROVAL' AND id IN (SELECT id FROM jobs WHERE state='CANCELLED')")
        if m in ('PAUSED','EMERGENCY_STOP'):return
        if m=='AUTONOMOUS':
            digest=hashlib.sha256(executor.STATUS.read_bytes()).hexdigest()
            previous=q.db.execute("SELECT v FROM sandbox_settings WHERE k='observed'").fetchone()
            if not previous or previous[0]!=digest:
                q._create('project_status','planner','watch-'+digest[:36],priority=20)
                q.db.execute("INSERT OR REPLACE INTO sandbox_settings VALUES('observed',?)",(digest,))
        if m in ('GOAL','AUTONOMOUS'):
            for g in q.db.execute('SELECT * FROM goals WHERE job IS NULL ORDER BY created LIMIT 5').fetchall():
                k='project_status' if g['goal']=='verify_project' else 'review'
                j=q._create(k,'planner','goal-'+hashlib.sha256(g['id'].encode()).hexdigest()[:36],priority=75)
                q.db.execute('UPDATE goals SET job=? WHERE id=?',(j,g['id']))
        for row in q.db.execute("""SELECT * FROM jobs WHERE state='COMPLETED' AND kind='project_status'
            AND id NOT IN (SELECT job FROM checks) LIMIT 10""").fetchall():
            j=row['id']
            child=q._create('review','planner','verify-'+j,parent=j,deps=[j],priority=80)
            q.db.execute("INSERT INTO checks VALUES(?,?,'PENDING')",(j,child))
            q.log(j,'followup',child)
        for c in q.db.execute("SELECT * FROM checks WHERE verdict='PENDING'").fetchall():
            child=q._job(c['followup'])
            if child['state'] in DONE:
                ok=child['state']=='COMPLETED' and child['verdict']=='PASS'
                outcome='PASS' if ok else 'FAILED'
                q.db.execute('UPDATE checks SET verdict=? WHERE job=?',(outcome,c['job']))
                q.log(c['job'],'acceptance',outcome)

def step(q):
    reconcile(q)
    if mode(q) in ('PAUSED','EMERGENCY_STOP'):return
    with q.change():
        if mode(q) in ('PAUSED','EMERGENCY_STOP'):return
        q._recover()
        row=q.db.execute("""SELECT id FROM jobs WHERE state='READY' AND kind IN ('project_status','review')
                   ORDER BY priority DESC,created,id LIMIT 1""").fetchone()
    if not row:return
    job=q.claim('local-pro',row[0])
    if not job:return
    if mode(q) in ('PAUSED','EMERGENCY_STOP'):return
    if job['kind']=='review' and job['parent']:
        parent=q.get(job['parent'],True)
        result=parent['result']
        try:
            tests={'hash':result['sha256']==hashlib.sha256(executor.STATUS.read_bytes()).hexdigest(),
                   'fields':set(result['summary'])=={'阶段','进度','下一步','限制'},
                   'transport':result['operation']=='fs/readFile' and result['executor']=='codex app-server',
                   'budget':parent['cost']==0}
            q.finish(job,tests,all(tests.values()))
        except PermissionError:pass
    else:executor.execute(q,job)
    reconcile(q)
    return job['id']

def worker(directory,stop):
    q=connect(directory)
    try:
        remember(q)
        last=-100
        while not stop.is_set():
            try:
                if time.monotonic()-last>=10:
                    q.register('local-pro',['codex','git'])
                    last=time.monotonic()
                if not step(q):stop.wait(.4)
            except Exception:
                q.log(None,'recover','worker_exception')
                stop.wait(1)
    finally:q.db.close()

VERSIONS=bridge.VERSIONS

def rpc(q,req,writable=False,ready=True):
    if not isinstance(req,dict) or req.get('jsonrpc')!='2.0' or not ready:
        raise PermissionError
    method=req.get('method')
    if method=='tools/list':
        return {'tools':[schema(n) for n in sorted(OPERATOR)]}
    if method!='tools/call':
        return bridge.rpc(q,req,False,ready)
    try:
        p=req['params']
        name=p['name']
        data=dispatch(q,'operator','pinned_owner',name,p.get('arguments',{}))
        if name=='submit_task':
            deadline=time.monotonic()+6
            while time.monotonic()<deadline and mode(q) not in ('PAUSED','EMERGENCY_STOP'):
                data=apply(q,'pinned_owner','get_task_result',{'job_id':data['id']})
                if data['state'] in DONE and (data['kind']!='project_status' or
                        data['state']!='COMPLETED' or (data['acceptance'] or {}).get('verdict')=='PASS'):
                    break
                time.sleep(.15)
        return dict(isError=False,structuredContent=data,content=[dict(type='text',text=json.dumps(data,ensure_ascii=False))])
    except Exception:
        return dict(isError=True,content=[dict(type='text',text='SANDBOX_REQUEST_DENIED_OR_UNAVAILABLE')])
