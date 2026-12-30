"""test_engine.py WORKDIR: the synchronizing itself; a plain folder plays the server, the copies are changed the way offlinefs.c marks them"""
import os, shutil, sys, tempfile, time
sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), '../rootfs/offline/rootfs/usr/lib/paneless/offline'), '/usr/lib/paneless/offline') if os.path.isdir(p)]
import engine, store
from gi.repository import Gio
W = tempfile.mkdtemp(dir=sys.argv[1]); SRV = W + '/srv'; os.mkdir(SRV)
n = bad = 0


def ok(what, cond, more=''):
    global n, bad
    n, bad = (n + 1, bad) if cond else (n, bad + 1)
    if not cond: print('FAILED', what, more)


def w(p, t, mode='w'):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode) as f: f.write(t)


def r(p):
    try:
        with open(p) as f: return f.read()
    except OSError: return None


st = store.Store(W + '/home'); s = st.add_share('file://' + SRV, 'srv', 'docs')
asked = []
answers = {}
WORDS = {47: '%s (%s v%s)%s'}


def words(k, *v): return WORDS[k] % v if k in WORDS else '%d %s' % (k, ' '.join(map(str, v)))


def ask(kind, share, rel, info):
    asked.append((kind, rel)); return answers.get(rel, answers.get(kind))


def sync(only=None, online=False, **kw):
    asked.clear()
    e = engine.Sync(s, ask, words=words, online=online, **kw); res = e.run(only); e2 = getattr(e, 'trim', 0)
    if e2: open(s.journal, 'w').close()
    return res


def edit(rel, t):                      # offline: marked before the change
    p = s.path(rel); fresh = not os.path.exists(p)
    if fresh: os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').close()
    store.put(p, 'dirty', '1'); w(p, t)


def delete(rel):
    with open(s.journal, 'a') as f: f.write('D %s\n' % rel.replace('%', '%25').replace(' ', '%20'))
    p = s.path(rel); os.rmdir(p) if os.path.isdir(p) else os.unlink(p)


def dirty(): return [k for k, v in s.local().items() if v[2]]


w(SRV + '/a.txt', 'a'); w(SRV + '/Work/x.doc', 'x'); w(SRV + '/Work/deep/y.doc', 'y'); w(SRV + '/Other/no.txt', 'no'); w(SRV + '/Work/zero', '')
s.pin('a.txt', False, False); s.pin('Work', True, True)
res = sync(); ok('first', sorted(k for k, v in s.local().items() if not v[0]) == ['Work/deep/y.doc', 'Work/x.doc', 'Work/zero', 'a.txt'], s.local())
ok('private', oct(os.stat(s.path('a.txt')).st_mode)[-3:] == '600' and oct(os.stat(st.home).st_mode)[-3:] == '700')
ok('nothing twice', not engine.Sync(s, ask, words=words).plan(), engine.Sync(s, ask, words=words).plan())
ok('pins marked', store.get(s.path('Work/deep'), 'pin') == '1' and store.get(s.path('Work/x.doc'), 'pin') == '1')
w(SRV + '/Work/x.doc', 'x2'); w(SRV + '/Work/new.doc', 'n'); os.unlink(SRV + '/Work/zero'); sync()
ok('server changed', r(s.path('Work/x.doc')) == 'x2' and r(s.path('Work/new.doc')) == 'n' and r(s.path('Work/zero')) is None and not asked, asked)
edit('Work/x.doc', 'mine'); edit('Work/made here.doc', 'neu äöü'); edit('Work/sub/folder/f', '1'); [store.put(s.path(d), 'dirty', '1') for d in ('Work/sub', 'Work/sub/folder')]; delete('Work/new.doc')
ok('counted', s.changes() == 6, s.changes())
res = sync(); ok('changed here', r(SRV + '/Work/x.doc') == 'mine' and r(SRV + '/Work/made here.doc') == 'neu äöü' and r(SRV + '/Work/sub/folder/f') == '1' and r(SRV + '/Work/new.doc') is None, os.listdir(SRV + '/Work'))
ok('all clean', not dirty() and s.changes() == 0 and not asked and not res.left, (dirty(), res.messages)); ok('no leftovers', not [f for d, _, fs in os.walk(SRV) for f in fs if '.~off' in f] and not os.listdir(st.home + '/tmp'))
# both changed
edit('Work/x.doc', 'here'); w(SRV + '/Work/x.doc', 'there'); res = sync(); ok('nobody to ask', asked and r(s.path('Work/x.doc')) == 'here' and r(SRV + '/Work/x.doc') == 'there' and res.left == 1)
answers['conflict'] = engine.BOTH; sync(); import getpass; me = getpass.getuser()
ok('both kept', r(SRV + '/Work/x.doc') == 'there' == r(s.path('Work/x.doc')) and r(SRV + '/Work/x (%s v1).doc' % me) == 'here' == r(s.path('Work/x (%s v1).doc' % me)), os.listdir(SRV + '/Work'))
edit('Work/x.doc', 'here2'); w(SRV + '/Work/x.doc', 'there2'); answers['conflict'] = engine.MINE; sync(); ok('mine', r(SRV + '/Work/x.doc') == 'here2' == r(s.path('Work/x.doc')))
edit('Work/x.doc', 'here3'); w(SRV + '/Work/x.doc', 'there3'); answers['conflict'] = engine.THEIRS; sync(); ok('theirs', r(SRV + '/Work/x.doc') == 'there3' == r(s.path('Work/x.doc')) and not dirty())
edit('Work/x.doc', 'same'); w(SRV + '/Work/x.doc', 'same'); sync(); ok('same on both sides', not asked and not dirty())
edit('Work/n.txt', 'here'); w(SRV + '/Work/n.txt', 'there'); answers['conflict'] = None; sync(); ok('two new ones', asked == [('conflict', 'Work/n.txt')] and r(SRV + '/Work/n.txt') == 'there'); answers['conflict'] = engine.THEIRS; sync()
# deleted there, changed here
edit('Work/x.doc', 'precious'); os.unlink(SRV + '/Work/x.doc'); answers.pop('gone file', None); sync(); ok('gone there, nobody', asked == [('gone file', 'Work/x.doc')] and r(s.path('Work/x.doc')) == 'precious')
answers['gone file'] = 'keep'; sync(); ok('gone there, kept', r(SRV + '/Work/x.doc') == 'precious' and not dirty())
delete('Work/x.doc'); w(SRV + '/Work/x.doc', 'newer'); sync(); ok('deleted here, changed there', r(SRV + '/Work/x.doc') == 'newer' == r(s.path('Work/x.doc')) and not asked)
os.unlink(s.path('Work/x.doc')); sync(); ok('lost here without a note', r(SRV + '/Work/x.doc') == 'newer' == r(s.path('Work/x.doc')))
# the server's disk is not there
for i in range(5): w(SRV + '/Work/many/%d' % i, str(i))
sync(); shutil.move(SRV + '/Work/many', W + '/away'); os.mkdir(SRV + '/Work/many'); answers.pop('gone folder', None); sync(); ok('emptied folder is asked about', asked == [('gone folder', 'Work/many')] and len(os.listdir(s.path('Work/many'))) == 5, asked)
answers['gone folder'] = 'keep'; sync(); ok('and brought back', len(os.listdir(SRV + '/Work/many')) == 5)
shutil.move(SRV + '/Work', W + '/Work'); answers.pop('gone folder'); sync(); ok('pinned folder gone', asked == [('gone folder', 'Work')] and r(s.path('Work/x.doc')) == 'newer', asked)
shutil.move(W + '/Work', SRV + '/Work'); sync(); ok('and back', not asked and r(s.path('Work/x.doc')) == 'newer', asked)
os.rename(SRV, W + '/x'); res = sync(); ok('share gone', res.away and r(s.path('Work/x.doc')) == 'newer'); os.rename(W + '/x', SRV)
# folders deleted here
delete('Work/sub/folder/f'); delete('Work/sub/folder'); delete('Work/sub'); w(SRV + '/Work/sub/other', 'o'); sync(); ok('folder with something new stays', r(SRV + '/Work/sub/other') == 'o' == r(s.path('Work/sub/other')) and not os.path.exists(SRV + '/Work/sub/folder'), s.local())
# online: what was saved and is newer there
p = s.path('Work/x.doc'); store.put(p, 'dirty', '2'); w(p, 'saved'); w(SRV + '/Work/x.doc', 'later'); sync(['Work/x.doc'], online=True); ok('online newer there', r(p) == 'later' and not asked, asked)
store.put(p, 'dirty', '2'); w(p, 'v3'); w(SRV + '/Work/x.doc', 'v3'); sync(['Work/x.doc'], online=True); ok('online the same', not dirty())
# read-only file on the server
w(SRV + '/Work/ro', '1'); os.chmod(SRV + '/Work/ro', 0o444); sync(); ok('read only noted', store.get(s.path('Work/ro'), 'ro') == '1')
# the line cut between "old one away" and "new one there"
edit('a.txt', 'cut2'); open(SRV + '/.~off0123456789ab.tmp', 'w').write('half'); st.do(("INSERT OR REPLACE INTO pending VALUES (?, 'a.txt', '', '.~off0123456789ab.tmp')", (s.id,))); sync(); ok('left over on the server', not os.path.exists(SRV + '/.~off0123456789ab.tmp') and r(SRV + '/a.txt') == 'cut2' and not st.rows('SELECT * FROM pending'))
edit('a.txt', 'cut'); st.do(('INSERT OR REPLACE INTO pending VALUES (?, ?, ?, ?)', (s.id, 'a.txt', 'x', None))); os.unlink(SRV + '/a.txt'); answers.clear(); sync(); ok('pending', r(SRV + '/a.txt') == 'cut' and not asked, asked)
# the line cut while a program was saving: what lies on the server is the beginning of it
edit('Work/cut.txt', 'whole text'); store.put(s.path('Work/cut.txt'), 'cut', '1'); w(SRV + '/Work/cut.txt', 'whole'); sync(); ok('cut save', r(SRV + '/Work/cut.txt') == 'whole text' and not asked and store.get(s.path('Work/cut.txt'), 'cut') is None, asked)
edit('Work/cut.txt', 'whole text 2'); store.put(s.path('Work/cut.txt'), 'cut', '1'); w(SRV + '/Work/cut.txt', 'other'); sync(); ok('cut save, somebody else', asked == [('conflict', 'Work/cut.txt')], asked); os.unlink(SRV + '/Work/cut.txt'); answers['gone file'] = 'delete'; sync(); answers.clear()
# deleted here, but the server does not allow it: reported once, and the file is here again
w(SRV + '/Work/fixed/g.txt', 'guide'); sync(); os.chmod(SRV + '/Work/fixed', 0o555); delete('Work/fixed/g.txt'); x = sync(); ok('delete refused', r(s.path('Work/fixed/g.txt')) == 'guide' and any(m[0] == 'error' for m in x.messages), x.messages)
x = sync(); ok('delete refused, quiet afterwards', not x.messages and not x.left, x.messages); os.chmod(SRV + '/Work/fixed', 0o755)
# taken out again below a folder that stays
for x in ('Out/a', 'Out/in/b', 'Out/in/deep/c', 'Out/two/d'): w(SRV + '/Work/' + x, x)
sync(); s.unpin('Work/Out/in', True)
ok('exception', not s.covered('Work/Out/in/b', False) and not s.covered('Work/Out/in/deep', True) and s.covered('Work/Out/a', False) and s.covered('Work/Out/two/d', False))
shutil.rmtree(s.path('Work/Out/in')); st.do(("DELETE FROM file WHERE rel LIKE 'Work/Out/in%'", ())); w(SRV + '/Work/Out/e', 'e'); w(SRV + '/Work/Out/in/f', 'f'); x = sync()
ok('exception stays away', not os.path.exists(s.path('Work/Out/in')) and r(s.path('Work/Out/e')) == 'e' and os.path.exists(SRV + '/Work/Out/in/deep/c'), x.messages)
s.pin('Work/Out/in/deep', True, True); sync(); ok('a mark below an exception', r(s.path('Work/Out/in/deep/c')) and not os.path.exists(s.path('Work/Out/in/b')))
s.unpin('Work/Out', True, False); p = s.pins(); ok('its folders stay', s.covered('Work/Out/two/d', False) and not s.covered('Work/Out/a', False) and s.covered('Work/Out/in/deep/c', False) and not s.covered('Work/Out/in/b', False), dict(p))
s.pin('Work/Out', True, True); ok('all of it again', s.covered('Work/Out/in/b', False)); sync(); ok('and back', r(s.path('Work/Out/in/f')) == 'f')
s.unpin('Work/Out/a', False); ok('one file', not s.covered('Work/Out/a', False) and s.covered('Work/Out/e', False)); s.pin('Work/Out', True, True); sync()
# upper and lower case
os.rename(SRV + '/Work/n.txt', SRV + '/Work/N.TXT'); edit('Work/n.txt', 'case'); sync(); ok('case', r(SRV + '/Work/N.TXT') == 'case' and 'N.TXT' in os.listdir(s.path('Work')) and not asked, (asked, os.listdir(s.path('Work'))))
# an unmarked copy that differs from the index (power cut): never sent without a question
w(s.path('Work/N.TXT'), ''); sync(); ok('empty after a power cut', asked == [('conflict', 'Work/N.TXT')] and r(SRV + '/Work/N.TXT') == 'case', asked); answers['conflict'] = engine.THEIRS; sync(); ok('', r(s.path('Work/N.TXT')) == 'case')
# names, many files
for x in ('ä ö%20&#;.txt', "it's (1) [2] {3}.txt", '日本語.txt', '%41', 'a+b=c,d~.txt', '-n'): w(SRV + '/Work/names/' + x, x)
sync(); ok('names', sorted(os.listdir(SRV + '/Work/names')) == sorted(os.listdir(s.path('Work/names')))); [edit('Work/names/' + x, 'new' + x) for x in os.listdir(s.path('Work/names'))]; sync(); ok('names back', all(r(SRV + '/Work/names/' + x) == 'new' + x for x in os.listdir(SRV + '/Work/names')) and not dirty())
[delete('Work/names/' + x) for x in list(os.listdir(s.path('Work/names')))]; sync(); ok('names deleted', not os.listdir(SRV + '/Work/names'), os.listdir(SRV + '/Work/names'))
for i in range(3000): w(SRV + '/Work/lots/d%d/%d.txt' % (i % 30, i), str(i))
t = time.time(); sync(); a = time.time(); todo = engine.Sync(s, ask, words=words).plan(); b = time.time(); ok('3000 files %.1f s, looked at again %.1f s' % (a - t, b - a), not todo and len([1 for v in s.local().values() if not v[0]]) > 3000); print('3000 files %.1f s, looked at again %.1f s' % (a - t, b - a))
# this disk is full / stop
stop = [0]
def halt(): stop[0] += 1; return stop[0] > 40
for i in range(100): edit('Work/lots/d1/%d.txt' % i, 'e%d' % i)
try: sync(stop=halt); ok('stopped', False)
except engine.Stop: ok('stopped', True)
answers.clear(); sync(); ok('after a stop', all(r(SRV + '/Work/lots/d1/%d.txt' % i) == 'e%d' % i for i in range(100)) and not dirty(), (asked[:3], len(dirty())))
print(n, 'ok,', bad, 'failed'); shutil.rmtree(W)
