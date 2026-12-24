#!/usr/bin/env python3
"""No VM, no root: folders in new folders go again when an update is removed, a folder with somebody's own file in it stays."""
import importlib.util, os, sys, tempfile
sys.dont_write_bytecode = True; T = os.path.dirname(os.path.abspath(__file__)) + '/../target'; sys.path.insert(0, T)
import debfile; s = importlib.util.spec_from_file_location('engine', T + '/engine.py'); E = importlib.util.module_from_spec(s); s.loader.exec_module(E); E.log = print
d = tempfile.mkdtemp(); ops = []
for p, b in (('/a', None), ('/a/c', None), ('/a/c/x.pyc', 'x'), ('/a/m.py', 'm'), ('/a-b', 'n'), ('/own', None), ('/own/f', 'f')):
    os.mkdir(d + p) if b is None else open(d + p, 'w').write(b); ops.append({'p': d + p, 'before': {'t': '-', 's': '-'}, 'after': E.look(d + p)})
open(d + '/own/mine', 'w').write('mine'); e = E.Engine()
src = open(T + '/engine.py').read(); a = src.index("new = [o for o in plan['ops'] if o['before']['t'] == '-']"); order = src[a:src.index('\n', a)]; ns = {'plan': {'ops': ops}}; exec(order, ns)
for o in sorted(ns['new'], key=lambda o: o['p'], reverse=True): e.back(o, d)
left = sorted(os.path.relpath(os.path.join(r, f), d) for r, ds, fs in os.walk(d) for f in ds + fs); print(left); assert left == ['own', 'own/mine']; print('ok')
