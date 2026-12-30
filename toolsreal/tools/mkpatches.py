#!/usr/bin/python3
"""mkpatches.py     makes patches/ from the current tree: every edit below is made on a fresh copy, so a change of
another folder never ends up in our patches. Stops if a text to replace is not there exactly once."""
import os, shutil, subprocess, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T = os.path.dirname(B)
A = 'admintools/rootfs/usr/local/lib/paneless/admintools/'
TOPICS = []
def topic(name, *edits): TOPICS.append((name, edits))
exec(open(os.path.join(B, 'tools', 'edits.py')).read())
new, out = os.path.join(B, 'work/new'), os.path.join(B, 'patches')
shutil.rmtree(new, ignore_errors=True); os.makedirs(new); os.makedirs(out, exist_ok=True)
for f in os.listdir(out):
    if f.endswith('.patch'): os.unlink(os.path.join(out, f))
def get(p):
    d = os.path.join(new, p)
    if not os.path.exists(d):
        os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(os.path.join(T, p), d)
    return d
for name, edits in TOPICS:
    before = {}
    for p, old, rep in edits:
        d = get(p)
        before.setdefault(p, open(d).read())
        s = open(d).read()
        if callable(old): s = old(s)
        else:
            if s.count(old) != 1: sys.exit('%s: %s: text found %d times: %r' % (name, p, s.count(old), old[:80]))
            s = s.replace(old, rep)
        open(d, 'w').write(s)
    text = ''
    for p, b in before.items():
        q = os.path.join(B, 'work/.old'); open(q, 'w').write(b)
        text += subprocess.run(['diff', '-u', '--label', 'a/' + p, '--label', 'b/' + p, q, os.path.join(new, p)], capture_output=True, text=True).stdout
        os.unlink(q)
    open(os.path.join(out, name + '.patch'), 'w').write(text)
    r = subprocess.run(['patch', '-p1', '--dry-run', '-d', T, '-i', os.path.join(out, name + '.patch')], capture_output=True, text=True)
    print(name, 'ok' if r.returncode == 0 else 'FAILS ALONE\n' + r.stdout)
