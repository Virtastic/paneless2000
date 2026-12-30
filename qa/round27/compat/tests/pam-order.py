#!/usr/bin/python3
"""In a VM with release 24, as root: pam-order.py FRESH. FRESH: release 23's own etc/pam.d/common-* and var/lib/pam (as the image has them).
For every combination of our nine profiles, with and without encrypted files (fscrypt): the files that pam-auth-update makes with the old names and with
the new ones are the same but for the word; and files with the old names whose words were replaced (what the update does) are taken by it as its own."""
import itertools, os, re, shutil, subprocess, sys
import paneless_oldname as O
CONF = '/usr/share/pam-configs'; T = '/tmp/pam-order'; shutil.rmtree(T, ignore_errors=True)
OURS = sorted(n for n in os.listdir(CONF) if O.NEW in n)
def root(name, old):
    r = '%s/%s' % (T, name); shutil.copytree(sys.argv[1], r); os.makedirs(r + CONF)
    for n in os.listdir(CONF): b = open(CONF + '/' + n).read(); open(r + CONF + '/' + (O.to_old(n) if old else n), 'w').write(O.to_old(b) if old else b)
    for d in ('/etc/pam.d', '/var/lib/pam'):
        for n in os.listdir(r + d): b = open(r + d + '/' + n).read(); open(r + d + '/' + n, 'w').write((O.to_old if old else O.to_new)(b))
    return r
def pau(r, *a):
    p = subprocess.run(['pam-auth-update', '--root', r, '--package', *a], capture_output=True, text=True, env=dict(os.environ, DEBIAN_FRONTEND='noninteractive', PERL_BADLANG='0')); return (p.stdout + p.stderr).strip()
def read(r): return {d + n: open(r + d + n).read() for d in ('/etc/pam.d/', '/var/lib/pam/') for n in sorted(os.listdir(r + d))}
def norm(d): return {k: '\n'.join(sorted(v.split('\n'))) if k.endswith('/seen') else v for k, v in d.items()}
def on(r): return {n for n in ('auth', 'account', 'password', 'session') for l in open('%s/var/lib/pam/%s' % (r, n)) if l.startswith('Module: ')} and {l.split()[1] for n in ('auth', 'account', 'password', 'session') for l in open('%s/var/lib/pam/%s' % (r, n)) if l.startswith('Module: ')}
base_old, base_new = root('old', True), root('new', False); n = bad = 0
fresh = read(base_old); m = pau(base_old); print('as in a fresh release 23, run again:', m or 'nothing to say', '| changed:', [k for k in fresh if norm(fresh)[k] != norm(read(base_old)).get(k)])
print('on in a fresh one:', sorted(on(base_old)))
for efs in ((), ('fscrypt',)):
    for k in range(len(OURS) + 1):
        for c in itertools.combinations(OURS, k):
            for d in ('a', 'b'): shutil.rmtree('%s/%s' % (T, d), ignore_errors=True)
            shutil.copytree(base_old, T + '/a'); shutil.copytree(base_new, T + '/b'); want = [*c, *efs]
            if want: x = pau(T + '/a', '--enable', *map(O.to_old, want)); y = pau(T + '/b', '--enable', *want)
            else: x, y = pau(T + '/a'), pau(T + '/b')
            a = {p: O.to_new(v) for p, v in read(T + '/a').items()}; b = read(T + '/b'); n += 1
            if x or y or norm(a) != norm(b): bad += 1; print('DIFFERENT', want, x, y, [p for p in b if norm(a).get(p) != norm(b)[p]])
            if {p for p in on(T + '/b') if O.NEW in p} != set(c): bad += 1; print('ON', c, on(T + '/b'))
            # the update replaces the words in the generated files and in the notes; then a package runs pam-auth-update
            for p, v in a.items(): open(T + '/b' + p, 'w').write(v)
            z = pau(T + '/b')
            if z or norm(read(T + '/b')) != norm(a) or {p for p in on(T + '/b') if O.NEW in p} != set(c): bad += 1; print('AFTER THE UPDATE', want, z)
print(n, 'combinations,', bad, 'differences'); print(open(T + '/b/etc/pam.d/common-account').read() if '-v' in sys.argv else '')
