"""Run the local sandbox HTTPS gateway without claiming the shared production tunnel."""
import os, signal, ssl, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BASE = Path.home() / 'Library/Application Support/StateVerge/Bridge'
sys.path.insert(0, str(ROOT))
from scripts.ops.sandbox_service import prepare
from stateverge_super_agent.core import phase5

def run(home):
    rt = prepare(home)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    directory = home / 'phase5-sandbox'
    q = phase5.connect(directory)
    def blocked():
        return stop.is_set() or (home / 'STOP').exists() or (BASE / 'STOP').exists() or q.stopped()
    if blocked():
        return
    rt.keys = rt.pubkeys()
    if not rt.keys:
        raise PermissionError
    http = rt.server(18784, BASE / 'ca.pem', BASE / 'localhost.key', directory, rt.verify, 'owner', rt.RESOURCE, rt.ISSUER)
    ctx = ssl.create_default_context(cafile=str(BASE / 'ca.pem'))
    api = threading.Thread(target=http.serve_forever, daemon=True)
    worker = threading.Thread(target=phase5.worker, args=(directory, stop), daemon=True)
    api.start()
    try:
        try:
            urllib.request.urlopen(rt.RESOURCE, data=b'{}', timeout=3, context=ctx)
        except urllib.error.HTTPError as e:
            if e.code != 401:
                raise
        else:
            raise PermissionError
        worker.start()
        print('sandbox gateway ready', flush=True)
        refresh = time.monotonic() + 900
        while not blocked():
            if not worker.is_alive() or not api.is_alive():
                raise RuntimeError('service offline')
            if time.monotonic() >= refresh:
                rt.keys = rt.pubkeys()
                if not rt.keys:
                    raise PermissionError
                refresh = time.monotonic() + 900
            stop.wait(1)
    finally:
        stop.set()
        http.shutdown()
        http.server_close()
        if worker.ident:
            worker.join(16)
        q.db.close()

if __name__ == '__main__':
    os.umask(0o077)
    run(Path(sys.argv[1]))
