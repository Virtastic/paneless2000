"""Read, pack again and build .deb files without dpkg-deb (the build PC has none, and an installed machine packs its old packages for undo)."""
import glob, gzip, hashlib, io, os, re, stat, tarfile, time


def members(path):
    with open(path, 'rb') as f:
        if f.read(8) != b'!<arch>\n': raise ValueError('not a package: ' + path)
        while len(h := f.read(60)) == 60:
            n = int(h[48:58]); yield h[:16].decode().strip().rstrip('/'), f.read(n)
            if n % 2: f.read(1)


def _control(path):
    for n, b in members(path):
        if n.startswith('control.tar'):
            with tarfile.open(fileobj=io.BytesIO(b)) as t:          # zst, xz or gz: Python 3.14 reads them all
                return {m.name.removeprefix('./'): t.extractfile(m).read() for m in t if m.isfile()}
    raise ValueError('no control part: ' + path)


def control(path): return dict(re.findall(r'^([A-Za-z-]+): (.*)$', _control(path)['control'].decode(), re.M))
def waves(files):
    """The files in groups for one dpkg each: what another file of the set needs before it can even be unpacked (Pre-Depends: systemd on its library) goes first,
    with what that needs itself. dpkg -i sets up nothing before everything is unpacked, and refuses such a package."""
    names = lambda c, *k: {re.split(r'[\s:(]', x.strip())[0] for y in k for x in re.split(r'[,|]', c.get(y, '')) if x.strip()}
    c = {f: control(f) for f in files}; by = {c[f]['Package']: f for f in files}; out, rest = [], list(files)
    while rest:
        left = {c[f]['Package'] for f in rest}; first = set().union(*(names(c[f], 'Pre-Depends') for f in rest)) & left; todo = list(first)
        while todo:
            for n in names(c[by[todo.pop()]], 'Pre-Depends', 'Depends') & left - first: first.add(n); todo.append(n)
        now = [f for f in rest if c[f]['Package'] in first]
        if not now or len(now) == len(rest): return out + [rest]
        out += waves(now); rest = [f for f in rest if f not in now]
    return out
def md5sums(path): return dict(reversed(l.split('  ', 1)) for l in _control(path).get('md5sums', b'').decode(errors='surrogateescape').splitlines() if l)


def pkgsum(roots, pk):
    """Fingerprint of an installed package's contents (file hashes and scripts): tells two builds with the same version apart."""
    for r in roots:
        d = r + '/var/lib/dpkg/info/'
        for b in (pk, pk + ':amd64'):
            if os.path.exists(d + b + '.list') and not os.path.islink(d + b + '.list'):
                h = hashlib.sha256()
                for k in ('md5sums', 'preinst', 'postinst', 'prerm', 'postrm', 'triggers'):
                    if os.path.exists(d + b + '.' + k): h.update(k.encode() + b'\n'.join(sorted(open(d + b + '.' + k, 'rb').read().splitlines())))
                return h.hexdigest()[:16]
    return ''


def write(out, control_files, data_tar, name='data.tar'):
    """An .ar with the three parts. control_files: {name: (bytes, mode)}."""
    c = io.BytesIO()
    with gzip.GzipFile(fileobj=c, mode='wb', mtime=0) as z, tarfile.open(fileobj=z, mode='w') as t:
        for n, (b, m) in sorted(control_files.items()):
            i = tarfile.TarInfo('./' + n); i.size, i.mode = len(b), m; t.addfile(i, io.BytesIO(b))
    tmp = out + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(b'!<arch>\n')
        for n, b in (('debian-binary', b'2.0\n'), ('control.tar.gz', c.getvalue()), (name, data_tar)):
            f.write(('%-16s%-12d%-6d%-6d%-8s%-10d`\n' % (n, 0, 0, 0, '100644', len(b))).encode()); f.write(b)
            if len(b) % 2: f.write(b'\n')
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, out)


def _find(roots, p):
    for r in roots:
        if os.path.lexists(r + p): return r + p


def repack(pk, roots, outdir, divert, lenient=False, version=None, plain=False, folders={}):
    """Make the .deb of an installed package from its files. None if a file is not the package's own any more (lenient: such a file is left out;
    it stays on the disk as it is). divert: {path: where the package's own copy lies}."""
    canon = lambda p: re.sub(r'^/(bin|sbin|lib|lib64)/', r'/usr/\1/', p)
    st = open(_find(roots, '/var/lib/dpkg/status'), errors='surrogateescape').read()
    para = next((x for x in st.split('\n\n') if re.search(r'^Package: %s$' % re.escape(pk), x, re.M)), None)
    if not para: return None
    body, keep = [], True
    for l in para.splitlines():
        if l[:1] != ' ': keep = not re.match(r'(Status|Conffiles|Config-Version|Triggers-\w+):', l)
        if keep: body.append('Version: ' + version if version and l.startswith('Version:') else l)
    f = dict(re.findall(r'^([A-Za-z-]+): (.*)$', '\n'.join(body), re.M)); conf = [l.split()[0] for l in re.findall(r'^ (/.*)$', para, re.M) if len(l.split()) >= 2]
    info = {}
    for r in roots:
        d = r + '/var/lib/dpkg/info/'
        for n in os.listdir(d) if os.path.isdir(d) else ():
            b, _, k = n.rpartition('.')
            if b.split(':')[0] == pk and k not in info and not os.path.islink(d + n): info[k] = open(d + n, 'rb').read()
        if 'list' in info: break
    md5 = {l.split('  ', 1)[1]: l.split('  ', 1)[0] for l in info.get('md5sums', b'').decode(errors='surrogateescape').splitlines() if l}
    seen = set()
    def others():
        if not seen:
            for r in roots:
                for n in glob.glob(glob.escape(r) + '/var/lib/dpkg/info/*.list'):
                    if os.path.basename(n)[:-5].split(':')[0] != pk: seen.update(open(n, errors='surrogateescape').read().splitlines())
        return seen
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, format=tarfile.GNU_FORMAT, **({'mode': 'w'} if plain else {'mode': 'w:gz', 'compresslevel': 1})) as t:
        for p in info['list'].decode(errors='surrogateescape').splitlines():
            if p in ('/.', ''): continue
            real = _find(roots, divert.get(canon(p), p))
            if not real:
                if p in conf: continue                                             # a settings file that the image leaves out on purpose
                if p in folders: i = tarfile.TarInfo('.' + p); i.type, i.mode, i.mtime = tarfile.DIRTYPE, folders[p], 0; t.addfile(i); continue
                if p[1:] not in md5 and p in others(): continue                    # a folder of other packages too, in a layer that is not unpacked here
                if lenient or p.startswith(('/usr/share/doc/', '/usr/share/man/', '/usr/share/locale/', '/usr/share/info/')): continue
                return None
            s = os.lstat(real); i = tarfile.TarInfo('.' + p); i.mode = stat.S_IMODE(s.st_mode); i.mtime = int(s.st_mtime)
            if roots == ['']: i.uid, i.gid = s.st_uid, s.st_gid
            if stat.S_ISDIR(s.st_mode) or (os.path.islink(real) and os.path.isdir(real) and p.count('/') == 1): i.type = tarfile.DIRTYPE; i.mode = 0o755 if os.path.islink(real) else i.mode; t.addfile(i); continue
            if stat.S_ISLNK(s.st_mode): i.type, i.linkname, i.mode = tarfile.SYMTYPE, os.readlink(real), 0o777; t.addfile(i); continue
            b = open(real, 'rb').read(); h = hashlib.md5(b).hexdigest()
            if p[1:] in md5 and md5[p[1:]] != h:
                if lenient: continue
                return None
            i.size = len(b); t.addfile(i, io.BytesIO(b))
    ctl = {'control': (('\n'.join(body) + '\n').encode(errors='surrogateescape'), 0o644), 'md5sums': (info.get('md5sums', b''), 0o644)}
    if conf: ctl['conffiles'] = (''.join(c + '\n' for c in conf if _find(roots, divert.get(canon(c), c))).encode(), 0o644)
    for k in ('preinst', 'postinst', 'prerm', 'postrm', 'triggers', 'shlibs', 'symbols', 'config', 'templates'):
        if k in info: ctl[k] = (info[k], 0o755 if k in ('preinst', 'postinst', 'prerm', 'postrm', 'config') else 0o644)
    os.makedirs(outdir, exist_ok=True); out = '%s/%s_%s_%s.deb' % (outdir, pk, f['Version'].replace(':', '%3a'), f['Architecture'])
    write(out, ctl, buf.getvalue(), 'data.tar' if plain else 'data.tar.gz'); return out


PACKAGE = 'windows-2000-update'       # the fifth image's Setup Wizard shows "Windows 2000 Update"
def build_setup(out, here, payload, index_sha, index):
    """The update file: setup program + payload (build PC only)."""
    T, now = here + '/target/', int(time.time()); lib, share = 'usr/lib/paneless/update/', 'usr/share/paneless/update/'
    files = {lib + 'engine': (T + 'engine.py', 0o755), lib + 'setup': (T + 'setup.py', 0o755), lib + 'userstep': (T + 'userstep.py', 0o755), lib + 'debfile.py': (T + 'debfile.py', 0o644), lib + 'crossing.py': (T + 'crossing.py', 0o644),
             lib + 'carry.py': (here + '/../rootfs/usr/lib/paneless/oldname/carry.py', 0o644), lib + 'paneless_oldname.py': (here + '/../rootfs/usr/lib/python3/dist-packages/paneless_oldname.py', 0o644),
             'usr/lib/paneless/arp.d/update': (T + 'arp-update', 0o755), 'etc/xdg/autostart/paneless-user-update.desktop': (T + 'paneless-user-update.desktop', 0o644),
             'usr/share/polkit-1/actions/org.paneless.update.policy': (T + 'org.paneless.update.policy', 0o644)}
    for u in ('paneless-update.service', 'paneless-update-resume.service', 'paneless-update-offline.service'): files['usr/lib/systemd/system/' + u] = (T + u, 0o644)
    for a in sorted(os.listdir(here + '/art')):
        if a.endswith(('.png', '.txt')): files[share + a] = (here + '/art/' + a, 0o644)
    data = {n: (open(f, 'rb').read(), m) for n, (f, m) in files.items()}
    data[share + 'payload.tar.xz'] = (payload, 0o644); data[share + 'index.sha256'] = ((index_sha + '\n').encode(), 0o644)
    data[share + 'about'] = (('RELEASE=%d\nNAME=%s\n' % (index['release'], index['name'])).encode(), 0o644)
    was = lambda n: re.sub('paneless', 'ment' '2k', n)         # the two old paths in this package: Windows Update up to release 23 reads the first and waits for a program of the second name
    data[was(share) + 'about'] = data[share + 'about']
    buf, dirs = io.BytesIO(), set()
    with tarfile.open(fileobj=buf, mode='w', format=tarfile.GNU_FORMAT) as t:
        def entry(n, b=None, m=0o755, link=None):
            for i in range(1, n.count('/') + 1):
                d = '/'.join(n.split('/')[:i])
                if d not in dirs: dirs.add(d); x = tarfile.TarInfo('./' + d); x.type, x.mode, x.mtime = tarfile.DIRTYPE, 0o755, now; t.addfile(x)
            x = tarfile.TarInfo('./' + n); x.mode, x.mtime = m, now
            if link: x.type, x.linkname = tarfile.SYMTYPE, link
            else: x.size = len(b)
            t.addfile(x, None if link else io.BytesIO(b))
        for n, (b, m) in sorted(data.items()): entry(n, b, m)
        entry(was(lib) + 'setup', link='/usr/lib/paneless/update/setup')
        entry('usr/lib/systemd/system/multi-user.target.wants/paneless-update-resume.service', link='../paneless-update-resume.service')
        entry('usr/lib/systemd/system/system-update.target.wants/paneless-update-offline.service', link='../paneless-update-offline.service')
        entry('usr/share/paneless/drive-c/WINNT/svcpack.log', link='/var/log/svcpack.log')
    size = sum(len(b) for b, m in data.values()) // 1024 + 1
    ctl = {'control': (('Package: %s\nVersion: %d\nArchitecture: amd64\nMaintainer: Windows 2000 <root@localhost>\nInstalled-Size: %d\nDepends: python3 (>= 3.14), python3-gi, gir1.2-gtk-3.0, dpkg, apt\n'
                        'Section: admin\nPriority: optional\nDescription: Windows 2000 %s\n Setup program and files. The files of the system are replaced by its wizard, not by this package.\n'
                        % (PACKAGE, index['release'], size, index['name'])).encode(), 0o644),
           'md5sums': (''.join('%s  %s\n' % (hashlib.md5(b).hexdigest(), n) for n, (b, m) in sorted(data.items())).encode(), 0o644)}
    for s in ('preinst', 'postinst', 'prerm', 'postrm'): ctl[s] = (open(T + s, 'rb').read(), 0o755)
    write(out, ctl, buf.getvalue(), 'data.tar')
