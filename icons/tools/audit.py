#!/usr/bin/env python3
"""Icon coverage audit for the PANELESS Xubuntu image.
usage: audit.py <hicolor listing (audit/iso-hicolor-listing.txt)> <Idk2k dir> [<Win2K overlay dir>] > report.tsv
Resolution order mimics GTK3: overlay -> Idk2k -> hicolor, exact name first, then
'-symbolic' stripped, then generic fallback (strip trailing '-part')."""
import os, sys, collections
here = os.path.dirname(os.path.abspath(__file__))
listing, idk = sys.argv[1], sys.argv[2]
overlay = sys.argv[3] if len(sys.argv) > 3 else None
EXT = ('.png', '.svg', '.xpm')
def names_in_dir(d, valid_only=False):
    """name -> 'ok' | 'partial' (some size files empty/dangling) | 'broken' (all)."""
    st = {}
    for root, dirs, files in os.walk(d):
        for f in files:
            if not f.endswith(EXT): continue
            p = os.path.join(root, f); n = f.rsplit('.', 1)[0]
            good = os.path.exists(p) and os.path.getsize(p) > 0
            st.setdefault(n, set()).add(good)
    out = {}
    for n, g in st.items():
        out[n] = 'ok' if g == {True} else ('broken' if g == {False} else 'partial')
    return out
hicolor = set()
for line in open(listing):
    line = line.strip()
    if line.startswith('usr/share/icons/hicolor/') and line.endswith(EXT):
        hicolor.add(os.path.basename(line).rsplit('.', 1)[0])
up = '/var/tmp/paneless-build/upper/usr/share/icons/hicolor'
if os.path.isdir(up): hicolor |= set(names_in_dir(up))
themes = []
if overlay: themes.append(('Win2K', names_in_dir(overlay)))
themes += [('Idk2k', names_in_dir(idk)), ('hicolor', {n: 'ok' for n in hicolor})]
def candidates(n):
    c = [n]
    if n.endswith('-symbolic'): c.append(n[:-9])
    base = c[-1]
    while '-' in base:
        base = base.rsplit('-', 1)[0]; c.append(base)
    return c
def resolve(n):
    if n.startswith('/'): return ('abspath', n)
    for i, cand in enumerate(candidates(n)):
        for t, s in themes:
            if cand in s:
                r = t if i == 0 else t + '~fallback'
                if s[cand] != 'ok': r += '!' + s[cand]
                return (r, cand)
    return ('MISSING', '')
names = collections.OrderedDict()
for line in open(os.path.join(here, '..', 'audit', 'standard-names.txt')):
    if line.startswith('#') or not line.strip(): continue
    toks = line.split(); cat = toks[0]
    for n in toks[1:]: names.setdefault(n, 'std:' + cat)
for line in open(os.path.join(here, '..', 'audit', 'desktop-icons.tsv')):
    n, src = line.rstrip('\n').split('\t')
    if n not in names: names[n] = 'desktop:' + os.path.basename(src)
for n, src in names.items():
    r, hit = resolve(n)
    print(f'{n}\t{src}\t{r}\t{hit}')
