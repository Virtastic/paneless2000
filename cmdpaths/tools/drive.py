#!/usr/bin/env python3
"""Drive cmd's real rcfile in a pty (readline and cmdrc's Enter rewrite active, as in the
console window) and print the screen text. usage: drive.py <libdir with wincmd+cmdrc> <commands>"""
import os, pty, re, select, sys, time

lib, cmds = sys.argv[1], sys.argv[2]
env = dict(os.environ, PANELESS_CMD_LIB=lib, TERM="dumb", HISTFILE="/dev/null", COLUMNS="100")
env.pop("PANELESS_CMD_ALIASES", None)
pid, fd = pty.fork()
if pid == 0:
    os.execvpe("bash", ["bash", "--rcfile", os.path.join(lib, "cmdrc"), "-i"], env)


def drain(t=0.6):
    buf, end = b"", time.time() + t
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                d = os.read(fd, 65536)
            except OSError:
                break
            if not d:
                break
            buf += d
            end = max(end, time.time() + 0.25)
    return buf


out = drain(2.0)
for line in open(cmds).read().splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    os.write(fd, line.encode() + b"\r")
    out += drain()
os.write(fd, b"exit\r")
out += drain(0.5)
txt = out.decode("utf-8", "replace")
txt = re.sub(r"\x1b\][^\x07]*\x07", "", txt)          # window titles
txt = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", txt)      # cursor moves
txt = txt.replace("\r\n", "\n").replace("\r", "")
# a dumb terminal shows the typed line again after cmdrc's Enter rewrite: keep the last copy
lines, keep = txt.split("\n"), []
for i, l in enumerate(lines):
    nxt = lines[i + 1] if i + 1 < len(lines) else ""
    m = re.match(r"^([A-Z]:\\[^>]*>)", l)
    if m and nxt.startswith(m.group(1)) and len(nxt) > len(m.group(1)):
        continue
    keep.append(l)
sys.stdout.write("\n".join(keep))
