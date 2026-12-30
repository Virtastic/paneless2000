#!/usr/bin/python3 -I
"""Runs as root in a test VM: every file of the system with its hash, mode, owner -> stdout as JSON lines (kernel's own and moving parts left out)."""
import hashlib, json, os, stat, sys
SKIP = ('/proc', '/sys', '/dev', '/run', '/tmp', '/var/log', '/var/cache', '/var/tmp', '/snap', '/media', '/mnt', '/swapfile', '/swap.img', '/var/lib/snapd', '/var/lib/paneless/update')
for d, ds, fs in os.walk('/'):
    ds[:] = [x for x in ds if os.path.join(d, x) not in SKIP]
    for n in ds + fs:
        p = os.path.join(d, n)
        try: s = os.lstat(p)
        except OSError: continue
        k = 'l' if stat.S_ISLNK(s.st_mode) else 'd' if stat.S_ISDIR(s.st_mode) else 'f' if stat.S_ISREG(s.st_mode) else '?'
        try: h = os.readlink(p) if k == 'l' else hashlib.file_digest(open(p, 'rb'), 'sha256').hexdigest() if k == 'f' else ''
        except OSError: h = 'unreadable'
        print(json.dumps([p, k, oct(stat.S_IMODE(s.st_mode)), s.st_uid, s.st_gid, h]))
