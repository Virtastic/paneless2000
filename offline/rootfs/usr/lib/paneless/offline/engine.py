"""Brings the copies on this computer and the files on the server together (one share at a time).

Rules, in this order of importance:
- A file is only replaced by a complete one: it is written under another name, read back and compared, then renamed.
- Before a file on the server is replaced or deleted it is looked at again. It must still be the version this computer's copy came from; if not,
  the user decides. What is the same byte for byte is never asked about.
- A copy with changes of the user is only removed or replaced when the user says so.
- A copy that is missing here without a note in the journal was lost, not deleted: it is fetched again and never deleted on the server."""
import ctypes
import errno
import hashlib
import os
import re
import stat
import uuid
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib
import store as st_

BLOCK = 1 << 20
ATTRS = 'standard::name,standard::type,standard::size,time::modified,time::modified-usec,time::changed,time::changed-usec,access::can-write'
TEMP = re.compile(r'\.~off[0-9a-f]{12}\.tmp$')
SKIP = re.compile(r'(\.~off[0-9a-f]{12}\.tmp|\.fuse_hidden.*|\.giosave.*|\.goutputstream-.*|\.Trash-.*)$', re.I)
MINE, THEIRS, BOTH = 'mine', 'theirs', 'both'
libc = ctypes.CDLL(None, use_errno=True)
new_uri = getattr(Gio.File.new_for_uri, 'plain', Gio.File.new_for_uri)          # the server itself, never our own path


class Stop(Exception):
    pass


class Away(Exception):
    """the server is gone"""


class DiskFull(Exception):
    pass


class R:
    """a file or folder on the server"""
    __slots__ = ('dir', 'size', 'mtime', 'ctime', 'ro', 'name')

    def __init__(self, info):
        t = info.get_file_type()
        self.dir = t == Gio.FileType.DIRECTORY
        self.name = info.get_name()
        self.size = 0 if self.dir else info.get_size()
        self.mtime = info.get_attribute_uint64('time::modified') * 1000000 + info.get_attribute_uint32('time::modified-usec')
        self.ctime = info.get_attribute_uint64('time::changed') * 1000000 + info.get_attribute_uint32('time::changed-usec')
        self.ro = info.has_attribute('access::can-write') and not info.get_attribute_boolean('access::can-write')

    def same(self, x):
        """is it the version that row x of the index describes?"""
        return x is not None and not x[0] and not self.dir and (self.size, self.mtime, self.ctime) == (x[1], x[2], x[3])


def code(e):
    return e.code if e.domain == GLib.quark_to_string(Gio.io_error_quark()) else -1


C = Gio.IOErrorEnum
LOST = (C.TIMED_OUT, C.HOST_NOT_FOUND, C.HOST_UNREACHABLE, C.NETWORK_UNREACHABLE, C.CONNECTION_REFUSED, C.CONNECTION_CLOSED, C.NOT_MOUNTED, C.CLOSED, C.NOT_CONNECTED,
        C.PROXY_FAILED)


class Result:
    def __init__(self):
        self.messages = []            # [(level, name, text)]: 'error', 'warning', 'info'
        self.up = self.down = self.gone = self.left = 0        # left: changes that are still only here
        self.away, self.why = False, ''


class Sync:
    """ask(kind, share, rel, info) -> answer or None (nobody there: leave it). tell(done, total, text). alive() -> False when the server is known to be away"""

    def __init__(self, share, ask=lambda *a: None, tell=lambda *a: None, stop=lambda: False, alive=lambda: True, words=lambda n, *v: str(n), online=False, quiet=False):
        self.s, self.ask, self.tell, self.stop, self.alive, self.words, self.online = share, ask, tell, stop, alive, words, online
        self.quiet = quiet                    # in the background: what the user changed offline waits until the user synchronizes
        self.base = new_uri(share.uri)
        self.tmp = os.path.join(share.store.home, 'tmp')
        self.res = Result()
        self.batch, self.weight = [], 0

    # ------------------------------------------------------------ the server
    def far(self, rel):
        return self.base.resolve_relative_path(rel) if rel else self.base

    def check(self):
        if self.stop():
            raise Stop()
        if not self.alive():
            raise Away()

    def fail(self, e):
        """an error of GIO: the server gone, or only this file?"""
        if code(e) in LOST or not self.alive() or re.search(r'Input/output error|not connected|timed out|Connection|endpoint', e.message or '', re.I):
            raise Away() from e
        if code(e) == C.NO_SPACE:
            raise DiskFull() from e

    def note(self, level, rel, number, *v):
        self.res.messages.append((level, rel, self.words(number, *v)))

    def info(self, rel):
        """R, or None: there is no such thing on the server. Only a clear answer counts"""
        try:
            return R(self.far(rel).query_info(ATTRS, Gio.FileQueryInfoFlags.NONE, None))
        except GLib.Error as e:
            if code(e) in (C.NOT_FOUND, C.NOT_DIRECTORY):
                return None
            self.fail(e)
            raise

    def listing(self, rel):
        out = {}
        en = self.far(rel).enumerate_children(ATTRS, Gio.FileQueryInfoFlags.NONE, None)
        while True:
            i = en.next_file(None)
            if i is None:
                break
            if i.get_file_type() in (Gio.FileType.REGULAR, Gio.FileType.DIRECTORY) and not SKIP.match(i.get_name()):
                r = R(i)
                out[r.name] = r
        en.close(None)
        return out

    # ------------------------------------------------------------ what is to do
    def plan(self, only=None):
        """only: names that changed; everything else is left alone"""
        s, far, listed, unknown = self.s, {}, set(), set()
        pins, x = s.pins(), s.index()
        dead, self.journal_size = s.deleted()
        self.top = None
        inside = (lambda r: True) if only is None else (lambda r: any(r == o or r.startswith(o + '/') or o.startswith(r + '/') or not o for o in only))

        def look(rel, deep):
            self.check()
            self.tell(0, 0, rel)
            try:
                got = self.listing(rel)
            except GLib.Error as e:
                self.fail(e)
                self.note('error', rel, 108 if code(e) == C.PERMISSION_DENIED else 110, *((os.path.basename(rel) or s.share, s.unc) + ((e.message,) if code(e) != C.PERMISSION_DENIED else ())))
                unknown.add(rel)
                return
            listed.add(rel)
            for n, r in got.items():
                k = rel + '/' + n if rel else n
                far[k] = r
                if r.dir and deep and inside(k) and k not in pins.no:
                    look(k, pins.get(k, (1, 1))[1])
        if self.info('') is None:                                       # the share itself is not there: never take that for "all files deleted"
            raise Away()
        for rel, (isdir, rec) in sorted(pins.items()):
            if not inside(rel) or rel in listed or rel in far and not isdir or any(rel == u or rel.startswith(u + '/') for u in unknown):
                continue
            r = self.info(rel)
            if rel:
                far[rel] = r
            if r is not None and r.dir and isdir:
                look(rel, rec)
        here = s.local()
        lower = {k.lower(): k for k, v in far.items() if v is not None}
        for k in list(here):                                            # the server writes the name another way now (upper and lower case)
            want = lower.get(k.lower())
            if want and want != k and want not in here and os.path.dirname(want) == os.path.dirname(k):
                try:
                    os.rename(s.path(k), s.path(want))
                    here[want] = here.pop(k)
                    if k in x:
                        x[want] = x.pop(k)
                        s.store.do(('UPDATE OR REPLACE file SET rel = ? WHERE share = ? AND rel = ?', (want, s.id, k)))
                except OSError:
                    pass
        dead_all = {k for k in x if any(k == d or k.startswith(d + '/') for d in dead) and k not in here}
        for k in sorted(set(here) | set(x)):
            if k in far or not inside(k):
                continue
            up = os.path.dirname(k)
            if up in unknown or any(k.startswith(u + '/') for u in unknown):
                continue
            if up in listed or up in far and far[up] is None:
                far[k] = None
            else:
                self.check()
                far[k] = self.info(k)
        todo = []
        for k in sorted(set(far) | set(here) | set(x)):
            if not inside(k) or k in unknown and k not in far or k not in far:
                continue
            if self.quiet and (k in dead_all or here.get(k) and here[k][2] == '1'):
                continue
            a = self.decide(k, far[k], here.get(k), x.get(k), k in dead_all, pins)
            if a:
                todo.append((a, k))
        asked = tuple(k + '/' for a, k in todo if a == 'ask folder')           # the answer for a folder is the one for everything in it
        todo = [(a, k) for a, k in todo if not k.startswith(asked)] if asked else todo
        # a whole folder that has lost everything: more likely a disk that is not in the server than a decision
        lost = {}
        for a, k in todo:
            if a == 'gone here':
                lost.setdefault(os.path.dirname(k), []).append(k)
        for up, names in lost.items():
            if len(names) >= 3 and up in listed and not any(far[k] is not None for k in far if os.path.dirname(k) == up):
                todo = [t for t in todo if t[1] not in names] + [('ask emptied', up)]
                self.emptied = getattr(self, 'emptied', {})
                self.emptied[up] = names
        self.far_seen, self.here, self.x = far, here, x
        order = {'make there': 0, 'make here': 1, 'ask folder': 2, 'ask emptied': 2, 'remove folder there': 8, 'gone here folder': 9}
        todo.sort(key=lambda t: (order.get(t[0], 5), -t[1].count('/') if order.get(t[0], 5) > 7 else 0, t[1]))
        return todo

    def decide(self, k, r, l, x, dead, pins):
        s = self.s
        mark = l[2] if l else None
        isdir = l[0] if l else bool(x[0]) if x else r.dir
        if r is not None and l is not None and r.dir != l[0]:
            return 'mixed'
        if isdir:
            if l is None:
                if dead and x:
                    return 'remove folder there' if r is not None else 'forget'
                return 'make here' if r is not None and s.covered(k, True, pins) else 'forget' if x else None
            if r is None:
                if mark or x is None:
                    return 'make there' if mark else 'gone here folder' if not s.leads(k, pins) else None
                return 'ask folder' if k in pins or self.has_changes(k) else 'gone here folder'
            if mark or x is None or l[0] and (st_.get(s.path(k), 'ro') == '1') != r.ro:
                return 'note folder'
            return None
        if l is None:
            if dead and x:
                return 'forget' if r is None else 'remove there' if r.same(x) else 'fetch'
            if r is None:
                return 'forget' if x else None
            return 'fetch' if x or s.covered(k, False, pins) else None
        known = x is not None and not mark and (l[1].st_size, l[1].st_mtime_ns) == (x[5], x[6])
        if known:
            if r is None:
                return 'ask file' if k in pins else 'gone here'
            if not r.same(x):
                return 'fetch'
            return None if st_.get(s.path(k), 'base') == '%d %d' % (r.size, r.mtime // 1000000) and bool(st_.get(s.path(k), 'pin')) == s.covered(k, False, pins) \
                and (st_.get(s.path(k), 'ro') == '1') == r.ro else 'note'
        if r is None:                                                        # changed here, not on the server
            return 'send new' if x is None or self.pending(k) else 'ask file'
        if x is not None and r.same(x) and mark:
            return 'send'
        return 'compare'

    def has_changes(self, rel):
        return any(v[2] == '1' for v in self.s.local(rel).values())

    def pending(self, k):
        return bool(self.s.store.rows("SELECT 1 FROM pending WHERE share = ? AND rel = ? AND sha != ''", self.s.id, k))

    # ------------------------------------------------------------ copying
    def fetch(self, rel, want=None):
        """the server's file as a finished file in tmp/: (path, sha, R)"""
        r = self.info(rel) if want is None else want
        for _ in range(3):
            if r is None or r.dir:
                raise FileNotFoundError(rel)
            tmp = os.path.join(self.tmp, '.~off%s.tmp' % uuid.uuid4().hex[:12])
            h, n = hashlib.sha256(), 0
            fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            try:
                src = self.far(rel).read(None)
                while True:
                    self.check()
                    b = src.read_bytes(BLOCK, None).get_data()
                    if not b:
                        break
                    h.update(b)
                    n += len(b)
                    while b:
                        b = b[os.write(fd, b):]
                src.close(None)
            except BaseException as e:
                os.close(fd)
                os.unlink(tmp)
                if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT):
                    raise DiskFull('here') from e
                raise
            os.close(fd)
            again = self.info(rel)
            if again is not None and (again.size, again.mtime, again.ctime) == (r.size, r.mtime, r.ctime) == (n, r.mtime, r.ctime):
                return tmp, h.hexdigest(), r
            os.unlink(tmp)
            r = again
        raise OSError(errno.EBUSY, 'changes all the time')

    def take(self, rel, tmp, sha, r, seen):
        """tmp becomes the copy. seen: what the copy here looked like when that was decided; it must still look so"""
        self.batch.append((rel, tmp, sha, r, seen))
        self.weight += r.size
        if len(self.batch) >= 200 or self.weight > 64 << 20:
            self.settle()

    def keep_done(self):
        """stopped, or the server went away: what has been fetched as a whole stays"""
        try:
            self.settle()
        except (DiskFull, OSError):
            self.throw_away()

    def settle(self):
        """a power cut must not leave empty files under good names: all of them to the disk first, then the names, then the index"""
        if not self.batch:
            return
        fd = os.open(self.tmp, os.O_RDONLY)
        ok = libc.syncfs(fd) == 0
        os.close(fd)
        batch, self.batch, self.weight = self.batch, [], 0
        if not ok:
            for b in batch:
                os.unlink(b[1])
            raise DiskFull('here')
        steps, pins = [], self.s.pins()
        for rel, tmp, sha, r, seen in batch:
            p = self.s.path(rel)
            try:
                cur = os.lstat(p)
                cur = (cur.st_size, cur.st_mtime_ns, st_.get(p, 'dirty'))
            except OSError:
                cur = None
            if cur != seen:                                                  # it was changed here meanwhile: the next time looks at it again
                os.unlink(tmp)
                self.res.left += 1
                continue
            os.utime(tmp, ns=(r.mtime * 1000, r.mtime * 1000))
            self.marks(tmp, rel, r, pins)
            st_.private(os.path.dirname(p)) if not os.path.isdir(os.path.dirname(p)) else None
            os.replace(tmp, p)
            steps.append(self.row(rel, r, sha, os.lstat(p)))
            self.res.down += 1
        self.s.store.do(*steps)

    def marks(self, p, rel, r, pins=None):
        st_.put(p, 'cut', None)
        st_.put(p, 'base', '%d %d' % (r.size, r.mtime // 1000000))
        st_.put(p, 'ro', '1' if r.ro else None)
        st_.put(p, 'pin', '1' if self.s.covered(rel, r.dir, pins) else None)

    def row(self, rel, r, sha, l):
        return ('INSERT INTO file (share, rel, dir, size, mtime, ctime, sha, lsize, lmtime) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (share, rel) DO UPDATE SET '
                'dir = excluded.dir, size = excluded.size, mtime = excluded.mtime, ctime = excluded.ctime, sha = excluded.sha, lsize = excluded.lsize, lmtime = excluded.lmtime',
                (self.s.id, rel, int(r.dir), r.size, r.mtime, r.ctime, sha, l.st_size, l.st_mtime_ns))

    def clean(self, rel, r, sha, before):
        """the copy and the server's file are the same: no mark any more, unless it was changed again meanwhile"""
        p, l = self.s.path(rel), None
        try:
            l = os.lstat(p)
            if (l.st_size, l.st_mtime_ns) != before:
                raise FileExistsError
            self.marks(p, rel, r)
            st_.put(p, 'dirty', None)
            l = os.lstat(p)
            if (l.st_size, l.st_mtime_ns) != before:
                st_.put(p, 'dirty', '1')
                raise FileExistsError
        except OSError:
            self.note('warning', rel, 111, os.path.basename(rel))
            self.res.left += 1
            return False
        self.s.store.do(self.row(rel, r, sha, l), ('DELETE FROM pending WHERE share = ? AND rel = ?', (self.s.id, rel)))
        return True

    def send(self, rel, expect, to=None):
        """the copy here becomes the server's file. expect: R that may be replaced, or None: there must not be one. to: another name.
        Returns (R, sha, stat of the copy) or raises FileExistsError when the server's file is not the expected one any more"""
        p, to = self.s.path(rel), to or rel
        old = os.lstat(p)
        before = (old.st_size, old.st_mtime_ns)
        parent = os.path.dirname(to)
        self.folders(parent)
        name = '.~off%s.tmp' % uuid.uuid4().hex[:12]
        name = parent + '/' + name if parent else name
        tmp = self.far(name)
        # its name is written down first: when the power goes in the middle, the next time takes it away (no sum yet: the file itself is not "ours to bring")
        self.s.store.do(("INSERT INTO pending VALUES (?, ?, '', ?) ON CONFLICT (share, rel) DO UPDATE SET tmp = excluded.tmp", (self.s.id, rel, name)))
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            try:
                out = tmp.create(Gio.FileCreateFlags.NONE, None)
                while True:
                    self.check()
                    b = f.read(BLOCK)
                    if not b:
                        break
                    h.update(b)
                    out.write_all(b, None)
                out.close(None)
                info = Gio.FileInfo()
                info.set_attribute_uint64('time::modified', old.st_mtime_ns // 1000000000)
                info.set_attribute_uint32('time::modified-usec', old.st_mtime_ns // 1000 % 1000000)
                try:
                    tmp.set_attributes_from_info(info, 0, None)
                except GLib.Error:
                    pass
                back = hashlib.sha256()                                       # what arrived is what was sent
                src = tmp.read(None)
                while True:
                    self.check()
                    b = src.read_bytes(BLOCK, None).get_data()
                    if not b:
                        break
                    back.update(b)
                src.close(None)
                now = os.lstat(p)
                if (now.st_size, now.st_mtime_ns) != before:
                    raise BlockingIOError(rel)                                # a program is writing it
                if back.digest() != h.digest():
                    raise OSError(errno.EIO, 'the server has not kept the file as it was sent')
                have = self.info(to)
                if have is not None and (expect is None or (have.size, have.mtime, have.ctime) != (expect.size, expect.mtime, expect.ctime)):
                    raise FileExistsError(to)
                # if the power goes between "old file away" and "new file there", the next time knows that the missing file is ours to bring
                self.s.store.do(('INSERT OR REPLACE INTO pending VALUES (?, ?, ?, ?)', (self.s.id, rel, h.hexdigest(), name)))
                tmp.move(self.far(to), Gio.FileCopyFlags.OVERWRITE if have is not None else Gio.FileCopyFlags.NONE, None, None, None)
            except BaseException:
                try:
                    if self.alive():
                        tmp.delete(None)
                except GLib.Error:
                    pass
                raise
        r = self.info(to)
        if r is None:
            raise OSError(errno.EIO, 'the file is not on the server')
        return r, h.hexdigest(), before

    def folders(self, rel):
        """the folder on the server, made when it is one of ours"""
        if not rel or self.info(rel) is not None:
            return
        self.folders(os.path.dirname(rel))
        try:
            self.far(rel).make_directory(None)
        except GLib.Error as e:
            if code(e) != C.EXISTS:
                raise
        self.note_folder(rel)

    def note_folder(self, rel):
        r, p = self.info(rel), self.s.path(rel)
        if r is None or not os.path.isdir(p):
            return
        self.marks(p, rel, r)
        if self.s.leads(rel) and not self.s.covered(rel, True):
            st_.put(p, 'pin', None)
        st_.put(p, 'dirty', None)
        self.s.store.do(self.row(rel, r, None, os.lstat(p)))

    # ------------------------------------------------------------ doing it
    def run(self, only=None):
        """Result. Raises nothing but Stop"""
        s, res = self.s, self.res
        try:
            for n in os.listdir(self.tmp):                                    # of a download that was cut off
                p = os.path.join(self.tmp, n)
                if TEMP.match(n) and os.lstat(p).st_mtime < os.stat('/proc/self').st_mtime:
                    os.unlink(p)
            count = self.sweep_pending()
            todo = self.plan(only)
            for i, (what, k) in enumerate(todo):
                self.check()
                self.tell(i, len(todo), k)
                try:
                    self.one(what, k)
                except GLib.Error as e:
                    self.fail(e)
                    name = os.path.basename(k)
                    if code(e) == C.PERMISSION_DENIED:
                        self.note('error', k, 108, name, s.unc)
                    else:
                        self.note('error', k, 103 if code(e) == C.BUSY else 106, name, s.unc, e.message)
                    res.left += 1
                except BlockingIOError:
                    self.note('warning', k, 111, os.path.basename(k))
                    res.left += 1
                except OSError as e:
                    if e.errno in (errno.ENOSPC, errno.EDQUOT):
                        raise DiskFull('here') from e
                    self.note('error', k, 106, os.path.basename(k), s.unc, e.strerror or str(e))
                    res.left += 1
            self.settle()
            if only is None and not self.quiet and not any(m[0] == 'error' for m in res.messages):
                self.forget_journal()
            self.tell(len(todo), len(todo), '')
        except Away as e:
            res.away, res.why = True, str(e.__cause__ or 'no answer')
            self.keep_done()
        except DiskFull as e:
            self.note('error', '', 105 if e.args else 104)
            self.throw_away()
            res.left += 1
        except Stop:
            self.keep_done()
            raise
        except GLib.Error as e:
            self.throw_away()
            try:
                self.fail(e)
                self.note('error', '', 109, s.unc, e.message)
                res.left += 1
            except (Away, DiskFull):
                res.away = True
        return res

    def throw_away(self):
        for b in self.batch:
            try:
                os.unlink(b[1])
            except OSError:
                pass
        self.batch = []

    def forget_journal(self):
        left = [r for r in self.s.deleted()[0] if r in self.s.index()]
        self.trim = 0 if left else self.journal_size

    def sweep_pending(self):
        """names under which a file was sent when the line was cut"""
        for rel, tmp in self.s.store.rows('SELECT rel, tmp FROM pending WHERE share = ?', self.s.id):
            self.check()
            if tmp:
                try:
                    if self.info(tmp) is not None:
                        self.far(tmp).delete(None)
                    self.s.store.do(('UPDATE pending SET tmp = NULL WHERE share = ? AND rel = ?', (self.s.id, rel)),
                                    ("DELETE FROM pending WHERE share = ? AND rel = ? AND sha = ''", (self.s.id, rel)))
                except GLib.Error as e:
                    self.fail(e)

    def seen(self, k):
        l = self.here.get(k)
        return (l[1].st_size, l[1].st_mtime_ns, l[2]) if l else None

    def one(self, what, k):
        s, p, name = self.s, self.s.path(k), os.path.basename(k)
        r, l, x = self.far_seen.get(k), self.here.get(k), self.x.get(k)
        drop = ('DELETE FROM file WHERE share = ? AND rel = ?', (s.id, k))
        if what == 'fetch':
            tmp, sha, r = self.fetch(k, r)
            if x is not None and sha == x[4] and l is not None and self.seen(k)[2] is None:   # only its date was touched
                os.unlink(tmp)
                self.clean(k, r, sha, self.seen(k)[:2])
            else:
                self.take(k, tmp, sha, r, self.seen(k))
        elif what == 'note':
            self.clean(k, r, x[4], (l[1].st_size, l[1].st_mtime_ns))
        elif what in ('send', 'send new'):
            self.deliver(k, r)
        elif what == 'compare':
            self.compare(k)
        elif what == 'make there':
            self.folders(k)
            self.note_folder(k)
        elif what == 'make here':
            st_.private(p)
            self.note_folder(k)
        elif what == 'note folder':
            self.note_folder(k)
        elif what == 'forget':
            s.store.do(drop)
        elif what == 'remove there':
            now = self.info(k)
            if now is not None and now.same(x):
                try:
                    self.far(k).delete(None)
                except GLib.Error as e:
                    if code(e) != C.PERMISSION_DENIED:
                        raise
                    self.note('error', k, 108, name, s.unc)                    # the server keeps it: so it comes back here, too
                    return self.one('fetch', k)
                self.note('info', k, 102, name, s.unc)
                self.res.gone += 1
                s.store.do(drop)
            elif now is not None:                                              # somebody changed it meanwhile: it stays and comes back here
                self.one('fetch', k)
            else:
                s.store.do(drop)
        elif what == 'remove folder there':
            try:
                self.far(k).delete(None)                                       # only when it is empty
            except GLib.Error as e:
                if code(e) != C.NOT_EMPTY and code(e) != C.NOT_FOUND:
                    self.fail(e)
                if code(e) != C.NOT_FOUND and self.info(k) is not None and s.covered(k, True):
                    os.makedirs(p, 0o700, exist_ok=True)
                    self.note_folder(k)
                    return
            s.store.do(drop)
        elif what == 'gone here':
            self.remove_copy(k, self.seen(k), drop)
        elif what == 'gone here folder':
            self.drop_folder(k)
        elif what in ('ask file', 'ask folder', 'ask emptied'):
            a = self.ask({'ask file': 'gone file', 'ask folder': 'gone folder'}.get(what, 'gone folder'), s, k, None)
            names = self.emptied[k] if what == 'ask emptied' else [k]
            if a == 'keep':
                for n in names:
                    self.keep(n)
            elif a == 'delete':
                for n in names:
                    if self.here.get(n) and not self.here[n][0]:
                        self.remove_copy(n, self.seen(n), ('DELETE FROM file WHERE share = ? AND rel = ?', (s.id, n)))
                    else:
                        self.drop_folder(n, True)
                    s.store.do(('DELETE FROM pin WHERE share = ? AND rel = ?', (s.id, n)))
            else:
                self.res.left += 1
        elif what == 'mixed':
            self.note('error', k, 107, name, s.unc, '')
            self.res.left += 1

    def deliver(self, k, expect):
        try:
            r, sha, before = self.send(k, expect)
        except FileExistsError:
            return self.compare(k)
        if self.clean(k, r, sha, before):
            self.res.up += 1

    def keep(self, rel):
        """gone on the server, the user wants it there again"""
        for k, v in sorted({rel: self.here.get(rel), **{rel + '/' + n: w for n, w in self.s.local(rel).items() if not rel}, **{n: w for n, w in self.s.local(rel).items()}}.items()):
            if v is None:
                continue
            if v[0]:
                self.folders(k)
                self.note_folder(k)
            else:
                self.deliver(k, None)

    def remove_copy(self, k, seen, drop):
        p = self.s.path(k)
        try:
            cur = os.lstat(p)
            if (cur.st_size, cur.st_mtime_ns, st_.get(p, 'dirty')) != seen:
                self.res.left += 1
                return
            os.unlink(p)
        except FileNotFoundError:
            pass
        self.s.store.do(drop)

    def drop_folder(self, k, told=False):
        """the copies of a folder that the server has not any more. A changed file stays, whatever happens, unless the user has said so"""
        for n, (isdir, st, mark) in sorted(self.s.local(k).items(), reverse=True):
            try:
                if isdir:
                    os.rmdir(self.s.path(n))
                elif not mark or told:
                    os.unlink(self.s.path(n))
                else:
                    continue
                self.s.store.do(('DELETE FROM file WHERE share = ? AND rel = ?', (self.s.id, n)))
            except OSError:
                pass
        try:
            os.rmdir(self.s.path(k))
            self.s.store.do(('DELETE FROM file WHERE share = ? AND rel = ?', (self.s.id, k)))
        except OSError:
            pass

    def compare(self, k):
        """both have it and one of them is not what the index says"""
        s, p, name = self.s, self.s.path(k), os.path.basename(k)
        seen = self.seen(k)
        tmp, sha, r = self.fetch(k)
        try:
            h, n, part = hashlib.sha256(), 0, None
            with open(p, 'rb') as f:
                while True:
                    b = f.read(BLOCK if n >= r.size else min(BLOCK, r.size - n))
                    if not b:
                        break
                    h.update(b)
                    n += len(b)
                    if n == r.size:
                        part = h.hexdigest()
            if h.hexdigest() == sha:
                self.clean(k, r, sha, seen[:2])
                return
            if st_.get(p, 'cut') and (part == sha or not r.size):              # the beginning of this very file: the line was cut while it was being saved
                self.deliver(k, r)
                return
            x = self.x.get(k)
            if x is not None and x[4] == sha and seen[2] == '1':               # the server's file is still the one this change began with, only its times moved
                self.deliver(k, r)
                return
            if seen[2] == '2' and self.online:                                 # saved while connected, and the server has something newer already
                self.take(k, tmp, sha, r, seen)
                tmp = None
                return
            if self.pending(k) and self.s.store.rows('SELECT 1 FROM pending WHERE share = ? AND rel = ? AND sha = ?', s.id, k, sha):
                self.deliver(k, r)                                             # what lies there is an older change of ours that arrived before the line was cut
                return
            a = self.ask('conflict', s, k, {'here': os.lstat(p), 'there': r, 'copy': tmp})
            if a == MINE:
                self.deliver(k, r)
            elif a == THEIRS:
                self.take(k, tmp, sha, r, seen)
                tmp = None
            elif a == BOTH:
                to = self.free_name(k)
                self.send(k, None, to)
                self.note('info', k, 99, name, os.path.basename(to), s.unc)
                self.res.up += 1
                s.store.do(('DELETE FROM pending WHERE share = ? AND rel = ?', (s.id, k)))
                self.take(k, tmp, sha, r, seen)
                tmp = None
                self.settle()
                if s.covered(to, False):                                       # the second one belongs to the offline files, too
                    self.here.pop(to, None)
                    t2, sha2, r2 = self.fetch(to)
                    self.take(to, t2, sha2, r2, None)
            else:
                self.res.left += 1
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)

    def free_name(self, k):
        """'Report (anna v1).doc' (string 47)"""
        up, name = os.path.split(k)
        a, ext = os.path.splitext(name)
        for n in range(1, 1000):
            to = self.words(47, a, GLib.get_user_name(), n, ext)
            to = up + '/' + to if up else to
            if self.info(to) is None and not os.path.lexists(self.s.path(to)):
                return to
        raise OSError(errno.EEXIST, 'no free name')
