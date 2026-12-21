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
NAME = r'^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$'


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
    return {
        'materials_dir': root,
        'authorized_local_sources': sources,
        'allow_network_collect': bool(data.get('allow_network_collect', False)),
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
        # resolve() on a non-existent path still collapses .. if present; name is already sanitized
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
        if item.name in (AUDIT_NAME, WRITE_FLAG) or item.name.startswith('.'):
            continue
        if item.is_symlink() or not item.is_file():
            continue
        names.append(item.name)
    audit(root, 'list', {'count': len(names)}, True)
    return {'materials': names, 'root': str(root)}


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
    flag = Path(write_flag) if write_flag else root / WRITE_FLAG
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        if not flag.exists() or flag.is_symlink() or flag.stat().st_uid != os.getuid():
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
    flag = Path(write_flag) if write_flag else root / WRITE_FLAG
    if cfg.get('allow_network_collect'):
        audit(root, 'collect', {'error': 'network collect disabled'}, False)
        raise GedDenied('network collect is not authorized')
    source = next((s for s in cfg['authorized_local_sources'] if s['id'] == source_id), None)
    try:
        if not allow_write:
            raise GedDenied('write permission required')
        if not flag.exists() or flag.is_symlink() or flag.stat().st_uid != os.getuid():
            raise GedDenied('write permission required')
        if source is None:
            raise GedDenied('source not authorized')
        raw = Path(source['path'])
        if raw.is_symlink():
            raise GedDenied('symlink rejected')
        src = raw.resolve()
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
