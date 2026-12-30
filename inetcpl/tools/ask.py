#!/usr/bin/python3 -I
"""ask.py '{"op":"get","names":[...]}': talk to the browser-side agent by hand (test helper)."""
import glob, os, socket, sys
for p in glob.glob(os.environ['XDG_RUNTIME_DIR'] + '/paneless-ie-*.sock'):
    s = socket.socket(socket.AF_UNIX); s.settimeout(20); s.connect(p)
    s.sendall(sys.argv[1].encode() + b'\n')
    b = b''
    while not b.endswith(b'\n'):
        d = s.recv(65536)
        if not d:
            break
        b += d
    print(b.decode())
