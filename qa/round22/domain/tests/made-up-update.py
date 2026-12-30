#!/usr/bin/python3 -I
"""made-up-update.py OLD NEW: root, in a test machine that has the update engine. OLD and NEW are the unpacked files before and with this part (both from /).
Puts NEW in place and writes down what the setup program writes when it has installed them as release 99, with winbind's three packages as new ones; then
Add/Remove Programs (`setup --remove 99`) (or `drive.py "undo 99"`) takes them away as it would a real one. For: removing the update on a member of a domain."""
import json, os, shutil, subprocess, sys
sys.path.insert(0, '/usr/lib/paneless/update')
import importlib.util
s = importlib.util.spec_from_file_location('engine', '/usr/lib/paneless/update/engine.py' if os.path.exists('/usr/lib/paneless/update/engine.py') else '/usr/lib/paneless/update/engine')
if s is None or s.loader is None:
    from importlib.machinery import SourceFileLoader
    s = importlib.util.spec_from_loader('engine', SourceFileLoader('engine', '/usr/lib/paneless/update/engine'))
e = importlib.util.module_from_spec(s); s.loader.exec_module(e)
old, new = (a.rstrip('/') for a in sys.argv[1:3]); A = e.V + '/archive/99'; os.makedirs(A + '/b', 0o700, exist_ok=True); ops = []
for a, _, files in os.walk(new):
    for f in files:
        p = os.path.join(a, f)[len(new):]; before = e.look(old + p) if os.path.lexists(old + p) else {'t': '-', 's': '-'}
        if before['t'] == 'f': shutil.copyfile(old + p, A + '/b/' + before['s'])
        if before['t'] != '-': before.update(u=0, g=0)
        if os.path.islink(new + p):
            if os.path.lexists(p): os.unlink(p)
            os.makedirs(os.path.dirname(p), exist_ok=True); os.symlink(os.readlink(new + p), p)
        else: os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copy2(new + p, p); os.chown(p, 0, 0)
        ops.append({'p': p, 'before': before, 'after': e.look(p)})
packages = [{'package': n, 'version': e.version(n), 'before': None, 'undo': None, 'before_sum': None} for n in ('libpam-winbind', 'libnss-winbind', 'winbind')]
last = {'p': e.RELFILE, 'before': e.look(e.RELFILE), 'after': e.look(e.RELFILE)}
if last['before']['t'] == 'f': shutil.copyfile(e.RELFILE, A + '/b/' + last['before']['s'])
plan = {'release': 99, 'name': 'Update Rollup 99', 'from': 98, 'keep_archive': True, 'ops': ops, 'packages': packages, 'divert': {'add': [], 'drop': []}, 'alts': [], 'notes': [], 'steps': [], 'last': last, 'eve_rerun': False, 'eve_ucm': False}
e.save(A + '/undo.json', plan)
inst = [x for x in e.load(e.V + '/installed.json', []) if x['release'] != 99] + [{'release': 99, 'name': 'Update Rollup 99', 'from': 98, 'date': '2026-12-27', 'archive': True, 'size': 1}]
e.save(e.V + '/installed.json', inst, 0o644); print(len(ops), 'files,', len([o for o in ops if o['before']['t'] == '-']), 'of them new')
