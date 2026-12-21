"""Fail-closed profile generation for an isolated StateVerge sandbox tunnel."""
from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from urllib.parse import urlsplit


PROFILE = 'stateverge-sandbox-dedicated'
TUNNEL_ID = re.compile(r'tunnel_(?:[a-z0-9]{4}_)?[a-z0-9]{32}\Z')
_PROFILE_ID = re.compile(
    r'^\s*tunnel_id:\s*(?:"(tunnel_[a-z0-9_]+)"|\'(tunnel_[a-z0-9_]+)\'|(tunnel_[a-z0-9_]+))\s*(?:#.*)?$',
    re.MULTILINE,
)


def _private(path: Path, *, directory=False):
    st = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise PermissionError('private tunnel configuration required')
    if path.resolve() != path:
        raise PermissionError('symlinked tunnel configuration')


def read_readonly_id(path: Path) -> str:
    """Read the known local generated readonly profile; never accept ambiguity."""
    _private(path)
    if path.stat().st_size > 65536:
        raise ValueError('readonly configuration too large')
    raw = path.read_text()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        blocks = re.findall(r'^control_plane:[ \t]*(?:#.*)?\n((?:[ \t]+[^\n]*\n|[ \t]*\n)*)',
                            raw + '\n', re.MULTILINE)
        if len(blocks) != 1:
            raise ValueError('readonly control_plane unavailable')
        matches = _PROFILE_ID.findall(blocks[0])
        ids = [next(value for value in match if value) for match in matches]
    else:
        if not isinstance(parsed, dict) or not isinstance(parsed.get('control_plane'), dict):
            raise ValueError('readonly tunnel identity unavailable')
        ids = [parsed['control_plane'].get('tunnel_id')]
    if len(ids) != 1 or not isinstance(ids[0], str) or not TUNNEL_ID.fullmatch(ids[0]):
        raise ValueError('readonly tunnel identity unavailable')
    return ids[0]


def build_profile(sandbox_id: str, readonly_id: str, resource: str, issuer: str) -> dict:
    for value in (sandbox_id, readonly_id):
        if not isinstance(value, str) or not TUNNEL_ID.fullmatch(value):
            raise ValueError('invalid tunnel identity')
    if sandbox_id == readonly_id:
        raise PermissionError('sandbox must not reuse production readonly tunnel')
    endpoint = urlsplit(resource)
    if (endpoint.scheme != 'https' or endpoint.hostname not in ('localhost', '127.0.0.1')
            or endpoint.port != 18784 or endpoint.path != '/mcp'
            or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment):
        raise PermissionError('sandbox MCP endpoint must remain on its private loopback port')
    auth = urlsplit(issuer)
    if (auth.scheme != 'https' or not auth.hostname or auth.username or auth.password
            or auth.path not in ('', '/') or auth.query or auth.fragment):
        raise PermissionError('invalid approved OAuth issuer')
    origin = f'{auth.scheme}://{auth.netloc}'
    return {
        'config_version': 1,
        'control_plane': {
            'base_url': 'https://api.openai.com',
            'tunnel_id': sandbox_id,
            'api_key': 'env:CONTROL_PLANE_API_KEY',
        },
        'health': {'listen_addr': '127.0.0.1:18785'},
        'admin_ui': {'open_browser': False},
        'log': {'level': 'info', 'format': 'json'},
        'mcp': {'server_urls': [{'channel': 'main', 'url': resource}],
                'oauth_trusted_origins': [origin]},
    }


def write_profile(directory: Path, profile: dict) -> Path:
    """Write only the dedicated profile; never replace an existing configuration."""
    directory.mkdir(mode=0o700, exist_ok=True)
    _private(directory, directory=True)
    path = directory / (PROFILE + '.yaml')
    # JSON is a YAML-compatible serialization; contains an env reference, not a key.
    body = json.dumps(profile, sort_keys=True, indent=2) + '\n'
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        _private(path)
        if path.read_text() != body:
            raise PermissionError('existing dedicated profile differs; review locally')
    else:
        with os.fdopen(fd, 'w') as handle:
            handle.write(body)
    return path
