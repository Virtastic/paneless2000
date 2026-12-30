#!/usr/bin/python3
"""make-synthetic24.py TREE23 NEW: a made-up release 24, which is release 23 with nothing but the other internal name, for tests of the update across it.
TREE23: a work folder of make-update with release 23 unpacked (tree, tree.lls), only read. Compiled files and packages come from this project, where they were
built again; texts are the ones of release 23 with the word replaced, except those that were changed for the move itself. Then
  update/make-update 23 NEW --base TREE23/../lower --out X.deb"""
import collections, glob, hashlib, os, re, shutil, subprocess, sys
TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..'))
sys.path[:0] = [TOP + '/rootfs/usr/lib/python3/dist-packages', TOP + '/update/target']
import paneless_oldname as O, debfile
src, dst = sys.argv[1:3]
W = O.OLD.encode()
SKIP = ('/boot/', '/snap/')
ours = {}
for d, dirs, files in os.walk(TOP):
    dirs[:] = [x for x in dirs if x not in ('.git', 'qa', 'docs', 'node_modules')]
    if '/rootfs' in d:
        for n in files: ours.setdefault('/' + (d + '/' + n).split('/rootfs/', 1)[1], d + '/' + n)
changed = subprocess.run(['git', '-C', TOP, 'status', '--porcelain', '-uall'], capture_output=True, text=True, check=True).stdout.splitlines() + \
    ['   ' + l for l in subprocess.run(['git', '-C', TOP, 'diff', '--name-only', 'a26c8bf5', 'HEAD'], capture_output=True, text=True, check=True).stdout.splitlines()]
mine = {'/' + l[3:].split('/rootfs/', 1)[-1].removeprefix('rootfs/') for l in changed if 'rootfs/' in l and not l.startswith(' D')}
stat = collections.Counter(); lls = []; dirs = set(); missing = []
os.makedirs(dst, exist_ok=True)
def out(p): os.makedirs(os.path.dirname(dst + p), exist_ok=True); return dst + p
for line in open(src + '.lls', errors='surrogateescape'):
    m = re.match(r'(\S+ \S+\s+)(\d+, *\d+|\d+)( \S+ \S+ squashfs-root)(.*)$', line.rstrip('\n'))
    if not m: lls.append(line); continue
    kind = m[1][0]; p, arrow, to = m[4].partition(' -> ') if kind == 'l' else (m[4], '', '')
    q = O.to_new(p) if not p.startswith('/var/lib/dpkg/') else p; size = m[2]
    if q != p: stat['renamed'] += 1
    if kind == 'd':
        if p: os.makedirs(dst + q, exist_ok=True)
    elif kind == 'l': os.symlink(O.to_new(to), out(q))
    elif kind == '-' and os.path.lexists(src + p):
        b = open(src + p, 'rb').read(); st = os.stat(src + p); new = b
        if p.startswith('/var/lib/dpkg/'): pass
        elif q in mine and q in ours: new = open(ours[q], 'rb').read(); stat['changed for the move'] += 1
        elif W in b.lower():
            if b'\0' not in b: new = O.to_new(b); stat['texts'] += 1
            elif q in ours: new = open(ours[q], 'rb').read(); stat['built again'] += 1
            else: missing.append(q)
        with open(out(q), 'wb') as f: f.write(new)
        os.utime(dst + q, ns=(st.st_mtime_ns, st.st_mtime_ns)); size = str(len(new))
    lls.append('%s%s%s%s%s%s\n' % (m[1], size, m[3], q, arrow, O.to_new(to)))
have = {l.partition('squashfs-root')[2].split(' -> ')[0].rstrip('\n') for l in lls}
def add(p, b, mode='-rw-r--r--'):
    if p not in have: lls.append('%s 0/0 %d 2026-12-30 00:00 squashfs-root%s\n' % (mode, len(b), p)); have.add(p)
    with open(out(p), 'wb') as f: f.write(b)
for q in sorted(mine - have):
    if q in ours: add(q, open(ours[q], 'rb').read(), '-rwxr-xr-x' if os.access(ours[q], os.X_OK) else '-rw-r--r--'); print('new:', q)
add('/usr/share/%s/release' % O.NEW, b'RELEASE=24\nNAME=Service Pack 8\nBUILT=2026-12-30\n')
# ---- packages under their new names
D = dst + '/var/lib/dpkg/'; st = open(D + 'status', errors='surrogateescape').read().split('\n\n'); div = open(D + 'diversions').read()
open(D + 'diversions', 'w').write(O.to_new(div))
for f in glob.glob(D + 'alternatives/*'): b = open(f).read(); open(f, 'w').write(O.to_new(b))
low = os.path.dirname(src) + '/lower/var/lib/dpkg/info/'
for deb in [f for g in ('winelook/debs', 'animations/marco/debs', 'animations/xfce4-panel/debs', 'dragicons/xfdesktop/debs') for f in glob.glob('%s/%s/*%s*.deb' % (TOP, g, O.NEW))]:
    c = debfile.control(deb); pk = c['Package']; was = O.to_old(pk); i = next((i for i, x in enumerate(st) if re.search(r'^Package: %s$' % re.escape(was), x, re.M)), None)
    if i is None: print('not in release 23:', pk); continue
    was_v = re.search(r'^Version: (.*)$', st[i], re.M)[1]
    if O.to_new(was_v) != c['Version']: print('other version, left out:', deb, was_v); continue
    x = subprocess.run(['bsdtar', '-xOf', deb, 'control.tar.*'], capture_output=True).stdout; t = '/var/tmp/compat-deb'; shutil.rmtree(t, ignore_errors=True); os.makedirs(t + '/c'); os.makedirs(t + '/d')
    subprocess.run(['bsdtar', '-xf', '-', '-C', t + '/c'], input=x, check=True); subprocess.run(['bash', '-c', 'bsdtar -xOf "$1" "data.tar*" | bsdtar -xf - -C "$2"', '-', deb, t + '/d'], check=True)
    conff = re.search(r'\nConffiles:\n(?: .*\n?)+', st[i] + '\n'); st[i] = 'Package: %s\nStatus: install ok installed\n%s%s' % (pk, re.sub(r'^Package:.*\n', '', open(t + '/c/control').read(), flags=re.M).strip(), (O.to_new(conff[0]).rstrip()) if conff else '')
    base = [f for f in glob.glob(D + 'info/%s*' % was) + glob.glob(low + was + '*') if re.fullmatch(re.escape(was) + r'(:amd64)?\.\w+', os.path.basename(f))]; arch = ':amd64' if any(':amd64' in f for f in base) else ''
    for f in base:
        if f.startswith(D): os.unlink(f); q = f[len(dst):]; lls = [l for l in lls if not l.rstrip('\n').endswith('squashfs-root' + q)]; have.discard(q)
    names = ['/.'] + sorted((dd + '/' + n)[len(t) + 2:] for dd, ds, fs in os.walk(t + '/d') for n in ds + fs)
    add('/var/lib/dpkg/info/%s%s.list' % (pk, arch), ('\n'.join(names) + '\n').encode())
    for n in os.listdir(t + '/c'):
        if n not in ('control', 'conffiles'): add('/var/lib/dpkg/info/%s%s.%s' % (pk, arch, n), open(t + '/c/' + n, 'rb').read(), '-rwxr-xr-x' if n in ('preinst', 'postinst', 'prerm', 'postrm') else '-rw-r--r--')
    print('package', pk, c['Version']); shutil.rmtree(t)
    to = {a: b for a, b in zip(O.to_new(div).splitlines()[::3], O.to_new(div).splitlines()[1::3])}
    subprocess.run(['bash', '-c', 'mkdir -p "$2" && bsdtar -xOf "$1" "data.tar*" | bsdtar -xf - -C "$2"', '-', deb, '/var/tmp/compat-deb'], check=True)
    for dd, ds, fs in os.walk('/var/tmp/compat-deb'):
        for n in fs:
            f = dd + '/' + n; p = f[len('/var/tmp/compat-deb'):]
            if to.get(p) and pk != 'wine-%s-look' % O.NEW: p = to[p]
            if os.path.islink(f):
                if p not in have: lls.append('lrwxrwxrwx 0/0 1 2026-12-30 00:00 squashfs-root%s -> %s\n' % (p, os.readlink(f))); have.add(p)
                if os.path.lexists(dst + p): os.unlink(dst + p)
                os.symlink(os.readlink(f), out(p))
            else: add(p, open(f, 'rb').read())
    shutil.rmtree('/var/tmp/compat-deb')
open(D + 'status', 'w', errors='surrogateescape').write('\n\n'.join(st))
open(dst + '.lls', 'w', errors='surrogateescape').writelines(lls)
print(dict(stat)); print('compiled files that still have the old word:', len(missing), *collections.Counter(os.path.splitext(x)[1] for x in missing).most_common(8)); open(dst + '.missing', 'w').write('\n'.join(missing))
