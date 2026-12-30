#!/usr/bin/env python3
"""watchcut.py NAME PERCENT LATER WHAT: run drive.py in the VM on the serial console and return at the moment it says CUTNOW."""
import re, socket, sys, time
n, p, l, a = sys.argv[1:5]; s = socket.socket(socket.AF_UNIX); s.connect('/var/tmp/paneless-update/vm/%s.ser' % n); s.settimeout(1)
s.sendall(b"\n"); time.sleep(.3); s.sendall(("CUT=%s LATER=%s python3 -I /root/drive.py '%s' 2>&1 </dev/null\n" % (p, l, a)).encode()); buf, end = '', time.time() + 170
while time.time() < end:
    try: buf += s.recv(65536).decode(errors='replace')
    except TimeoutError: continue
    if re.search(r'^CUTNOW', buf, re.M): break
print(re.search(r'CUT at.*|$', buf)[0].strip() or 'NO CUT: ' + buf[-500:])
