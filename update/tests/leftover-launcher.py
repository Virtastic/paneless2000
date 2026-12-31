#!/usr/bin/env python3
"""Setup's menu entry (ubuntu-desktop-bootstrap...desktop) on machines from releases 1 to 23 named the program of the older internal name; release 24's update left it.
    leftover-launcher.py make DIR     on the build computer: the entry make-update writes for it, from the lists in releases/, and the file -> DIR
    leftover-launcher.py run DIR      in a test machine, as root: the real plan, archive, install and undo of that one file (the machine is as before afterwards)"""
import hashlib, importlib.machinery, importlib.util, json, lzma, os, shutil, sys, tempfile
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[2]; P = '/usr/local/share/applications/ubuntu-desktop-bootstrap_ubuntu-desktop-bootstrap.desktop'
def load(name, path): l = importlib.machinery.SourceFileLoader(name, path); m = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, l)); l.exec_module(m); return m
if sys.argv[1] == 'make':
    M = load('mu', H + '/../make-update'); src = H + '/../../installer/rootfs' + P; b = open(src, 'rb').read(); s = hashlib.sha256(b).hexdigest()
    old = {n: json.load(lzma.open('%s/../releases/%d.json.xz' % (H, n)))['files'].get(P) for n in range(1, 25)}
    c = M.classify(P); print('class', c, '| releases with another file:', [n for n, e in old.items() if e and e['s'] != s]); assert c == 'program' and old[24]['s'] == s
    for p in ('/usr/share/apport/package-hooks/ubuntu-desktop-bootstrap.py', '/usr/local/bin/paneless-setup', '/usr/share/applications/paneless-setup.desktop'): assert M.classify(p) == 'live', p
    os.makedirs(D, exist_ok=True); open(D + '/' + s, 'wb').write(b)
    json.dump({'t': 'f', 's': s, 'm': 0o644, 'u': 'root', 'g': 'root', 'mt': old[24]['mt'], 'n': len(b), 'c': c, 'old': {str(n): e['s'] if e else '-' for n, e in old.items()}}, open(D + '/entry.json', 'w'))
else:
    sys.path.insert(0, H + '/../target'); E = load('engine', H + '/../target/engine.py'); T = tempfile.mkdtemp(); E.STAGE = T; E.V = T; E.log = lambda *a: print('  log', *a); shutil.copytree(D, T + '/b')
    e = E.Engine(); en = json.load(open(D + '/entry.json')); first = E.look(P); keep = open(P, 'rb').read()
    e.index = {'release': 25, 'name': 'test', 'built': '-', 'files': {P: en}, 'divert': {'add': [], 'drop': []}, 'reapply': [], 'eve': {'copies': {}, 'rerun': [], 'ucm': ['/none']}, 'debs': [], 'drop': [], 'alts': {}, 'users': [], 'groups': [], 'steps': []}
    print('before :', [l for l in keep.decode().splitlines() if l.startswith('Exec')]); assert first['s'] in en['old'].values()
    plan = e.make_plan(24); ops = [o for o in plan['ops'] if o['p'] == P]; assert len(ops) == 1, ops; o = ops[0]
    shutil.copyfile(P, T + '/b/' + o['before']['s'])                                         # what make_archive does
    for i in (1, 2): e.one(o['p'], o['before'], o['after'], T + '/b')                       # twice: as after a cut
    now = open(P).read(); print('updated:', [l for l in now.splitlines() if l.startswith('Exec')]); assert E.look(P)['s'] == en['s'] and 'ment2k' not in now.lower()
    assert not [x for x in e.make_plan(24)['ops'] if x['p'] == P]                           # a second update finds nothing to do
    e.back(o, T + '/b'); assert E.look(P) == first and open(P, 'rb').read() == keep; print('undone : as before; ok'); shutil.rmtree(T)
