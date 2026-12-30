#!/usr/bin/python3
"""test_carry_cuts.py HOME: HOME is a copy of an account of release 23. The migration of the settings (carry.py) is cut off at every step that
changes a name on the disk, before and after it, then run again: the result is what it is without a cut. The same for the way back, and twice cut.
Without the bus: the trusted marks and dconf are tested in the VM."""
import hashlib, importlib.util, os, random, shutil, stat, sys, tempfile
R = os.path.dirname(os.path.abspath(__file__)) + '/../../../../rootfs/usr/lib/'
sys.dont_write_bytecode = True; sys.path.insert(0, R + 'python3/dist-packages')
s = importlib.util.spec_from_file_location('carry', R + 'paneless/oldname/carry.py'); C = importlib.util.module_from_spec(s); s.loader.exec_module(C)
C.trust = lambda: None; C.gsettings = lambda c, conf: None; C.subprocess.run = lambda *a, **k: None; os.sync = lambda: None; os.fsync = lambda f: None
CALLS = ('replace', 'rename', 'unlink', 'symlink', 'rmdir', 'makedirs')
def run(home, back, cut=None):
    """cut: number of the step; .5 more: after it. -> steps made, or -1 when cut"""
    r, w = os.pipe(); pid = os.fork()
    if not pid:
        n = 0
        def wrap(f):
            def g(*a, **k):
                nonlocal n
                n += 1
                if cut == n: os._exit(9)
                x = f(*a, **k)
                if cut == n + .5: os._exit(9)
                return x
            return g
        for c in CALLS: setattr(os, c, wrap(getattr(os, c)))
        os.environ['HOME'] = home; os.environ.pop('XDG_CONFIG_HOME', None); c = C.home(back); os.write(w, b'%d %d' % (n, len(c.failed))); os._exit(0)
    os.close(w); st = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]); b = os.read(r, 99).split(); os.close(r)
    if st == 9: return -1
    assert st == 0 and b[1] == b'0', (st, b); return int(b[0])
def state(top):
    out = {}
    for d, ds, fs in os.walk(top):
        for n in ds + fs:
            p = d + '/' + n; s = os.lstat(p)
            if n == 'carry.log': continue
            h = os.readlink(p) if stat.S_ISLNK(s.st_mode) else 'd' if stat.S_ISDIR(s.st_mode) else hashlib.sha256(open(p, 'rb').read()).hexdigest()
            out[p[len(top):]] = (h, oct(s.st_mode), 0 if stat.S_ISLNK(s.st_mode) or h == 'd' else s.st_mtime_ns, sorted((a, os.getxattr(p, a, follow_symlinks=False)) for a in os.listxattr(p, follow_symlinks=False)))
    return out
T = tempfile.mkdtemp(prefix='carry-'); bad = total = 0; random.seed(1)
def fresh(src): shutil.rmtree(T + '/h', ignore_errors=True); shutil.copytree(src, T + '/h', symlinks=True)
src = sys.argv[1]
for back in (False, True):
    fresh(src); steps = run(T + '/h', back); want = state(T + '/h'); again = run(T + '/h', back); assert again <= 1 and state(T + '/h') == want, again
    shutil.rmtree(T + '/ref', ignore_errors=True); os.rename(T + '/h', T + '/ref')
    for cut in [k / 2 for k in range(2, 2 * steps + 2)] + [(random.randint(1, steps), random.randint(1, steps)) for _ in range(40)]:
        fresh(src)
        for one in cut if isinstance(cut, tuple) else (cut,): run(T + '/h', back, one)
        run(T + '/h', back); got = state(T + '/h'); total += 1
        if got != want: bad += 1; print('DIFFERENT', 'back' if back else 'there', cut, [p for p in set(got) | set(want) if got.get(p) != want.get(p)][:4])
    print('back' if back else 'there', steps, 'steps', flush=True)
    if not back: src = T + '/ref2'; shutil.copytree(T + '/ref', src, symlinks=True)
print(total, 'cuts,', bad, 'different'); shutil.rmtree(T); sys.exit(bool(bad))
