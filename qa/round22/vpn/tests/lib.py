"""What the tests share.  They run as root on a test machine (never on a computer somebody uses):  python3 -B tests/run.py [TREE]
TREE: the folder with the parts (…/rootfs of this delivery); another one, for example the code before the review, shows that the tests fail there."""
import contextlib, importlib.machinery, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, types, unittest
sys.dont_write_bytecode = True
TREE = os.environ.get('TREE') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'rootfs')
LIB, LIBEXEC, CPL = 'shellnet/rootfs/usr/local/lib/paneless/ras/', 'shellnet/rootfs/usr/local/libexec/', 'shellfolders/rootfs/usr/lib/paneless/cpl2/'


def path(rel):
    return os.path.join(TREE, rel)


def load(name, rel):
    l = importlib.machinery.SourceFileLoader(name, path(rel))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, l))
    sys.modules[name] = m
    l.exec_module(m)
    return m


class Case(unittest.TestCase):
    """rascore, paneless-rasd and the helper with every file in a folder of the test's own"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='vpntest-')
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ras, self.d = load('rascore', LIB + 'rascore.py'), load('rasd', LIBEXEC + 'paneless-rasd')
        self.helper = load('rashelper', LIBEXEC + 'paneless-ras-helper')
        r, t = self.ras, self.tmp
        r.RUN, r.SWAN, r.CONF, r.SECRET = t + '/run', t + '/swan', t + '/incoming.json', t + '/secret'
        r.CALLERS, r.HASHES, r.TRIES, r.ACCOUNTS = r.RUN + '/callers', r.SECRET + '/passwords.json', r.SECRET + '/tries.json', t + '/none'
        for x in (r.CALLERS, r.SECRET, r.SWAN):
            os.makedirs(x)
        self.said, self.calls, self.answers = [], [], {}
        self.d.say = lambda text, *a: self.said.append(text)

    def fake_run(self):
        """no program is started; answers: {beginning of the command line: (exit code, output)}"""
        def run(*a, text=None, quiet=True):
            self.calls.append((a, text))
            rc, out = next((v for k, v in self.answers.items() if ' '.join(a).startswith(k)), (0, ''))
            return subprocess.CompletedProcess(a, rc, out, '')
        self.d.run = run

    def ran(self, start):
        return [a for a, _t in self.calls if ' '.join(a).startswith(start)]


def fakes(**mods):
    """modules of the desktop's toolkit, so that a window's logic runs without a screen"""
    class Any:
        def __getattr__(s, n): return Any()
        def __call__(s, *a, **k): return Any()
    for n, given in mods.items():
        m = types.ModuleType(n)
        m.__getattr__ = lambda a: Any()
        m.__dict__.update(given)
        sys.modules[n] = m
    return Any
