"""Guarded GED teaching-material collect and write. No general filesystem access."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / 'config' / 'ged_materials.json'
WRITE_FLAG = 'GED_WRITE'
AUDIT_NAME = 'audit.jsonl'
MAX_BYTES = 65536
MAX_VIDEO_BYTES = 50 * 1024 * 1024
NAME = r'^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$'
VIDEO_SUFFIXES = {'.mp4', '.mov', '.webm'}
DENIED_MARKERS = ('私人别碰', '/Volumes/Stateverge/personal', '/Volumes/SV_BACKUP/hawaii_trip')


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
    }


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
        if item.name in (AUDIT_NAME, WRITE_FLAG, 'videos') or item.name.startswith('.'):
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
