"""Guarded GED teaching-material collect and write. No general filesystem access."""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / 'config' / 'ged_materials.json'
WRITE_FLAG = 'GED_WRITE'
AUDIT_NAME = 'audit.jsonl'
MAX_BYTES = 65536
MAX_VIDEO_BYTES = 50 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024
NAME = r'^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$'
VIDEO_SUFFIXES = {'.mp4', '.mov', '.webm'}
DENIED_MARKERS = ('私人别碰', '/Volumes/Stateverge/personal', '/Volumes/SV_BACKUP/hawaii_trip')
STOP_NAME = 'STOP'
PROGRESS_NAME = 'task-progress.json'
CLASS_NAME = 'classifications.json'
ALLOWED_DOWNLOAD_HOSTS = {'www.collectedny.org', 'collectedny.org'}


class GedDenied(PermissionError):
    pass


def load_config(path=None):
    cfg_path = Path(path or DEFAULT_CONFIG)
    data = json.loads(cfg_path.read_text(encoding='utf-8'))
    root = Path(data['materials_dir'])
    if not root.is_absolute():
        root = (ROOT / root).resolve()
    else:
        root = root.resolve()
    sources = []
    for item in data.get('authorized_local_sources', []):
        src = Path(item['path'])
        if not src.is_absolute():
            src = ROOT / src
        if src.is_symlink():
            raise GedDenied('symlink rejected')
        src = src.resolve()
        sources.append({**item, 'path': src})
    videos = []
    for item in data.get('authorized_video_sources', []):
        src = Path(item['path'])
        if not src.is_absolute():
            src = ROOT / src
        if src.is_symlink():
            raise GedDenied('symlink rejected')
        src = src.resolve()
        videos.append({**item, 'path': src})
    video_dir = Path(data.get('video_dir') or (root / 'videos'))
    if not video_dir.is_absolute():
        video_dir = (ROOT / video_dir).resolve()
    else:
        video_dir = video_dir.resolve()
    return {
        'materials_dir': root,
        'video_dir': video_dir,
        'authorized_local_sources': sources,
        'authorized_video_sources': videos,
        'allow_network_collect': bool(data.get('allow_network_collect', False)),
        'max_video_bytes': int(data.get('max_video_bytes') or MAX_VIDEO_BYTES),
        'authorized_public_downloads': data.get('authorized_public_downloads') or [],
        'max_download_bytes': int(data.get('max_download_bytes') or MAX_DOWNLOAD_BYTES),
    }


def stopped(root):
    path = Path(root) / STOP_NAME
    return path.exists() and not path.is_symlink()


def require_running(root, action):
    if stopped(root):
        audit(root, action, {'error': 'emergency_stop'}, False)
        raise GedDenied('emergency stop')


def set_progress(root, task_id, state, detail=None):
    path = Path(root) / PROGRESS_NAME
    payload = {'task_id': task_id, 'state': state, 'detail': detail or {}, 't': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.chmod(path, 0o600)
    return payload


def _audit_path(root):
    return root / AUDIT_NAME


def audit(root, action, detail, allowed):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    record = {
        't': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        'action': action,
        'allowed': bool(allowed),
        'detail': detail,
    }
    path = _audit_path(root)
    with path.open('a', encoding='utf-8') as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + '\n')
    os.chmod(path, 0o600)
    return record


def _is_relative_to(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _denied_location(path):
    text = str(path)
    return any(marker in text for marker in DENIED_MARKERS)


def resolve_material(root, name):
    if not isinstance(name, str) or not __import__('re').fullmatch(NAME, name):
        raise GedDenied('invalid name')
    if name in ('.', '..') or '/' in name or '\\' in name:
        raise GedDenied('invalid name')
    root = Path(root).resolve()
    candidate = root / name
    if candidate.exists() or candidate.is_symlink():
        resolved = candidate.resolve()
    else:
        resolved = (root / name).resolve()
    if candidate.is_symlink() or (resolved.exists() and resolved.is_symlink()):
        raise GedDenied('symlink rejected')
    if not _is_relative_to(resolved, root):
        raise GedDenied('path escape')
    if resolved.parent != root:
        raise GedDenied('path escape')
    return resolved


def ensure_root(root):
    root = Path(root)
    if root.exists() and (root.is_symlink() or root.resolve() != root):
        raise GedDenied('materials root must be a real directory')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_uid != os.getuid():
        raise GedDenied('owner')
    return root.resolve()


def list_materials(config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    names = []
    for item in sorted(root.iterdir()):
        if item.name in (AUDIT_NAME, WRITE_FLAG, 'videos', STOP_NAME, PROGRESS_NAME, CLASS_NAME) or item.name.startswith('.'):
            continue
        if item.is_symlink() or not item.is_file():
            continue
        names.append(item.name)
    video_root = cfg['video_dir']
    videos = []
    if video_root.exists():
        for item in sorted(video_root.iterdir()):
            if item.is_symlink() or not item.is_file():
                continue
            videos.append(item.name)
    audit(root, 'list', {'count': len(names), 'videos': len(videos)}, True)
    return {'materials': names, 'videos': videos, 'root': str(root)}


def read_material(name, config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    try:
        path = resolve_material(root, name)
        if not path.is_file() or path.is_symlink():
            raise GedDenied('missing')
        data = path.read_bytes()
        if len(data) > MAX_BYTES:
            raise GedDenied('too large')
        audit(root, 'read', {'name': name, 'sha256': hashlib.sha256(data).hexdigest()}, True)
        return {'name': name, 'sha256': hashlib.sha256(data).hexdigest(), 'text': data.decode('utf-8')}
    except Exception as exc:
        audit(root, 'read', {'name': name, 'error': type(exc).__name__}, False)
        raise


def write_material(name, text, *, allow_write=False, config=None, write_flag=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        require_running(root, 'write')
        if not isinstance(text, str) or not text or len(text.encode('utf-8')) > MAX_BYTES:
            raise GedDenied('invalid body')
        path = resolve_material(root, name)
        if path.exists() and path.is_symlink():
            raise GedDenied('symlink rejected')
        path.write_text(text, encoding='utf-8')
        os.chmod(path, 0o600)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        audit(root, 'write', {'name': name, 'sha256': digest}, True)
        return {'name': name, 'sha256': digest, 'written': True}
    except Exception as exc:
        audit(root, 'write', {'name': name, 'error': type(exc).__name__}, False)
        raise


def collect_local(source_id, dest_name=None, *, allow_write=False, config=None, write_flag=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    if cfg.get('allow_network_collect'):
        audit(root, 'collect', {'error': 'network collect disabled'}, False)
        raise GedDenied('network collect is not authorized')
    source = next((s for s in cfg['authorized_local_sources'] if s['id'] == source_id), None)
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        require_running(root, 'collect')
        if source is None:
            raise GedDenied('source not authorized')
        raw = Path(source['path'])
        if raw.is_symlink():
            raise GedDenied('symlink rejected')
        src = raw.resolve()
        if _denied_location(src):
            raise GedDenied('source denied')
        allowed_parents = {(ROOT / 'academy').resolve(), root}
        if not src.is_file():
            raise GedDenied('source missing')
        if not any(_is_relative_to(src, parent) for parent in allowed_parents):
            raise GedDenied('source outside academy')
        data = src.read_bytes()
        if len(data) > MAX_BYTES:
            raise GedDenied('too large')
        name = dest_name or source.get('dest_name') or src.name
        path = resolve_material(root, name)
        path.write_bytes(data)
        os.chmod(path, 0o600)
        digest = hashlib.sha256(data).hexdigest()
        audit(root, 'collect', {'source_id': source_id, 'name': name, 'sha256': digest}, True)
        return {'source_id': source_id, 'name': name, 'sha256': digest, 'collected': True}
    except Exception as exc:
        audit(root, 'collect', {'source_id': source_id, 'error': type(exc).__name__}, False)
        raise


def _looks_like_video(path, data):
    suffix = path.suffix.lower()
    if suffix not in VIDEO_SUFFIXES:
        return False
    if suffix == '.webm':
        return data.startswith(b'\x1aE\xdf\xa3')
    return b'ftyp' in data[:64]


def collect_video(source_id, dest_name=None, *, allow_write=False, config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    video_root = ensure_root(cfg['video_dir'])
    if not _is_relative_to(video_root, root):
        audit(root, 'collect_video', {'error': 'video dir escape'}, False)
        raise GedDenied('video dir escape')
    source = next((s for s in cfg['authorized_video_sources'] if s['id'] == source_id), None)
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        require_running(root, 'collect_video')
        if source is None:
            raise GedDenied('source not authorized')
        raw = Path(source['path'])
        if raw.is_symlink():
            raise GedDenied('symlink rejected')
        src = raw.resolve()
        if _denied_location(src):
            raise GedDenied('source denied')
        allowed_parents = {(ROOT / 'academy').resolve(), root, Path('/Users/ziweizhang/Documents/Codex/2026-12-17/new-chat-4/outputs').resolve()}
        if not src.is_file():
            raise GedDenied('source missing')
        if not any(_is_relative_to(src, parent) for parent in allowed_parents):
            raise GedDenied('source outside allowlist')
        data = src.read_bytes()
        if len(data) > cfg['max_video_bytes']:
            raise GedDenied('too large')
        if not _looks_like_video(src, data):
            raise GedDenied('unsupported type')
        name = dest_name or source.get('dest_name') or src.name
        path = resolve_material(video_root, name)
        path.write_bytes(data)
        os.chmod(path, 0o600)
        digest = hashlib.sha256(data).hexdigest()
        audit(root, 'collect_video', {'source_id': source_id, 'name': name, 'sha256': digest, 'bytes': len(data)}, True)
        return {'source_id': source_id, 'name': name, 'sha256': digest, 'bytes': len(data), 'collected': True}
    except Exception as exc:
        audit(root, 'collect_video', {'source_id': source_id, 'error': type(exc).__name__}, False)
        raise


def search_materials(query, config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    q = (query or '').strip().lower()
    hits = []
    catalog = []
    for item in cfg['authorized_local_sources'] + cfg['authorized_public_downloads'] + cfg['authorized_video_sources']:
        catalog.append({k: item.get(k) for k in ('id', 'title', 'url', 'license', 'filename', 'dest_name', 'note') if item.get(k)})
    listed = list_materials(cfg)
    for name in listed['materials'] + listed['videos']:
        catalog.append({'id': name, 'filename': name})
    for item in catalog:
        blob = json.dumps(item, ensure_ascii=False).lower()
        if not q or q in blob:
            hits.append(item)
    audit(root, 'search', {'query': query, 'hits': len(hits)}, True)
    return {'query': query, 'hits': hits}


def download_public(source_id, *, allow_write=False, config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    source = next((s for s in cfg['authorized_public_downloads'] if s['id'] == source_id), None)
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        require_running(root, 'download')
        if source is None:
            raise GedDenied('source not authorized')
        url = source['url']
        if not url.startswith('https://'):
            raise GedDenied('https required')
        host = urllib.parse.urlparse(url).hostname
        if host not in ALLOWED_DOWNLOAD_HOSTS:
            raise GedDenied('host not authorized')
        set_progress(root, source_id, 'DOWNLOADING', {'url': url})
        req = urllib.request.Request(url, headers={'User-Agent': 'StateVergeAcademyGED/1.0 (controlled educational download)'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status != 200:
                raise GedDenied('download failed')
            final = resp.geturl()
            if urllib.parse.urlparse(final).hostname not in ALLOWED_DOWNLOAD_HOSTS:
                raise GedDenied('redirect host not authorized')
            data = resp.read(cfg['max_download_bytes'] + 1)
        if len(data) > cfg['max_download_bytes']:
            raise GedDenied('too large')
        if not data.startswith(b'%PDF'):
            raise GedDenied('unsupported type')
        name = source.get('filename') or 'download.pdf'
        path = resolve_material(root, name)
        path.write_bytes(data)
        os.chmod(path, 0o600)
        digest = hashlib.sha256(data).hexdigest()
        record = {
            'source_id': source_id,
            'url': url,
            'license': source.get('license'),
            'name': name,
            'bytes': len(data),
            'sha256': digest,
            'downloaded': True,
        }
        audit(root, 'download', record, True)
        set_progress(root, source_id, 'DOWNLOADED', record)
        return record
    except Exception as exc:
        audit(root, 'download', {'source_id': source_id, 'error': type(exc).__name__}, False)
        set_progress(root, source_id, 'FAILED', {'error': type(exc).__name__})
        raise


def checksum_material(name, config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    try:
        path = resolve_material(root, name)
        if not path.is_file() or path.is_symlink():
            video = cfg['video_dir'] / name
            if video.is_file() and not video.is_symlink() and _is_relative_to(video.resolve(), cfg['video_dir']):
                path = video
            else:
                raise GedDenied('missing')
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        audit(root, 'checksum', {'name': name, 'sha256': digest, 'bytes': len(data)}, True)
        return {'name': name, 'sha256': digest, 'bytes': len(data)}
    except Exception as exc:
        audit(root, 'checksum', {'name': name, 'error': type(exc).__name__}, False)
        raise


def classify_material(name, category=None, *, allow_write=False, config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        require_running(root, 'classify')
        info = checksum_material(name, cfg)
        guessed = category or (
            'ged-math-packet' if name.endswith('.pdf') else
            'ged-video' if name.endswith(('.mp4', '.mov', '.webm')) else
            'ged-notes'
        )
        path = root / CLASS_NAME
        current = json.loads(path.read_text()) if path.exists() else {}
        current[name] = {'category': guessed, 'sha256': info['sha256'], 'bytes': info['bytes']}
        path.write_text(json.dumps(current, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.chmod(path, 0o600)
        audit(root, 'classify', {'name': name, 'category': guessed}, True)
        set_progress(root, name, 'CLASSIFIED', current[name])
        return {'name': name, **current[name]}
    except Exception as exc:
        audit(root, 'classify', {'name': name, 'error': type(exc).__name__}, False)
        raise


def task_progress(config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    path = root / PROGRESS_NAME
    data = json.loads(path.read_text()) if path.exists() else {'state': 'IDLE'}
    audit(root, 'progress', {'state': data.get('state')}, True)
    return data


def error_report(config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    path = root / AUDIT_NAME
    errors = []
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines()[-50:]:
            row = json.loads(line)
            if not row.get('allowed'):
                errors.append(row)
    audit(root, 'error_report', {'count': len(errors)}, True)
    return {'errors': errors, 'stopped': stopped(root)}


def engage_stop(config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    path = root / STOP_NAME
    path.write_text('stop\n', encoding='utf-8')
    os.chmod(path, 0o600)
    audit(root, 'emergency_stop', {'engaged': True}, True)
    set_progress(root, 'control', 'STOPPED')
    return {'stopped': True}


def clear_stop(config=None):
    cfg = config or load_config()
    root = ensure_root(cfg['materials_dir'])
    path = root / STOP_NAME
    if path.exists():
        path.unlink()
    audit(root, 'emergency_stop', {'engaged': False}, True)
    return {'stopped': False}
