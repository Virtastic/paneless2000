#!/usr/bin/python3
"""Saved data across the change of the internal name: the code of release 23 (from git, commit OLDREV) writes, today's code reads, and the reverse.
usage: test_formats.py [-v]      needs a file system with user attributes under /var/tmp"""
import importlib.util, io, os, shutil, subprocess, sys, tarfile, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.abspath(os.path.join(HERE, '../../../..'))
OLDREV = os.environ.get('OLDREV', 'ec854d29')
NEWLIB = os.path.join(TOP, 'rootfs/usr/lib/python3/dist-packages')
sys.path.insert(0, NEWLIB)
import paneless_oldname as O  # noqa: E402

W = O.OLD                                                            # the old word
FILES = {'aclmodel': 'shellnet/rootfs/usr/lib/%s/cpl2/aclmodel.py', 'efs': 'explorer/rootfs/usr/lib/%s/efs.py',
         'ntbackup_efs': 'systools/rootfs/usr/lib/%s-systools/ntbackup_efs.py', 'rascore': 'shellnet/rootfs/usr/local/lib/%s/ras/rascore.py',
         'safecopy': 'offline/rootfs/usr/lib/%s-explorer/safecopy.py'}


def setUpModule():
    global T
    T = tempfile.mkdtemp(prefix='compat-', dir='/var/tmp')
    if os.environ.get('OLDFILES'):                                   # inside a VM without git: the files ready, as <name>.py
        shutil.copytree(os.environ['OLDFILES'], T + '/old')
        return
    os.mkdir(T + '/old')
    for n, p in FILES.items():
        with open(T + '/old/' + n + '.py', 'wb') as f:
            f.write(subprocess.run(['git', '-C', TOP, 'show', OLDREV + ':' + p % W], check=True, capture_output=True).stdout)


def tearDownModule():
    shutil.rmtree(T)


def load(name, old):
    p = T + '/old/%s.py' % name if old else os.path.join(TOP, FILES[name] % 'paneless')
    if name == 'ntbackup_efs':
        sys.modules['efs'] = load('efs', old)
    spec = importlib.util.spec_from_file_location(name + ('_old' if old else '_new'), p)
    m = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(m)
    return m


def fresh(name='f', data=b'x'):
    p = os.path.join(T, name)
    with open(p, 'wb') as f:
        f.write(data)
    return p


class Deny(unittest.TestCase):
    rows = {'user:me': (15, 0), 'Everyone': (5, 0), 'user:bob': (4, 2), 'group:none-such': (0, 7)}

    def both(self, wr, rd):
        a, b, p = load('aclmodel', wr), load('aclmodel', rd), fresh('deny')
        raw = a.make(self.rows, 'user:me', lambda g: set())
        a.remember(p, self.rows, raw)
        return b.explain(p, raw, 'user:me', lambda g: set()), p, b, raw

    def test_old_read_by_new(self):
        got, p, b, raw = self.both(True, False)
        self.assertEqual(got, self.rows)
        b.remember(p, self.rows, raw)                               # written again: the new name only
        self.assertEqual(os.listxattr(p), [b.NAME])

    def test_new_read_by_old_is_no_wider(self):                      # an older release reads the list itself: what is refused stays refused
        got, _p, _b, raw = self.both(False, True)
        for w, (a, d) in got.items():
            self.assertEqual(a & 7 & ~d, raw.get(w, 0) & ~d & 7)
        self.assertTrue(got['group:none-such'][1] & 5)

    def test_two_the_fitting_one(self):
        new, old, p = load('aclmodel', False), load('aclmodel', True), fresh('two')
        raw1 = new.make(self.rows, 'user:me', lambda g: set())
        new.remember(p, self.rows, raw1)
        r2 = dict(self.rows, **{'user:bob': (0, 7)})
        raw2 = old.make(r2, 'user:me', lambda g: set())
        old.remember(p, r2, raw2)                                   # release 23 on another computer changed it
        self.assertEqual(len(os.listxattr(p)), 2)
        self.assertEqual(new.explain(p, raw2, 'user:me', lambda g: set()), r2)
        self.assertEqual(new.explain(p, raw1, 'user:me', lambda g: set()), self.rows)

    def test_removed(self):
        new, old, p = load('aclmodel', False), load('aclmodel', True), fresh('gone')
        raw = old.make(self.rows, 'user:me', lambda g: set())
        old.remember(p, self.rows, raw)
        new.remember(p, {'Everyone': (7, 0)}, {'Everyone': 7})
        self.assertEqual(os.listxattr(p), [])


class Efs(unittest.TestCase):
    def test_mode(self):
        old, new, p = load('efs', True), load('efs', False), fresh('efs')
        os.setxattr(p, old.MODE, b'640')
        self.assertEqual(new._kept_mode(p), 0o640)
        os.setxattr(p, new.MODE, b'604')
        self.assertEqual(new._kept_mode(p), 0o600)                  # never wider than either
        O.removexattr(p, new.MODE)
        self.assertEqual(os.listxattr(p), [])
        self.assertRaises(OSError, new._kept_mode, p)

    def test_created_stays_the_first(self):
        old, new, p = load('efs', True), load('efs', False), fresh('born')
        os.setxattr(p, old.BORN, b'5')
        self.assertTrue(O.hasxattr(p, new.BORN))
        self.assertEqual(O.getxattr(p, new.BORN), b'5')

    def test_names(self):
        old, new = load('efs', True), load('efs', False)
        for k in ('MODE', 'BORN'):
            self.assertEqual(O.both(getattr(new, k)), (getattr(new, k), getattr(old, k)))


@unittest.skipUnless(importlib.util.find_spec('cryptography'), 'python3-cryptography is not here: run it in a VM')
class Backup(unittest.TestCase):
    raw = bytes(range(32))

    def make(self, old, data):
        m = load('ntbackup_efs', old)
        name = 'ab' * 16
        m._keys[name] = self.raw
        m.efs.encrypted = lambda p: True
        m.efs.policy = lambda p: b'\0' * 8 + bytes.fromhex(name)
        m.efs.BASE = T
        os.makedirs(T + '/recovery', exist_ok=True)
        with open(T + '/recovery/%s.p7m' % name, 'wb') as f:
            f.write(b'blob')
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode='w', format=tarfile.PAX_FORMAT) as t:
            ti = tarfile.TarInfo('secret')
            ti.size = len(data)
            src = m.seal(ti, 'secret', io.BytesIO(data))
            t.addfile(ti, src)
            d = tarfile.TarInfo('dir')
            d.type = tarfile.DIRTYPE
            m.folder(d, 'dir')
            t.addfile(d)
        b.seek(0)
        return b

    def test_read(self):
        for size in (0, 5, (1 << 20) + 3):
            data = os.urandom(size)
            for old in (True, False):
                new = load('ntbackup_efs', False)
                new._keys['ab' * 16] = self.raw
                with tarfile.open(fileobj=self.make(old, data)) as t:
                    m, d = t.getmembers()
                    self.assertTrue(new.is_sealed(m))
                    self.assertFalse(new.is_sealed(d))
                    self.assertEqual(O.header(d.pax_headers, new.FOLDER)[0], '1')
                    f, out = new.contents(t, m), b''
                    while True:
                        x = f.read(65536)
                        if not x:
                            break
                        out += x
                    self.assertEqual(out, data)

    def test_new_writes_new(self):
        with tarfile.open(fileobj=self.make(False, b'x')) as t:
            self.assertFalse([k for m in t for k in m.pax_headers if W in k.lower()])


class Ras(unittest.TestCase):
    def test_stamp(self):
        old, new = load('rascore', True), load('rascore', False)
        for wr in (old, new):
            for m in (old, new):
                m.shadow = lambda u: '$y$abc'
            d = {'me': {'nt': '00' * 16, 'of': wr.stamp('$y$abc')}}
            new.read_json = lambda p, z: d
            self.assertEqual(new.known('me'), bytes(16))
        d = {'me': {'nt': '00' * 16, 'of': new.stamp('$y$other')}}
        self.assertIsNone(new.known('me'))


class Copy(unittest.TestCase):
    def test_own_attributes_stay_behind(self):
        self.assertTrue(O.ours('user.%s.deny' % W) and O.ours('user.paneless.deny') and not O.ours('user.xdg.tags'))
        self.assertIn('ours(n)', open(os.path.join(TOP, FILES['safecopy'] % 'paneless')).read())


class Words(unittest.TestCase):
    def test_there_and_back(self):
        for s in ('%s-x /usr/lib/%s/y' % (W, W), 'X-%s-StartMenu' % W.upper(), 'X-%s-Shortcut' % W.capitalize(), '%sfax:/' % W):
            self.assertNotIn(W, O.to_new(s).lower())
            self.assertEqual(O.to_old(O.to_new(s)), s)

    def test_kept(self):
        for s in ('User738git/' + W.upper(), 'https://example.org/paneless2000/x', 'paneless-2000'):
            self.assertEqual(O.to_new(s), s)
            self.assertEqual(O.to_old('https://example.org/paneless2000/x'), 'https://example.org/paneless2000/x')

    def test_shortcut(self):
        old = '[Desktop Entry]\nName=My %s notes\nExec=%s-explorer "/home/a/%s-stuff"\nIcon=%s-games\nX-%s-StartMenu=Programs/G\n' % (W, W, W, W, W.upper())
        self.assertEqual(O.shortcut(old), '[Desktop Entry]\nName=My %s notes\nExec=paneless-explorer "/home/a/%s-stuff"\nIcon=paneless-games\nX-PANELESS-StartMenu=Programs/G\n' % (W, W))

    def test_settings_text(self):
        n = O.NEW
        for a, b in (('Exec=@-explorer /home/a/@-notes/x', 'Exec=#-explorer /home/a/@-notes/x'), ('"/home/a/My @ x/y"', None),
                     ('Name=@ notes\nIcon=@-x\nComment[de]=mein @', 'Name=@ notes\nIcon=#-x\nComment[de]=mein @'), ('[Unit]\nDescription=my @ task', None), ('Name=org.@.Fax', 'Name=org.#.Fax'),
                     ('/home/a/.config/@/x', '/home/a/.config/#/x'), ('Path=/home/a/big @ dir', None),
                     ('"Z:\\\\home\\\\a\\\\@ docs\\\\x"', None), ('"Z:\\\\usr\\\\share\\\\@"', '"Z:\\\\usr\\\\share\\\\#"'), ('Z:\\home\\a\\@\\x', None),
                     ('<v>file:///home/a/@ b</v> @', '<v>file:///home/a/@ b</v> #'), ('~/@ ~/.config/@', '~/@ ~/.config/#'),
                     ('sh -c "cd $HOME/@ && @-cpl"', 'sh -c "cd $HOME/@ && #-cpl"'), ('/run/@-x /media/u/@/f', '/run/#-x /media/u/@/f')):
            old, new = a.replace('@', W), (b or a).replace('@', W).replace('#', n)
            self.assertEqual(O.text(old), new)
            self.assertEqual(O.text(new, True), old)


if __name__ == '__main__':
    unittest.main()
