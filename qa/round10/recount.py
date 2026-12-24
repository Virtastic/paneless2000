#!/usr/bin/python3 -I
"""recount.py: round 9's map with round 10's results put over it -> MAP.tsv here; prints the counts. Same 640 functions, new ones counted apart."""
import csv, collections, glob, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
def rows(p):
    return [r for r in csv.reader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE) if len(r) > 5]
base = [[p.split('/')[1]] + r for p in sorted(glob.glob('round9/*/MAP.tsv')) for r in rows(p)]
exact, byname = {}, {}
DONE = {'Private Character Editor: draw characters, link to a font', 'Scraps: drag text to the desktop'}       # round 10 split these rows into several
for i, r in enumerate(base):
    exact[r[1].strip(), r[2].strip()] = i
    byname.setdefault(r[2].strip().lower(), []).append(i)
for r in base:
    if r[2].strip() in DONE:
        r[6], r[-1] = 'works', 'see the new rows of round 10'
new = []
for p in sorted(glob.glob('round10/*/MAP.tsv')):
    if '/look/' in p:
        continue                                     # drawing, not functions
    for r in rows(p):
        i = exact.get((r[0].strip(), r[1].strip()))
        if i is None and len(byname.get(r[1].strip().lower(), [])) == 1:
            i = byname[r[1].strip().lower()][0]
        if i is None:
            new.append([p.split('/')[1]] + r)
        else:
            base[i] = base[i][:1] + r
with open('round10/MAP.tsv', 'w', encoding='utf-8') as f:
    f.writelines('\t'.join(r) + '\n' for r in base + new)
print(collections.Counter(r[6].strip() for r in base if r[1] != 'xubuntu'), 'new:', collections.Counter(r[6].strip() for r in new))
for s in ('missing', 'untested'):
    print('==', s)
    for r in base:
        if r[1] != 'xubuntu' and r[6].strip() == s:
            print(r[0][:6], '|', r[2][:90], '|', r[-1][:110])
