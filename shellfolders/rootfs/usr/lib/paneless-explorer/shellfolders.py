# PANELESS Explorer - virtual shell folders: Printers, Network and Dial-up Connections, Fonts, Scheduled Tasks.
#
# A folder is described by <share>/Shell Folders/<Name>/.paneless-folder.json (names, icon, web view text) and
# served by one Provider class here (items, menus, commands). Explorer itself only knows the Provider
# interface. Wording, menu order and columns follow Windows 2000's shell32, netshell, fontext and mstask.
# Items are read in a thread (lpstat, fontconfig and systemctl can be slow): the window never waits.
import json, os, shlex, shutil, subprocess, sys, threading, time
from urllib.parse import quote
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gio, GLib
import paneless_policy as P
import shellns as ns
from model import Item, gicon_named

CPL2_LIB = os.environ.get('PANELESS_CPL2_LIB', '/usr/lib/paneless/cpl2')
NET_LIB = os.environ.get('PANELESS_NET_LIB', '/usr/lib/paneless/network')
TASK_LIB = os.environ.get('PANELESS_TASK_LIB', '/usr/lib/paneless')
SHORTCUT_TEXT = ('Windows cannot create a shortcut here.\n'
                 'Do you want the shortcut to be placed on the desktop instead?')


def _lib(path):
    if path not in sys.path:
        sys.path.append(path)        # after Explorer's own modules: cpl2/ has generic names (display, fonts ...)


def msg(win, title, text, icon='dialog-warning', buttons=None):
    from paneless_words import plain
    text = plain(text)
    from fileops import msgbox, OK
    return msgbox(win, title, text, icon, buttons or (OK,))


def ask(win, title, text, icon='dialog-question'):
    from fileops import msgbox, YES, NO
    return msgbox(win, title, text, icon, (YES, NO)) == YES


def detail(label, data):
    """Win2K web view: 'Label: data' on one line, on two when it is longer than 32 characters"""
    return '%s:%s%s' % (label, '\n' if len(label) + len(data) > 32 else ' ', data)


class Provider:
    kind = ''                   # type text of the items
    columns = [('name', 'Name', 200, 0)]
    arrange = [('by _Name', 'name')]
    advanced = None             # title of an extra menu left of Help
    has_view = False            # adds items to the View menu
    has_props = False           # the folder itself has Properties
    wizard = None               # (key, name, icon, web view text) of the first item

    def __init__(self, uri, meta):
        self.uri, self.meta = uri, meta
        self.title = meta['title']
        self._subs = []
        self._sig = None

    # ---- contents
    def fetch(self):
        """runs in a thread: plain data only, no GTK"""
        return []

    def build(self, data):
        return []

    def item(self, key, name, icon, order=1, **extra):
        return Item('%s/%s' % (self.uri, quote(key)), name, None, tname=self.kind, gicon=gicon_named(icon),
                    kind='virtual', extra=dict(extra, key=key, order=order))

    def load(self, done):
        def finish(data, err):
            if err is None:
                try:
                    items = self.build(data)
                    if self.wizard and not P.on({'paneless-printer-add': 'NoAddPrinter', 'paneless-task-add': 'TaskCreation'}.get(self.wizard[1], '')):
                        items.insert(0, self.item('@new', self.wizard[0], self.wizard[1], 0))
                    done(items)
                    return False
                except Exception as e:
                    err = e
            done(None, '%s: %s' % (type(err).__name__, err))
            return False

        def work():
            try:
                data, err = self.fetch(), None
            except Exception as e:
                data, err = None, e
            GLib.idle_add(finish, data, err)
        threading.Thread(target=work, daemon=True).start()

    # ---- live updates while a window shows the folder
    def subscribe(self, cb):
        self._subs.append(cb)
        if len(self._subs) == 1:
            self.start()

    def unsubscribe(self, cb):
        if cb in self._subs:
            self._subs.remove(cb)
            if not self._subs:
                self.stop()

    def changed(self, *a):
        for cb in list(self._subs):
            cb()

    def start(self):
        pass

    def stop(self):
        pass

    def watch_paths(self, *paths):
        """file monitors that report into changed()"""
        self._mons = []
        for p in paths:
            f = Gio.File.new_for_path(p)
            try:
                m = f.monitor(Gio.FileMonitorFlags.NONE, None)
                m.connect('changed', self.changed)
                self._mons.append(m)
            except GLib.Error:
                pass

    def unwatch_paths(self):
        for m in getattr(self, '_mons', []):
            m.cancel()
        self._mons = []

    # ---- menus. win._mi / _sep / _sub are Explorer's own helpers
    def fill_file(self, win, m, sel):
        """top part of the File menu, down to Properties"""
        self.item_menu(win, m, sel) if sel else self.empty_file_menu(win, m)

    def empty_file_menu(self, win, m):
        self.fixed(win, m)

    def fixed(self, win, m):
        """Create Shortcut / Delete / Rename / Properties, grey: nothing is selected"""
        for l in ('Create _Shortcut', '_Delete', 'Rena_me'):
            win._mi(m, l, None, sensitive=False)
        win._mi(m, 'P_roperties', lambda: self.folder_properties(win), sensitive=self.has_props)

    def item_menu(self, win, m, sel):
        win._mi(m, '_Open', lambda: self.activate(win, sel[0]), bold=True, help='Opens the selected items.')

    def background_extra(self, win, m):
        """below Refresh in the folder's own context menu"""

    def fill_advanced(self, win, m):
        pass

    def fill_view(self, win, m):
        """extra items at the end of the View menu"""

    # ---- commands
    def activate(self, win, it):
        pass

    def properties(self, win, items):
        pass

    def folder_properties(self, win):
        pass

    def can_delete(self, sel):
        return False

    def delete(self, win, sel):
        pass

    def can_rename(self, it):
        return False

    def rename(self, win, it, new):
        pass

    def link(self, win, target):
        """a web view link; True when handled"""
        return False

    # ---- what the window says about it
    def status(self, win, sel, items):
        return '%d object(s) selected' % len(sel) if sel else '%d object(s)' % len(items)

    def details(self, it):
        """web view lines for one selected item (blocks of WebViewPane)"""
        return []

    def pane(self, win, sel):
        wv = self.meta.get('webview') or {}
        B = []
        if len(sel) == 1:
            it = sel[0]
            B += [('bold', it.name), ('gap', 13)]
            if it.extra.get('key') == '@new':
                return B + [('markup', self.wizard[2])]
            for k, b in enumerate(self.details(it)):
                B += ([('gap', 13)] if k else []) + [b]
        elif sel:
            B += [('text', '%d items selected.' % len(sel)), ('gap', 13)]
            if len(sel) <= 16:
                B += [('text', it.name) for it in sel]
        else:
            for t in wv.get('intro', []):
                B += [('markup', t), ('gap', 12)]
            if wv.get('hint'):
                B.append(('text', wv['hint']))
        return B

    # ---- helpers
    def busy(self, win, fn, done=None, error_title=None):
        """fn() -> error text, in a thread; then refresh"""
        def finish(err):
            if err and error_title:
                msg(win, error_title, err, 'dialog-error')
            if done:
                done(err)
            self.changed()
            return False
        threading.Thread(target=lambda: GLib.idle_add(finish, fn()), daemon=True).start()

    def spawn(self, win, argv):
        if os.environ.get('PANELESS_CPL_DRYRUN') == '1':
            print('shellfolders: would start', ' '.join(map(shlex.quote, argv)), flush=True)
            return
        if not shutil.which(argv[0]):
            msg(win, self.title, "Windows cannot find '%s'." % argv[0], 'dialog-error')
            return
        try:
            subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL)
        except OSError as e:
            msg(win, self.title, "Windows cannot find '%s'. %s" % (argv[0], e.strerror), 'dialog-error')

    def shortcut(self, win, name, argv, icon):
        """Create Shortcut: these folders cannot hold one, so Win2K offers the desktop"""
        if not ask(win, 'Shortcut', SHORTCUT_TEXT):
            return
        base = 'Shortcut to ' + name.replace('/', '-')
        path = os.path.join(ns.DESKDIR, base + '.desktop')
        n = 1
        while os.path.exists(path):
            n += 1
            path = os.path.join(ns.DESKDIR, '%s (%d).desktop' % (base, n))
        # desktop entry string escapes, then Exec quoting
        esc = lambda s: s.replace('\\', '\\\\').replace('\n', ' ')
        q = lambda a: a if a and all(c.isalnum() or c in '-_./=:@+,' for c in a) else \
            '"%s"' % ''.join('\\' + c if c in '"`$\\' else c for c in a)
        try:
            os.makedirs(ns.DESKDIR, exist_ok=True)
            with open(path, 'x', encoding='utf-8') as f:
                f.write('[Desktop Entry]\nType=Application\nName=%s\nExec=%s\nIcon=%s\nTerminal=false\n' % (
                    esc(base if n == 1 else '%s (%d)' % (base, n)), esc(' '.join(q(a) for a in argv).replace('%', '%%')), icon))
            os.chmod(path, 0o755)
            trust_launcher(path)
        except OSError as e:
            msg(win, 'Shortcut', 'Unable to create the shortcut.\n\n%s' % e.strerror, 'dialog-error')


def trust_launcher(path):
    """xfdesktop starts a launcher without asking when it is executable and carries its own checksum"""
    import hashlib
    with open(path, 'rb') as f:
        h = hashlib.sha256(f.read()).hexdigest()
    try:
        Gio.File.new_for_path(path).set_attribute_string('metadata::xfce-exe-checksum', h, 0, None)
    except GLib.Error:
        pass


# =================================================================================================
class Printers(Provider):
    kind = 'Printer'
    has_props = True
    wizard = ('Add Printer', 'paneless-printer-add',
              'The Add Printer wizard gives you step-by-step instructions for installing a printer. '
              'To install a new printer, double-click the Add Printer icon.')
    columns = [('name', 'Name', 180, 0), ('x:jobs', 'Documents', 70, 1), ('x:status', 'Status', 90, 0),
               ('x:comment', 'Comment', 120, 0), ('x:location', 'Location', 100, 0), ('x:model', 'Model', 170, 0)]
    arrange = [('by _Name', 'name'), ('by Doc_uments', 'x:jobs'), ('by _Status', 'x:status'), ('by _Comment', 'x:comment'),
               ('by _Location', 'x:location'), ('by _Model', 'x:model')]

    def __init__(self, *a):
        super().__init__(*a)
        _lib(CPL2_LIB)
        import cupsinfo
        self.cups = cupsinfo
        self._sub_id = 0

    def fetch(self):
        return self.cups.printers()

    def build(self, data):
        out = []
        for p in data:
            out.append(self.item(p.queue, p.name, ('paneless-fax' if p.uri.startswith('panelessfax:') else 'paneless-printer') + ('-default' if p.default else ''), 1, p=p,
                                 jobs=str(p.jobs), status=p.status, comment=p.comment, location=p.location, model=p.model))
        return out

    # CUPS keeps its queues and jobs in these files; lpoptions keeps the user's default printer
    def start(self):
        self.watch_paths('/etc/cups/printers.conf', '/etc/printcap', '/run/cups/printcap', '/var/cache/cups/job.cache',
                         os.path.expanduser('~/.cups/lpoptions'))

    def stop(self):
        self.unwatch_paths()

    def details(self, it):
        p = it.extra['p']
        green = p.status in ('Ready', 'Printing', 'Initializing')
        st = 'Status:%s<b><span foreground="%s">%s</span></b>' % (
            '\n' if len('Status') + len(p.status) > 32 else ' ', '#008000' if green else '#ff0000', GLib.markup_escape_text(p.status))
        B = [('text', detail('Documents', str(p.jobs))), ('markup', st)]
        for label, v in (('Comment', p.comment), ('Location', p.location), ('Model', p.model)):
            if v:
                B.append(('text', detail(label, v)))
        if p.jobs == 0:
            B.append(('text', 'Waiting Time: 0'))
        return B

    def activate(self, win, it):
        if it.extra['key'] == '@new':
            self.spawn(win, self.cups.cmd_add())
        else:
            self.spawn(win, self.cups.cmd_jobs(it.extra['key']))

    def item_menu(self, win, m, sel):
        it = sel[0]
        if it.extra['key'] == '@new':
            win._mi(m, '_Open', lambda: self.activate(win, it), bold=True, help='Adds a new printer.')
            win._sep(m)
            win._mi(m, 'Create _Shortcut', lambda: self.shortcut(win, it.name, self.cups.cmd_add(), 'paneless-printer-add'),
                    help='Creates shortcuts to the selected items.')
            return
        c, p = self.cups, it.extra['p']
        ps = [i.extra['p'] for i in sel if 'p' in i.extra]
        one = len(sel) == 1

        def each(cmd, title):
            def run():
                for x in ps:
                    err = c.do(cmd(x))
                    if err:
                        return '%s\n\n%s' % (x.name, err)
                return ''
            return lambda: self.busy(win, run, error_title=title)
        win._mi(m, '_Open', lambda: [self.activate(win, i) for i in sel], bold=True, help='Opens the selected items.')
        win._sep(m)
        win._mi(m, 'Set as De_fault Printer', each(lambda x: c.cmd_set_default(x.queue), 'Printers'), sensitive=one and not p.default,
                check=True if p.default else None, help='Specifies that the selected printer is the default printer.')
        win._mi(m, 'Prin_ting Preferences...', lambda: self.spawn(win, c.cmd_preferences(p.queue)), sensitive=one,
                help='Changes the document settings of the selected printer.')
        win._sep(m)
        paused = p.paused and not p.offline
        win._mi(m, 'P_ause Printing', each(lambda x: c.cmd_pause(x.queue, not paused), 'Printers'), check=paused or None,
                help='Pauses printing on the selected printers.')
        def cancel_all():
            for x in ps:
                if not ask(win, 'Printers', "Are you sure you want to cancel all documents for '%s'?" % x.name):
                    return
            each(lambda x: c.cmd_cancel_all(x.queue), 'Printers')()
        win._mi(m, 'Ca_ncel All Documents', cancel_all,
                help='Cancels all print jobs on the selected printers.')
        win._sep(m)
        win._mi(m, 'S_haring...', lambda: self.spawn(win, c.cmd_properties(p.queue, 'Sharing')), sensitive=one,
                help='Changes the sharing settings of the selected printer.')
        win._mi(m, '_Use Printer Offline', each(lambda x: c.cmd_pause(x.queue, not p.offline, True), 'Printers'),
                check=p.offline or None, help='Holds the documents until the printer is used online again.')
        win._sep(m)
        win._mi(m, 'Create _Shortcut', lambda: self.shortcut(win, p.name, c.cmd_jobs(p.queue), 'paneless-printer'), sensitive=one,
                help='Creates shortcuts to the selected items.')
        win._mi(m, '_Delete', lambda: self.delete(win, sel), help='Deletes the selected items.')
        win._mi(m, 'Rena_me', None, sensitive=False)      # CUPS queue names are fixed
        win._sep(m)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel), sensitive=one,
                help='Displays the properties of the selected items.')

    def empty_file_menu(self, win, m):
        if not P.on('NoAddPrinter'):
            win._mi(m, '_Add Printer', lambda: self.spawn(win, self.cups.cmd_add()), help='Adds a new printer.')
        win._mi(m, 'Ser_ver Properties', lambda: self.folder_properties(win), help='Changes the properties of the print server.')
        win._sep(m)
        self.fixed(win, m)

    def background_extra(self, win, m):
        if not P.on('NoAddPrinter'):
            win._mi(m, '_Add Printer', lambda: self.spawn(win, self.cups.cmd_add()), help='Adds a new printer.')
        win._mi(m, 'Ser_ver Properties', lambda: self.folder_properties(win))

    def folder_properties(self, win):
        self.spawn(win, self.cups.cmd_server())

    def properties(self, win, items):
        if not items:
            self.folder_properties(win)
        elif 'p' in items[0].extra:
            self.spawn(win, self.cups.cmd_properties(items[0].extra['key']))

    def can_delete(self, sel):
        return bool(sel) and all('p' in it.extra for it in sel)

    def delete(self, win, sel):
        if P.refused('NoDeletePrinter', win):
            return
        c = self.cups
        ps = [it.extra['p'] for it in sel if 'p' in it.extra]
        text = "Are you sure you want to delete the printer '%s'?" % ps[0].name if len(ps) == 1 else \
            'Are you sure you want to delete these %d printers?' % len(ps)
        if not ps or not ask(win, 'Printers', text):
            return

        def run():
            for p in ps:
                err = c.do(c.cmd_delete(p.queue))
                if err:
                    return '%s\n\n%s' % (p.name, err)
            return ''

        def after(err):
            if not err and any(p.default for p in ps):
                left = [p for p in c.printers() if p.queue not in [x.queue for x in ps]]
                new = next((p for p in left if p.default), left[0] if left else None)
                if new is None:
                    msg(win, 'Printers', 'Warning: The default printer has been deleted.\nThere are no other printers installed on this computer.')
                    return
                if not new.default:
                    c.do(c.cmd_set_default(new.queue))
                msg(win, 'Printers', "Warning: The default printer has been deleted.\nThe new default printer is '%s'." % new.name)
        self.busy(win, run, after, 'Printers')


# =================================================================================================
class Network(Provider):
    kind = 'LAN Connection'
    wizard = ('Make New Connection', 'paneless-conn-new',
              'The Network Connection wizard helps you create a new connection so that your computer can have access to '
              'other computers and networks.')
    columns = [('name', 'Name', 180, 0), ('x:type', 'Type', 100, 0), ('x:status', 'Status', 130, 0),
               ('x:device', 'Device Name', 220, 0), ('x:owner', 'Owner', 80, 0)]
    arrange = [('By _Name', 'name'), ('By _Type', 'x:type'), ('By _Status', 'x:status'), ('By _Owner', 'x:owner'),
               ('By De_vice Name', 'x:device')]
    advanced = 'Adva_nced'

    def __init__(self, *a):
        super().__init__(*a)
        _lib(NET_LIB)
        from panelessnet import common, nm_backend, status, folder
        self.common, self.st, self.folder, self.nm = common, status, folder, nm_backend
        common.setup_css()
        self.be = nm_backend.backend()
        self.be.subscribe(self._nm_changed)
        # VPN, broadband and direct connections made by the Network Connection wizard; without them the adapters still show
        self.conns = self.nc = None
        _lib(CPL2_LIB)
        try:
            import netconns
            self.nc, self.conns = netconns, netconns.Connections()
        except (ImportError, GLib.Error) as e:
            print('shellfolders: no dial-up connections:', e, flush=True)
        try:
            import rasconf                       # Incoming Connections and who has dialled in
            self.ras = rasconf
        except ImportError:
            self.ras = None

    # NetworkManager objects belong to the main loop's thread: no fetch() in a thread here
    def load(self, done):
        def go():
            try:
                ads = self.be.adapters()
                self._sig = self._signature(ads)
                items = [self.item('@new', self.wizard[0], self.wizard[1], 0)]
                items += [self.item(a.key, a.name, self.folder.conn_icon(a), 1, a=a, type=a.type_text, status=a.folder_status,
                                    device=a.product, owner='') for a in ads]
                if self.conns is not None:
                    items += [self.item('conn:' + c.uuid, c.name, self._conn_icon(c), 1, c=c, type=c.type_text, status=c.status_text,
                                        device=c.device_text, owner=c.owner) for c in self.conns.list()]
                items += self._incoming()
            except Exception as e:
                done(None, '%s: %s' % (type(e).__name__, e))
                return False
            done(items)
            return False
        GLib.idle_add(go)

    def _incoming(self):
        """the icon of Incoming Connections and one for every caller"""
        cfg = self.ras.config() if self.ras is not None else None
        if cfg is None:
            return []
        on = self.ras.callers()
        kind, up = 'Incoming', 'Connected'                       # netshell.dll 1021, 1042, 1040
        res = [self.item('incoming', cfg['name'], 'paneless-conn-incoming', 1, inc=cfg, type=kind, status=up if on else 'Disconnected', device='',
                         owner='System')]
        return res + [self.item(self.ras.IN + c['iface'], c.get('user') or cfg['name'], 'paneless-conn-caller', 1, caller=c, type=kind, status=up,
                                device='WAN Miniport (L2TP)', owner='System') for c in on]

    def _signature(self, ads):
        return [(a.key, a.name, a.state, a.product, a.uuid) for a in ads] + [(c['iface'], c.get('user')) for c in (self.ras.callers() if self.ras else [])]

    @staticmethod
    def _conn_icon(c):
        return ('paneless-conn-modem' if c.kind == 'dialup' else 'paneless-conn-dial') + ('' if c.state == 'connected' else '-off')

    def start(self):
        if self.conns is not None:
            self.conns.watch(self.changed)
        if self.ras is not None and os.path.isdir(os.path.dirname(self.ras.CONF)):
            self.watch_paths(os.path.dirname(self.ras.CONF))

    def stop(self):
        if self.conns is not None:
            self.conns.unwatch()
        self.unwatch_paths()

    def _nm_changed(self):
        # access points come and go all the time: only a visible change is worth a refresh
        if self._subs and self._signature(self.be.adapters()) != self._sig:
            self.changed()

    def details(self, it):
        c = it.extra.get('c')
        if c is not None:
            return [('text', detail('Type', c.type_text)), ('text', detail('Status', c.status_text)), ('text', c.host or c.device_text)]
        if 'a' not in it.extra:
            why = self.ras.trouble() if 'inc' in it.extra else ''
            who = it.extra.get('caller') or {}
            return [('text', detail('Type', it.extra['type'])), ('text', detail('Status', it.extra['status']))] + \
                [('text', t) for t in (why, who.get('address')) if t]
        a = it.extra['a']
        return [('text', detail('Type', a.type_text)), ('text', detail('Status', a.folder_status)), ('text', a.product)]

    def _wizard(self):
        """our wizard when its parts are there, else NetworkManager's own editor"""
        if self.nc is not None and shutil.which('paneless-cpl2') and os.path.exists(os.path.join(os.path.dirname(self.nc.__file__), 'netconwiz.py')):
            return ['paneless-cpl2', 'netwizard']
        return ['nm-connection-editor', '--create']

    def _new(self, win):
        self.spawn(win, self._wizard())

    def _connect(self, win, c):
        self.spawn(win, ['paneless-cpl2', 'netconnect', c.uuid])

    def _done(self, win, title):
        return lambda err: msg(win, title, err, 'dialog-error') if err else self.changed()

    def _conn_menu(self, win, m, sel):
        c = sel[0].extra['c']
        one, up = len(sel) == 1, c.state == 'connected'
        if up:
            win._mi(m, '_Disconnect', lambda: self.conns.deactivate(c.active, self._done(win, c.name)), sensitive=one,
                    help='Disconnects the selected connection.')
            win._mi(m, 'Stat_us', lambda: self._connect(win, c), sensitive=one, bold=True, help='Displays the status of the selected connection.')
        else:
            win._mi(m, 'C_onnect...', lambda: self._connect(win, c), sensitive=one, bold=True, help='Connects the selected connection.')
            win._mi(m, 'Stat_us', None, sensitive=False)
        win._sep(m)
        win._mi(m, 'Create _Shortcut', lambda: self.shortcut(win, c.name, ['paneless-cpl2', 'netconnect', c.uuid], 'paneless-conn-modem' if c.kind == 'dialup' else 'paneless-conn-dial'),
                sensitive=one, help='Creates shortcuts to the selected items.')
        win._mi(m, '_Delete', lambda: self.delete(win, sel), help='Deletes the selected items.')
        win._mi(m, 'Rena_me', win.rename_selected, sensitive=one, help='Renames the selected item.')
        win._sep(m)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel), sensitive=one, help='Displays the properties of the selected items.')

    def _in_menu(self, win, m, sel):
        """netshell.dll menu 11030 of Incoming Connections, 11032 of a caller"""
        it, one = sel[0], len(sel) == 1
        if 'caller' in it.extra:
            win._mi(m, 'Disc_onnect', lambda: self._send_away(win, it), sensitive=one, help='Disconnects the selected connection.')
            win._mi(m, 'Stat_us', lambda: self.activate(win, it), sensitive=one, bold=True, help='Displays the status of the selected connection.')
            win._sep(m)
            win._mi(m, '_Delete', None, sensitive=False)
        else:
            win._mi(m, 'Stat_us', None, sensitive=False)
            win._sep(m)
            win._mi(m, '_Delete', lambda: self.delete(win, sel), help='Deletes the selected items.')
            win._mi(m, 'Rena_me', win.rename_selected, sensitive=one, help='Renames the selected item.')
        win._sep(m)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel), sensitive=one, bold='inc' in it.extra,
                help='Displays the properties of the selected items.')

    def _ask_helper(self, win, title, **req):
        """a change of Incoming Connections; a closed password question says nothing"""
        def run():
            rc, out = self.ras.helper(req)
            return '' if rc in (0, 126, 127) else str(out) or 'Access is denied.'
        self.busy(win, run, error_title=title)

    def _send_away(self, win, it):
        self._ask_helper(win, 'Error Disconnecting', do='disconnect', iface=it.extra['caller']['iface'])

    def can_delete(self, sel):
        return bool(sel) and all('c' in it.extra or 'inc' in it.extra for it in sel)

    def delete(self, win, sel):
        inc = [it for it in sel if 'inc' in it.extra]
        if inc:
            if self.ras.callers():
                msg(win, 'Error Deleting Connection', 'You cannot delete an active connection. Please disconnect and try again.', 'dialog-error')
            elif ask(win, 'Confirm Connection Delete', "Are you sure you want to delete '%s'?" % inc[0].name):
                self._ask_helper(win, 'Error Deleting Connection', do='delete')
            sel = [it for it in sel if 'inc' not in it.extra]
        cs = [it.extra['c'] for it in sel if 'c' in it.extra]
        if any(c.active for c in cs):
            msg(win, 'Error Deleting Connection', 'Cannot delete a connection while it is active. Disconnect it first.', 'dialog-error')
        elif cs and ask(win, 'Confirm Connection Delete', "Are you sure you want to delete the connection '%s'?" % cs[0].name if len(cs) == 1 else
                        'Are you sure you want to delete these %d connections?' % len(cs)):
            for c in cs:
                self.conns.delete(c, self._done(win, c.name))

    def _status(self, win, a):
        self.spawn(win, ['paneless-wireless' if a.kind == 'wifi' and a.state != 'connected' else 'paneless-netstatus', a.key])

    def _toggle(self, win, a):
        self.st.toggle_enabled(self.be, a, win, lambda ok: self.changed())

    def activate(self, win, it):
        a = it.extra.get('a')
        if 'c' in it.extra:
            self._connect(win, it.extra['c'])
        elif 'inc' in it.extra:
            self.properties(win, [it])
        elif 'caller' in it.extra:
            self.spawn(win, ['paneless-netstatus', 'conn:' + it.extra['key']])
        elif a is None:
            self._new(win)
        elif a.state == 'disabled':        # Win2K: double-clicking a disabled connection enables it
            self._toggle(win, a)
        else:
            self._status(win, a)

    def item_menu(self, win, m, sel):
        it = sel[0]
        a = it.extra.get('a')
        if 'c' in it.extra:
            self._conn_menu(win, m, sel)
            return
        if 'inc' in it.extra or 'caller' in it.extra:
            self._in_menu(win, m, sel)
            return
        if a is None:
            win._mi(m, '_New Connection...', lambda: self._new(win), bold=True, help='Creates a new connection.')
            win._sep(m)
            win._mi(m, 'Create _Shortcut', lambda: self.shortcut(win, it.name, self._wizard(), 'paneless-conn-new'),
                    help='Creates shortcuts to the selected items.')
            return
        one = len(sel) == 1
        off = a.state == 'disabled'
        # the bold one is what a double-click does
        win._mi(m, 'En_able' if off else 'Disa_ble', lambda: self._toggle(win, a), sensitive=one, bold=off,
                help='Enables the selected connection.' if off else 'Disables the selected connection.')
        win._mi(m, 'Stat_us', lambda: self._status(win, a), sensitive=one and not off, bold=not off,
                help='Displays the status of the selected connection.')
        if a.kind == 'wifi':
            win._mi(m, 'Connect to _Wireless Network...', lambda: self.spawn(win, ['paneless-wireless', a.key]), sensitive=one)
        win._sep(m)
        win._mi(m, 'Create _Shortcut', lambda: self.shortcut(win, a.name, ['paneless-netstatus', a.key], 'paneless-conn-lan'),
                sensitive=one, help='Creates shortcuts to the selected items.')
        win._mi(m, '_Delete', None, sensitive=False)       # an adapter's connection cannot be deleted
        win._mi(m, 'Rena_me', win.rename_selected, sensitive=one, help='Renames the selected item.')
        win._sep(m)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel), sensitive=one,
                help='Displays the properties of the selected items.')

    def empty_file_menu(self, win, m):
        win._mi(m, 'Ne_w Connection...', lambda: self._new(win), help='Creates a new connection.')
        win._sep(m)
        self.fixed(win, m)

    def background_extra(self, win, m):
        win._mi(m, 'Ne_w Connection...', lambda: self._new(win), help='Creates a new connection.')

    def fill_advanced(self, win, m):
        win._mi(m, 'O_perator-Assisted Dialing', None, sensitive=False)
        win._mi(m, '_Dial-up Preferences...', None, sensitive=False)
        win._sep(m)
        win._mi(m, '_Network Identification...', lambda: self.link(win, 'netid'),
                help='Displays the network identification of this computer.')
        win._mi(m, 'Advanced _Settings...', None, sensitive=False)
        win._mi(m, '_Optional Networking Components...', lambda: self.link(win, 'netcomp'), help='Adds networking components.')

    def link(self, win, target):
        if target == 'netid':
            self.spawn(win, ['paneless-cpl', 'system', '1'])
        elif target == 'netcomp':
            self.spawn(win, ['paneless-cpl2', 'appwiz', 'components'])
        else:
            return False
        return True

    def properties(self, win, items):
        a = items[0].extra.get('a') if items else None
        if a is not None:
            self.st.open_properties(a, win)
        elif items and ('inc' in items[0].extra or 'caller' in items[0].extra):
            self.spawn(win, ['paneless-cpl2', 'netprops', 'incoming'])
        elif items and 'c' in items[0].extra:
            c = items[0].extra['c']
            ours = os.path.exists(os.path.join(os.path.dirname(self.nc.__file__), 'netprops.py'))
            self.spawn(win, ['paneless-cpl2', 'netprops', c.uuid] if ours else ['nm-connection-editor', '--edit=' + c.uuid])

    def can_rename(self, it):
        return 'a' in it.extra or 'c' in it.extra or 'inc' in it.extra

    def rename(self, win, it, new):
        new = new.strip()
        bad = '\\/:*?<>|"\t='
        if any(c in new for c in bad):
            msg(win, 'Error Renaming Connection', 'A connection name cannot contain tabs or any of the following characters:\n'
                '        \\ / : * ? < > | "', 'dialog-error')
        elif any(n.casefold() == new.casefold() and k != it.extra['key'] for n, k in self._names()):
            msg(win, 'Error Renaming Connection', 'Cannot rename this connection. A connection with the name you specified '
                'already exists. Specify a different name.', 'dialog-error')
        elif new and 'c' in it.extra:                # NetworkManager keeps this name (and may ask who you are)
            self.conns.rename(it.extra['c'], new, self._done(win, 'Error Renaming Connection'))
        elif new and 'inc' in it.extra:
            self._ask_helper(win, 'Error Renaming Connection', do='rename', name=new)
        elif new:
            self.nm.save_name(it.extra['key'], new)
            self.changed()

    def _names(self):
        return [(a.name, a.key) for a in self.be.adapters()] + \
            [(c.name, 'conn:' + c.uuid) for c in (self.conns.list() if self.conns is not None else [])] + \
            [(cfg['name'], 'incoming') for cfg in [self.ras.config() if self.ras else None] if cfg]


# =================================================================================================
class Fonts(Provider):
    kind = 'Font file'
    has_view = True
    columns = [('name', 'Font Name', 180, 0), ('x:file', 'Filename', 120, 0), ('x:size', 'Size', 60, 1),
               ('x:modified', 'Modified', 120, 0), ('x:attr', 'Attributes', 70, 0)]
    arrange = [('by _Name', 'name'), ('by _Filename', 'x:file'), ('by Si_ze', 'x:size'), ('by _Date', 'x:modified')]
    KIND = {'truetype': 'TrueType Font file', 'opentype': 'OpenType Font file', 'type1': 'Type 1 Font file', 'bitmap': 'Font file'}

    def __init__(self, *a):
        super().__init__(*a)
        _lib(CPL2_LIB)
        import fontinfo
        self.fi = fontinfo
        self.hidden = 0
        self.everything = self.novar = False
        self.pan = {}                                      # font -> PANOSE numbers

    def fetch(self):
        fonts, others = self.fi.fonts(self.everything)
        out, hidden = [], 0
        for f in fonts:
            if self.novar and f.variation:
                hidden += 1
                continue
            try:
                st = os.stat(f.path)
                out.append((f, st.st_size, st.st_mtime))
            except OSError:
                out.append((f, 0, 0))
            if f.name not in self.pan:                  # Modern, Small Fonts ...: another font stands in for them here
                self.pan[f.name] = self.fi.panose(f.path) if f.kind in ('truetype', 'opentype') else None
        return out, hidden

    def build(self, data):
        rows, self.hidden = data
        items = []
        for k, (f, size, mtime) in enumerate(rows):
            it = self.item('%s|%s' % (f.name, f.path), f.name, 'paneless-font-' + f.kind, 1, f=f, file=f.file_name,
                           size=ns.fmt_kb(size), modified=ns.fmt_date(mtime), attr='A')
            it.tname, it.gfile = self.KIND[f.kind], Gio.File.new_for_path(f.path)
            it.extra['sort'] = {'x:size': size, 'x:modified': mtime}
            items.append(it)
        return items

    def start(self):
        try:
            os.makedirs(self.fi.USER_FONTS, exist_ok=True)
        except OSError:
            pass
        self.watch_paths(self.fi.USER_FONTS, self.fi.ALL_FONTS, self.fi.WINE_FONTS, '/usr/share/fonts', '/usr/local/share/fonts')

    def stop(self):
        self.unwatch_paths()

    def status(self, win, sel, items):
        if sel:
            return '%d font(s) selected' % len(sel)
        return '%d font(s)' % len(items) + (' (plus %d hidden)' % self.hidden if self.hidden else '')

    def details(self, it):
        return [('text', it.tname), ('text', detail('Filename', it.extra['file'])), ('text', detail('Modified', it.extra['modified'])),
                ('text', detail('Size', it.extra['size']))]

    def activate(self, win, it):
        f = it.extra['f']
        self.spawn(win, ['paneless-cpl2', 'fontview', f.path] + ([f.name, f.family] if f.win2k else []))

    def _print(self, win, sel):
        for it in sel[:8]:
            f = it.extra['f']
            self.spawn(win, ['paneless-cpl2', 'fontview', f.path, f.name, f.family, '--print'])

    def fill_file(self, win, m, sel):
        win._mi(m, '_Open', lambda: [self.activate(win, i) for i in sel[:16]], sensitive=bool(sel), bold=bool(sel),
                help='Opens the selected fonts.')
        win._mi(m, '_Print', lambda: self._print(win, sel), sensitive=bool(sel), help='Prints a sample of the selected fonts.')
        win._mi(m, '_Install New Font...', lambda: self.link(win, 'install'), help='Installs new fonts on your computer.')
        win._sep(m)
        win._mi(m, 'Create _Shortcut', None, sensitive=False)
        win._mi(m, '_Delete', lambda: self.delete(win, sel), sensitive=self.can_delete(sel), help='Deletes the selected fonts.')
        win._mi(m, 'Rena_me', None, sensitive=False)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel), sensitive=bool(sel),
                help='Displays the properties of the selected fonts.')

    def item_menu(self, win, m, sel):
        win._mi(m, '_Open', lambda: [self.activate(win, i) for i in sel[:16]], bold=True)
        win._mi(m, '_Print', lambda: self._print(win, sel))
        win._sep(m)
        win._mi(m, 'Create _Shortcut', None, sensitive=False)
        win._mi(m, '_Delete', lambda: self.delete(win, sel), sensitive=self.can_delete(sel))
        win._mi(m, 'Rename', None, sensitive=False)
        win._sep(m)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel))

    def background_extra(self, win, m):
        self.fill_view(win, m)

    def fill_view(self, win, m):
        on = getattr(win, 'font_bar', None) is not None
        win._mi(m, 'List Fonts By _Similarity', lambda: self.similar(win, not on), check=on, help='Displays object by similarity.')
        win._mi(m, '_Hide Variations (Bold, Italic, etc.)', lambda: self._flip('novar'), check=self.novar,
                help='Shows one icon for each font family.')
        win._mi(m, 'Show _All Fonts', lambda: self._flip('everything'), check=self.everything,
                help='Shows every font on this computer, not only the Windows fonts and the ones you installed.')

    # ---- "List Fonts By Similarity": the fonts nearest to a chosen one come first (their PANOSE numbers, as on Windows 2000)
    def similar(self, win, on):
        bar, view = getattr(win, 'font_bar', None), win.view
        if not on:
            if bar is not None:
                win.font_bar = None
                for o, h in bar.hooks:
                    o.disconnect(h)
                bar.destroy()
                if win.vf is self:
                    view.set_columns(list(self.columns))
                    view.resort('name', True)
            return
        names = [it.name for it in view.items if self.pan.get(it.name)]
        if bar is not None or not names:
            return
        sel = [it.name for it in view.selected() if it.name in names]
        win.font_bar = bar = Gtk.Box(spacing=6)
        bar.set_border_width(4)
        lab = Gtk.Label(label='_List fonts by similarity to:', use_underline=True)
        bar.combo = cb = Gtk.ComboBoxText()
        for n in names:
            cb.append(n, n)
        cb.set_active_id(sel[0] if sel else 'Arial' if 'Arial' in names else names[0])
        lab.set_mnemonic_widget(cb)
        bar.pack_start(lab, False, False, 0)
        bar.pack_start(cb, False, False, 0)
        box = win.header.get_parent()
        box.pack_start(bar, False, False, 0)
        box.reorder_child(bar, 0)
        bar.show_all()
        from views import DETAILS
        win.set_mode(DETAILS)
        cb.connect('changed', lambda *_: self.compare(win))
        # another folder or another view ends it; new and removed fonts are compared again
        off = lambda *_: GLib.idle_add(lambda: self.similar(win, False) and False)
        bar.hooks = [(view, view.connect('selection-changed', lambda *_: off() if win.vf is not self else self.compare(win, True))),
                     (win.header, win.header.connect('notify::visible', lambda h, _p: None if h.get_visible() else off()))]
        self.compare(win)

    def compare(self, win, fresh=False):
        view, name = win.view, win.font_bar.combo.get_active_text()
        if fresh and all('sim' in it.extra for it in view.items):
            return
        one = next((it for it in view.items if it.name == name), None)
        base = self.pan.get(one.name) if one else None
        for it in view.items:
            d = 0 if it is one else self.fi.likeness(base, self.pan.get(it.name))
            it.extra['sim'] = 'No Panose information available' if d is None else 'Very similar' if d < 25 else \
                'Fairly similar' if d < 60 else 'Not similar'
            it.extra['sort']['x:sim'] = 1 << 30 if d is None else d
        view.set_columns([('name', 'Name', 200, 0), ('x:sim', 'Similarity to %s' % name, 230, 0)])
        view.resort('x:sim', True)

    def _flip(self, k):
        setattr(self, k, not getattr(self, k))
        self.changed()

    def link(self, win, target):
        if target != 'install':
            return False
        self.spawn(win, ['paneless-cpl2', 'addfonts'])       # fontinfo's folder monitor brings the new icon
        return True

    def properties(self, win, items):
        from props import PropertiesDialog
        from model import item_from_info
        out = []
        for it in items[:1]:
            try:
                info = it.gfile.query_info('standard::*,time::*,access::*', 0, None)
            except GLib.Error as e:
                msg(win, self.title, e.message, 'dialog-error')
                return
            x = item_from_info(it.gfile.get_parent(), info)
            x.name, x.tname, x.gicon = it.name, it.tname, it.gicon
            out.append(x)
        if out:
            PropertiesDialog(win, out, it.gfile.get_parent().get_uri())

    def drop(self, win, uris):
        """font files dropped on the folder (or on its icon in Control Panel) are installed for all users"""
        paths = [p for p in (Gio.File.new_for_uri(u).get_path() for u in uris) if p]
        paths = [p for p in paths if not self.fi.installed(p) and not p.startswith(('/usr/share/fonts/', '/usr/local/share/fonts/'))]
        if not paths:
            return
        if os.environ.get('PANELESS_CPL_DRYRUN') == '1':
            print('shellfolders: would install', paths, flush=True)
            return

        def run():
            return '\n\n'.join(self.fi.install(paths)[:3])
        self.busy(win, run, error_title='Windows Fonts Folder')

    def can_delete(self, sel):
        return bool(sel) and all(self.fi.installed(it.extra['f'].path) for it in sel)

    def delete(self, win, sel):
        if not self.can_delete(sel) or not ask(win, 'Windows Fonts Folder', 'Are you sure you want to delete these fonts?'):
            return
        ours = [it.extra['f'].path for it in sel if it.extra['f'].path.startswith(self.fi.ALL_FONTS + os.sep)]
        files = [it.gfile for it in sel if it.extra['f'].path not in ours]

        def run():
            errs = self.fi.remove(ours) if ours else []
            if errs:
                return '\n\n'.join(errs[:3])
            for f in files:
                try:
                    f.trash(None)
                except GLib.Error as e:
                    return e.message
            return ''
        self.busy(win, run, error_title='Windows Fonts Folder')


# =================================================================================================
class Tasks(Provider):
    kind = 'Task Object'
    wizard = ('Add Scheduled Task', 'paneless-task-add',
              'The Scheduled Task wizard walks you step-by-step through adding tasks. Just follow the instructions on each screen.')
    columns = [('name', 'Name', 170, 0), ('x:schedule', 'Schedule', 170, 0), ('x:next', 'Next Run Time', 130, 0),
               ('x:last', 'Last Run Time', 130, 0), ('x:status', 'Status', 70, 0), ('x:result', 'Last Result', 70, 0),
               ('x:creator', 'Creator', 80, 0)]
    arrange = [('by _Name', 'name'), ('by Ne_xt Run Time', 'x:next'), ('by _Last Run Time', 'x:last'),
               ('by Last _Result', 'x:result'), ('by _Schedule', 'x:schedule'), ('by _Creator', 'x:creator')]
    advanced = 'Adva_nced'

    def __init__(self, *a):
        super().__init__(*a)
        _lib(TASK_LIB)
        import schedtasks
        self.t = schedtasks
        self.everything = False

    def fetch(self):
        return self.t.tasks(self.everything)

    def build(self, data):
        out = []
        for t in data:
            it = self.item(('user/' if t.user else 'system/') + t.unit, t.name, 'paneless-task', 1, t=t, schedule=t.schedule,
                           next=t.next_text, last=t.last_text, status=t.status, result=t.result, creator=t.creator)
            it.extra['sort'] = {'x:next': t.next or 1 << 62, 'x:last': t.last or 0}
            out.append(it)
        return out

    def start(self):
        for d in (self.t.UNITS, self.t.STATE):      # a task was added, changed or has run
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                pass
        self.watch_paths(self.t.UNITS, self.t.STATE)

    def stop(self):
        self.unwatch_paths()

    def details(self, it):
        t = it.extra['t']
        return [('text', detail(l, v)) for l, v in (('Schedule', t.schedule), ('Next Run Time', t.next_text), ('Last Run Time', t.last_text),
                                                    ('Status', t.status), ('Last Result', t.result), ('Creator', t.creator)) if v]

    @staticmethod
    def _policy(name):
        """Group Policy, Task Scheduler: TaskCreation, TaskDeletion, TaskExecution, TaskPropertyPages"""
        return P.on(name)

    def _new(self, win):
        if self._policy('TaskCreation'):
            msg(win, 'Restrictions', 'This operation has been cancelled due to restrictions in effect on this computer. Please contact your '
                'system administrator.', 'dialog-error')
            return
        self.spawn(win, ['paneless-cpl2', 'taskwizard'])

    def activate(self, win, it):
        self._new(win) if it.extra['key'] == '@new' else self.properties(win, [it])

    def _do(self, win, sel, fn):
        ts = [i.extra['t'] for i in sel if 't' in i.extra]

        def run():
            for t in ts:
                err = fn(t)
                if err:
                    return '%s\n\n%s' % (t.name, err)
            return ''
        self.busy(win, run, error_title='Task Scheduler')

    def item_menu(self, win, m, sel):
        it = sel[0]
        if it.extra['key'] == '@new':
            win._mi(m, '_Open', lambda: self._new(win), bold=True, help='Creates a new task.')
            return
        run = any(i.extra['t'].status == 'Running' for i in sel if 't' in i.extra)
        if not self._policy('TaskExecution'):
            win._mi(m, 'R_un', lambda: self._do(win, sel, self.t.run_now), help='Runs the selected tasks now.')
            win._mi(m, '_End Task', lambda: self._do(win, sel, self.t.end), sensitive=run, help='Ends the selected tasks.')
            win._sep(m)
        win._mi(m, 'Cu_t', None, sensitive=False)
        win._mi(m, '_Copy', None, sensitive=False)
        win._sep(m)
        if not self._policy('TaskDeletion'):
            win._mi(m, '_Delete', lambda: self.delete(win, sel), sensitive=self.can_delete(sel), help='Deletes the selected items.')
        win._mi(m, 'Rena_me', win.rename_selected, sensitive=len(sel) == 1 and self.can_rename(it), help='Renames the selected item.')
        if not self._policy('TaskPropertyPages'):
            win._sep(m)
            win._mi(m, 'P_roperties', lambda: self.properties(win, sel), bold=True, sensitive=len(sel) == 1,
                    help='Displays the properties of the selected items.')

    def empty_file_menu(self, win, m):
        sub = win._sub(m, 'Ne_w', 'Contains commands for creating new items.')
        win._mi(sub, '_Scheduled Task', lambda: self._new(win), help='Creates a new task.')
        win._sep(m)
        self.fixed(win, m)

    def background_extra(self, win, m):
        sub = win._sub(m, 'Ne_w')
        win._mi(sub, '_Scheduled Task', lambda: self._new(win))

    has_view = True

    def fill_view(self, win, m):
        win._mi(m, 'Show _System Tasks', self._flip, check=self.everything, help='Shows the tasks that Windows runs by itself.')

    def _flip(self):
        self.everything = not self.everything
        self.changed()

    def fill_advanced(self, win, m):
        now = self.t.service()

        def turn(to):
            err = self.t.set_service(to)
            if err:
                msg(win, 'Task Scheduler', err, 'dialog-error')
        if now == 'stopped':
            win._mi(m, '_Start Using Task Scheduler', lambda: turn('running'), help='Starts the Task Scheduler service so that scheduled programs will be run.')
        else:
            win._mi(m, '_Stop Using Task Scheduler', lambda: turn('stopped'), help='Quits the Task Scheduler service. None of the scheduled programs will be run.')
        if now == 'paused':
            win._mi(m, '_Continue Task Scheduler', lambda: turn('running'), help='When continued, Task Scheduler will run all scheduled programs.')
        else:
            win._mi(m, '_Pause Task Scheduler', lambda: turn('paused'), sensitive=now == 'running',
                    help='When paused, temporarily prevents Task Scheduler from running all scheduled programs.')

        def tell():
            err = self.t.notify(not self.t.notify())
            if err:
                msg(win, 'Task Scheduler', err, 'dialog-error')
        win._mi(m, '_Notify Me of Missed Tasks', tell, check=self.t.notify(), help='Notifies you when scheduled tasks have been missed.')
        win._mi(m, 'A_T Service Account', None, sensitive=False)
        win._mi(m, '_View Log', lambda: self.spawn(win, ['paneless-notepad', self.t.LOG]), sensitive=os.path.exists(self.t.LOG),
                help='Displays a log of the programs that Task Scheduler has run recently.')

    def can_rename(self, it):
        return 't' in it.extra and it.extra['t'].own

    def rename(self, win, it, new):
        self.busy(win, lambda: self.t.rename(it.extra['t'], new), error_title='Task Scheduler')

    def properties(self, win, items):
        t = items[0].extra.get('t') if items else None
        if t is not None and not self._policy('TaskPropertyPages'):
            self.spawn(win, ['paneless-cpl2', 'taskprops', 'user' if t.user else 'system', t.unit])

    def can_delete(self, sel):
        return bool(sel) and all('t' in i.extra and i.extra['t'].own for i in sel) and not self._policy('TaskDeletion')

    def delete(self, win, sel):
        if self.can_delete(sel):
            text = "Are you sure you want to delete '%s'?" % sel[0].name if len(sel) == 1 else \
                'Are you sure you want to delete these %d items?' % len(sel)
            if ask(win, 'Confirm File Delete', text):
                self._do(win, sel, self.t.delete)


# =================================================================================================
class OfflineFiles(Provider):
    """the local copies of network files (netpath.py, usr/lib/paneless/offline), as cscui.dll shows them (strings 229-235, 112-120, 227, 228)"""
    kind = 'File'
    columns = [('name', 'Name', 150, 0), ('type', 'Type', 110, 0), ('x:sync', 'Synchronization', 190, 0), ('x:avail', 'Availability', 150, 0),
               ('x:where', 'Location', 180, 0), ('size', 'Size', 70, 1), ('mtime', 'Modified', 120, 0)]
    arrange = [('by _Name', 'name'), ('by _Type', 'type'), ('by Si_ze', 'size'), ('by _Date', 'mtime')]

    def fetch(self):
        import stat
        np, out = ns.netpath, []
        if not np.shares() and np.enabled():                       # nobody has asked for offline files since logon: wake the program that has them
            try:
                Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync('org.paneless.OfflineFiles', '/org/paneless/OfflineFiles', 'org.paneless.OfflineFiles', 'State',
                                                                      None, None, 0, 15000, None)
            except GLib.Error:
                pass
            time.sleep(.35)
        for s in np.shares():
            for top, dirs, files in os.walk(s['cache']):
                rel = os.path.relpath(top, s['cache'])
                rel = '' if rel == '.' else rel
                for n in files:
                    p = os.path.join(top, n)
                    try:
                        st = os.lstat(p)
                    except OSError:
                        continue
                    if stat.S_ISREG(st.st_mode):
                        out.append((s, os.path.join(rel, n), st.st_size, int(st.st_mtime), np.attr(p, 'dirty'), np.attr(p, 'base'), np.attr(p, 'pin')))
        return out

    def build(self, data):
        import exts
        np, items = ns.netpath, []
        for s, rel, size, mtime, dirty, base, pin in data:
            name = os.path.basename(rel)
            path = os.path.join(np.NET, s['server'], s['share'], rel)
            ct = ns.file_type(Gio.content_type_guess(name, None)[0], name)
            where = np.uri_of(os.path.dirname(path))
            it = self.item(path, name, 'text-x-generic', 1, net=np.uri_of(path), where=ns.netdrives.unc(where),
                           sync='File is synchronized' if dirty != '1' else 'Local copy data has been modified' if base else 'Only local copy exists',
                           avail='Always available offline' if pin == '1' else 'Temporarily available offline')
            it.gfile, it.gicon = Gio.File.new_for_path(path), exts.icon(ct, name) or Gio.content_type_get_icon(ct)
            it.tname, it.size, it.mtime = ns.type_name(ct, name, False), size, mtime
            it.offline = pin == '1'
            items.append(it)
        return items

    def start(self):
        self._sig = Gio.bus_get_sync(Gio.BusType.SESSION, None).signal_subscribe(None, 'org.paneless.OfflineFiles', 'Changed', '/org/paneless/OfflineFiles', None, 0,
                                                                               lambda *_: self.changed())

    def stop(self):
        if self._sig:
            Gio.bus_get_sync(Gio.BusType.SESSION, None).signal_unsubscribe(self._sig)
            self._sig = None

    def details(self, it):
        return [('text', it.tname), ('text', detail('Modified', ns.fmt_date(it.mtime))), ('text', detail('Size', ns.fmt_bytes(it.size))),
                ('text', detail('Location', it.extra['where'])), ('text', detail('Synchronization', it.extra['sync'])), ('text', detail('Availability', it.extra['avail']))]

    def activate(self, win, it):
        win.app.launch_file(it.gfile, win)

    def item_menu(self, win, m, sel):
        uris = [i.extra['net'] for i in sel]
        win._mi(m, '_Open', lambda: [self.activate(win, i) for i in sel[:16]], bold=True, help='Opens the selected items.')
        win._sep(m)
        win._mi(m, 'S_ynchronize', lambda: ns.netpath.call('Synchronize', uris), help='Synchronize the selected items now.')
        win._mi(m, 'Make A_vailable Offline', lambda: ns.netpath.call('Toggle', uris), check=all(i.offline for i in sel),
                help='Guarantee that this item will be available offline.')
        win._sep(m)
        win._mi(m, '_Delete', lambda: self.delete(win, sel), help='Deletes local copy of the selected items.')
        win._sep(m)
        win._mi(m, 'P_roperties', lambda: self.properties(win, sel), help='Displays the properties of the selected items.')

    def background_extra(self, win, m):
        win._mi(m, 'S_ynchronize', lambda: ns.netpath.call('Synchronize', [ns.netpath.uri_of(os.path.join(ns.netpath.NET, s['server'], s['share'])) for s in ns.netpath.shares()]),
                sensitive=bool(ns.netpath.shares()))

    def properties(self, win, items):
        if items:
            win.app.show_properties([i.extra['net'] for i in items])

    def can_delete(self, sel):
        return bool(sel)

    def delete(self, win, sel):
        ns.netpath.call('Delete', [i.extra['net'] for i in sel])


# =================================================================================================
PROVIDERS = {'printers': Printers, 'network': Network, 'fonts': Fonts, 'tasks': Tasks, 'offline': OfflineFiles}
_cache = {}


def get(uri):
    """The provider of a virtual folder (one per process). Raises when it cannot work here."""
    if uri not in _cache:
        meta = ns.VFOLDERS[uri]
        _cache[uri] = PROVIDERS[meta['provider']](uri, meta)
    return _cache[uri]


