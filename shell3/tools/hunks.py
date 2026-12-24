#!/usr/bin/env python3
"""hunks.py <tree path> <first> <last>: only these hunks (1-based, negative from the end) of base -> work, as a patch on stdout."""
import subprocess, sys, re
f, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
d = subprocess.run(['diff', '-u', '--label', 'a/' + f, '--label', 'b/' + f, 'base/' + f, 'work/' + f], capture_output=True, text=True).stdout
head, *h = re.split(r'(?m)^(?=@@ )', d)
n = len(h); a = a if a > 0 else n + 1 + a; b = b if b > 0 else n + 1 + b
sys.stdout.write(head + ''.join(h[a - 1:b]))
