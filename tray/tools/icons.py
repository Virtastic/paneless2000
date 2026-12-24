"""the docked icons from left to right with their window titles (run inside the session)"""
import re, subprocess
t = subprocess.run(['xwininfo', '-root', '-tree'], capture_output=True, text=True).stdout.splitlines()
out = []
for i, l in enumerate(t):
    m = re.search(r'\(has no name\).*? (\d+)x(\d+)\+-?\d+\+-?\d+  \+(-?\d+)\+(-?\d+)', l)
    if m and m[1] == m[2] and int(m[1]) in (16, 32):
        c = re.search(r'0x\w+ (.*?): \(.*? (\d+x\d+)\+0\+0 ', ' '.join(t[i + 1:i + 3]) + ' ')
        out.append((int(m[3]), int(m[4]), m[1] + 'px', c[1] + ' ' + c[2] if c else '(empty socket)'))
for o in sorted(out): print(*o)
