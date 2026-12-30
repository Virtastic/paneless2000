"""Inspect an installation package (as the user, before anything is installed): product name,
version, publisher, licence text, icon, and how to install it.

kind: deb | appimage | flatpakref | flatpak | snap | run
"""
import configparser
import glob
import hashlib
import os
import re
import shutil
import sys
import subprocess
import tempfile

EXTS = {'.deb': 'deb', '.appimage': 'appimage', '.flatpakref': 'flatpakref', '.flatpak': 'flatpak',
        '.snap': 'snap', '.run': 'run', '.sh': 'run', '.bin': 'run'}


def kind_of(path):
    low = path.lower()
    for ext, k in EXTS.items():
        if low.endswith(ext):
            return k
    try:
        with open(path, 'rb') as f:
            head = f.read(16)
    except OSError:
        return None
    if head.startswith(b'!<arch>\ndebian'):
        return 'deb'
    if head[:4] == b'\x7fELF' and head[8:11] in (b'AI\x01', b'AI\x02'):
        return 'appimage'
    if head.startswith(b'#!'):
        return 'run'
    return None


def _run(argv, timeout=30, cwd=None):
    try:
        p = subprocess.run(argv, capture_output=True, timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout.decode('utf-8', 'replace')
    except (OSError, subprocess.SubprocessError):
        return 127, ''


def parse_desktop(text):
    kv, sect = {}, False
    for line in text.splitlines():
        if line.startswith('['):
            sect = line.strip() == '[Desktop Entry]'
        elif sect and '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            kv.setdefault(k.strip(), v.strip())
    return kv


def pretty(pkgname):
    return ' '.join(w.capitalize() for w in re.split(r'[-_]+', pkgname) if w)


def publisher_of(maint):
    return re.sub(r'\s*<[^>]*>', '', maint or '').strip()


def inside(root, path):
    """The real place of a file of the package; None if a link in it leads out of the package."""
    p = os.path.realpath(path)
    return p if os.path.isfile(p) and p.startswith(os.path.realpath(root) + os.sep) else None


class Package:
    def __init__(self, path):
        self.path = os.path.abspath(path)
        self.kind = kind_of(path)
        self.id = ''            # deb package / flatpak app id / snap name / appimage id
        self.name = os.path.basename(path)
        self.version = ''
        self.publisher = ''
        self.summary = ''
        self.licence = ''
        self.icon = None        # absolute png path or icon name
        self.desktop = None     # extracted .desktop path (appimage)
        self.size_kb = 0
        self.classic = False
        self.tmp = tempfile.mkdtemp(prefix='paneless-setup-')
        self.error = None
        self.sha256 = ''
        try:
            if self.kind in ('deb', 'snap', 'appimage'):                # before anything is read from it: this very file gets installed
                with open(self.path, 'rb') as f:
                    self.sha256 = hashlib.file_digest(f, 'sha256').hexdigest()
            getattr(self, 'inspect_' + (self.kind or 'none'))()
        except Exception as e:          # never crash the wizard on a strange package
            print('pkginfo: %r' % e, file=sys.stderr)
            self.inspect_none()

    def sum(self):
        return ['sha256:' + self.sha256] if self.sha256 else []

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------------ .deb
    def inspect_deb(self):
        rc, out = _run(['dpkg-deb', '-f', self.path, 'Package', 'Version', 'Maintainer', 'Description',
                        'Installed-Size'])
        if rc != 0:
            self.error = 'The installation package could not be opened.'
            return
        f = {}
        for line in out.splitlines():
            if ': ' in line and not line.startswith(' '):
                k, v = line.split(': ', 1)
                f[k] = v
        self.id = f.get('Package', '')
        self.version = f.get('Version', '')
        self.publisher = publisher_of(f.get('Maintainer'))
        self.summary = f.get('Description', '')
        try:
            self.size_kb = int(f.get('Installed-Size', '0'))
        except ValueError:
            pass
        self.name = pretty(self.id)
        # .desktop, icon and copyright from the data archive (no root, nothing installed)
        ex = os.path.join(self.tmp, 'x')
        os.makedirs(ex)
        _run(['dpkg-deb', '-x', self.path, ex], 120)
        desks = sorted(glob.glob(ex + '/usr/share/applications/*.desktop'))
        desks = [d for d in desks if inside(ex, d)]
        if desks:
            kv = parse_desktop(open(desks[0], encoding='utf-8', errors='replace').read())
            self.name = kv.get('Name', self.name)
            self.icon = self.find_icon(ex, kv.get('Icon', ''))
        cp = os.path.join(ex, 'usr/share/doc', self.id, 'copyright')
        for c in (cp, cp + '.gz'):
            if inside(ex, c) and not os.path.islink(c):
                if c.endswith('.gz'):
                    import gzip
                    self.licence = gzip.open(c, 'rt', encoding='utf-8', errors='replace').read()
                else:
                    self.licence = open(c, encoding='utf-8', errors='replace').read()
                break

    @staticmethod
    def find_icon(root, name):
        if not name:
            return None
        if name.startswith('/'):
            return inside(root, root + name) or name
        best = None
        for size in ('48x48', '32x32', '64x64', '128x128', '256x256', 'scalable'):
            for p in glob.glob('%s/usr/share/icons/hicolor/%s/apps/%s.*' % (root, size, name)):
                if inside(root, p):
                    return inside(root, p)
        for p in glob.glob('%s/usr/share/pixmaps/%s.*' % (root, name)):
            best = inside(root, p) or best
        return best or name

    # ------------------------------------------------------------------ AppImage
    def inspect_appimage(self):
        exe = os.path.join(self.tmp, 'app.AppImage')
        shutil.copyfile(self.path, exe)
        os.chmod(exe, 0o755)
        st = os.stat(self.path)
        self.size_kb = st.st_size // 1024
        _run([exe, '--appimage-extract', '*.desktop'], 60, cwd=self.tmp)
        _run([exe, '--appimage-extract', '.DirIcon'], 60, cwd=self.tmp)
        root = os.path.join(self.tmp, 'squashfs-root')
        desks = sorted(glob.glob(root + '/*.desktop'))
        base = re.sub(r'(?i)\.appimage$', '', os.path.basename(self.path))
        base = re.sub(r'[-_](x86_64|amd64|aarch64|i386)$', '', base)
        m = re.match(r'^(.*?)[-_]v?(\d[\w.]*)$', base)
        self.name, self.version = (m.group(1), m.group(2)) if m else (base, '')
        desks = [inside(root, d) for d in desks if inside(root, d)]
        if desks:
            self.desktop = desks[0]
            kv = parse_desktop(open(desks[0], encoding='utf-8', errors='replace').read())
            self.name = kv.get('Name', self.name)
            self.version = kv.get('X-AppImage-Version', self.version)
            self.publisher = kv.get('X-AppImage-Publisher', '')
            iname = kv.get('Icon', '')
            if iname:
                _run([exe, '--appimage-extract', iname + '.png'], 60, cwd=self.tmp)
                _run([exe, '--appimage-extract', iname + '.svg'], 60, cwd=self.tmp)
                for ext in ('.png', '.svg'):
                    self.icon = inside(root, os.path.join(root, iname + ext))
                    if self.icon:
                        break
        di = os.path.join(root, '.DirIcon')
        if not self.icon:
            self.icon = inside(root, di)
        self.id = re.sub(r'[^A-Za-z0-9._-]', '', self.name.replace(' ', '')) or 'AppImage'

    # ------------------------------------------------------------------ Flatpak
    def inspect_flatpakref(self):
        cp = configparser.ConfigParser(interpolation=None)
        cp.read(self.path, encoding='utf-8')
        s = cp['Flatpak Ref'] if cp.has_section('Flatpak Ref') else {}
        self.id = s.get('Name', '')
        self.name = s.get('Title', '') or self.id.rsplit('.', 1)[-1]
        self.version = s.get('Branch', '')
        self.summary = s.get('Comment', '') or s.get('Description', '')
        self.publisher = s.get('Url', '')

    def inspect_flatpak(self):
        base = re.sub(r'(?i)\.flatpak$', '', os.path.basename(self.path))
        self.id = base
        self.name = base.rsplit('.', 1)[-1] if '.' in base else base
        self.size_kb = os.stat(self.path).st_size // 1024

    # ------------------------------------------------------------------ Snap
    def inspect_snap(self):
        rc, y = _run(['unsquashfs', '-cat', self.path, 'meta/snap.yaml'])
        self.size_kb = os.stat(self.path).st_size // 1024
        def get(key):
            m = re.search(r'^%s:\s*(.+)$' % key, y, re.M)
            return m.group(1).strip().strip('\'"') if m else ''
        self.id = get('name') or re.sub(r'_.*$', '', os.path.basename(self.path))
        self.name = get('title') or pretty(self.id)
        self.version = get('version')
        self.summary = get('summary')
        self.classic = get('confinement') == 'classic'
        lic = get('license')
        if lic:
            self.licence = 'This program is licensed under the terms of: %s' % lic
        ic = os.path.join(self.tmp, 'icon.png')
        rc, _ = _run(['sh', '-c', 'unsquashfs -cat "$1" meta/gui/icon.png > "$2"', 'sh', self.path, ic])
        if os.path.isfile(ic) and os.path.getsize(ic) > 0:
            self.icon = ic

    # ------------------------------------------------------------------ .run / .sh
    def inspect_run(self):
        base = os.path.basename(self.path)
        self.name = re.sub(r'(?i)\.(run|sh|bin)$', '', base)
        self.size_kb = os.stat(self.path).st_size // 1024

    def inspect_none(self):
        self.error = 'This installation package could not be opened. Verify that the package exists and ' \
                     'that you can access it, or contact the application vendor to verify that this is a ' \
                     'valid installation package.'
