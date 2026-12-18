"""Local-only MCP over a private process pipe. No TCP listener or API credentials."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys
import threading
import time

from .operations import CAP, open_store, validate
from .local_executor import changes, execute, overview, project_status

TOOLS = {
    "get_system_status":"Read aggregate local operations health.",
    "get_project_status":"Read the approved project summary using Codex App Server.",
    "submit_task":"Submit one allowlisted job. Reuse request_id for safe retries.",
    "list_tasks":"List the latest 100 tasks.",
    "get_task_status":"Get progress and approval state by job identifier.",
    "get_task_result":"Read the saved structured result by identifier.",
    "get_execution_logs":"Read up to 50 sanitized execution events.",
    "review_changes":"Read Git revision and change counts only.",
    "cancel_task":"Cancel a job created through this local bridge.",
    "request_approval":"Pause a bridge job for human review. Does not grant approval.",
    "get_device_status":"Read device capabilities and heartbeat status."
}
WRITE = {"submit_task","cancel_task","request_approval"}
ONE = {"get_task_status","get_task_result","get_execution_logs","cancel_task","request_approval"}
KINDS = sorted(set(CAP)-{"accept"})
ID = dict(type="string",pattern="^[A-Za-z0-9_-]{1,48}$")
VERSIONS = ("2025-11-25","2025-06-18","2025-03-26","2024-11-05")


def schema(name):
    fields = dict(job_id=ID) if name in ONE else {}
    if name=="submit_task":
        fields = dict(kind=dict(type="string",enum=KINDS),request_id=ID,
                      priority=dict(type="integer",minimum=0,maximum=100))
    return dict(name=name,description=TOOLS[name],inputSchema=dict(
        type="object",properties=fields,additionalProperties=False,
        required=[k for k in fields if k!="priority"]),
        annotations=dict(readOnlyHint=name not in WRITE,destructiveHint=name=="cancel_task",
                         openWorldHint=False))


def invoke(queue, name, inputs, writable=False):
    if name not in TOOLS or not isinstance(inputs,dict):
        raise ValueError("unknown operation")
    definition = schema(name)["inputSchema"]
    if set(inputs)-set(definition["properties"]) or set(definition["required"])-set(inputs):
        raise ValueError("bad arguments")
    if name in WRITE and not writable:
        raise PermissionError("read-only")
    job = validate(inputs["job_id"]) if name in ONE else None
    if name=="submit_task":
        if inputs["kind"] not in KINDS:
            raise ValueError("invalid type")
        job = queue.submit(inputs["kind"],"mcp",inputs["request_id"],inputs.get("priority",50))
    if name in ("cancel_task","request_approval"):
        if queue._job(job)["source"]!="mcp":
            raise PermissionError("not bridge owned")
        queue.control("cancel" if name=="cancel_task" else "request",job)
    if name=="get_execution_logs":
        return {"events":queue.logs(job)}
    if job:
        return queue.get(job,name=="get_task_result")
    if name=="get_project_status":
        if queue.stopped():
            raise PermissionError("stopped")
        return project_status(queue.stopped)
    if name=="get_device_status":
        return {"devices":queue.device_status()}
    if name=="review_changes":
        return changes()
    if name=="list_tasks":
        return {"tasks":queue.jobs()}
    return overview(queue)


def worker(directory, stop):
    q = open_store(directory)
    last = -100
    try:
        while not stop.is_set():
            now = time.monotonic()
            if now-last>25:
                q.register("local-pro",set(CAP.values()))
                last = now
            row = q.claim("local-pro")
            if row:
                execute(q,row)
            else:
                stop.wait(.3)
    finally:
        q.db.close()


def rpc(q, req, writable, ready):
    if not isinstance(req,dict) or req.get("jsonrpc")!="2.0":
        raise ValueError
    method = req.get("method")
    params = req.get("params",{})
    if not isinstance(params,dict):
        raise ValueError
    if method=="initialize":
        version = params.get("protocolVersion")
        return dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                    capabilities={"tools":{"listChanged":False}},
                    serverInfo={"name":"stateverge","version":"1.0.0"})
    if method=="ping":
        return {}
    if not ready:
        raise PermissionError
    if method=="tools/list":
        return {"tools":[schema(n) for n in TOOLS if writable or n not in WRITE]}
    if method!="tools/call":
        raise LookupError
    name = params.get("name")
    safe = name if isinstance(name,str) and name in TOOLS else "unknown"
    try:
        data = invoke(q,name,params.get("arguments",{}),writable)
    except Exception:
        q.log(None,"denied_or_failed",safe)
        return dict(isError=True,content=[dict(type="text",text="REQUEST_REJECTED_OR_UNAVAILABLE")])
    q.log(None,"mcp",safe)
    return dict(isError=False,content=[dict(type="text",text=json.dumps(data,ensure_ascii=False))],
                structuredContent=data)


def serve(q, writable):
    initialized = ready = False
    while True:
        raw = sys.stdin.buffer.readline(65537)
        if not raw or len(raw)>65536:
            return
        reply = {"jsonrpc":"2.0","id":None}
        try:
            req = json.loads(raw)
            if not isinstance(req,dict):
                raise ValueError
            if "id" not in req:
                if initialized and req.get("method")=="notifications/initialized":
                    ready = True
                continue
            reply["id"] = req["id"]
            reply["result"] = rpc(q,req,writable,ready)
            initialized |= req.get("method")=="initialize"
        except LookupError:
            reply["error"] = dict(code=-32601,message="Unsupported method")
        except Exception:
            reply["error"] = dict(code=-32600,message="Invalid request")
        print(json.dumps(reply,ensure_ascii=False),flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--state",required=True,type=Path)
    parser.add_argument("--allow-tasks",action="store_true")
    parser.add_argument("--worker",action="store_true")
    parser.add_argument("action",choices=["serve","approve","deny","stop","resume","rollback","snapshot"])
    parser.add_argument("job",nargs="?")
    args = parser.parse_args()
    if os.geteuid()!=os.getuid() or os.getuid()==0:
        parser.error("run as the local project owner")
    if Path(__file__).stat().st_uid!=os.getuid():
        parser.error("incorrect project owner")
    q = open_store(args.state)
    try:
        if args.action=="snapshot":
            print(json.dumps(overview(q),ensure_ascii=False))
        elif args.action!="serve":
            if not sys.stdin.isatty():
                parser.error("local operator terminal required")
            q.control(args.action,args.job)
        else:
            if not all(stat.S_ISFIFO(os.fstat(i).st_mode) or stat.S_ISSOCK(os.fstat(i).st_mode)
                       for i in (0,1)):
                parser.error("stdio client required")
            stop = threading.Event()
            if args.worker and not args.allow_tasks:
                parser.error("worker requires task permission")
            if args.worker:
                thread = threading.Thread(target=worker,args=(args.state,stop))
                thread.start()
            try:
                serve(q,args.allow_tasks)
            finally:
                stop.set()
                if args.worker:
                    thread.join()
    finally:
        q.db.close()


if __name__=="__main__":
    main()
