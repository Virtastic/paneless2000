#!/usr/bin/env python3
"""Minimal Marionette client: runs chrome-context JavaScript in Thunderbird. usage: mn.py <sock> -c 'code' | mn.py <sock> file.js [args...]
The code is the body of an async function; `win` = the main window, `args` = extra arguments; `return x` prints x."""
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.settimeout(180); s.connect(sys.argv[1]); buf = b""
def recv():
    global buf
    while b":" not in buf: 
        d = s.recv(65536)
        if not d: sys.exit("closed")
        buf += d
    n, buf = buf.split(b":", 1); n = int(n)
    while len(buf) < n:
        d = s.recv(65536)
        if not d: sys.exit("closed")
        buf += d
    r, buf = buf[:n], buf[n:]; return json.loads(r)
mid = 0
def cmd(name, params):
    global mid; mid += 1
    m = json.dumps([0, mid, name, params]).encode(); s.sendall(str(len(m)).encode() + b":" + m)
    while True:
        r = recv()
        if isinstance(r, list) and r[0] == 1 and r[1] == mid:
            if r[2]: raise SystemExit("ERR " + r[2].get("message", "") + "\n" + r[2].get("stacktrace", ""))
            return r[3]
recv()
cmd("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {"acceptInsecureCerts": False, "unhandledPromptBehavior": "ignore"}}})
cmd("Marionette:SetContext", {"value": "chrome"})
cmd("WebDriver:SetTimeouts", {"script": 170000})
code = sys.argv[3] if sys.argv[2] == "-c" else open(sys.argv[2]).read()
import os
lib = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ("lib-ff.js" if "run-ff" in sys.argv[1] or os.environ.get("APP") == "ff" else "lib.js"))).read()
if os.environ.get("CTX") == "content":                 # CTX=content: runs in the page itself
    cmd("Marionette:SetContext", {"value": "content"}); r = cmd("WebDriver:ExecuteScript", {"script": code, "args": [], "sandbox": "system", "newSandbox": True}); print(r["value"]); cmd("WebDriver:DeleteSession", {}); sys.exit()
wrap = """const args = arguments[0], done = arguments[arguments.length-1];
const win = Services.wm.getMostRecentWindow("mail:3pane") || Services.wm.getMostRecentWindow("navigator:browser") || window; const sleep = ms => new Promise(r => { const t = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer); globalThis.__t = (globalThis.__t || []); globalThis.__t.push(t); t.initWithCallback(() => r(), ms, 0); });
%s
(async () => { %s })().then(r => done(r === undefined ? null : (typeof r == "string" ? r : JSON.stringify(r, null, 1))), e => done("EXC " + e + "\\n" + e.stack));""" % (lib, code)
r = cmd("WebDriver:ExecuteAsyncScript", {"script": wrap, "args": [sys.argv[4:] if sys.argv[2] == "-c" else sys.argv[3:]], "sandbox": "system", "newSandbox": True})
if r["value"] is not None: print(r["value"])
try: cmd("WebDriver:DeleteSession", {})
except SystemExit: pass
