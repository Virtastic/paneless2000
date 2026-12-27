#!/usr/bin/python3 -I
"""ask-time.py USER [SECONDS]: root, in a test machine. How long an administrator of this computer waits until pkexec asks for a password. 0 = it asked in time (5 s)."""
import os, pty, pwd, re, select, sys, time
u = pwd.getpwnam(sys.argv[1]); most = float(sys.argv[2]) if len(sys.argv) > 2 else 5
t = time.monotonic(); pid, fd = pty.fork()
if pid == 0:
    os.initgroups(u.pw_name, u.pw_gid); os.setgid(u.pw_gid); os.setuid(u.pw_uid); os.chdir('/')
    os.execve('/usr/bin/pkexec', ['pkexec', '/usr/bin/id'], {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': u.pw_dir})
out = ''; asked = None
while time.monotonic() - t < 180 and asked is None:
    if select.select([fd], [], [], .2)[0]:
        try: out += os.read(fd, 4096).decode(errors='replace')
        except OSError: break
        if re.search(r'assword|Choose identity', out): asked = time.monotonic() - t
os.close(fd)
print('asked after %.1f s, %d identities' % (asked, max(1, len(re.findall(r'(?m)^\s*\d+\.\s', out)))) if asked is not None else 'did not ask in %.0f s: %r' % (time.monotonic() - t, out[-200:]))
sys.exit(not (asked is not None and asked <= most))
