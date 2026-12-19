"""Run the isolated test window. No installation or launchd registration."""
import hashlib, os, signal, ssl, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=Path.home()/'Library/Application Support/StateVerge/Bridge'
sys.path.insert(0,str(ROOT))
from stateverge_super_agent.core import phase5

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
        end=time.monotonic()+2700
        refresh=time.monotonic()+900
        attempts=0
        while not blocked() and time.monotonic()<end:
            if not worker.is_alive() or not api.is_alive():raise RuntimeError('service offline')
            if time.monotonic()>=refresh:
                rt.keys=rt.pubkeys()
                if not rt.keys:raise PermissionError
                refresh=time.monotonic()+900
            if not child or child.poll()!=None:
                if attempts>=5:raise RuntimeError('restart limit')
                if attempts and (stop.wait(2**attempts) or blocked()):break
                child=subprocess.Popen([BASE/'tunnel-v0.0.23/tunnel-client','run','--profile-dir',home/'profiles',
                    '--profile','stateverge-sandbox'],env=dict(HOME=str(Path.home()),PATH='/usr/bin:/bin',
                    CA_BUNDLE=str(BASE/'ca.pem'),CONTROL_PLANE_API_KEY=secret),
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                attempts+=1
                print('sandbox tunnel started',attempts,flush=True)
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
