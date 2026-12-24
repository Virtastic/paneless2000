#!/usr/bin/env python3
"""against-list.py SNAPSHOT RELEASE.json.xz: does an updated machine hold what the release's image holds? Prints files of ours that are missing or different."""
import collections, json, lzma, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
S = {(r := json.loads(l))[0]: r[1:] for l in open(sys.argv[1])}; R = json.load(lzma.open(sys.argv[2])); out = collections.Counter(); show = []
rules = json.load(open(H + '/../rules.json')); skip = [re.compile(x) for k in ('never', 'cache', 'live') for x in rules[k]]
for p, e in R['files'].items():
    if any(x.search(p) for x in skip) or e['t'] == 'd': out['not looked at'] += 1; continue
    s = S.get(p); want = e.get('s')
    ok = s is not None and str(want).removeprefix('link:') in (str(s[4]), str(s[4]).removeprefix('link:'))
    if e['t'] == 'w': ok = s is None                       # the image took it away: it must not be there
    out['same' if ok else 'missing' if s is None else 'should be gone' if e['t'] == 'w' else 'different'] += 1
    if not ok: show.append((p, 'missing' if s is None else 'different', str(want)[:12], str(s and s[4])[:12]))
print(dict(out)); [print('  ', *x) for x in show[:60]]
