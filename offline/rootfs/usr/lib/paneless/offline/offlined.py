#!/usr/bin/python3 -I
"""offlined - Offline Files and Synchronization Manager of one user (D-Bus name org.paneless.OfflineFiles).

It keeps the folder /run/user/UID/net (offlinefs.c), decides when a server is gone and when it is back, runs the synchronizing (engine.py) and shows the
icon in the notification area and the windows (ui.py, syncmgr.py). It is started at logon only when there is something to do for it, and by the bus when
somebody asks. Nothing is stored until the user has made something available offline."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, '/usr/lib/paneless-explorer', '/usr/lib/paneless/cpl2', '/usr/local/lib/paneless/tray']
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gio, GLib, Gtk
import engine
import net
import netpath
import store

NAME, PATH = 'org.paneless.OfflineFiles', '/org/paneless/OfflineFiles'
XML = """<node><interface name="org.paneless.OfflineFiles">
<method name="State"><arg type="s" direction="out"/></method>
<method name="Toggle"><arg type="as" name="uris" direction="in"/><arg type="s" direction="out"/></method>
<method name="Synchronize"><arg type="as" name="uris" direction="in"/></method>
<method name="Run"><arg type="s" name="why" direction="in"/><arg type="as" name="items" direction="in"/><arg type="s" direction="out"/></method>
<method name="Show"><arg type="s" name="what" direction="in"/></method>
<method name="Delete"><arg type="as" name="uris" direction="in"/></method>
<method name="Settings"><arg type="s" name="json" direction="in"/><arg type="s" direction="out"/></method>
<method name="Policy"><arg type="s" name="uri" direction="in"/><arg type="i" direction="out"/></method>
<method name="Skip"/>
<signal name="Changed"/>
</interface></node>"""
PROBE = 15                   # seconds between two looks for a server that is away


def log(*a):
    print('offline files:', *a, file=sys.stderr, flush=True)


class Live:
    """one share while this program runs"""

    def __init__(self, s):
        self.s, self.online, self.reach, self.count, self.handles = s, False, False, 0, 0
        self.changes, self.told, self.ack = 0, None, queue.Queue()
        self.judging = threading.Lock()


class Files:
    """the file system and what it says"""

    def __init__(self, d):
        self.d, self.p, self.lock = d, None, threading.Lock()
        self.trimmed = queue.Queue()

    def start(self):
        if self.p is not None and self.p.poll() is None:
            return True
        subprocess.run(['fusermount3', '-u', '-z', '-q', netpath.NET], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.makedirs(netpath.NET, 0o700, exist_ok=True)
            self.p = subprocess.Popen([os.path.join(HERE, 'offlinefs'), netpath.NET], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                                      errors='surrogateescape', start_new_session=True)
        except OSError as e:
            log('cannot start:', e)
            return False
        ready = threading.Event()
        threading.Thread(target=self.read, args=(self.p, ready), daemon=True).start()
        return ready.wait(10)

    def say(self, *words):
        line = ' '.join(''.join(c if c > ' ' and c not in '%\x7f' else '%%%02X' % ord(c) for c in str(w)) for w in words)
        with self.lock:
            try:
                self.p.stdin.write(line + '\n')
                self.p.stdin.flush()
            except (OSError, ValueError, AttributeError):
                pass

    def read(self, p, ready):
        from urllib.parse import unquote
        for line in p.stdout:
            w = line.rstrip('\n').split(' ')
            try:
                if w[0] == 'ready':
                    ready.set()
                    continue
                live = self.d.live.get(w[1]) if len(w) > 1 else None
                if live is None:
                    continue
                if w[0] in ('trouble', 'slow'):
                    threading.Thread(target=self.d.judge, args=(live,), daemon=True).start()
                elif w[0] == 'changed':
                    live.count = int(w[2])
                    self.d.touched(live, unquote(w[3], errors='surrogateescape') if len(w) > 3 else '')
                elif w[0] == 'look':
                    self.d.touched(live, unquote(w[2], errors='surrogateescape') if len(w) > 2 else '')
                elif w[0] == 'opened':
                    self.d.opened(live, unquote(w[2], errors='surrogateescape'))
                elif w[0] in ('on', 'busy'):
                    if w[0] == 'busy':
                        live.count, live.handles = int(w[2]), int(w[3])
                    live.ack.put(w[0])
                elif w[0] == 'trimmed':
                    self.trimmed.put(w[1])
            except (ValueError, IndexError) as e:
                log('event', line, e)
        if self.d.files is self and not self.d.ending:
            log('the file system has ended')
            GLib.idle_add(self.d.restart_files)


class Offline(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=NAME, flags=Gio.ApplicationFlags.IS_SERVICE)
        self.live, self.ending, self.busy, self.windows = {}, False, threading.Lock(), 0
        self.todo, self.todo_timer = {}, 0
        self.stop, self.progress = threading.Event(), None
        self.icon = None
        self.reminder = 0
        self.wake = threading.Event()

    # ------------------------------------------------------------ start and end
    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.store = store.Store()
        self.files = Files(self)
        self.hold()
        for s in self.store.shares():
            self.live[s.id] = Live(s)
        if self.live and self.store.settings()['enabled']:
            self.begin()
        else:
            self.release_later()
        Gio.NetworkMonitor.get_default().connect('network-changed', lambda *_: self.wake.set())
        self.mounts = Gio.VolumeMonitor.get()                      # the user gave the password in Explorer: go on from there
        self.mounts.connect('mount-added', lambda _v, m: self.wake.set() if m.get_root().get_uri().startswith('smb:') else None)
        import syncmgr
        syncmgr.start(self)
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, 15, self.leave)

    def do_activate(self):
        pass

    def leave(self):
        self.ending = True
        self.stop.set()
        try:
            os.unlink(netpath.LIST)
        except OSError:
            pass
        if self.files.p:
            try:
                self.files.p.stdin.close()                         # the file system lets go of its folder
                self.files.p.wait(4)
            except (OSError, subprocess.TimeoutExpired):
                pass
        sys.stderr.flush()
        os._exit(0)                                                # a window that is open has a loop of its own; what is being copied is made for a power cut

    def release_later(self):
        """nothing of the user is offline: do not stay"""
        def look():
            if self.live or self.windows or self.busy.locked():
                return True
            self.leave()
            return False
        GLib.timeout_add_seconds(60, look)

    def do_dbus_register(self, bus, path):
        node = Gio.DBusNodeInfo.new_for_xml(XML)
        self.bus = bus
        bus.register_object(PATH, node.interfaces[0], self.call, None, None)
        return True

    def begin(self):
        """the file system on, every share offline first; whoever answers goes online"""
        if not self.files.start():
            return False
        for live in self.live.values():
            self.register(live)
        self.publish()
        if not getattr(self, 'watching', None):
            self.watching = threading.Thread(target=self.watch, daemon=True)
            self.watching.start()
        self.wake.set()
        return True

    def register(self, live):
        s = live.s
        store.private(os.path.dirname(s.files))
        store.private(s.files)
        self.files.say('share', s.id, s.server, s.share, '/nonexistent', s.files, os.path.join(self.store.home, 'tmp'), s.journal, int(s.policy in (1, 2)))
        live.online, live.count = False, 0

    def restart_files(self):
        self.files = Files(self)
        self.begin()
        return False

    def publish(self):
        """the list for netpath.py: programs find the lasting path by it"""
        d = {'shares': [{'id': i, 'server': v.s.server, 'share': v.s.share, 'online': v.online, 'reach': v.reach, 'cache': v.s.files} for i, v in self.live.items()]}
        tmp = netpath.LIST + '.new'
        with open(os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as f:
            json.dump(d, f)
        os.replace(tmp, netpath.LIST)

        def out():
            try:
                self.bus.emit_signal(None, PATH, NAME, 'Changed', None)
            except GLib.Error:
                pass
            self.show_icon()
            return False
        GLib.idle_add(out)

    # ------------------------------------------------------------ online and offline
    def never(self, live):
        c = self.store.settings()
        return c['computers'].get(live.s.server.lower(), c['never_offline'])

    def judge(self, live):
        """an operation has failed or hangs: is the server still there? The program that waits gets its answer from here"""
        if not live.judging.acquire(blocking=False):
            return
        try:
            s = live.s
            there = net.answers(s.uri)
            if there and net.mounted(s.uri) and net.responds(s.uri):
                self.files.say('still', s.id)
                return
            net.drop(s.uri)
            if there and net.mount(s.uri, bool(s.guest)):
                self.files.say('live', s.id, net.folder(s.uri) or '/nonexistent')
                self.files.say('still', s.id)
                return
            live.reach = there
            if self.never(live):
                self.files.say('still', s.id)                       # the program is told that the file cannot be reached
                return
            self.go_offline(live)
        except Exception as e:
            log('judge', type(e).__name__, e)
            self.go_offline(live)
        finally:
            live.judging.release()

    def go_offline(self, live, tell=True):
        was, live.online = live.online, False
        self.files.say('off', live.s.id)
        live.changes = live.s.changes()
        self.publish()
        if was and tell:
            GLib.idle_add(self.balloon_offline, live)

    def go_online(self, live, tries=3):
        """only when nothing that was changed here is left out and no program has a file of the cache open"""
        s = live.s
        if not net.mounted(s.uri):
            return False
        self.files.say('live', s.id, net.folder(s.uri) or '/nonexistent')
        while not live.ack.empty():
            live.ack.get()
        self.files.say('on', s.id, live.count)
        try:
            ok = live.ack.get(timeout=5) == 'on'
        except queue.Empty:
            ok = False
        if ok:
            live.online, live.reach, live.told = True, True, None
            live.changes = s.changes()
            self.publish()
            who = net.user(s.uri)
            if who is not None and (who, int(not who)) != (s.user, s.guest):
                s.set(user=who or s.user, guest=int(not who))              # without a name: the same is tried when the server comes back
        return ok

    def watch(self):
        """looks for servers that are away"""
        while not self.ending:
            away = [v for v in self.live.values() if not v.online]
            ts = [threading.Thread(target=self.back, args=(v,), daemon=True) for v in away]
            for t in ts:
                t.start()
            for t in ts:
                t.join(40)
            self.wake.wait(PROBE if away else 60)
            if self.wake.is_set():
                time.sleep(1)                                      # a cable that was just plugged in needs a moment
                self.wake.clear()

    def back(self, live):
        s = live.s
        there = net.answers(s.uri, 1.5, 1)
        if there != live.reach:
            live.reach = there
            live.changes = s.changes()
            self.publish()
        if not there or self.busy.locked():
            return
        connected = net.mount(s.uri, bool(s.guest))
        if connected:
            import policy
            now = policy.of(s.uri)                                 # the share's owner may have changed its Caching Settings
            if now != s.policy:
                s.set(policy=now)
                self.files.say('auto', s.id, int(now in (1, 2)))
        live.changes = s.changes()
        if connected and not live.changes and self.go_online(live):
            self.later(live, '')                                   # what is new on the server
            return
        if self.logon and time.monotonic() < self.born + 20 and self.store.link()['logon']:
            return                                                 # the synchronization at logon asks for it anyway
        if live.told != 'back':
            live.told = 'back'
            GLib.idle_add(self.balloon_back, live)
        self.publish()

    # ------------------------------------------------------------ little things in the background
    def touched(self, live, rel):
        if live.online:
            self.later(live, rel)
        else:
            live.changes = max(1, live.changes)
            GLib.idle_add(self.show_icon)

    def later(self, live, rel):
        def add():
            self.todo.setdefault(live.s.id, set()).add(rel)
            if self.todo_timer:
                GLib.source_remove(self.todo_timer)
            self.todo_timer = GLib.timeout_add(1500, self.small)
            return False
        GLib.idle_add(add)

    def opened(self, live, rel):
        """automatic caching: a file that was opened is kept for a while (the share's owner wants that, the user has turned Offline Files on)"""
        s = live.s
        if s.store.rows('SELECT 1 FROM file WHERE share = ? AND rel = ?', s.id, rel):
            s.store.do(('UPDATE file SET used = ? WHERE share = ? AND rel = ?', (int(time.time()), s.id, rel)))
            return

        def fetch():
            with self.busy:
                e = engine.Sync(s, alive=lambda: live.online, online=True)
                try:
                    r = e.info(rel)
                    if r is None or r.dir or r.size > self.room() // 4 or os.path.lexists(s.path(rel)):
                        return
                    e.here, e.x = {}, {}
                    tmp, sha, r = e.fetch(rel, r)
                    e.take(rel, tmp, sha, r, None)
                    e.settle()
                    s.store.do(('UPDATE file SET used = ? WHERE share = ? AND rel = ?', (int(time.time()), s.id, rel)))
                    self.shrink()
                except (GLib.Error, OSError, engine.Away, engine.DiskFull) as x:
                    log('automatic', rel, x)
        threading.Thread(target=fetch, daemon=True).start()

    def room(self):
        v = os.statvfs(self.store.home)
        return v.f_blocks * v.f_frsize * self.store.settings()['percent'] // 100

    def shrink(self):
        """temporary copies stay within their part of the disk; the longest unused goes first, never a changed one"""
        rows, total = [], 0
        for live in self.live.values():
            pins = live.s.pins()
            for rel, x in live.s.index().items():
                if not x[0] and not live.s.covered(rel, False, pins):
                    rows.append((x[7], x[5] or 0, live.s, rel, x))
                    total += x[5] or 0
        for used, size, s, rel, x in sorted(rows, key=lambda r: r[0]):
            if total <= self.room():
                break
            if self.forget_copy(s, rel):
                total -= size

    def forget_copy(self, s, rel):
        p = s.path(rel)
        if store.get(p, 'dirty'):
            return False
        s.store.do(('DELETE FROM file WHERE share = ? AND rel = ?', (s.id, rel)))      # first the note, then the file: never "deleted here"
        try:
            os.unlink(p)
        except OSError:
            pass
        self.empty_folders(s, os.path.dirname(rel))
        return True

    def empty_folders(self, s, rel):
        while rel and not s.covered(rel, True) and not store.get(s.path(rel), 'dirty'):
            try:
                os.rmdir(s.path(rel))
            except OSError:
                return
            s.store.do(('DELETE FROM file WHERE share = ? AND rel = ?', (s.id, rel)))
            rel = os.path.dirname(rel)

    def small(self):
        """what was changed while online is compared with the server, quietly; nothing is asked"""
        self.todo_timer = 0
        todo, self.todo = self.todo, {}

        def go():
            with self.busy:
                for sid, rels in todo.items():
                    live = self.live.get(sid)
                    if live is None or not live.online:
                        continue
                    try:
                        r = engine.Sync(live.s, alive=lambda: live.online, stop=lambda: self.ending, words=self.words, online=True, quiet=True).run(None if '' in rels else sorted(rels))
                        live.changes = live.s.changes()
                        for m in r.messages:
                            log(live.s.unc, *m)
                    except engine.Stop:
                        return
                    except Exception as e:
                        log('background', type(e).__name__, e)
            GLib.idle_add(self.publish)
        if todo:
            threading.Thread(target=go, daemon=True).start()
        return False

    # ------------------------------------------------------------ synchronizing
    def words(self, n, *v):
        import ui
        return ui.s(n, *v)

    def synchronize(self, ids, ask, tell, note=lambda *a: None, stop=None, only=None, connect=None, online=True, skip=lambda sid: False):
        """in a thread. ids: shares. Returns {id: Result}; every share that is whole afterwards is online"""
        out = {}
        stop = stop or self.stop.is_set
        with self.busy:
            for n, sid in enumerate(ids):
                live = self.live.get(sid)
                if live is None:
                    continue
                s = live.s
                res = out[sid] = engine.Result()
                if stop():
                    raise engine.Stop()
                if skip(sid):
                    note(sid, None)
                    continue
                tell(sid, 0, 0, '')
                if not net.answers(s.uri):
                    res.away = True
                elif not net.mount(s.uri, bool(s.guest)):
                    why = connect(s) if connect else 'Logon failure: unknown user name or bad password.'
                    if not net.mounted(s.uri):
                        res.away = True
                        res.messages.append(('error', '', self.words(109, s.unc, why or 'The operation was canceled by the user.')))
                if res.away:
                    if not res.messages:
                        res.messages.append(('error', '', self.words(109, s.unc, 'The network path was not found.')))
                    live.reach = net.answers(s.uri, 1, 1)
                    note(sid, res)
                    continue
                live.reach = True
                for _ in range(3):
                    count = live.count
                    e = engine.Sync(s, ask, lambda i, k, t, sid=sid: tell(sid, i, k, t), lambda sid=sid: stop() or skip(sid), lambda: self.connected(live), self.words, live.online)
                    try:
                        r = e.run((only or {}).get(sid))
                    except engine.Stop:
                        live.changes = s.changes()
                        if stop():
                            raise
                        res = None
                        break
                    if r.away:
                        log(s.unc, 'away:', r.why)
                    if r.away and _ < 2 and net.answers(s.uri) and (net.responds(s.uri) or (net.drop(s.uri), net.mount(s.uri, bool(s.guest)))[1]):
                        live.reach = True                          # the server is there: only the old connection was dead
                        continue
                    r.up, r.down, r.gone = r.up + res.up, r.down + res.down, r.gone + res.gone
                    res = out[sid] = r
                    if getattr(e, 'trim', 0):
                        self.files.say('trim', s.id, e.trim)
                        try:
                            self.files.trimmed.get(timeout=5)
                        except queue.Empty:
                            pass
                    live.changes = s.changes()
                    if r.away or live.online or not online or r.left or live.changes:
                        break
                    live.count = count
                    if self.go_online(live):
                        break
                    if live.handles:                               # "open files": it goes on offline, the next look tries again
                        res.messages.append(('warning', '', self.words(111, s.unc)))
                        break
                if res is not None and not res.away:
                    self.store.save(last=dict(self.store.settings()['last'], **{sid: int(time.time())}))
                if res is not None and res.away and not res.messages:
                    res.messages.append(('error', '', self.words(109, s.unc, 'The network path was not found.')))
                note(sid, res)
            self.shrink()
        GLib.idle_add(self.publish)
        return out

    def connected(self, live):
        """asked very often while synchronizing"""
        t = time.monotonic()
        if t - getattr(live, 'looked', 0) > 3:
            live.looked = t

            def look():
                live.reach = net.answers(live.s.uri, 2, 2)
                if not live.reach:
                    net.drop(live.s.uri)
                live.looked = time.monotonic()
            threading.Thread(target=look, daemon=True).start()
        return live.reach

    # ------------------------------------------------------------ icon and balloons
    def state(self):
        """'offline', 'back' (a server can be connected again), 'changes' (there are changes to synchronize), or None"""
        away = [v for v in self.live.values() if not v.online]
        if any(v.reach and v.changes for v in away) or any(v.online and v.changes for v in self.live.values()):
            return 'changes'
        if any(v.reach for v in away):
            return 'back'
        return 'offline' if away else None

    def show_icon(self):
        import ui
        ui.tray(self)
        return False

    def balloon_offline(self, live):
        import ui
        away = [v for v in self.live.values() if not v.online]
        ui.balloon(self, 'offline', 4106, ui.s(4107, live.s.server) if len(away) == 1 else ui.s(4108), 4111)
        self.show_icon()
        return False

    def balloon_back(self, live):
        import ui
        one = len([v for v in self.live.values() if v.reach and not v.online]) == 1
        if live.changes:
            ui.balloon(self, 'changes', 4114, ui.s(4118, live.s.server) if one else ui.s(4119), 4112)
        else:
            ui.balloon(self, 'back', 4115, ui.s(4116, live.s.server) if one else ui.s(4117), 4112)
        self.show_icon()
        return False

    # ------------------------------------------------------------ what others ask for
    def find(self, uri):
        """(Live or None, name in it)"""
        s, rel = netpath.share_of(uri)
        if s:
            return self.live.get(s['id']), rel
        x = netpath.split(uri)
        for v in self.live.values():
            if x and netpath.host(v.s.server) == netpath.host(x[0]) and v.s.share.lower() == x[1].lower():
                return v, x[2]
        return None, x[2] if x else ''

    def adopt(self, uri, policy=0):
        """a share whose files are to be offline files"""
        live, rel = self.find(uri)
        if live:
            return live, rel
        server, share, rel = netpath.split(uri)
        base = 'smb://%s/%s' % (GLib.uri_escape_string(server, '[]:', False), GLib.uri_escape_string(share, "$!'()*~", True))
        s = self.store.add_share(base, server, share, policy)
        live = self.live[s.id] = Live(s)
        if not self.files.start():
            return None, rel
        self.register(live)
        self.begin()
        self.go_online(live)
        return live, rel

    def abandon(self, live):
        """nothing of this share is an offline file any more"""
        s = live.s
        if s.pins() or s.changes() or s.policy in (1, 2) and s.index():
            return
        self.files.say('drop', s.id)
        self.live.pop(s.id, None)
        self.store.do(*[('DELETE FROM %s WHERE %s = ?' % (t, 'id' if t == 'share' else 'share'), (s.id,)) for t in ('file', 'pin', 'pending', 'share')])
        for top, dirs, files in os.walk(s.files, topdown=False):
            for n in dirs:
                try:
                    os.rmdir(os.path.join(top, n))
                except OSError:
                    pass
        for p in (s.files, os.path.dirname(s.files)):
            try:
                os.rmdir(p)
            except OSError:
                pass
        self.publish()

    def call(self, _bus, _sender, _path, _iface, method, args, inv):
        import ui
        a = args.unpack()
        try:
            if method == 'State':
                inv.return_value(GLib.Variant('(s)', (json.dumps({'state': self.state(), 'settings': self.store.settings(), 'shares': [
                    {'id': i, 'server': v.s.server, 'share': v.s.share, 'uri': v.s.uri, 'online': v.online, 'reach': v.reach, 'changes': v.changes, 'policy': v.s.policy}
                    for i, v in self.live.items()]}),)))
            elif method == 'Settings':
                new = json.loads(a[0])
                old = self.store.settings()
                now = self.store.save(**{k: v for k, v in new.items() if k in store.DEFAULT})
                if old['shortcut'] != now['shortcut']:
                    ui.shortcut(now['shortcut'])
                if old['enabled'] != now['enabled']:
                    self.switch(now['enabled'])
                self.show_icon()
                inv.return_value(GLib.Variant('(s)', (json.dumps(now),)))
            elif method == 'Policy':
                import policy
                threading.Thread(target=lambda: inv.return_value(GLib.Variant('(i)', (policy.of(a[0]),))), daemon=True).start()
            elif method == 'Skip':
                self.stop.set()
                inv.return_value(None)
            elif method == 'Toggle':
                inv.return_value(GLib.Variant('(s)', ('',)))
                GLib.idle_add(ui.guard, self, ui.toggle, self, a[0])
            elif method == 'Synchronize':
                inv.return_value(None)
                GLib.idle_add(ui.guard, self, ui.synchronize, self, a[0])
            elif method == 'Delete':
                inv.return_value(None)
                GLib.idle_add(ui.guard, self, ui.delete_copies, self, a[0])
            elif method == 'Show':
                inv.return_value(None)
                GLib.idle_add(ui.guard, self, ui.show, self, a[0])
            elif method == 'Run':
                import syncmgr
                syncmgr.run_for(self, a[0], a[1], lambda text: inv.return_value(GLib.Variant('(s)', (text,))))
            else:
                inv.return_dbus_error(NAME + '.Unknown', method)
        except Exception as e:
            log(method, type(e).__name__, e)
            inv.return_dbus_error(NAME + '.Failed', str(e) or type(e).__name__)

    def switch(self, on):
        """Folder Options > Enable Offline Files"""
        if on:
            if self.live:
                self.begin()
            return
        for v in self.live.values():
            v.online = False
        try:
            os.unlink(netpath.LIST)
        except OSError:
            pass
        if self.files.p:
            old, self.files = self.files, Files(self)
            try:
                old.p.stdin.close()
            except OSError:
                pass
        self.show_icon()


if __name__ == '__main__':
    os.umask(0o077)
    netpath.install(Gio)
    GLib.set_prgname('offline-files')
    if sys.argv[1:] == ['--logon']:                                # from the session's start: only when there is something to do
        if not os.path.exists(os.path.join(store.HOME, 'index.db')):
            sys.exit(0)
        st = store.Store()
        c = st.settings()
        if not (st.shares() and c['enabled']):
            sys.exit(0)
    app = Offline()
    app.logon, app.born = sys.argv[1:] == ['--logon'], time.monotonic()
    GLib.set_application_name('Synchronization Manager')
    sys.exit(app.run([sys.argv[0]]))
