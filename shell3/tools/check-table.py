"""check-table.py: every program of programs.txt that PREFER (the Start menu's table) also knows must start the same command"""
import re, os
FD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(FD + '/work/startmenu/rootfs/usr/local/bin/paneless-startmenu').read()
i = src.index('PREFER = {'); d = 0
for j in range(i + 9, len(src)):
    d += {'{': 1, '}': -1}.get(src[j], 0)
    if d == 0: break
P = eval(src[i + 9:j + 1], {'os': os, 'HOME': '/home/User'})
T = [l.rstrip('\n').split('\t') for l in open(FD + '/rootfs/usr/share/paneless/startmenu/programs.txt') if l.strip() and l[0] != '#']
by = {}
for t in T: by.setdefault(t[0], t[1])
print(len(T), 'names in the table,', len(P), 'keys in PREFER')
print('in both:', ' '.join(k for k in P if k in by))
for k, v in P.items():
    first = v[0] if isinstance(v, (list, tuple)) else v
    first = ' '.join(first) if isinstance(first, (list, tuple)) else str(first)
    if k in by and by[k] != first: print('differs: %-14s table %-40r PREFER %r' % (k, by[k], v))
