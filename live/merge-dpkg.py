#!/usr/bin/env python3
"""merge-dpkg.py STANDARD OURS LIVE: bring the package database of the live layer up to date with our layer.

The stock live layer sits on top of ours and carries whole copies of the package database as it was in stock Xubuntu plus the
installer's packages. In the try-out session that hid everything our layer changed: removed programs came back in Add/Remove
Programs and in updates, our packages were missing, and our dpkg diversions (they keep our files from being overwritten) were gone.
Result, written into LIVE: our database + what the live layer itself changed against stock."""
import os
import re
import sys

std, ours, live = sys.argv[1:]


def read(root, p):
    with open(os.path.join(root, p), encoding='utf-8', errors='surrogateescape') as f:
        return f.read()


def write(p, text):
    q = os.path.join(live, p)
    st = os.stat(q)
    with open(q, 'w', encoding='utf-8', errors='surrogateescape') as f:
        f.write(text)
    os.chmod(q, st.st_mode & 0o7777)


def stanzas(text):
    d = {}
    for s in text.split('\n\n'):
        if s.strip():
            n = re.search(r'^Package: (\S+)', s, re.M)[1]
            a = re.search(r'^Architecture: (\S+)', s, re.M)
            d[n, a[1] if a else ''] = s.strip('\n')
    return d


def state(v):
    """what counts in a package entry; the live layer also has other Priority and Section lines, which mean nothing"""
    return re.findall(r'^(?:Status|Version|Config-Version|Auto-Installed): .*', v, re.M)


def triples(text):
    x = text.splitlines()
    assert len(x) % 3 == 0, 'diversions: not a multiple of three lines'
    return {tuple(x[i:i + 3]): None for i in range(0, len(x), 3)}


for p in ('var/lib/dpkg/status', 'var/lib/apt/extended_states', 'var/lib/dpkg/diversions'):
    f = triples if p.endswith('diversions') else stanzas
    s, o, l = (f(read(r, p)) for r in (std, ours, live))
    new = dict(o)
    added = [k for k in l if k not in s and k not in o]
    changed = [k for k in l if k in s and k in o and l[k] != s[k] and state(l[k]) != state(s[k])]
    gone = [k for k in s if k not in l]
    for k in added + changed:
        new[k] = l[k]
    for k in gone:
        new.pop(k, None)
    if p.endswith('diversions'):
        write(p, ''.join('\n'.join(k) + '\n' for k in new))
    else:
        write(p, ''.join(v + '\n\n' for v in new.values()))
    print('  %s: %d entries (ours %d; live adds %d, changes %d, drops %d)' % (p, len(new), len(o), len(added), len(changed), len(gone)))
