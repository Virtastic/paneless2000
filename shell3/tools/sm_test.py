#!/usr/bin/python3
"""Test data: a usage file where only a few Programs entries were used recently (runs in the harness)."""
import json, os, runpy, sys, time
used = sys.argv[1:]
os.makedirs(os.path.expanduser('~/.config/paneless'), exist_ok=True)
sys.argv = ['x', '--dump']
m = runpy.run_path('/usr/local/bin/paneless-startmenu', run_name='smtest')
paths = m['build_programs']().paths
items = {p: [1, 9 if any(p == 'Programs/' + u or p.startswith('Programs/' + u + '/') for u in used) else 1] for p in paths}
json.dump({'session': 10, 'stamp': time.time(), 'items': items}, open(os.path.expanduser('~/.config/paneless/startmenu-usage.json'), 'w'))
print(len(paths), 'entries,', sum(v[1] == 9 for v in items.values()), 'recent')
