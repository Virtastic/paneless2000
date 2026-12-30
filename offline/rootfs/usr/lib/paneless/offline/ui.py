"""The windows of Offline Files (cscui.dll): the icon in the notification area with its balloon and status box, the wizard, the questions."""
import os
import re
import threading
import time
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkX11', '3.0')
from gi.repository import Gdk, GdkX11, Gio, GLib, Gtk, Pango
import pages
pages.load()
import cplbase
import w2kdlg
from fileops import msgbox, OK, YES, NO, CANCEL
from w2kdlg import DlgPage, Etched, S
import engine
import paneless_policy
import net
import netpath
import policy
import store
import trayconf

M = 'cscui'
EXPLORER = '/usr/local/bin/paneless-explorer'
FOLDER = 'shell:offlinefiles'


def s(n, *v):
    t = S(M, n)
    if v or n in (96, 97, 98, 106, 107, 109, 110):                            # in one go: a file may be called "%41.txt"
        t = re.sub(r'%(?:(\d)(?:!d!)?|%)', lambda m: '%' if not m[1] else str(v[int(m[1]) - 1]) if 0 < int(m[1]) <= len(v) else '', t)
    else:
        t = t.replace('%%', '%')
    return t.rstrip()


def guard(app, fn, *args):
    """a window: the program stays while it is open, and an error in it does not end the program"""
    app.windows += 1
    try:
        fn(*args)
    except Exception as e:
        import traceback
        traceback.print_exc()
        msgbox(None, s(45), '%s' % e, 'dialog-error')
    finally:
        app.windows -= 1
    return False


def text_of(uri):
    """\\\\server\\share\\folder"""
    x = netpath.split(uri)
    return '\\\\' + '\\'.join([x[0], x[1]] + ([x[2].replace('/', '\\')] if x[2] else [])) if x else uri


def box(dlg, parent=None, custom=None, title=None):
    d = w2kdlg.dialog(parent, M, str(dlg), title=title, custom=custom)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_icon_name('paneless-offline-files')
    d.set_skip_taskbar_hint(False)
    return d


def front(d):
    """this program was asked by another one: its window still comes to the front"""
    d.realize()
    w = d.get_window()
    try:
        w.set_events(w.get_events() | Gdk.EventMask.PROPERTY_CHANGE_MASK)
        w.set_user_time(GdkX11.x11_get_server_time(w))
    except (AttributeError, TypeError):
        pass


def run(d, focus=None, wait=0):
    front(d)
    d.show_all()
    if focus:
        focus.grab_focus()
    t = GLib.timeout_add_seconds(wait, lambda: d.response(Gtk.ResponseType.CANCEL) or True) if wait else 0
    r = d.run()
    if t:
        GLib.source_remove(t)
    d.hide()
    return r == Gtk.ResponseType.OK


def fileicon(name, isdir=False, size=32):
    if isdir:
        return Gio.ThemedIcon.new('folder')
    import exts
    import shellns as ns
    ct = ns.file_type(Gio.content_type_guess(name, None)[0], name)
    return exts.icon(ct, name) or Gio.content_type_get_icon(ct)


# ------------------------------------------------------------------------------------------ icon and balloon
_tray = {}


def tray(app):
    st = app.state() if app.store.settings()['enabled'] and app.live else None
    if st is None:
        if _tray.get('icon'):
            _tray.pop('icon').set_visible(False)
            _tray.pop('shown', None)
            if _tray.get('note'):                                               # its balloon goes with it
                app.bus.call('org.freedesktop.Notifications', '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'CloseNotification',
                             GLib.Variant('(u)', (_tray.pop('note'),)), None, 0, 2000, None, None)
        remind(app, False)
        return
    names = [v.s.server for v in app.live.values() if (v.reach and (v.changes or not v.online) if st != 'offline' else not v.online)]
    one = len(set(names)) == 1
    tip = s(4148) + ' ' + (names[0] + ' - ' + {'offline': 'Offline', 'back': s(4115), 'changes': s(4154)}[st] if one and st != 'offline'
                     else s(4154) if st == 'changes' else s(4151) if st == 'back' else s(4149))
    if not _tray.get('icon'):
        i = _tray['icon'] = trayconf.status_icon(s(45))
        i.connect('activate', lambda *_: guard(app, status, app))
        i.connect('popup-menu', lambda icon, button, at: menu(app, icon, button, at))
    i = _tray['icon']
    pb = cplbase.pixbuf('%s-%d-16' % (M, {'offline': 1213, 'back': 1214, 'changes': 1215}[st]), 'ico', cplbase.scale_factor())
    if _tray.get('shown') != st:
        i.set_from_pixbuf(pb)
        _tray['shown'] = st
    i.set_tooltip_text(tip)
    i.set_visible(True)
    remind(app, True)


def menu(app, icon, button, at):
    m = Gtk.Menu()
    for text, what in ((s(4144), 'status'), (s(4162), 'sync'), (s(180), 'files'), (s(4125), 'settings')):
        if what == 'files' and paneless_policy.on('NoCacheViewer'):
            continue
        i = Gtk.MenuItem.new_with_mnemonic(text)
        if what == 'status':
            i.get_child().set_markup('<b>%s</b>' % GLib.markup_escape_text(text))
        i.connect('activate', lambda _i, w=what: guard(app, show, app, w))
        m.append(i)
    m.show_all()
    _tray['menu'] = m
    m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, at)


def balloon(app, kind, title, text, hint):
    """one at a time; a new one takes the place of the last one"""
    def sent(bus, res):
        try:
            _tray['note'] = bus.call_finish(res).unpack()[0]
        except GLib.Error:
            pass
    if 'heard' not in _tray:
        def clicked(_c, _s, _p, _i, _n, args):
            if args.unpack()[0] == _tray.get('note'):
                guard(app, status, app)
        _tray['heard'] = app.bus.signal_subscribe('org.freedesktop.Notifications', 'org.freedesktop.Notifications', 'ActionInvoked', None, None, 0, clicked)
    icon = {'offline': 'dialog-information', 'back': 'dialog-information', 'changes': 'dialog-warning'}[kind]
    app.bus.call('org.freedesktop.Notifications', '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'Notify', GLib.Variant(
        '(susssasa{sv}i)', (s(45), _tray.get('note', 0), icon, s(title) if isinstance(title, int) else title, text + '\n\n' + s(hint), ['default', 'Status'], {}, 15000)),
        None, 0, 5000, None, sent)


def remind(app, on):
    """Enable reminders: the balloon comes again every N minutes"""
    c = app.store.settings()
    want = c['minutes'] if on and c['reminders'] else 0
    if want == _tray.get('every', 0):
        return
    if _tray.get('timer'):
        GLib.source_remove(_tray.pop('timer'))
    _tray['every'] = want
    if want:
        def again():
            st = app.state()
            names = sorted({v.s.server for v in app.live.values() if (not v.online if st == 'offline' else v.reach and (not v.online or v.changes))})
            if st and names:
                a, b, title, hint = {'offline': (4109, 4110, 4106, 4111), 'back': (4120, 4121, 4115, 4112), 'changes': (4122, 4123, 4114, 4112)}[st]
                balloon(app, st, title, s(a, names[0]) if len(names) == 1 else s(b), hint)
            return True
        _tray['timer'] = GLib.timeout_add_seconds(60 * max(1, want), again)


# ------------------------------------------------------------------------------------------ status
_open = {}


def only(name):
    """a second click on the same thing brings its window to the front"""
    w = _open.get(name)
    if w is not None:
        w.present()
        return False
    return True


def servers(app):
    out = {}
    for v in app.live.values():
        out.setdefault(v.s.server.lower(), []).append(v)
    return out


def info_of(vs):
    n = sum(v.changes for v in vs)
    reach, off = any(v.reach for v in vs), any(not v.online for v in vs)
    if not off:
        return s(4166, n) if n else ''
    return (s(4166, n) if n else s(4169)) if reach else (s(4168, n) if n else s(4170))


def status(app):
    if not only('status'):
        return
    d = _open['status'] = box(1342)
    try:
        p, sv, chosen, full = d.page, servers(app), {}, [False]
        away = {k: v for k, v in sv.items() if any(not x.online or x.changes for x in v)}
        for k, v in away.items():
            chosen[k] = any(x.reach for x in v)
        from checklist import Box, Words, plain_list
        st = Gtk.ListStore(bool, str, str, str, str)

        def fill():
            st.clear()
            for k, v in sorted((sv if not away else away).items()):
                st.append([chosen.get(k, False), v[0].s.server, s(52) if any(not x.online for x in v) else s(51), info_of(v), k])
        fill()
        tv = p.w[2174]
        plain_list(tv)
        tv.set_model(st)
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_headers_visible(True)
        for i, (n, w) in enumerate(((4145, 130), (4146, 66), (4147, 240))):
            c = Gtk.TreeViewColumn(s(n))
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            if i == 0:
                b = Box(True)

                def tick(_r, path):
                    k = st[path][4]
                    chosen[k] = not chosen.get(k, False)
                    st[path][0] = chosen[k]
                b.connect('toggled', tick)
                c.pack_start(b, False)
                c.add_attribute(b, 'active', 0)
            r = Words(False, False, 17, bar=i == 0)
            c.pack_start(r, True)
            c.add_attribute(r, 'text', i + 1)
            tv.append_column(c)
        tv.connect('key-press-event', lambda w, ev: ev.keyval == Gdk.KEY_space and w.get_cursor()[0] is not None and (tick(None, w.get_cursor()[0]) or True))
        words = p.w[2178]
        names = [v[0].s.server for v in (away or sv).values()]
        kind = app.state()
        a, b = {'offline': (4157, 4163), 'back': (4158, 4164), 'changes': (4158, 4164) if any(not v.online for v in app.live.values()) else (4159, 4165)}.get(kind, (0, 0))
        words.set_text(s(a, names[0], names[0]) if a and len(names) == 1 else s(b) if b else s(4190))
        p.check(2183, False)
        if kind != 'back' and kind != 'changes' or not any(not v.online and v.reach and v.changes for v in app.live.values()):
            p.sensitive(2183, False)
        tall = d.page.dh

        def details(*_):
            full[0] = not full[0]
            layout()

        def layout():
            on = full[0]
            p.w[2171].set_label(w2kdlg.mnemonic(s(223 if on else 195)))
            for c in (2179, 2174, 4299, 2176, 2175):
                p.outer[c].set_no_show_all(not on)
                p.outer[c].set_visible(on)
            p.dh = tall if on else 80
            p.set_size_request(w2kdlg.mx(p.dw), w2kdlg.my(p.dh))
            p.queue_resize()
            d.resize(1, 1)
        p.click(2171, details)
        p.click(2176, lambda: settings())
        p.click(2175, lambda: files())
        d.page.w[2174].show()
        d.connect('show', lambda *_: layout())
        ok = run(d, p.w[1])
        plain = p.check(2183)
    finally:
        _open.pop('status', None)
        d.destroy()
    if not ok:
        return
    ids = [v.s.id for k, vs in sv.items() if chosen.get(k) for v in vs if not v.online or v.changes]
    if not ids:
        return
    if plain:
        threading.Thread(target=lambda: online_only(app, ids), daemon=True).start()
    else:
        sync(app, ids)


def online_only(app, ids):
    """Work online without synchronizing changes: they stay here and wait"""
    for i in ids:
        v = app.live[i]
        if not v.online and net.answers(v.s.uri) and net.mount(v.s.uri, bool(v.s.guest)):
            for _ in range(3):
                if app.go_online(v):
                    break
    GLib.idle_add(tray, app)


def files():
    Gio.Subprocess.new([EXPLORER, FOLDER], 0)


def settings():
    Gio.Subprocess.new(['paneless-folderoptions', '--tab', 'offline'], 0)


def show(app, what):
    what, _, xid = what.partition(':')
    if what == 'status':
        status(app)
    elif what == 'files':
        files()
    elif what == 'settings':
        settings()
    elif what == 'sync':
        sync(app, [i for i, v in app.live.items()])
    elif what == 'delete':
        delete_files(app, int(xid or 0))
    elif what == 'manager':
        import syncmgr
        syncmgr.items(app)
    elif what == 'setup':
        import syncmgr
        syncmgr.setup(app, None)


# ------------------------------------------------------------------------------------------ connecting (a password may be needed)
def join(parent, *a, **k):
    """netdrive.mount; this program has no window of its own, so its windows are brought to the middle and to the front as box() does"""
    import netdrive

    class Connecting(netdrive.Connecting):
        def __init__(self, *b):
            super().__init__(*b)
            self.set_position(Gtk.WindowPosition.CENTER)
            front(self)
    old, netdrive.Connecting = netdrive.Connecting, Connecting if parent is None else netdrive.Connecting
    try:
        return netdrive.mount(parent, *a, **k)
    finally:
        netdrive.Connecting = old


def connect(app, share, parent=lambda: None):
    """from a thread: ask the user as Explorer does. '' = connected, None = cancelled, else the reason"""
    done, out = threading.Event(), []

    def ask():
        try:
            out.append(join(parent(), share.uri, share.user or None, title=s(45)))
        except Exception as e:
            out.append(str(e))
        done.set()
        return False
    GLib.idle_add(ask)
    done.wait()
    if net.mounted(share.uri):
        return ''
    return out[0] if out and isinstance(out[0], str) else None


# ------------------------------------------------------------------------------------------ the questions while synchronizing
class Asker:
    """engine.Sync's ask(): one box at a time, and "Do this for every ..." remembered for this run.
    wait: at logoff nobody may be there; after so many seconds nothing is decided and everything stays as it is"""

    def __init__(self, parent=lambda: None, wait=0):
        self.parent, self.all, self.wait = parent, {}, wait

    def __call__(self, kind, share, rel, info):
        key = kind if kind == 'conflict' else (kind, share.id)
        if key in self.all:
            return self.all[key]
        ev, out = threading.Event(), []

        def go():
            try:
                a, always = conflict(self.parent(), share, rel, info, self.wait) if kind == 'conflict' else missing(self.parent(), kind, share, rel, self.wait)
                if always:
                    self.all[key] = a
                out.append(a)
            except Exception:
                import traceback
                traceback.print_exc()
            ev.set()
            return False
        GLib.idle_add(go)
        ev.wait()
        return out[0] if out else None


def missing(parent, kind, share, rel, wait=0):
    folder = kind == 'gone folder'
    d = box(1353 if folder else 1331, parent)
    p = d.page
    p.w[2147].set_text(share.unc + ('\\' + rel.replace('/', '\\') if rel else ''))
    info = Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(fileicon(os.path.basename(rel), folder), 32, d.get_scale_factor(), Gtk.IconLookupFlags.FORCE_SIZE)
    if info and 2133 in p.w:
        p.w[2133].set_from_surface(info.load_surface(None))
    p.check(2148, True)
    ok = run(d, p.w[2148], wait)
    out = ('keep' if p.check(2148) else 'delete') if ok else None, p.check(2193)
    d.destroy()
    return out


def stamp(t):
    """a date as the region wants it"""
    import shellns as ns
    return ns.fmt_date(t)


def conflict(parent, share, rel, info, wait=0):
    """Resolve File Conflicts (mobsync.dll 3132)"""
    d = w2kdlg.dialog(parent, 'mobsync', '3132')
    d.set_position(Gtk.WindowPosition.CENTER)
    p, name = d.page, os.path.basename(rel)
    a, ext = os.path.splitext(name)
    m = lambda n, *v: re.sub("'%ws'", lambda _x, it=iter(v): "'%s'" % next(it), S('mobsync', n))
    p.icon(4511, 'mobsync-3129-32')
    gi_ = Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(fileicon(name), 32, d.get_scale_factor(), Gtk.IconLookupFlags.FORCE_SIZE)
    if gi_:
        p.w[4510].set_from_surface(gi_.load_surface(None))
    p.w[4501].set_text(name + '\n' + share.unc + ('\\' + os.path.dirname(rel).replace('/', '\\') if '/' in rel else ''))
    p.w[4501].set_line_wrap(False)
    p.w[4501].set_ellipsize(Pango.EllipsizeMode.MIDDLE)
    p.w[4505].set_text(s(47, a, GLib.get_user_name(), 1, ext))
    p.w[4505].set_ellipsize(Pango.EllipsizeMode.MIDDLE)
    p.w[4507].set_text(m(4521, stamp(info['there'].mtime / 1e6)))
    p.w[4506].set_text(m(4522, stamp(info['here'].st_mtime)))
    pic = {4502: 3135, 4503: 3136, 4504: 3137}
    for r in pic:
        p.w[r].connect('toggled', lambda b, r=r: b.get_active() and p.icon(4512, 'mobsync-%d-48' % pic[r]))
    p.check(4502, True)
    p.icon(4512, 'mobsync-3135-48')

    def view(path, there):
        """a copy that can only be read: what is changed in it would be lost"""
        import shutil
        import tempfile
        t = tempfile.mkdtemp(prefix='view-', dir=os.path.join(share.store.home, 'tmp'))
        q = os.path.join(t, '%s%s' % (a + (' (Network)' if there else ''), ext))
        shutil.copyfile(path, q)
        os.chmod(q, 0o400)
        try:
            Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(q, None), None)
        except GLib.Error:
            Gio.Subprocess.new(['xdg-open', q], 0)
    p.click(4508, lambda: view(share.path(rel), False))
    p.click(4509, lambda: view(info['copy'], True))
    ok = run(d, p.w[4502], wait)
    out = (engine.BOTH if p.check(4502) else engine.MINE if p.check(4503) else engine.THEIRS) if ok else None, p.check(4520)
    d.destroy()
    return out


# ------------------------------------------------------------------------------------------ synchronizing with the progress box
def sync(app, ids, only_=None, after=None, quiet_when_good=True):
    import syncmgr
    return syncmgr.progress(app, ids, only_, after=after)


def synchronize(app, uris):
    """Explorer: File > Synchronize"""
    if app.busy.locked() and _open.get('progress'):
        msgbox(None, s(45), s(4193), 'dialog-information')
        return
    want = {}
    for u in uris:
        live, rel = app.find(u)
        if live:
            want.setdefault(live.s.id, set()).add(rel)
    if want:
        sync(app, list(want), {i: None if '' in r else sorted(r) for i, r in want.items()})


# ------------------------------------------------------------------------------------------ Make Available Offline
def toggle(app, uris):
    """the menu entry with the check mark: make available, or remove when it is already"""
    if not app.store.settings()['enabled']:
        return
    items = []
    for u in uris:
        live, rel = app.find(u)
        items.append((u, live, rel, bool(live and live.s.covered(rel, os.path.isdir(live.s.path(rel))))))
    if all(i[3] for i in items):
        return unpin(app, items)
    if app.busy.locked() and _open.get('progress'):
        msgbox(None, s(45), s(4192), 'dialog-information')
        return
    bad = [text_of(i[0]) for i in items if re.search(r'(?i)\.(pst|slm|mdb|ldb|mdw|mde|db.?)$', i[2])]                # the original's list of files not to be cached
    items = [i for i in items if text_of(i[0]) not in bad]
    if bad:
        msgbox(None, s(45), s(4195) + '\n\n' + '\n'.join(bad[:10]), 'dialog-warning')
    if not items:
        return
    kinds, shares = {}, {}
    for u, live, rel, on in items:
        x = netpath.split(u)
        key = (x[0].lower(), x[1].lower())
        if key not in shares:
            shares[key] = live.s.policy if live else policy.of(u)
            if live and shares[key] != policy.of(u) and net.answers(u, 1, 1):
                shares[key] = policy.of(u)
                live.s.set(policy=shares[key])
        if not live and not net.mounted(u):                       # nobody has opened this share yet: connect as Open does, with its password window
            no = join(None, 'smb://%s/%s' % (x[0], GLib.uri_escape_string(x[1], None, True)), title=s(45))
            if no == '':
                return
            if no:
                msgbox(None, s(45), s(96, os.path.basename(rel) or x[1], text_of(u), no), 'dialog-error')
                return
        try:
            info = Gio.File.new_for_uri(u).query_info('standard::type', 0, None) if not live else None
            kinds[u] = info.get_file_type() == Gio.FileType.DIRECTORY if info else os.path.isdir(netpath.path_of(u))
        except GLib.Error as e:
            msgbox(None, s(45), s(96, os.path.basename(rel) or x[1], text_of(u), e.message), 'dialog-error')
            return
    no = [i for i in items if shares[tuple(p.lower() for p in netpath.split(i[0])[:2])] == policy.NONE]
    if no:
        msgbox(None, s(45), s(96, os.path.basename(no[0][2]) or netpath.split(no[0][0])[1], text_of(no[0][0]).rsplit('\\', 1)[0], s(4195)), 'dialog-warning')
        items = [i for i in items if i not in no]
        if not items:
            return
    if not app.store.settings()['wizard_done'] and not wizard(app):
        return
    deep = True
    if any(kinds[i[0]] and has_folders(i[0]) for i in items):
        d = box(1328)
        d.page.check(2145, True)
        ok = run(d, d.page.w[2145])
        deep = d.page.check(2145)
        d.destroy()
        if not ok:
            return
    want = {}
    for u, live, rel, on in items:
        x = netpath.split(u)
        live, rel = app.adopt(u, shares[(x[0].lower(), x[1].lower())])
        if live is None:
            msgbox(None, s(45), s(4183), 'dialog-error')
            return
        if not on:
            live.s.pin(rel, kinds[u], kinds[u] and deep)
            want.setdefault(live.s.id, set()).add(rel)
    app.publish()
    sync(app, list(want), {i: None if '' in r else sorted(r) for i, r in want.items()})


def has_folders(uri):
    try:
        en = Gio.File.new_for_uri(uri).enumerate_children('standard::type', 0, None)
        for i in en:
            if i.get_file_type() == Gio.FileType.DIRECTORY:
                return True
    except (GLib.Error, TypeError):
        pass
    return False


def unpin(app, items):
    """no longer available offline"""
    deep = True
    if any(v[0] and i[1].s.covered(k, True) for i in items for k, v in i[1].s.local(i[2]).items()):
        d = box(1341)
        d.page.check(2145, True)
        ok = run(d, d.page.w[2145])
        deep = d.page.check(2145)
        d.destroy()
        if not ok:
            return
    lose = [(i, k) for i in items for k, v in i[1].s.local(i[2]).items() if v[2] == '1' and not v[0]]
    lose += [(i, i[2]) for i in items if store.get(i[1].s.path(i[2]), 'dirty') == '1' and os.path.isfile(i[1].s.path(i[2]))]
    if lose and msgbox(None, s(45), s(129).replace('\\n', '\n'), 'dialog-warning', (OK, CANCEL), CANCEL) != OK:
        return
    drop = {k for i, k in lose}
    for u, live, rel, on in items:
        live.s.unpin(rel, os.path.isdir(live.s.path(rel)), deep)
        remove(app, live, rel, drop)
        app.abandon(live)
    app.publish()


def remove(app, live, rel, sure=()):
    """the copies under rel that nothing keeps any more. A change that is only here goes only when it is in sure"""
    sh, pins = live.s, live.s.pins()
    have = dict(sh.local(rel))
    if rel and os.path.lexists(sh.path(rel)):
        have[rel] = (os.path.isdir(sh.path(rel)), os.lstat(sh.path(rel)), store.get(sh.path(rel), 'dirty'))
    n = size = 0
    for k, (isdir, st, mark) in sorted(have.items(), reverse=True):
        if sh.covered(k, isdir, pins) or not isdir and mark == '1' and k not in sure:
            continue
        if not isdir and mark:
            store.put(sh.path(k), 'dirty', None)
        if isdir:
            store.put(sh.path(k), 'pin', None)
            app.empty_folders(sh, k)
        elif app.forget_copy(sh, k):
            n, size = n + 1, size + st.st_size
    live.changes = sh.changes()
    return n, size


# ------------------------------------------------------------------------------------------ the wizards
class Wiz(Gtk.Dialog):
    """a wizard as cscui and mobsync have it: pages of 294 x 154 with the picture at the left"""

    def __init__(self, title, module, numbers, art, parent=None):
        super().__init__(title=title, transient_for=parent, modal=bool(parent))
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_icon_name('paneless-offline-files')
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        area = self.get_content_area()
        area.set_border_width(0)
        self.stack = Gtk.Stack()
        for side in ('top', 'bottom', 'start', 'end'):                       # a classic wizard keeps 7 units around its page (TechNet's pictures of the Scheduled Task Wizard)
            getattr(self.stack, 'set_margin_' + side)(11)
        area.pack_start(self.stack, False, False, 0)
        self.ps, self.at = [], 0
        for n in numbers:
            p = DlgPage(module, str(n), custom=self.custom(n))
            pic, (w, h) = cplbase.image(art), cplbase.logical_size(art)
            p.put(pic, 0, 0)
            pic._w2k_rect = (0, 0, w, h)
            self.ps.append(p)
            self.stack.add_named(p, str(n))
        line = Etched('horz')
        line.set_margin_start(11)
        line.set_margin_end(11)
        area.pack_start(line, False, False, 0)
        bar = Gtk.Box()
        bar.set_margin_top(9)
        bar.set_margin_bottom(11)
        bar.set_margin_end(11)
        area.pack_start(bar, False, False, 0)
        self.back, self.next = self.button('< _Back', lambda: self.go(-1), 0), self.button('_Next >', lambda: self.go(1), 0)
        for b in (self.button('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL), 10), self.next, self.back):
            bar.pack_end(b, False, False, 0)

    def custom(self, n):
        return None

    @staticmethod
    def button(text, cb, gap):
        b = Gtk.Button.new_with_mnemonic(text)
        b.get_style_context().add_class('paneless-button')
        b.get_style_context().add_class('paneless-cpl2-sized')
        b.set_size_request(75, 24)
        b.set_can_default(True)
        b.set_margin_start(gap)
        b.connect('clicked', lambda *_: cb())
        return b

    def leave(self, i):
        """False: stay on page i"""
        return True

    def enter(self, i):
        pass

    def go(self, step):
        if step > 0 and not self.leave(self.at):
            return
        if self.at + step == len(self.ps):
            self.response(Gtk.ResponseType.OK)
            return
        self.at += step
        self.enter(self.at)
        self.stack.set_visible_child(self.ps[self.at])
        self.back.set_sensitive(self.at > 0)
        self.next.set_label('Finish' if self.at == len(self.ps) - 1 else '_Next >')
        self.next.grab_default()
        self.next.grab_focus()

    def ask(self):
        front(self)
        self.show_all()
        self.get_action_area().hide()
        self.go(0)
        return self.run() == Gtk.ResponseType.OK


def headline(label):
    label.set_markup('<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288">%s</span>' % GLib.markup_escape_text(label.get_text()))


def wizard(app):
    """the first time only: Offline Files Wizard (cscui 1332-1334)"""
    d = Wiz(s(45) + ' Wizard', M, (1332, 1333, 1334), M + '-1340')
    for p in d.ps:
        for num in (1350, 1346):
            c = next((c for c in p.ctrls if c.text == '#%d' % num), None)
            if c:
                img, (w, h), (x, y, cw, ch) = cplbase.image('%s-%d' % (M, num)), cplbase.logical_size('%s-%d' % (M, num)), c.px()
                p.put(img, x, y)
                img._w2k_rect = (x, y, w, h)
    ps = d.ps
    headline(ps[0].w[2168])
    c = app.store.settings()
    ps[1].check(2165, True)
    ps[2].check(2155, c['reminders'])
    ps[2].check(2166, c['shortcut'])
    ok = d.ask()
    if ok:
        on = ps[1].check(2165)
        app.store.save(wizard_done=True, at_logoff=on, reminders=ps[2].check(2155), shortcut=ps[2].check(2166))
        app.store.set_link(store.LAN, logon=on, logoff=on)
        shortcut(ps[2].check(2166))
    d.destroy()
    return ok


def shortcut(on):
    """"Shortcut to Offline Files" on the desktop"""
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    p = os.path.join(desk, s(4180) + '.desktop')
    if on and not os.path.lexists(p):
        with open(p, 'w', encoding='utf-8') as f:
            f.write('[Desktop Entry]\nType=Application\nName=%s\nIcon=paneless-offline-files\nExec=%s %s\nX-Paneless-Shortcut=true\n' % (s(4180), EXPLORER, FOLDER))
        os.chmod(p, 0o700)
        try:
            import shellfolders
            shellfolders.trust_launcher(p)
        except Exception:
            pass
    elif not on:
        try:
            with open(p, encoding='utf-8') as f:
                if 'Exec=%s %s\n' % (EXPLORER, FOLDER) in f.read():
                    os.unlink(p)
        except OSError:
            pass


# ------------------------------------------------------------------------------------------ deleting copies
def delete_copies(app, uris):
    """the Offline Files folder: Delete"""
    items = [(u,) + app.find(u) for u in uris]
    items = [i for i in items if i[1]]
    if not items:
        return
    if not app.store.settings()['no_ask_delete']:
        d = box(1349)
        ok = run(d, d.page.w[1])
        if ok and d.page.check(2186):
            app.store.save(no_ask_delete=True)
        d.destroy()
        if not ok:
            return
    every, sure = None, set()
    lose = [(live, rel) for u, live, rel in items if store.get(live.s.path(rel), 'dirty') == '1']
    for live, rel in lose:
        a = every or changed_question(rel, len(lose) > 1)
        if a == 'cancel':
            return
        if a == 'none':
            every = a
        if a == 'yes':
            sure.add((live.s.id, rel))
    for u, live, rel in items:
        if store.get(live.s.path(rel), 'dirty') == '1' and (live.s.id, rel) not in sure:
            continue
        live.s.unpin(rel, False)
        store.put(live.s.path(rel), 'dirty', None)
        store.put(live.s.path(rel), 'pin', None)
        app.forget_copy(live.s, rel)
        live.changes = live.s.changes()
        app.abandon(live)
    app.publish()


def changed_question(rel, many):
    d = box(1351)
    p = d.page
    p.w[2187].set_text(s(4191, os.path.basename(rel)).replace('\\n', '\n'))
    out = ['cancel']
    for c, what in ((6, 'yes'), (7, 'no'), (5, 'none')):
        p.click(c, lambda w=what: (out.__setitem__(0, w), d.response(Gtk.ResponseType.OK)))
    p.sensitive(5, many)
    p.w[7].set_can_default(True)
    p.w[7].grab_default()
    ok = run(d, p.w[7])
    d.destroy()
    return out[0] if ok else 'cancel'


def delete_files(app, xid=0):
    """Folder Options > Delete Files... (cscui 1330)"""
    rows = [v for v in app.live.values() if v.s.index() or v.s.local()]
    if not rows:
        msgbox(None, s(45), s(4303), 'dialog-information')
        return
    d = box(1330)
    from checklist import CheckList
    p, on = d.page, [True] * len(rows)

    def tick(i, v):
        on[i] = v
        cl.store[i][0] = v
        p.sensitive(1, any(on))
    cl = CheckList([(True, v.s.unc, None) for v in rows], tick, flat=True, view=p.w[2195])
    p.check(2150, True)
    if xid:
        d.realize()
        w = GdkX11.X11Window.foreign_new_for_display(d.get_display(), xid)
        if w is not None:
            d.get_window().set_transient_for(w)
    ok = run(d, p.w[1])
    both = p.check(2151)
    d.destroy()
    if not ok:
        return
    n = size = 0
    every = None
    for live, want in zip(rows, on):
        if not want:
            continue
        sh, sure = live.s, set()
        pins = {} if both else sh.pins()
        lose = [k for k, v in sh.local().items() if v[2] == '1' and not v[0] and not sh.covered(k, False, pins)]
        for k in lose:
            a = every or changed_question(k, len(lose) > 1)
            if a == 'cancel':
                return
            if a == 'none':
                every = a
            if a == 'yes':
                sure.add(k)
        if both:
            sh.store.do(('DELETE FROM pin WHERE share = ?', (sh.id,)))
        a, b = remove(app, live, '', sure)
        n, size = n + a, size + b
        app.abandon(live)
    app.publish()
    GLib.idle_add(tray, app)
    import shellns as ns
    msgbox(None, s(45), s(4177 if n == 1 else 4176, n, ns.fmt_bytes(size)), 'dialog-information')
