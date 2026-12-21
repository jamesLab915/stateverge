"""Report Phase 5 health without printing secrets."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
import urllib.request
from pathlib import Path

BRIDGE = Path.home() / 'Library/Application Support/StateVerge/Bridge'
PHASE5 = Path.home() / 'Documents/Codex/2026-12-17/new-chat-4/work/phase5'
AUTH = Path.home() / '.codex/auth.json'


def port_state(port):
    r = subprocess.run(['/usr/sbin/lsof', '-nP', f'-iTCP:{port}', '-sTCP:LISTEN'],
                       capture_output=True, text=True)
    return 'listen' if r.returncode == 0 and r.stdout.strip() else 'closed'


def heartbeat(db):
    if not db.exists():
        return {'db': 'missing'}
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    row = con.execute("SELECT t FROM events WHERE action='heartbeat' ORDER BY seq DESC LIMIT 1").fetchone()
    devices = [dict(name=r[0], seen=r[1]) for r in con.execute('SELECT name, seen FROM devices')]
    con.close()
    now = time.time()
    last = row[0] if row else None
    return {
        'last_heartbeat_age_s': None if last is None else round(now - last, 1),
        'devices': [{'name': d['name'], 'age_s': round(now - d['seen'], 1)} for d in devices],
    }


def jwt_window(token):
    import base64
    if not isinstance(token, str) or token.count('.') != 2:
        return {'present': bool(token), 'jwt': False}
    payload = token.split('.')[1]
    payload += '=' * ((4 - len(payload) % 4) % 4)
    claims = json.loads(base64.urlsafe_b64decode(payload))
    exp = claims.get('exp')
    now = time.time()
    return {
        'present': True,
        'jwt': True,
        'expired': bool(exp and exp < now),
        'seconds_left': int(exp - now) if isinstance(exp, (int, float)) else None,
    }


def oauth_status():
    out = {'jwks': None, 'codex_auth': None, 'refresh_token_present': False}
    try:
        url = 'https://dev-3d2pz64zpx5c5hn7.us.auth0.com/.well-known/jwks.json'
        with urllib.request.urlopen(url, timeout=8) as r:
            keys = json.loads(r.read(100000)).get('keys') or []
            out['jwks'] = {'http': r.status, 'key_count': len(keys)}
    except Exception as exc:
        out['jwks'] = {'error': type(exc).__name__, 'code': getattr(exc, 'code', None)}
    if AUTH.exists():
        data = json.loads(AUTH.read_text())
        tokens = data.get('tokens') or {}
        out['codex_auth'] = {
            'auth_mode': data.get('auth_mode'),
            'last_refresh': data.get('last_refresh'),
            'access_token': jwt_window(tokens.get('access_token')),
            'id_token': jwt_window(tokens.get('id_token')),
        }
        rt = tokens.get('refresh_token')
        out['refresh_token_present'] = isinstance(rt, str) and len(rt) > 10
    return out


def connections():
    ps = subprocess.check_output(['/bin/ps', '-ax', '-o', 'pid=,command='], text=True)
    tunnels = []
    mcp = []
    for line in ps.splitlines():
        if 'tunnel-client' in line:
            tunnels.append(line.strip()[:160])
        if 'read_six.py' in line or 'sandbox_service.py' in line or 'bridge_service.py' in line:
            mcp.append(line.strip()[:160])
    return {
        'primary_tunnel_id': 'tunnel_6b25aff20f808191944d2828da770c87',
        'tunnel_processes': tunnels,
        'bridge_processes': mcp,
        'ports': {str(p): port_state(p) for p in (18764, 18765, 18784, 18785)},
        'readonly_profile': str(BRIDGE / 'profiles/stateverge-readonly.yaml'),
        'sandbox_profile': str(PHASE5 / 'profiles/stateverge-sandbox.yaml'),
        'dedicated_sandbox_profile': str(PHASE5 / 'dedicated-profiles/stateverge-sandbox-dedicated.yaml'),
        'dedicated_profile_present': (PHASE5 / 'dedicated-profiles/stateverge-sandbox-dedicated.yaml').is_file(),
        'note': 'profile presence does not establish tunnel readiness',
    }


def main():
    report = {
        'phase5_code': str(Path(__file__).resolve().parents[2]),
        'phase5_runtime': str(PHASE5),
        'heartbeat_sandbox': heartbeat(PHASE5 / 'phase5-sandbox/operations.sqlite'),
        'heartbeat_readonly_queue': heartbeat(BRIDGE / 'tasks/operations.sqlite'),
        'oauth': oauth_status(),
        'connections': connections(),
        'stop_bridge': (BRIDGE / 'STOP').exists(),
        'stop_phase5': (PHASE5 / 'STOP').exists(),
        'readonly_keychain_item_present': subprocess.run(
            ['/usr/bin/security', 'find-generic-password', '-a', 'stateverge-readonly',
             '-s', 'local.stateverge.private-tunnel.verified'],
            capture_output=True).returncode == 0,
        'sandbox_keychain_item_present': subprocess.run(
            ['/usr/bin/security', 'find-generic-password', '-a', 'stateverge-sandbox',
             '-s', 'local.stateverge.private-tunnel.verified'],
            capture_output=True).returncode == 0,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    os.umask(0o077)
    main()
