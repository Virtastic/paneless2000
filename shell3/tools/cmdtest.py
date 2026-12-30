#!/usr/bin/env python3
"""Types lines into the real cmd-shell on a pty and prints what the Command Prompt shows.
usage (inside the harness): cmdtest.py script.txt"""
import os, pty, re, select, sys, time
pid, fd = pty.fork()
if pid == 0:
    os.environ['TERM'] = 'xterm'
    os.execvp('/usr/local/lib/paneless/cmd/cmd-shell', ['cmd-shell'])
import fcntl, struct, termios
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', int(os.environ.get('ROWS', 50)), int(os.environ.get('COLS', 200)), 0, 0))
CTL = re.compile(rb'\x1b\[[^a-zA-Z]*[a-zA-Z]|\x1b\][^\x07]*\x07')
def read(t):
    """until the prompt is back and nothing more has come for 0.3 s, at most t seconds"""
    b = b''; end = time.time() + t
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], .3)
        if r:
            try: b += os.read(fd, 65536)
            except OSError: break
        elif CTL.sub(b'', b).rstrip()[-1:] in (b'>', b'?', b')', b':', b'.', b'-'):
            break
    return b
buf = read(6)
for line in open(sys.argv[1]).read().splitlines():
    os.write(fd, line.encode() + b'\r'); buf += read(6)
os.write(fd, b'exit\r'); buf += read(1)
s = buf.decode('utf-8', 'replace')
s = re.sub(r'\x1b\][^\x07]*\x07|\x1b\[\?[0-9;]*[a-zA-Z]', '', s)
s = re.sub(r'[^\n]*\r?\n\r?\x1b\[\d+A\r\x1b\[J', '', s)           # readline's rewritten line, wiped by cmdrc
s = re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', s).replace('\r\n', '\n')
s = '\n'.join(([x for x in l.split('\r') if x] or [''])[-1] for l in s.split('\n'))
print(re.sub(r'\n{3,}', '\n\n', s))
