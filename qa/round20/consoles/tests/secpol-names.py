#!/usr/bin/env python3
"""secpol-names.py SNAP_SECPOL.PY CD-FOLDER: our policies against the CD's own: sceregvl.inf (names, kinds, choices, units), scecli.dll's list of rights with the
names of msprivs.dll and wsecedit.dll, wsecedit.dll's audit and account policies. CD-FOLDER holds these files expanded. Prints every difference; exit code 1 when there is one."""
import ast, re, struct, sys
src, cd = sys.argv[1], sys.argv[2]
tree = ast.parse(open(src, encoding='utf-8').read()); bad = 0
def say(*a):
    global bad; bad = 1; print(*a)
def strings(path, lang=9):
    d = open(path, 'rb').read(); u = struct.unpack_from; pe = u('<I', d, 60)[0]; n = u('<H', d, pe + 6)[0]; opt = u('<H', d, pe + 20)[0]; rva = u('<I', d, pe + 112 + 24)[0]
    secs = [u('<IIII', d, pe + 32 + opt + 40 * i) for i in range(n)]; off = lambda r: next(r - va + ro for vs, va, rs, ro in secs if va <= r < va + max(vs, rs)); b = off(rva); out = {}
    ent = lambda o: [u('<II', d, o + 16 + 8 * i) for i in range(sum(u('<HH', d, o + 12)))]
    for t, o in ent(b):
        for i, o2 in ent(b + (o & 0x7fffffff)) if t == 6 else ():
            for l, o3 in ent(b + (o2 & 0x7fffffff)):
                if l & 0x3ff != lang: continue
                r, s = u('<II', d, b + o3); m = d[off(r):off(r) + s]; p = 0
                for k in range(16):
                    q = u('<H', m, p)[0]; out[(i - 1) * 16 + k] = m[p + 2:p + 2 + 2 * q].decode('utf-16le'); p += 2 + 2 * q
    return out
inf = open(cd + '/sceregvl.inf', 'rb').read(); inf = inf.decode('utf-16' if inf[:2] == b'\xff\xfe' else 'latin1')
names = {k.strip().lower(): v.strip() for k, v in (l.split('=', 1) for l in inf.split('[Strings]')[1].splitlines() if '=' in l)}
real = {}
for l in inf.splitlines():
    m = re.match(r'MACHINE\\.*?,\d,%([\w-]+)%,\s*(\d)(?:,(.*))?', l)
    if m: real[names[m[1].lower()]] = (int(m[2]), [names[x.lower()] for x in re.findall(r'%([\w-]+)%', m[3] or '')])
ws = strings(cd + '/wsecedit.dll')
for i in (65, 67): real[ws[i]] = (2, [])
ours = next(n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == 'OPTIONS').value
consts = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
lit = lambda n: ast.literal_eval(consts[n.id] if isinstance(n, ast.Name) else n)
got = [tuple(lit(x) for x in e.elts) for e in ours.elts]
if [g[0] for g in got] != sorted(real, key=str.lower): say('Security Options: other names or order', set(real) ^ {g[0] for g in got})
for n, kind, more in got:
    k, w = real.get(n, (None, None))
    if k != kind or kind == 3 and list(more) != w or kind == 1 and more[0] != w[0]: say('Security Options:', n, kind, more, 'CD:', k, w)
    if kind == 1 and not {more[1], more[2]} <= set(ws.values()): say('heading not on the CD:', more)
print(len(got), 'security options')
pr = strings(cd + '/msprivs.dll'); allnames = set(pr.values()) | set(ws.values())
fn = lambda name: next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
r = [n.elts[0].value for n in ast.walk(fn('rights')) if isinstance(n, ast.Tuple) and len(n.elts) == 2 and isinstance(n.elts[0], ast.Constant) and isinstance(n.elts[0].value, str)]
raw = open(cd + '/scecli.dll', 'rb').read().decode('utf-16le', 'ignore') + open(cd + '/scecli.dll', 'rb').read()[1:].decode('utf-16le', 'ignore')
n = {m for m in re.findall(r'Se[A-Z]\w+?(?:Privilege|Right)(?=\0)', raw)}
if r != sorted(r, key=str.lower): say('rights: order')
if len(r) != len(n) or set(r) - allnames: say('rights:', len(r), 'CD', len(n), set(r) - allnames)
print(len(r), 'user rights, CD:', len(n))
a = [e.elts[0].value for e in consts['AUDIT'].elts]
cda = {ws[i] for i in (83, 84, 85, 86, 87, 88, 89, 272, 273)}
if set(a) != cda or a != sorted(a): say('audit', set(a) ^ cda)
print(len(a), 'audit policies'); sys.exit(bad)
