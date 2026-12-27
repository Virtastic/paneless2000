"""The Briefcase (syncui.dll, synceng.dll): a folder whose files are sync copies of files elsewhere. This is the part without windows; briefui.py draws them.

A Briefcase is an ordinary folder with two hidden files, as in Windows 2000: desktop.ini, which says what the folder is, and "Briefcase Database". The
database travels with the folder, so a Briefcase works from a stick, on another computer and back. It says for every sync copy
  - where the original is: computer (a number made of its machine-id, and its name), path; on a removable or second disk also the disk's own number and the
    path on it, for a network folder its address. A path counts only on the computer it was written on: the same path elsewhere is another file.
  - what both had in common the last time (SHA-256). Comparing both sides with that tells which one changed; times and sizes only save reading a file twice.
Every new file is written by safecopy.put(): next to the old one, read back, then put in its place."""
import errno
import fnmatch
import hashlib
import json
import os
import re
import socket
import subprocess
import threading
import time

import safecopy as sc

DB, INI, NAME = 'Briefcase Database', 'desktop.ini', 'New Briefcase'
CLSID = '{85BBD920-42A0-1069-A2E4-08002B30309D}'
OURS = {DB, INI, '.hidden'}                              # of the Briefcase itself, never a sync copy
VERSION = 1

# what a side of a pair is like
SAME, MOD, NEW, GONE, NONE, AWAY = 'same', 'modified', 'new', 'deleted', 'none', 'unavailable'
# what an update does with it: RIGHT = to the original (outside), LEFT = into the Briefcase
RIGHT, LEFT, SKIP, BOTH, DEL_R, DEL_L, KEEP, OK, NOTHERE = 'right', 'left', 'skip', 'both', 'delright', 'delleft', 'dontdelete', 'uptodate', 'away'


class BriefError(Exception):
    """number: a string of syncui.dll, args: what stands for %1"""

    def __init__(self, number, *args):
        super().__init__(number, *args)
        self.number, self.values = number, args


def _machine():
    try:
        with open('/etc/machine-id') as f:
            raw = f.read().strip()
    except OSError:
        raw = socket.gethostname()
    return hashlib.sha256(b'briefcase ' + raw.encode()).hexdigest()[:16]


MACHINE, HOST = _machine(), socket.gethostname().split('.')[0].upper()


def _disk(dev):
    """the number of the file system on a device (its UUID)"""
    try:
        real = os.path.realpath(dev)
        for n in os.listdir('/dev/disk/by-uuid'):
            if os.path.realpath('/dev/disk/by-uuid/' + n) == real:
                return n
    except OSError:
        pass
    return ''


def _disks(table):
    """{number: mount point} of what is mounted now; of a disk mounted twice the shortest way"""
    d = {}
    for at, _fs, dev in table:                           # the longest path first
        if dev.startswith('/dev/'):
            n = _disk(dev)
            if n:
                d[n] = at
    return d


# ---------------------------------------------------------------------------------------------- network folders
def net_uri(path):
    """smb://server/share/... of a path in a network folder, or None"""
    try:
        import netpath
        u = netpath.uri_of(path)
        if u:
            return u
    except ImportError:
        pass
    m = re.match(r'/run/user/\d+/gvfs/smb-share:(?:[^/]*,)?server=([^,/]+),share=([^,/]+)[^/]*(/.*)?$', path)
    if m:
        from gi.repository import Gio
        return Gio.File.new_for_path(path).get_uri()
    return None


def net_path(uri):
    """the path of such an address when the share is connected here"""
    try:
        import netpath
        p = netpath.path_of(uri)
        if p:
            return p
    except ImportError:
        pass
    from gi.repository import Gio
    return Gio.File.new_for_uri(uri).get_path()


def locate(path):
    """where an original is, written so that it can be found again"""
    path = os.path.abspath(path)
    loc = {'mach': MACHINE, 'host': HOST, 'path': path}
    u = net_uri(path)
    if u:
        loc['uri'] = u
        return loc
    at, _fs, dev = sc.mount_of(os.path.dirname(path))
    n = _disk(dev) if dev.startswith('/dev/') else ''
    if n:
        loc['disk'], loc['on'] = n, os.path.relpath(os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path)), at)
    try:
        import shellns
        loc['win'] = shellns.to_win(path)
    except Exception:
        pass
    return loc


class Places:
    """finds the originals; one per look at a Briefcase, because it reads the table of disks once"""

    def __init__(self):
        self.table = sc.mounts()
        self.disks = _disks(self.table)

    def find(self, loc):
        """(path, None) or (None, why): 'away' = its disk, server or computer is not there"""
        if loc.get('uri'):
            p = net_path(loc['uri'])
            return (p, None) if p and os.path.isdir(os.path.dirname(p)) else (None, AWAY)
        n, here = loc.get('disk'), loc.get('mach') == MACHINE
        if n:
            if n not in self.disks:
                return None, AWAY
            if here:                                      # the plain path, when it is still on that disk
                at, _fs, dev = sc.mount_of(os.path.dirname(loc['path']), self.table)
                if _disk(dev) == n and os.path.isdir(os.path.dirname(loc['path'])):
                    return loc['path'], None
            return os.path.join(self.disks[n], loc['on']), None
        return (loc['path'], None) if here else (None, AWAY)


def name_of(loc):
    """the original's place as Windows shows it, its folder"""
    if loc.get('uri'):
        try:
            from gi.repository import GLib
            return '\\\\' + GLib.uri_unescape_string(loc['uri'].split('://', 1)[1], None).rstrip('/').rsplit('/', 1)[0].replace('/', '\\')
        except Exception:
            return loc['uri']
    p = None
    if loc.get('mach') == MACHINE:
        p, _why = Places().find(loc)
        p = p or loc['path']
        try:
            import shellns
            return shellns.to_win(os.path.dirname(p))
        except Exception:
            return os.path.dirname(p)
    w = (loc.get('win') or loc['path']).replace('/', '\\')
    head = w.rsplit('\\', 1)[0]
    return '\\\\%s\\%s' % (loc.get('host', ''), re.sub(r'^([A-Za-z]):', r'\1', head).lstrip('\\'))


# ---------------------------------------------------------------------------------------------- the folder
def is_briefcase(folder):
    try:
        with open(os.path.join(folder, INI), 'rb') as f:
            return CLSID.encode() in f.read(4096).upper()
    except OSError:
        return False


def true_path(path):
    """a path without the shortcuts on the way to it (a folder shortcut is a link here); a link that is itself the item stays, unless it leads to a Briefcase"""
    p = os.path.abspath(path)
    if os.path.islink(p) and is_briefcase(p):
        return os.path.realpath(p)
    return os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p)) if p != '/' else p


def home_of(path):
    """the Briefcase a path is in (or is itself), or None"""
    p = true_path(path)
    while True:
        if is_briefcase(p):
            return p
        up = os.path.dirname(p)
        if up == p:
            return None
        p = up


def create(parent, name=None):
    """a new, empty Briefcase in the folder parent; returns its path"""
    if home_of(parent):
        raise BriefError(4134)
    base, n = name or NAME, 1
    while True:
        p = os.path.join(parent, base if n == 1 else '%s (%d)' % (base, n))
        try:
            os.mkdir(p)
            break
        except FileExistsError:
            n += 1
        except OSError as e:
            raise BriefError(4129 if e.errno == errno.ENAMETOOLONG else 4103 if e.errno in (errno.ENOSPC, errno.EDQUOT) else 4107, os.path.basename(p))
    try:
        sc.write(os.path.join(p, INI), ('[.ShellClassInfo]\r\nCLSID=%s\r\nConfirmFileOp=0\r\n' % CLSID).encode())
        with open(os.path.join(p, '.hidden'), 'w', encoding='utf-8') as f:
            f.write('%s\n%s\n' % (INI, DB))
        b = Briefcase(p)
        b.fresh = True
        b.save()
    except (OSError, BriefError):
        for n in (DB, '.hidden', INI):
            try:
                os.unlink(os.path.join(p, n))
            except OSError:
                pass
        try:
            os.rmdir(p)
        except OSError:
            pass
        raise BriefError(4107, os.path.basename(p))
    return p


class Pair:
    """one line of the Update window"""
    __slots__ = ('rel', 'root', 'a', 'b', 'in_a', 'in_b', 'action', 'choices', 'isdir', 'sa', 'sb', 'ha', 'hb', 'where')

    def __init__(self, rel, root, a, b):
        self.rel, self.root, self.a, self.b = rel, root, a, b      # a: path in the Briefcase, b: path of the original (None: away)
        self.in_a = self.in_b = NONE
        self.action, self.choices, self.isdir = OK, (), False
        self.sa = self.sb = self.ha = self.hb = None
        self.where = ''                                            # the folder of the original in words (briefui.py)

    @property
    def name(self):
        return os.path.basename(self.rel)


def _join(root, rest):
    return root if rest in ('', '.') else os.path.join(root, rest)


class Briefcase:
    def __init__(self, folder):
        self.folder = true_path(folder)
        self.db_path = os.path.join(self.folder, DB)
        self.lock = threading.RLock()
        self.roots, self.items, self.seen, self.mark = {}, {}, False, None
        self.broken = None                                          # number of the message why nothing can be linked here
        self.fresh = False
        self.load()

    # -------------------------------------------------------- database
    def load(self):
        try:
            with open(self.db_path, 'rb') as f:
                raw = f.read()
                st = os.fstat(f.fileno())
        except FileNotFoundError:
            self.roots, self.items, self.mark = {}, {}, None
            return
        except OSError:
            self.broken = 4120
            return
        self.mark, self.raw = (st.st_mtime_ns, st.st_size, st.st_ino), raw
        try:
            d = json.loads(raw)
            if d.get('format') != DB:
                raise ValueError
            if d['version'] > VERSION:
                self.broken = 4114
                return
            roots, items = d['roots'], d['items']
            for r, x in roots.items():
                if x['kind'] not in ('file', 'dir') or not self._safe(r) or not isinstance(x['loc'], dict) or not isinstance(x['loc']['path'], str):
                    raise ValueError
            for r, x in items.items():
                if not self._safe(r) or x['r'] not in roots or not (r == x['r'] or r.startswith(x['r'] + '/')):
                    raise ValueError
            self.roots, self.items, self.seen, self.broken = roots, items, bool(d.get('seen')), None
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError):
            self.broken = 4356                                      # the files are all right, but nothing knows their originals any more

    @staticmethod
    def _safe(rel):
        """a name in the database never leads out of the Briefcase"""
        return isinstance(rel, str) and rel and not rel.startswith('/') and '..' not in rel.split('/') and '\0' not in rel

    def reload(self):
        """another window or computer may have written it"""
        try:
            st = os.stat(self.db_path)
            if (st.st_mtime_ns, st.st_size, st.st_ino) != self.mark:
                self.load()
        except OSError:
            pass

    def save(self):
        if self.broken and self.broken != 4356:
            raise BriefError(self.broken)
        with self.lock:
            d = {'format': DB, 'version': VERSION, 'seen': self.seen, 'roots': self.roots, 'items': self.items}
            raw = json.dumps(d, ensure_ascii=True, separators=(',', ':')).encode()
            try:
                if raw == getattr(self, 'raw', None):                      # nothing new: a full or write-protected disk is no fault then
                    try:
                        st = os.stat(self.db_path)
                        if (st.st_mtime_ns, st.st_size, st.st_ino) == self.mark:
                            return
                    except OSError:
                        pass
                sc.write(self.db_path, raw)
                st = os.stat(self.db_path)
                self.mark, self.raw = (st.st_mtime_ns, st.st_size, st.st_ino), raw
            except OSError as e:
                if e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS) and os.path.exists(self.db_path) and self._gist(raw) == self._gist(getattr(self, 'raw', None)):
                    return                                                  # only remembered times are new: without them the files are read once more
                raise BriefError(4360 if e.errno in (errno.ENOSPC, errno.EDQUOT) else 4119)

    @staticmethod
    def _gist(raw):
        try:
            d = json.loads(raw)
            return d['seen'], d['roots'], {r: {k: v for k, v in x.items() if k not in 'ab'} for r, x in d['items'].items()}
        except (TypeError, ValueError, KeyError, AttributeError):
            return object()                                                 # equal to nothing

    def renew(self):
        """a database that cannot be read: put aside, start with an empty one"""
        n = 1
        while os.path.lexists(os.path.join(self.folder, 'Copy %d of corrupt %s' % (n, DB))):
            n += 1
        os.rename(self.db_path, os.path.join(self.folder, 'Copy %d of corrupt %s' % (n, DB)))
        self.roots, self.items, self.broken = {}, {}, None
        self.save()

    # -------------------------------------------------------- what belongs to what
    def rel(self, path):
        return os.path.relpath(true_path(path), self.folder)

    def root_of(self, rel):
        """the sync copy that rel is or lies in"""
        p = rel
        while p and p != '.':
            if p in self.roots:
                return p
            p = os.path.dirname(p)
        return None

    def _wants(self, root, rest, isdir):
        """does this folder's kind (Add dialog: file types, subfolders) take that file?"""
        x = self.roots[root]
        if '/' in rest and not x.get('rec', True) or isdir and not x.get('rec', True):
            return False
        pats = x.get('pat') or []
        return isdir or not pats or any(fnmatch.fnmatch(os.path.basename(rest).lower(), p.lower()) for p in pats)

    def _tree(self, top, root, inside, cancel=None):
        """{path below top: stat} of files and folders; links and special files stay where they are"""
        out = {}

        def walk(d, rel):
            if cancel and cancel():
                raise sc.Stop
            with os.scandir(d) as it:
                entries = list(it)
            sc.sweep(d, [e.name for e in entries])
            for e in entries:
                r = rel + e.name
                if sc.TEMP.match(e.name) or e.is_symlink():
                    continue
                try:
                    st = e.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                isdir = e.is_dir(follow_symlinks=False)
                if not isdir and not sc.plain(st) or not self._wants(root, r, isdir):
                    continue
                if isdir and inside and is_briefcase(e.path):
                    continue
                out[r] = st
                if isdir:
                    walk(e.path, r + '/')
        walk(top, '')
        return out

    # -------------------------------------------------------- compare
    def pairs(self, rels=None, exact=True, tick=None, cancel=None, places=None):
        """The pairs of the sync copies rels (None: all). exact: read the files that are not surely unchanged; else a changed time is enough to say 'modified'.
        tick(name): something to show while it takes time."""
        places, out = places or Places(), []
        roots = sorted(self.roots) if rels is None else sorted({r for r in map(self.root_of, rels) if r} | {x for x in self.roots for r in rels if x.startswith(r + '/')})
        part = None if rels is None else [r for r in rels if self.root_of(r) not in (None, r)]
        strong = {}

        def is_strong(p):
            d = os.path.dirname(p)
            if d not in strong:
                strong[d] = sc.mount_of(d, places.table)[1] in sc.STRONG
            return strong[d]

        def state(path, st, base, side):
            """(state, sha or None)"""
            if st is None:
                return (GONE, None) if base else (NONE, None)
            if not base:
                return NEW, None
            s = sc.same_stamp(base.get(side), st, is_strong(path))
            if s:
                return SAME, base['sha']
            if not exact:
                old = base.get(side)
                return (SAME if old and old[:2] == [st.st_size, st.st_mtime_ns] else MOD), None
            if tick:
                tick(path)
            sha, z = sc.digest(path)
            if sha == base['sha'] and s is None:
                base[side] = sc.stamp(z)
                return SAME, sha
            return MOD, sha

        for root in roots:
            x = self.roots[root]
            a0 = os.path.join(self.folder, root)
            b0, why = places.find(x['loc'])
            if x['kind'] == 'file':
                sts = []
                for p in (a0, b0):
                    if p is None:
                        sts.append(None)                            # its disk or computer is not here: that is not "deleted"
                        continue
                    try:
                        st = os.stat(p)
                        sts.append({'': st} if sc.plain(st) else {})
                    except FileNotFoundError:
                        sts.append({})
                    except OSError:
                        sts.append(None)
                ta, tb = sts
            else:
                try:
                    ta = self._tree(a0, root, True, cancel) if os.path.isdir(a0) else {}
                except OSError:
                    ta = None
                try:
                    tb = self._tree(b0, root, False, cancel) if b0 and os.path.isdir(b0) else {} if b0 else None
                except OSError:
                    tb = None
            if ta is None:
                raise BriefError(4109)
            known = {r[len(root) + 1:] for r in self.items if self.items[r]['r'] == root}
            names = set(ta) | (set(tb) if tb is not None else set()) | known
            for rest in sorted(names):
                if cancel and cancel():
                    raise sc.Stop
                rel = _join(root, rest)
                if part and not any(rel == p or rel.startswith(p + '/') for p in part) and self.root_of(rel) == root and root not in (rels or ()):
                    continue
                sa, sb, base = ta.get(rest), tb.get(rest) if tb is not None else None, self.items.get(rel)
                p = Pair(rel, root, _join(a0, rest), _join(b0, rest) if b0 else None)
                p.sa, p.sb = sa, sb
                p.isdir = any(s is not None and not sc.plain(s) for s in (sa, sb)) or bool(base and base.get('d') and sa is None and sb is None)
                if p.isdir:
                    self._pair_dir(p, base, tb is None)
                    if p.action != OK:
                        out.append(p)
                    continue
                if base and base.get('d'):
                    base = None
                try:
                    p.in_a, p.ha = state(p.a, sa, base, 'a')
                    if tb is None:
                        p.in_b, p.action = AWAY, NOTHERE
                        out.append(p)
                        continue
                    p.in_b, p.hb = state(p.b, sb, base, 'b')
                    self._decide(p, base, exact)
                except FileNotFoundError:                           # gone while we looked
                    p.action, p.choices = SKIP, (SKIP,)
                except OSError:
                    p.in_b, p.action = AWAY, NOTHERE
                out.append(p)
        return out

    def _decide(self, p, base, exact):
        a, b = p.in_a, p.in_b
        if base and base.get('x'):                                  # the user said Don't Delete: the other copy stays alone, until the missing one comes back
            if NONE in (a, b) or GONE in (a, b):
                p.action = OK
                return
        if a == SAME and b == SAME:
            p.action = OK
        elif a == GONE and b == GONE:
            self.items.pop(p.rel, None)
            p.action = OK
        elif GONE in (a, b):
            other = b if a == GONE else a
            if other == SAME:
                p.action, p.choices = KEEP, (DEL_R if a == GONE else DEL_L, KEEP)
            else:                                                   # deleted here, changed there
                back = LEFT if a == GONE else RIGHT
                p.action, p.choices = BOTH, (back, DEL_R if a == GONE else DEL_L, SKIP)
        elif NONE in (a, b):
            p.action = LEFT if a == NONE else RIGHT
            p.choices = (p.action, SKIP)
        elif a == SAME or b == SAME:
            p.action = LEFT if a == SAME else RIGHT
            p.choices = (RIGHT, LEFT, SKIP)
        else:                                                       # both new or both changed
            if p.sa.st_size == p.sb.st_size and exact:
                p.ha, p.sa = (p.ha, p.sa) if p.ha else sc.digest(p.a)
                p.hb, p.sb = (p.hb, p.sb) if p.hb else sc.digest(p.b)
                if p.ha == p.hb:
                    self._note(p, p.ha, p.sa, p.sb)
                    p.action = OK
                    return
            p.action, p.choices = BOTH, (RIGHT, LEFT, SKIP)

    def _pair_dir(self, p, base, away):
        """a folder: made on the other side; removed there only when nothing is left in it"""
        have = [s is not None and not sc.plain(s) for s in (p.sa, p.sb)]
        if away:
            p.action = OK
        elif all(have):
            if not base or not base.get('d'):
                self.items[p.rel] = {'r': p.root, 'd': 1}
        elif any(have) and None in (p.sa, p.sb):
            if base and (base.get('d') or base.get('x')):
                p.action = OK if base.get('x') else DEL_L if p.sb is None else DEL_R
                p.in_a, p.in_b = (SAME, GONE) if p.sb is None else (GONE, SAME)
            else:
                p.action = RIGHT if p.sb is None else LEFT
                p.in_a, p.in_b = (NEW, NONE) if p.sb is None else (NONE, NEW)
            p.choices = (p.action,)
        elif not any(have):
            self.items.pop(p.rel, None)
        else:                                                       # a file here, a folder there
            p.isdir = False
            p.in_a = p.in_b = MOD
            p.action, p.choices = BOTH, (SKIP,)

    def _note(self, p, sha, sa, sb):
        self.items[p.rel] = {'r': p.root, 'sha': sha, 'a': sc.stamp(sa), 'b': sc.stamp(sb)}

    # -------------------------------------------------------- update
    def update(self, pairs, tick=None, cancel=None, begin=None):
        """Do what the pairs say. begin(pair): before each one; tick(bytes): while copying. Returns {message number: [names]}."""
        bad, last, dirs = {}, time.monotonic(), []

        def trouble(e, p):
            if isinstance(e, BriefError):
                n = e.number
            elif isinstance(e, sc.Changed):
                n = 4110
            elif e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EFBIG):
                n = 4103
            elif e.errno == errno.EEXIST:
                n = 4110
            elif e.errno in (errno.ENAMETOOLONG, errno.EINVAL, errno.EILSEQ):
                n = 4126
            elif e.errno in (errno.EACCES, errno.EPERM, errno.EBUSY, errno.ETXTBSY):
                n = 4111
            else:
                n = 4109
            bad.setdefault(n, []).append(p.name)
        work = [p for p in pairs if p.action not in (OK, NOTHERE, SKIP, BOTH)]
        stopped, wait = False, []

        def settle():
            """many small files go to the disk together: that takes a hundredth of the time"""
            sc.settle([c for c, _p in wait], tick)
            for c, p in wait:
                if c.error:
                    trouble(c.error, p)
                else:
                    sha, s, d = c.done
                    self._note(p, sha, *((s, d) if p.action == RIGHT else (d, s)))
            del wait[:]
        for p in sorted(work, key=lambda p: p.rel):
            if cancel and cancel():
                stopped = True
                break
            if p.isdir and p.action in (DEL_L, DEL_R):
                dirs.append(p)
                continue
            if begin:
                begin(p)
            try:
                try:
                    c = self._one(p, tick)
                except OSError as e:
                    if e.errno not in (errno.ENOSPC, errno.EDQUOT) or not wait:
                        raise
                    settle()                                        # the old files that these replace give their space back
                    c = self._one(p, tick)
                if c:
                    wait.append((c, p))
            except (OSError, BriefError) as e:
                trouble(e, p)
            if len(wait) >= 64 or sum(c.size for c, _p in wait) >= 32 << 20:
                settle()
            if time.monotonic() - last > 5:
                settle()
                try:
                    self.save()
                except BriefError as e:
                    trouble(e, p)
                last = time.monotonic()
        settle()
        if not stopped:
            for p in sorted(dirs, key=lambda p: p.rel, reverse=True):          # the innermost first
                try:
                    os.rmdir(p.b if p.action == DEL_R else p.a)
                    self.items.pop(p.rel, None)
                except OSError:                                     # something is still in it
                    self.items[p.rel] = {'r': p.root, 'd': 1, 'x': 1}
        try:
            self.save()
        except BriefError as e:
            bad.setdefault(e.number, []).append('')
        return bad

    def _one(self, p, tick):
        if p.isdir:
            os.makedirs(p.b if p.action == RIGHT else p.a, exist_ok=True)
            self.items[p.rel] = {'r': p.root, 'd': 1}
            return None
        if p.action in (RIGHT, LEFT):
            src, dst, seen = (p.a, p.b, p.sb) if p.action == RIGHT else (p.b, p.a, p.sa)
            if seen is not None and not seen.st_mode & 0o200:
                raise BriefError(4096)                              # read-only files are not updated
            if p.action == RIGHT and not os.path.isdir(os.path.dirname(p.b)) or p.action == LEFT and not os.path.isdir(os.path.dirname(p.a)):
                if p.root == p.rel:
                    raise BriefError(4109)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
            return sc.ready(src, dst, seen, tick)
        elif p.action in (DEL_R, DEL_L):
            path, seen = (p.b, p.sb) if p.action == DEL_R else (p.a, p.sa)
            now = os.lstat(path)
            if (now.st_size, now.st_mtime_ns) != (seen.st_size, seen.st_mtime_ns):
                raise sc.Changed(errno.EBUSY, '', path)
            if not now.st_mode & 0o200:
                raise BriefError(4096)
            discard(path)
            self._forget(p.rel, p.root)
        elif p.action == KEEP:
            if p.rel == p.root:
                self._forget(p.rel, p.root)                         # from now on an orphan
            else:
                self.items[p.rel] = {'r': p.root, 'x': 1, 'sha': self.items.get(p.rel, {}).get('sha', '')}
        return None

    def _forget(self, rel, root):
        self.items.pop(rel, None)
        if rel == root:
            self.roots.pop(root, None)

    # -------------------------------------------------------- add
    def check_add(self, src, dest_rel=''):
        """raises BriefError when src cannot get a sync copy in the folder dest_rel of the Briefcase"""
        if self.broken:
            raise BriefError(self.broken)
        name = os.path.basename(src.rstrip('/'))
        real = os.path.realpath(src)
        if os.path.isdir(src):
            if is_briefcase(src) or home_of(src):
                raise BriefError(4105)
            if self.folder == real or os.path.realpath(self.folder).startswith(real.rstrip('/') + '/'):
                raise BriefError(4123)
        elif home_of(src):
            raise BriefError(4105)
        if dest_rel not in ('', '.') and self.root_of(dest_rel):
            raise BriefError(4132, os.path.basename(dest_rel))
        places = Places()
        for r, x in self.roots.items():
            p, _why = places.find(x['loc'])
            if not p:
                continue
            q = os.path.realpath(p)
            if q == real:
                raise BriefError(4131 if os.path.isdir(src) else 4130, name)
            if x['kind'] == 'dir' and real.startswith(q.rstrip('/') + '/') and self.items.get(_join(r, os.path.relpath(real, q))):
                raise BriefError(4131 if os.path.isdir(src) else 4130, name)
            if os.path.isdir(src) and q.startswith(real.rstrip('/') + '/'):
                raise BriefError(4131, name)

    def add(self, src, dest_rel='', pats=None, rec=True):
        """Link src with a sync copy in the folder dest_rel. The copy itself is made by the update of the returned name; a power cut before that leaves
        a link whose files Update All creates. The caller has asked about a file or folder of that name that is already there."""
        self.check_add(src, dest_rel)
        name = os.path.basename(src.rstrip('/'))
        rel = name if dest_rel in ('', '.') else os.path.join(dest_rel, name)
        if name in OURS or not self._safe(rel):
            raise BriefError(4126, name)
        for r in [r for r in self.roots if r == rel or r.startswith(rel + '/')]:
            self.split(r)                                           # it will be the copy of another file from now on
        x = {'kind': 'dir' if os.path.isdir(src) else 'file', 'loc': locate(os.path.realpath(src) if os.path.islink(src) else src)}
        if x['kind'] == 'dir':
            x['rec'] = bool(rec)
            if pats:
                x['pat'] = list(pats)
        self.roots[rel] = x
        self.save()
        return rel

    def fill(self, rel, over=True, **how):
        """copy the files of a new link into the Briefcase. What was there under the same name is replaced (over) or left alone."""
        ps = self.pairs([rel], tick=how.pop('look', None), cancel=how.get('cancel'))
        for p in ps:
            if p.in_b in (NEW, SAME, MOD) and p.in_a in (NONE, GONE) or over and p.action == BOTH and LEFT in p.choices:
                p.action = LEFT
            elif p.action not in (OK, NOTHERE):
                p.action = SKIP
        return self.update(ps, **how)

    # -------------------------------------------------------- split, status
    def split(self, rel):
        """rel is no longer a sync copy; both files stay as they are"""
        if rel not in self.roots:
            return False
        del self.roots[rel]
        for r in [r for r, i in self.items.items() if i['r'] == rel]:
            del self.items[r]
        return True

    def status(self, rel, cache=None):
        """(state, original's folder or '') for the columns Status and Sync Copy In.  state: 'orphan', 'sub', 'ok', 'update', 'away'"""
        root = self.root_of(rel)
        if root is None:
            return 'orphan', ''
        x = self.roots[root]
        rest = '' if rel == root else rel[len(root) + 1:]
        where = name_of(x['loc'])
        if rest:
            where += '\\' + os.path.basename(root) + ''.join('\\' + s for s in os.path.dirname(rest).split('/') if s)
        item = self.items.get(rel)
        if item and item.get('x'):
            return 'orphan', ''
        if rest and os.path.isdir(os.path.join(self.folder, rel)):
            return 'sub', where
        if cache is None:
            cache = {}
        if root not in cache:
            try:
                cache[root] = self.pairs([root], exact=False)
            except (OSError, BriefError):
                cache[root] = None
        if cache[root] is None:
            return 'away', where
        ps = [p for p in cache[root] if rel == root or p.rel == rel]
        if any(p.action == NOTHERE for p in ps) or not ps and Places().find(x['loc'])[0] is None:
            return 'away', where
        return ('ok' if all(p.action == OK for p in ps) else 'update'), where


def follow(old, new):
    """a sync copy was renamed or moved about in its Briefcase: it stays linked"""
    home = home_of(os.path.dirname(old)) if old and new else None
    if not home or home_of(os.path.dirname(new)) != home:
        return
    b = Briefcase(home)
    a, z = b.rel(old), b.rel(new)
    if b.broken or a == z or b.root_of(os.path.dirname(z)):                    # into a folder that is a sync copy itself: an ordinary file of it
        return
    names = [r for r in b.roots if r == a or r.startswith(a + '/')]
    if not names:
        return
    for r in names:
        to = z + r[len(a):]
        b.roots[to] = b.roots.pop(r)
        for i in [i for i, x in b.items.items() if x['r'] == r]:
            x = b.items.pop(i)
            x['r'] = to
            b.items[to + i[len(r):]] = x
    try:
        b.save()
    except BriefError:
        pass


def discard(path):
    """into the Recycle Bin where the disk has one, else gone"""
    try:
        from gi.repository import Gio, GLib
        try:
            if Gio.File.new_for_path(path).trash(None):
                return
        except GLib.Error:
            pass
    except ImportError:
        pass
    os.unlink(path)


def my_briefcase():
    """rundll32 syncui.dll,Briefcase_Create: "My Briefcase" on the desktop and in the Send To menu. Nothing happens when it is there already."""
    import sendto
    import shellns as ns
    p = os.path.join(ns.DESKDIR, 'My Briefcase')
    if os.path.lexists(p):
        return
    create(ns.DESKDIR, 'My Briefcase')
    sendto.make_folder()
    try:
        os.symlink(p, os.path.join(sendto.DIR, 'My Briefcase'))
    except OSError:
        pass


if __name__ == '__main__':
    try:
        my_briefcase()
    except BriefError:
        raise SystemExit(1)
