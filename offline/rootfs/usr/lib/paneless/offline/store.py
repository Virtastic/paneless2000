"""What Offline Files keep for a user, readable by that user only: ~/.local/share/paneless/offline (folder 0700, files 0600).

  files/SERVER/share/...   the copies, a plain tree (offlinefs.c shows it while the server is away)
  journal/ID               what was deleted or renamed while offline (offlinefs.c)
  tmp/                     downloads that are not finished
  index.db                 which version of the server every copy is
  settings.json            Folder Options > Offline Files and Synchronization Manager

A copy whose attribute user.offline.dirty is "1" holds the user's own changes: nothing here ever removes such a file without being told to."""
import json
import os
import re
import sqlite3
import stat
import threading

import paneless_policy

HOME = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless', 'offline')
DEFAULT = {'enabled': True, 'at_logoff': True, 'reminders': True, 'minutes': 60, 'shortcut': False, 'percent': 10, 'never_offline': False, 'computers': {},
           'wizard_done': False, 'no_ask_delete': False,
           'links': {}, 'idle': {'after': 15, 'again': True, 'every': 60, 'not_on_battery': True}, 'last': {}}
LAN = 'LAN Connection'
LINK = {'logon': False, 'logoff': False, 'ask': False, 'skip': [], 'idle': False, 'idle_skip': []}      # for every network connection; skip: items without a check mark
KEYS = ('dirty', 'base', 'ro', 'pin', 'cut')


def private(path):
    os.makedirs(path, 0o700, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def get(path, key):
    try:
        return os.getxattr(path, 'user.offline.' + key, follow_symlinks=False).decode('ascii', 'replace')
    except OSError:
        return None


def put(path, key, value):
    name = 'user.offline.' + key
    if value is None:
        try:
            os.removexattr(path, name, follow_symlinks=False)
        except OSError:
            pass
    else:
        os.setxattr(path, name, str(value).encode(), follow_symlinks=False)


class Store:
    def __init__(self, home=HOME):
        self.home = private(home)
        for d in ('files', 'journal', 'tmp'):
            private(os.path.join(home, d))
        self.lock = threading.RLock()
        path = os.path.join(home, 'index.db')
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.executescript("""
            PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL;
            CREATE TABLE IF NOT EXISTS share (id TEXT PRIMARY KEY, uri TEXT, server TEXT, share TEXT, policy INTEGER, guest INTEGER, away INTEGER DEFAULT 0, user TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS pin (share TEXT, rel TEXT, dir INTEGER, rec INTEGER, PRIMARY KEY (share, rel));
            CREATE TABLE IF NOT EXISTS file (share TEXT, rel TEXT, dir INTEGER, size INTEGER, mtime INTEGER, ctime INTEGER, sha TEXT, lsize INTEGER, lmtime INTEGER,
                                             used INTEGER DEFAULT 0, PRIMARY KEY (share, rel));
            CREATE TABLE IF NOT EXISTS pending (share TEXT, rel TEXT, sha TEXT, tmp TEXT, PRIMARY KEY (share, rel));""")
        for n in os.listdir(home):
            p = os.path.join(home, n)
            if stat.S_ISREG(os.lstat(p).st_mode):
                os.chmod(p, 0o600)

    # ---- settings
    def settings(self):
        """what counts: Group Policy (gpedit.msc) goes before the user's own choice, which is kept"""
        d = self.chosen()
        for key, name, on in (('at_logoff', 'SyncAtLogoff', True), ('reminders', 'NoReminders', False), ('never_offline', 'GoOfflineAction', True)):
            v = paneless_policy.value(name)
            if v is not None:
                d[key] = bool(v) == on
        return d

    def chosen(self):
        d = json.loads(json.dumps(DEFAULT))
        try:
            with open(os.path.join(self.home, 'settings.json'), encoding='utf-8') as f:
                for k, v in json.load(f).items():
                    if k in d and isinstance(v, type(d[k])):
                        if k == 'idle':
                            d[k].update({a: b for a, b in v.items() if a in d[k] and isinstance(b, type(d[k][a]))})
                        else:
                            d[k] = v
        except (OSError, ValueError, AttributeError):
            pass
        return d

    def link(self, name=LAN):
        d = dict(LINK)
        d.update({k: v for k, v in (self.settings()['links'].get(name) or {}).items() if k in d and isinstance(v, type(d[k]))})
        return d

    def set_link(self, name, **new):
        links = self.chosen()['links']
        links[name] = dict(self.link(name), **new)
        self.save(links=links)

    def save(self, **new):
        with self.lock:
            d = self.chosen()
            d.update(new)
            p = os.path.join(self.home, 'settings.json')
            with open(os.open(p + '.new', os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as f:
                json.dump(d, f, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(p + '.new', p)
        return d

    # ---- shares
    def rows(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def do(self, *steps):
        """[(sql, args)...] all or none"""
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                for sql, args in steps:
                    self.db.execute(sql, args)
                self.db.execute('COMMIT')
            except BaseException:
                self.db.execute('ROLLBACK')
                raise

    def shares(self):
        return [Share(self, *r) for r in self.rows('SELECT id, uri, server, share, policy, guest, away, user FROM share ORDER BY server, share')]

    def share(self, sid):
        return next((s for s in self.shares() if s.id == sid), None)

    def add_share(self, uri, server, share, policy=0, guest=0):
        for s in self.shares():
            if s.server.lower() == server.lower() and s.share.lower() == share.lower():
                return s
        n = 1 + max([int(r[0]) for r in self.rows('SELECT id FROM share')] or [0])
        self.do(('INSERT INTO share (id, uri, server, share, policy, guest) VALUES (?, ?, ?, ?, ?, ?)', (str(n), uri, server, share, policy, guest)))
        s = self.share(str(n))
        private(os.path.join(self.home, 'files', server))
        private(s.files)
        return s


class Pins(dict):
    """{name: (is a folder, with everything in it)}; no: names taken out again below one of them"""
    no = frozenset()


class Share:
    def __init__(self, store, sid, uri, server, share, policy, guest, away, user=''):
        self.store, self.id, self.uri, self.server, self.share, self.policy, self.guest, self.away, self.user = store, sid, uri, server, share, policy, guest, away, user
        self.files = os.path.join(store.home, 'files', server, share)
        self.journal = os.path.join(store.home, 'journal', sid)
        self.unc = '\\\\%s\\%s' % (server, share)

    def set(self, **kw):
        for k, v in kw.items():
            assert k in ('policy', 'guest', 'away', 'uri', 'user')
            self.store.do(('UPDATE share SET %s = ? WHERE id = ?' % k, (v, self.id)))
            setattr(self, k, v)

    # ---- what the user asked for
    def pins(self):
        rows = self.store.rows('SELECT rel, dir, rec FROM pin WHERE share = ?', self.id)
        out = Pins((r[0], (bool(r[1]), bool(r[2]))) for r in rows if r[2] >= 0)
        out.no = frozenset(r[0] for r in rows if r[2] < 0)
        return out

    def pin(self, rel, isdir, rec):
        steps = [('DELETE FROM pin WHERE share = ? AND rel = ?', (self.id, k)) for p in [self.pins()] for k in {*p, *p.no} if rec and (not rel or k.startswith(rel + '/'))]
        self.store.do(*steps, ('INSERT OR REPLACE INTO pin VALUES (?, ?, ?, ?)', (self.id, rel, int(isdir), int(rec))))

    def unpin(self, rel, isdir, deep=True):
        """no longer: with what is in it, or the folders in it stay, each with a mark of its own"""
        pins = self.pins()
        kids = [] if deep else [k for k, v in self.local(rel).items() if v[0] and os.path.dirname(k) == rel and k not in pins and self.covered(k, True, pins)]
        steps = [('DELETE FROM pin WHERE share = ? AND rel = ?', (self.id, k)) for k in {*pins, *pins.no} if k == rel or deep and (not rel or k.startswith(rel + '/'))]
        for k in kids:
            steps.append(('INSERT INTO pin VALUES (?, ?, 1, 1)', (self.id, k)))
        left = Pins((k, v) for k, v in pins.items() if k != rel)
        left.no = pins.no - {rel}
        if self.covered(rel, isdir, left):                                       # it lies in a folder that stays: an exception
            steps.append(('INSERT OR REPLACE INTO pin VALUES (?, ?, ?, -1)', (self.id, rel, int(isdir))))
        self.store.do(*steps)

    def covered(self, rel, isdir, pins=None):
        """does this file or folder belong to what is always available offline?"""
        pins = self.pins() if pins is None else pins
        no, k = getattr(pins, 'no', ()), rel
        while True:                                                              # the nearest mark decides
            if k in no:
                return False
            if k in pins:
                return k == rel or pins[k][1] or pins[k][0] and not isdir and k == os.path.dirname(rel)
            if not k:
                return False
            k = os.path.dirname(k)

    def leads(self, rel, pins=None):
        """a folder on the way to something always available"""
        top = rel + '/' if rel else ''
        return any(p != rel and p.startswith(top) for p in (self.pins() if pins is None else pins))

    # ---- the copies
    def path(self, rel):
        return os.path.join(self.files, rel) if rel else self.files

    def index(self):
        return {r[0]: r[1:] for r in self.store.rows('SELECT rel, dir, size, mtime, ctime, sha, lsize, lmtime, used FROM file WHERE share = ?', self.id)}

    def local(self, under=''):
        """{name: (is a folder, stat, dirty mark)} of every copy"""
        out = {}

        def walk(d, rel):
            try:
                with os.scandir(d) as it:
                    es = list(it)
            except OSError:
                return
            for e in es:
                r = rel + '/' + e.name if rel else e.name
                try:
                    st = e.stat(follow_symlinks=False)
                    if stat.S_ISDIR(st.st_mode):
                        out[r] = (True, st, get(e.path, 'dirty'))
                        walk(e.path, r)
                    elif stat.S_ISREG(st.st_mode):
                        out[r] = (False, st, get(e.path, 'dirty'))
                except OSError:
                    pass
        walk(self.path(under), under)
        return out

    def deleted(self):
        """(names deleted or renamed away offline that are really gone, size of the journal read)"""
        try:
            with open(self.journal, encoding='utf-8', errors='surrogateescape') as f:
                text = f.read()
        except OSError:
            return [], 0
        text = text[:text.rfind('\n') + 1]
        names = [re.sub(r'%([0-9A-F]{2})', lambda m: chr(int(m[1], 16)), line[2:]) for line in text.split('\n') if line.startswith('D ')]
        return [n for n in dict.fromkeys(names) if n and not os.path.lexists(self.path(n))], len(text.encode('utf-8', 'surrogateescape'))

    def changes(self):
        """how many files were changed here and not yet brought to the server"""
        x = self.index()
        n = len([r for r in self.deleted()[0] if r in x or any(k.startswith(r + '/') for k in x)])
        return n + sum(1 for d, st, mark in self.local().values() if mark == '1')

    def saved_unsure(self):
        return any(mark == '2' for d, st, mark in self.local().values())
