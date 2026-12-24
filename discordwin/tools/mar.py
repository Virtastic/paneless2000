#!/usr/bin/python3
"""Test-only: talk to the harness browser over Marionette (127.0.0.1:28411).
usage: mar.py js FILE|-e CODE   run in the page (test pages and the public sign-in page only)
       mar.py sys FILE|-e CODE  the same with browser privileges (InspectorUtils: scroll bar parts)
       mar.py chrome -e CODE    run in the window's own code          mar.py go URL"""
import json, socket, sys
s = socket.create_connection(('127.0.0.1', 28411), 20); s.settimeout(60)
buf = b''
def rd():
    global buf
    while b':' not in buf: buf += s.recv(65536)
    n, rest = buf.split(b':', 1); n = int(n)
    while len(rest) < n: rest += s.recv(1 << 20)
    buf = rest[n:]; return json.loads(rest[:n])
rd(); i = 0
def cmd(name, p=None):
    global i
    i += 1; m = json.dumps([0, i, name, p or {}]).encode(); s.sendall(str(len(m)).encode() + b':' + m)
    r = rd()
    if r[2]: sys.exit('ERR ' + json.dumps(r[2])[:1500])
    return r[3]
cmd('WebDriver:NewSession', {'capabilities': {'alwaysMatch': {'pageLoadStrategy': 'none'}}})
m = sys.argv[1]
if m == 'go': cmd('WebDriver:Navigate', {'url': sys.argv[2]})
else:
    if m == 'chrome': cmd('Marionette:SetContext', {'value': 'chrome'})
    if m == 'sys': pass
    code = sys.argv[3] if sys.argv[2] == '-e' else open(sys.argv[2]).read()
    r = cmd('WebDriver:ExecuteScript', {'script': code, 'args': sys.argv[4:], **({'sandbox': 'system'} if m == 'sys' else {})}).get('value')
    print(r if isinstance(r, str) else json.dumps(r, indent=1))
try: cmd('WebDriver:DeleteSession')
except SystemExit: pass
