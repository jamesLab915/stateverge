"""Run the isolated test window. No installation or launchd registration."""
import hashlib, os, signal, ssl, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=Path.home()/'Library/Application Support/StateVerge/Bridge'
sys.path.insert(0,str(ROOT))
from stateverge_super_agent.core import phase5
from stateverge_super_agent.core.reconnect import ReconnectPolicy, RetryBudgetExceeded, parse_retry_after

def prepare(home):
    if home.name!='phase5' or home.resolve()!=home or home.stat().st_mode&0o077 or home.stat().st_uid!=os.getuid():
        raise PermissionError
    for file,digest,changes in [
        ('gateway.py','0b7a39aacdd8358adcf1b11917719d604a3b3292ddbfcb71102b1262bef4bf2c',
         [('from read_six import bridge','from stateverge_super_agent.core import phase5 as bridge'),
          ('sv.project.status.read','sv.sandbox.tasks'),('bridge.open_store','bridge.connect')]),
        ('oauth_runtime.py','a6070a6957cc54e1dacb898de2d5f0d933854ac0b037fa6c16400e42ac29af9e',
         [('sys.path.insert(0,str(BASE))',''),('18764','18784'),
          ("APP='jhhsws5pGAKrdkbXh9OoOyJDULLZiyVY'","APP='Jayy0kHB3UPtqE9IhvPgAwufuOaDwSZr'")])]:
        raw=(BASE/file).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('bridge revision')
        code=raw.decode().split("if __name__==")[0]
        for old,new in changes:
            if code.count(old)!=1:raise ValueError('adapter')
            code=code.replace(old,new)
        dest=home/file
        if not dest.exists():
            with dest.open('x') as f:f.write(code)
        if dest.is_symlink() or dest.read_text()!=code:raise PermissionError
    sys.path.insert(0,str(home))
    import oauth_runtime
    return oauth_runtime

def run(home):
    rt=prepare(home)
    stop=threading.Event()
    for sig in (signal.SIGINT,signal.SIGTERM):
        signal.signal(sig,lambda *_:stop.set())
    directory=home/'phase5-sandbox'
    q=phase5.connect(directory)
    def blocked():
        return stop.is_set() or (home/'STOP').exists() or (BASE/'STOP').exists() or q.stopped()
    if blocked():return
    for item in (BASE/'owner.sha256',BASE/'localhost.key',BASE/'ca.pem',BASE/'oauth-verified'):
        if item.resolve()!=item or item.stat().st_uid!=os.getuid() or item.stat().st_mode&0o077:raise PermissionError
    rt.keys=rt.pubkeys()
    if not rt.keys:raise PermissionError
    http=rt.server(18784,BASE/'ca.pem',BASE/'localhost.key',directory,rt.verify,'owner',rt.RESOURCE,rt.ISSUER)
    ctx=ssl.create_default_context(cafile=str(BASE/'ca.pem'))
    api=threading.Thread(target=http.serve_forever,daemon=True)
    worker=threading.Thread(target=phase5.worker,args=(directory,stop),daemon=True)
    api.start()
    child=None
    try:
        try:urllib.request.urlopen(rt.RESOURCE,data=b'{}',timeout=3,context=ctx)
        except urllib.error.HTTPError as e:
            if e.code!=401:raise
        else:raise PermissionError
        secret=subprocess.check_output(['/usr/bin/security','find-generic-password','-a','stateverge-readonly',
              '-s','local.stateverge.private-tunnel.verified','-w'],timeout=60).decode().strip()
        if not secret:raise PermissionError
        worker.start()
        refresh=time.monotonic()+900
        policy=ReconnectPolicy(max_attempts=5,base=2.0,cap=60.0,jitter=0.25,window_seconds=2700)
        log_path=home/'tunnel-events.log'
        def note(msg):
            with log_path.open('a') as fh:
                fh.write(time.strftime('%Y-%m-%dT%H:%M:%S')+' '+msg+'\n')
        client_log=home/'tunnel-client.log'
        def other_tunnel():
            out=subprocess.check_output(['/bin/ps','-ax','-o','pid=,command='],text=True)
            hits=[]
            for line in out.splitlines():
                if 'tunnel-client' in line and 'run' in line:
                    hits.append(line.strip().split(None,1)[0])
            if child and child.poll() is None:
                hits=[pid for pid in hits if pid!=str(child.pid)]
            return hits
        def last_retry_after():
            if not client_log.exists():
                return None
            text=client_log.read_text(errors='ignore')[-4000:]
            if '429' not in text and 'Too Many' not in text:
                return None
            for token in text.replace(',',' ').split():
                if token.lower().startswith('retry-after'):
                    continue
            import re
            m=re.search(r'Retry-After:\s*([0-9]+(?:\.[0-9]+)?)', text, re.I)
            return parse_retry_after(m.group(1) if m else None)
        while not blocked() and not policy.expired():
            if not worker.is_alive() or not api.is_alive():
                note('service_offline')
                raise RuntimeError('service offline')
            if time.monotonic()>=refresh:
                try:
                    rt.keys=rt.pubkeys()
                    if not rt.keys:raise PermissionError
                except Exception:
                    note('jwks_refresh_failed')
                    delay=policy.wait(stop)
                    if delay is None or blocked():break
                    continue
                refresh=time.monotonic()+900
            if not child or child.poll()!=None:
                extras=other_tunnel()
                if extras:
                    note('duplicate_tunnel_blocked pids='+','.join(extras))
                    raise RuntimeError('duplicate tunnel')
                if child and child.poll() is not None:
                    retry_after=last_retry_after()
                    note('tunnel_exit code='+str(child.returncode)+(' retry_after='+str(retry_after) if retry_after else ''))
                    try:
                        delay=policy.wait(stop, retry_after=retry_after)
                    except RetryBudgetExceeded:
                        note('reconnect_budget_exhausted')
                        raise RuntimeError('restart limit')
                    if delay is None or blocked():break
                log_fh=client_log.open('ab')
                child=subprocess.Popen([BASE/'tunnel-v0.0.23/tunnel-client','run','--profile-dir',home/'profiles',
                    '--profile','stateverge-sandbox','--mcp.oauth-trusted-origin',
                    'https://dev-3d2pz64zpx5c5hn7.us.auth0.com'],
                    env=dict(HOME=str(Path.home()),PATH='/usr/bin:/bin',
                    CA_BUNDLE=str(BASE/'ca.pem'),CONTROL_PLANE_API_KEY=secret),
                    stdout=log_fh,stderr=subprocess.STDOUT)
                note('sandbox_tunnel_started attempt='+str(policy.attempts+1))
                print('sandbox tunnel started',policy.attempts+1,flush=True)
            stop.wait(1)
    finally:
        stop.set()
        if child and child.poll() is None:
            child.terminate()
            try:child.wait(6)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        http.shutdown()
        http.server_close()
        if worker.ident:worker.join(16)
        q.db.close()

if __name__=='__main__':
    os.umask(0o077)
    run(Path(sys.argv[1]))
