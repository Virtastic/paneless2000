#!/usr/bin/env python3
"""sh.py NAME COMMAND [seconds]: run a command as root on the test VM's serial console (tests only, see README of tests) and print its output."""
import base64, os, re, socket, sys, time
W = os.environ.get('W', '/var/tmp/paneless-update') + '/vm/'; s = socket.socket(socket.AF_UNIX); s.connect(W + sys.argv[1] + '.ser'); s.settimeout(1); limit = float(sys.argv[3]) if len(sys.argv) > 3 else 60
tag = 'E%d' % (time.time() * 1000 % 1e9); b = base64.b64encode(sys.argv[2].encode()).decode()
s.sendall(b'\x03\x15\n'); time.sleep(.2); s.sendall(b"stty -echo cols 9999; PS1=; > /tmp/.c\n"); time.sleep(.2)
for i in range(0, len(b), 900): s.sendall(('printf %%s %s >> /tmp/.c\n' % b[i:i + 900]).encode()); time.sleep(.05)
s.sendall(('echo; echo "B""%s"; bash -c "$(base64 -d /tmp/.c)" 2>&1 </dev/null; echo "%s""=$?="\n' % (tag, tag)).encode())
buf, end = '', time.time() + limit
while time.time() < end:
    try: d = s.recv(65536)
    except TimeoutError: continue
    if not d: break
    buf += d.decode(errors='replace')
    m = re.search(r'B%s\r?\n(.*?)%s=(\d+)=' % (tag, tag), buf, re.S)
    if m: print(m[1].replace('\r', ''), end=''); sys.exit(int(m[2]))
print(buf[-3000:]); sys.exit('timeout')
