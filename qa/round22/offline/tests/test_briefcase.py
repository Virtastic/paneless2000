#!/usr/bin/env python3
"""The Briefcase without windows: test_briefcase.py [folder for the Briefcase [folder for the originals]] (default: two temporary folders)."""
import json, os, shutil, sys, tempfile, time, errno
sys.dont_write_bytecode = True
sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), '../rootfs/offline/rootfs/usr/lib/paneless-explorer'), '/usr/lib/paneless-explorer') if os.path.isdir(p)]
import briefcase as B, safecopy as sc
A = tempfile.mkdtemp(dir=sys.argv[1] if len(sys.argv) > 1 else None); H = tempfile.mkdtemp(dir=sys.argv[2] if len(sys.argv) > 2 else None)
if B.home_of(A): sys.exit('a Briefcase already')
n = [0, 0]
def ok(what, cond):
    n[not cond] += 1; print('ok  ' if cond else 'FAIL', what)
def w(p, t, dt=0):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f: f.write(t)
    if dt: os.utime(p, (time.time() + dt,) * 2)
r = lambda p: open(p).read() if os.path.isfile(p) else None
def acts(b, rels=None): return {p.rel: p.action for p in b.pairs(rels) if p.action != B.OK}
def raises(num, f, *a):
    try: f(*a)
    except B.BriefError as e: return e.number == num
    return False
def upd(b, **choice):
    ps = b.pairs()
    for p in ps:
        if p.name in choice: p.action = choice[p.name]
    return b.update(ps)
p = B.create(A, 'My Briefcase'); b = B.Briefcase(p)
ok('is a Briefcase', B.is_briefcase(p) and not B.is_briefcase(A)); ok('none inside another', raises(4134, B.create, p))
w(H + '/a.txt', 'one'); w(H + '/Work/x.doc', 'x1'); w(H + '/Work/sub/y & \'z\' é %41.doc', 'y1'); os.makedirs(H + '/Work/empty'); os.symlink('/etc/passwd', H + '/Work/link')
b.fill(b.add(H + '/a.txt')); b.fill(b.add(H + '/Work'))
ok('copies are there', r(p + '/a.txt') == 'one' and r(p + '/Work/sub/y & \'z\' é %41.doc') == 'y1' and os.path.isdir(p + '/Work/empty') and not os.path.lexists(p + '/Work/link'))
ok('originals stay', r(H + '/a.txt') == 'one'); ok('up to date', acts(b) == {}); ok('status', b.status('a.txt')[0] == 'ok' and b.status('Work')[0] == 'ok' and b.status('Work/sub')[0] == 'sub')
ok('twice refused', raises(4130, b.add, H + '/a.txt') and raises(4131, b.add, H + '/Work') and raises(4123, b.add, A) and raises(4132, b.add, H + '/a.txt', 'Work'))
w(p + '/a.txt', 'two'); ok('changed inside', acts(b) == {'a.txt': B.RIGHT} and b.status('a.txt')[0] == 'update'); upd(b); ok('goes out', r(H + '/a.txt') == 'two' and acts(b) == {})
w(H + '/a.txt', 'TWO'); os.utime(H + '/a.txt', ns=(1, b.items['a.txt']['b'][1])); ok('same size, same time, other contents', acts(b) == {'a.txt': B.LEFT}); upd(b); ok('comes in', r(p + '/a.txt') == 'TWO')
w(H + '/a.txt', 'TWO', -9999); ok('other time, same contents', acts(b) == {})
w(p + '/a.txt', 'in'); w(H + '/a.txt', 'out'); ok('both changed', acts(b) == {'a.txt': B.BOTH}); upd(b); ok('nothing happens unasked', (r(p + '/a.txt'), r(H + '/a.txt')) == ('in', 'out'))
upd(b, **{'a.txt': B.LEFT}); ok('user decides', r(p + '/a.txt') == 'out' and acts(b) == {})
w(p + '/a.txt', 'same'); w(H + '/a.txt', 'same'); ok('both changed alike', acts(b) == {})
os.unlink(p + '/a.txt'); ok('deleted inside', acts(b) == {'a.txt': B.KEEP}); w(H + '/a.txt', 'new'); ok('deleted inside, changed outside', acts(b) == {'a.txt': B.BOTH}); upd(b, **{'a.txt': B.LEFT}); ok('brought back', r(p + '/a.txt') == 'new')
os.unlink(H + '/a.txt'); upd(b, **{'a.txt': B.DEL_L}); ok('deleted outside and inside', not os.path.exists(p + '/a.txt') and 'a.txt' not in b.roots)
w(p + '/Work/new.doc', 'n'); w(H + '/Work/sub/new2.doc', 'n2'); ok('new files', acts(b) == {'Work/new.doc': B.RIGHT, 'Work/sub/new2.doc': B.LEFT}); upd(b); ok('made', r(H + '/Work/new.doc') == 'n' and r(p + '/Work/sub/new2.doc') == 'n2')
os.unlink(H + '/Work/new.doc'); upd(b); ok("Don't Delete", r(p + '/Work/new.doc') == 'n' and acts(b) == {} and b.status('Work/new.doc')[0] == 'orphan')
os.unlink(H + '/Work/sub/new2.doc'); upd(b, **{'new2.doc': B.DEL_L}); ok('Delete in a folder', not os.path.exists(p + '/Work/sub/new2.doc') and acts(b) == {})
shutil.rmtree(H + '/Work/empty'); upd(b); ok('empty folder goes', not os.path.exists(p + '/Work/empty') and acts(b) == {})
os.chmod(H + '/Work/x.doc', 0o444); w(p + '/Work/x.doc', 'x2'); ok('read-only is left alone', 4096 in upd(b) and r(H + '/Work/x.doc') == 'x1'); os.chmod(H + '/Work/x.doc', 0o644); upd(b); ok('then updated', r(H + '/Work/x.doc') == 'x2')
# another computer
m = B.MACHINE; b.save(); w(p + '/Work/x.doc', 'x3'); B.MACHINE = 'f' * 16
real_disk = B._disk; B._disk = lambda d: ''
b2 = B.Briefcase(p); ok('other computer: same path is not the original', set(acts(b2).values()) == {B.NOTHERE} and b2.status('Work')[0] == 'away'); upd(b2); ok('untouched', r(H + '/Work/x.doc') == 'x2')
w(H + '/b.txt', 'b'); b2.fill(b2.add(H + '/b.txt')); ok('files of the other computer', r(p + '/b.txt') == 'b')
B._disk = real_disk
B.MACHINE = m; b = B.Briefcase(p); print(acts(b)); ok('back home', acts(b) == {'Work/x.doc': B.RIGHT, 'b.txt': B.NOTHERE}); upd(b); ok('updated at home', r(H + '/Work/x.doc') == 'x3')
# moved
os.rename(p, A + '/Moved'); p = A + '/Moved'; b = B.Briefcase(p); ok('moved Briefcase', all(v == B.NOTHERE for v in acts(b).values())); w(H + '/Work/x.doc', 'x4'); upd(b); ok('still updates', r(p + '/Work/x.doc') == 'x4')
# trouble while writing
w(H + '/Work/x.doc', 'x5' * 1000); real = os.write
def full(fd, data): raise OSError(errno.ENOSPC, 'full')
sc.os.write = full
try: bad = upd(b)
finally: sc.os.write = real
ok('disk full: old file whole', 4103 in bad and r(p + '/Work/x.doc') == 'x4' and not [f for f in os.listdir(p + '/Work') if 'bcs' in f])
real_rep = os.replace
def cut(a, c):
    if c.endswith('x.doc'): raise SystemExit
    real_rep(a, c)
pid = os.fork()
if not pid:
    sc.os.replace = cut; sc.os.unlink = lambda *_: None
    try: upd(b)
    finally: os._exit(0)
os.waitpid(pid, 0); left = [f for f in os.listdir(p + '/Work') if 'bcs' in f]; ok('cut off before the swap: old file whole', r(p + '/Work/x.doc') == 'x4' and len(left) == 1)
b = B.Briefcase(p); upd(b); ok('next update repairs it', r(p + '/Work/x.doc') == 'x5' * 1000)
seen = b.pairs(); w(H + '/Work/x.doc', 'late'); w(p + '/Work/x.doc', 'mine'); ps = b.pairs(); [setattr(q, 'action', B.RIGHT) for q in ps if q.name == 'x.doc']; w(H + '/Work/x.doc', 'later!'); ok('changed since the question: not replaced', 4110 in b.update(ps) and r(H + '/Work/x.doc') == 'later!')
b.split('Work'); b.save(); ok('split', acts(B.Briefcase(p)).get('Work/x.doc') is None and b.status('Work')[0] == 'orphan' and r(p + '/Work/x.doc') == 'mine')
for junk in (b'\x00\x01', b'[]', b'{"format":"Briefcase Database","version":1,"roots":{"../x":{"kind":"file","loc":{"path":"/etc/passwd"}}},"items":{}}'):
    open(p + '/' + B.DB, 'wb').write(junk); ok('broken database is not touched', B.Briefcase(p).broken == 4356 and raises(4356, B.Briefcase(p).add, H + '/b.txt'))
open(p + '/' + B.DB, 'w').write(json.dumps({'format': B.DB, 'version': 9})); q = B.Briefcase(p); ok('newer version', q.broken == 4114 and raises(4114, q.save))
q = B.create(A); b = B.Briefcase(q); t = time.time()
for i in range(3000): w(H + '/Many/%d/f%d.txt' % (i % 30, i), 'n%d' % i)
b.fill(b.add(H + '/Many')); t1 = time.time(); left = acts(b); t2 = time.time(); st = b.status('Many')[0]; t3 = time.time(); ok('3000 files: made %.1f s, compared %.1f s, status %.2f s' % (t1 - t, t2 - t1, t3 - t2), left == {} and st == 'ok')
shutil.rmtree(A); shutil.rmtree(H); print('%d ok, %d failed' % tuple(n)); sys.exit(bool(n[1]))
