#!/usr/bin/env python3
"""Standalone LSP driver for @tailwindcss/language-server.

Confirms: does the server read files under excluded dirs during init?
Scenario A: default config (4 default excludes only)
Scenario B: tailwindCSS.files.exclude includes **/biggen/**

Usage: lsp_driver.py <project_dir> <scenario:A|B> <seconds>
Prints per-interval read stats (rchar delta, fd count) for the whole process tree.
"""
import json, os, subprocess, sys, time

project = os.path.abspath(sys.argv[1])
scenario = sys.argv[2]
seconds = int(sys.argv[3])

SERVER = os.path.join(project, "node_modules/.bin/tailwindcss-language-server")

DEFAULT_EXCLUDES = ["**/.git/**", "**/node_modules/**", "**/.hg/**", "**/.svn/**"]

if scenario == "A":
    tailwind_cfg = {"files": {"exclude": DEFAULT_EXCLUDES}}
else:
    tailwind_cfg = {"files": {"exclude": DEFAULT_EXCLUDES + ["**/biggen/**", "**/deep/**"]}}

proc = subprocess.Popen(
    [SERVER, "--stdio"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    cwd=project,
)

msg_id = 0

def send(obj):
    data = json.dumps(obj).encode()
    proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
    proc.stdin.flush()

def notify(method, params):
    send({"jsonrpc": "2.0", "method": method, "params": params})

def reply(id_, result):
    send({"jsonrpc": "2.0", "id": id_, "result": result})

msg_id += 1
send({
    "jsonrpc": "2.0", "id": msg_id, "method": "initialize",
    "params": {
        "processId": os.getpid(),
        "rootUri": "file://" + project,
        "workspaceFolders": [{"uri": "file://" + project, "name": "twbug"}],
        "capabilities": {
            "textDocument": {"synchronization": {"didSave": True}},
            "workspace": {
                "workspaceFolders": True,
                "configuration": True,
                "didChangeWatchedFiles": {"dynamicRegistration": True},
                "didChangeConfiguration": {"dynamicRegistration": True},
            },
        },
    },
})

notify("initialized", {})

# read responses/requests from server, answer configuration + registerCapability
import threading

def read_hdr():
    hdr = {}
    while True:
        line = proc.stdout.readline().decode()
        if line in ("\r\n", "\n"):
            return hdr
        if not line:
            return None
        k, _, v = line.partition(":")
        hdr[k.strip().lower()] = v.strip()

def reader():
    while True:
        hdr = read_hdr()
        if hdr is None:
            return
        body = proc.stdout.read(int(hdr["content-length"])).decode()
        msg = json.loads(body)
        if "id" in msg and "method" in msg:
            m = msg["method"]
            print(f"  [server->request] {m}")
            if m == "workspace/configuration":
                reply(msg["id"], [tailwind_cfg if item.get("section") == "tailwindCSS" else {} for item in msg["params"]["items"]])
            elif m == "client/registerCapability":
                reply(msg["id"], None)
            else:
                reply(msg["id"], None)
        elif "method" in msg:
            m = msg["method"]
            if m == "window/logMessage":
                p = msg.get("params", {})
                t = p.get("message", "")
                limit = 3000 if ("Creating projects" in t or "EMFILE" in t or "rror" in t) else 150
                print(f"  [server] {p.get('type','')}: {t[:limit]}")

threading.Thread(target=reader, daemon=True).start()

def stderr_drain():
    for line in iter(proc.stderr.readline, b""):
        s = line.decode(errors="replace").strip()
        if s:
            print(f"  [stderr] {s[:300]}")

threading.Thread(target=stderr_drain, daemon=True).start()

def acc_rchar(pid, val, seen):
    seen[pid] = max(seen.get(pid, 0), val)

pids_seen = {}

def pid_tree(root):
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat") as f:
                parts = f.read().rsplit(") ", 1)[1].split()
                ppid = int(parts[1])
        except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError, ValueError):
            continue
        if ppid == root:
            out.append(int(d))
    return [root] + out

def read_stat(pids):
    rchar = 0
    fds = 0
    alive = 0
    for pid in pids:
        try:
            with open(f"/proc/{pid}/io") as f:
                d = dict(l.split(": ") for l in f.read().splitlines() if ": " in l)
                v = int(d.get("rchar", 0))
                acc_rchar(pid, v, pids_seen)
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    for pid in pids:
        try:
            fds += len(os.listdir(f"/proc/{pid}/fd"))
            alive += 1
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    return sum(pids_seen.values()), fds, alive

pids = pid_tree(proc.pid)
prev_rchar, _, _ = read_stat(pids)
t0 = time.time()
last_print = t0
prev_printed = prev_rchar
print(f"[{scenario}] start rchar={prev_rchar/1e6:.1f}MB pids={pids}")
while time.time() - t0 < seconds:
    time.sleep(0.3)
    pids = pid_tree(proc.pid)
    rchar, fds, alive = read_stat(pids)
    if time.time() - last_print > 5:
        delta = rchar - prev_printed
        print(f"[{scenario}] t+{time.time()-t0:4.0f}s read_delta={delta/1e6:8.2f}MB total={rchar/1e6:8.2f}MB fds={fds:4d} procs={alive} pids={len(pids_seen)}")
        last_print = time.time()
        prev_printed = rchar

proc.terminate()
print(f"[{scenario}] TOTAL READ: {sum(pids_seen.values())/1e6:.1f}MB over {len(pids_seen)} processes")
