"""Controlled GED MCP over stdio. Local owner only. Not the Read Only profile."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from stateverge_super_agent.core import ged_materials as ged

READ = {
    'search_ged_materials': 'Search the allowlisted Academy GED catalog and local files.',
    'list_ged_materials': 'List files in the allowlisted GED teaching-materials directory.',
    'read_ged_material': 'Read one allowlisted GED teaching-material text file by name.',
    'checksum_ged_material': 'Return SHA-256 and byte size for one GED file.',
    'get_ged_task_progress': 'Read the current GED task progress record.',
    'report_ged_error': 'Return recent denied or failed GED audit entries.',
}
WRITE = {
    'download_ged_resource': 'Download the one authorized public GED resource into the Academy GED directory.',
    'write_ged_material': 'Write one file inside the GED teaching-materials directory.',
    'classify_ged_material': 'Classify one GED file and store the category locally.',
    'collect_ged_resource': 'Copy one authorized local GED source into the teaching-materials directory.',
    'collect_ged_video': 'Copy one authorized local GED sample video into the video directory.',
    'engage_ged_stop': 'Engage emergency stop for GED downloads and writes.',
    'clear_ged_stop': 'Clear the GED emergency stop. Local operator only.',
}
TOOLS = {**READ, **WRITE}
VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
QUERY = r'^[A-Za-z0-9 ._:-]{0,64}$'


def schema(name):
    fields = {}
    if name in ('read_ged_material', 'checksum_ged_material', 'classify_ged_material'):
        fields['name'] = {'type': 'string', 'pattern': ged.NAME}
    if name == 'classify_ged_material':
        fields['category'] = {'type': 'string', 'pattern': r'^[A-Za-z0-9_-]{1,48}$'}
    if name == 'search_ged_materials':
        fields['query'] = {'type': 'string', 'pattern': QUERY}
    if name == 'write_ged_material':
        fields['name'] = {'type': 'string', 'pattern': ged.NAME}
        fields['text'] = {'type': 'string', 'minLength': 1, 'maxLength': ged.MAX_BYTES}
    if name in ('collect_ged_resource', 'collect_ged_video', 'download_ged_resource'):
        fields['source_id'] = {'type': 'string', 'pattern': r'^[a-zA-Z0-9_-]{1,48}$'}
        if name != 'download_ged_resource':
            fields['dest_name'] = {'type': 'string', 'pattern': ged.NAME}
    required = [k for k in fields if k not in ('dest_name', 'category', 'query')]
    return {
        'name': name,
        'description': TOOLS[name],
        'inputSchema': {'type': 'object', 'properties': fields, 'required': required, 'additionalProperties': False},
        'annotations': {'readOnlyHint': name in READ, 'destructiveHint': name == 'engage_ged_stop', 'openWorldHint': name == 'download_ged_resource'},
    }


def invoke(name, args):
    if name not in TOOLS or not isinstance(args, dict):
        raise ValueError('unknown')
    spec = schema(name)['inputSchema']
    if set(args) - set(spec['properties']) or set(spec['required']) - set(args):
        raise ValueError('bad arguments')
    if name == 'search_ged_materials':
        return ged.search_materials(args.get('query', ''))
    if name == 'list_ged_materials':
        return ged.list_materials()
    if name == 'read_ged_material':
        return ged.read_material(args['name'])
    if name == 'checksum_ged_material':
        return ged.checksum_material(args['name'])
    if name == 'get_ged_task_progress':
        return ged.task_progress()
    if name == 'report_ged_error':
        return ged.error_report()
    if name == 'download_ged_resource':
        return ged.download_public(args['source_id'], allow_write=True)
    if name == 'write_ged_material':
        return ged.write_material(args['name'], args['text'], allow_write=True)
    if name == 'classify_ged_material':
        return ged.classify_material(args['name'], args.get('category'), allow_write=True)
    if name == 'collect_ged_resource':
        return ged.collect_local(args['source_id'], args.get('dest_name'), allow_write=True)
    if name == 'collect_ged_video':
        return ged.collect_video(args['source_id'], args.get('dest_name'), allow_write=True)
    if name == 'engage_ged_stop':
        return ged.engage_stop()
    if name == 'clear_ged_stop':
        return ged.clear_stop()
    raise ValueError('unknown')


def rpc(req, ready):
    if not isinstance(req, dict) or req.get('jsonrpc') != '2.0':
        raise ValueError
    method = req.get('method')
    params = req.get('params', {})
    if method == 'initialize':
        version = params.get('protocolVersion')
        return dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                    capabilities={'tools': {'listChanged': False}},
                    serverInfo={'name': 'stateverge-ged', 'version': '1.0.0'})
    if method == 'ping':
        return {}
    if not ready:
        raise PermissionError
    if method == 'tools/list':
        return {'tools': [schema(n) for n in TOOLS]}
    if method != 'tools/call':
        raise LookupError
    name = params.get('name')
    try:
        data = invoke(name, params.get('arguments', {}))
    except Exception:
        return dict(isError=True, content=[dict(type='text', text='GED_REQUEST_DENIED_OR_UNAVAILABLE')])
    return dict(isError=False, structuredContent=data,
                content=[dict(type='text', text=json.dumps(data, ensure_ascii=False))])


def serve():
    initialized = ready = False
    while True:
        raw = sys.stdin.buffer.readline(65537)
        if not raw or len(raw) > 65536:
            return
        reply = {'jsonrpc': '2.0', 'id': None}
        try:
            req = json.loads(raw)
            if not isinstance(req, dict):
                raise ValueError
            if 'id' not in req:
                if initialized and req.get('method') == 'notifications/initialized':
                    ready = True
                continue
            reply['id'] = req['id']
            reply['result'] = rpc(req, ready)
            initialized |= req.get('method') == 'initialize'
        except LookupError:
            reply['error'] = dict(code=-32601, message='Unsupported method')
        except Exception:
            reply['error'] = dict(code=-32600, message='Invalid request')
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    if os.geteuid() != os.getuid() or os.getuid() == 0:
        raise SystemExit(2)
    serve()
