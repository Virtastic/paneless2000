# MENT2K Explorer - what a shortcut's Properties can ask for beside its command: how the window comes up (Run:), a key that
# starts it (Shortcut key:) and another icon
import os, re, shlex, subprocess
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import shellns as ns

# ---- Run: Normal window / Minimized / Maximized.  Everything that starts shortcuts reads Exec=, so it is kept there.
START = 'ment2k-explorer --start='
RUN = ('normal', 'min', 'max')                       # shell32 4148-4150


def split_run(text):
    """an Exec= line -> (how the window comes up, the command itself)"""
    m = re.match(re.escape(START) + r'(min|max) -- (.*)', text, re.S)
    return (m.group(1), m.group(2)) if m else ('normal', text)


def join_run(mode, text):
    return text if mode == 'normal' else '%s%s -- %s' % (START, mode, text)


AS = 'ment2k-cpl2 runas -- '


def split_as(text):
    """a command -> ("Run as different user" is ticked, the command itself)"""
    return (True, text[len(AS):]) if text.startswith(AS) else (False, text)


def start(app, argv, mode, cwd=None):
    """run argv and minimize or maximize the first window it opens"""
    gi.require_version('Wnck', '3.0')
    from gi.repository import Wnck
    ctx = app.launch_context()
    info = Gio.AppInfo.create_from_commandline(shlex.quote(argv[0]), None, Gio.AppInfoCreateFlags.SUPPORTS_STARTUP_NOTIFICATION)
    sid = ctx.get_startup_notify_id(info, [])
    env = [e for e in GLib.get_environ() if not e.startswith('DESKTOP_STARTUP_ID=')] + (['DESKTOP_STARTUP_ID=' + sid] if sid else [])
    pid = GLib.spawn_async(argv, envp=env, working_directory=cwd or GLib.get_home_dir(), flags=GLib.SpawnFlags.SEARCH_PATH)[0]
    scr = Wnck.Screen.get_default()
    scr.force_update()

    def ours(w):
        if w.get_window_type() not in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
            return False
        a = w.get_application()
        if sid and a is not None and a.get_startup_id() == sid:
            return True
        p = w.get_pid()
        for _ in range(12):
            if p == pid:
                return True
            try:
                with open('/proc/%d/stat' % p) as f:
                    p = int(f.read().rsplit(')', 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                break
        return (w.get_class_group_name() or '').lower() == os.path.basename(argv[0]).lower()      # handed to a running copy

    def opened(_s, w):
        if ours(w):
            stop()
            (w.minimize if mode == 'min' else w.maximize)()
    state = {'sig': scr.connect('window-opened', opened)}

    def stop():
        if state['sig']:
            scr.disconnect(state['sig'])
            state['sig'] = 0
        return False
    GLib.timeout_add_seconds(20, stop)


# ---- Shortcut key: kept in the shortcut, and in the keyboard settings as a command
KEY = 'X-Shortcut-Key'
CHANNEL = 'xfce4-keyboard-shortcuts'
COMMAND = 'ment2k-explorer --shortcut '


def key_text(accel):
    """'<Primary><Alt>k' -> 'Ctrl + Alt + K'"""
    if not accel:
        return 'None'
    mods = [t for m, t in (('<Primary>', 'Ctrl'), ('<Shift>', 'Shift'), ('<Alt>', 'Alt')) if m in accel]
    k = re.sub(r'<[^>]*>', '', accel)
    k = {'Prior': 'Page Up', 'Next': 'Page Down', 'Insert': 'Insert'}.get(k, k.replace('KP_', 'Num '))
    return ' + '.join(mods + [k.upper() if len(k) == 1 else k])


def accel_of(ev):
    """the shortcut key that a key press stands for: a letter alone becomes Ctrl + Alt + letter; '' = None; None: not a key"""
    k = Gdk.keyval_to_lower(ev.keyval)
    name = Gdk.keyval_name(k) or ''
    if name in ('BackSpace', 'Delete', 'space', 'Escape', 'Return', 'Tab', 'ISO_Left_Tab', 'KP_Enter') or not name or \
            re.match(r'(Control|Alt|Shift|Super|Meta|Hyper|Caps|Num|ISO)_', name):
        return '' if name in ('BackSpace', 'Delete', 'space') else None
    ctrl, shift, alt = (bool(ev.state & m) for m in (Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK))
    fkey = re.fullmatch(r'F\d+|KP_\w+', name)
    if not fkey and ctrl + shift + alt < 2:
        ctrl = alt = True
    return ('<Primary>' if ctrl else '') + ('<Shift>' if shift else '') + ('<Alt>' if alt else '') + name


def _xfconf(*args):
    try:
        r = subprocess.run(['xfconf-query', '-c', CHANNEL] + list(args), capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def key_free(accel, path):
    """no other command has this key"""
    cur = _xfconf('-p', '/commands/custom/' + accel)
    if not cur:
        return True
    if not cur.startswith(COMMAND):
        return False
    other = shlex.split(cur)[-1]
    return other == path or not os.path.exists(other)


def set_key(path, old, new):
    if old and (_xfconf('-p', '/commands/custom/' + old) or '').startswith(COMMAND):
        _xfconf('-p', '/commands/custom/' + old, '-r')
    if new:
        _xfconf('-p', '/commands/custom/' + new, '-n', '-t', 'string', '-s', COMMAND + shlex.quote(path))


def find_shortcut(path):
    """the shortcut a key belongs to: it may have been moved on the desktop or in the Start menu; when it is gone, so is the key"""
    if os.path.exists(path):
        return path
    for line in (_xfconf('-lv') or '').splitlines():
        prop, _, cmd = line.partition(' ')
        if cmd.strip() == COMMAND + shlex.quote(path):
            accel = prop.rsplit('/', 1)[1]
            for top in (ns.DESKDIR, os.path.join(GLib.get_home_dir(), 'Start Menu')):
                for d, _dirs, files in os.walk(top):
                    for f in files:
                        p = os.path.join(d, f)
                        if f.endswith('.desktop') and ns.read_desktop(p).get(KEY) == accel:
                            set_key(p, accel, accel)
                            return p
            _xfconf('-p', prop, '-r')
    return None


class KeyBox(Gtk.Entry):
    """msctls_hotkey32"""

    def __init__(self, accel, path):
        super().__init__()
        self.accel, self.path = accel, path
        self.set_text(key_text(accel))
        self.connect('key-press-event', self._key)

    def _key(self, w, ev):
        a = accel_of(ev)
        if a is None:
            return False
        if not a or key_free(a, self.path):
            self.accel = a
            self.set_text(key_text(a))
            self.set_position(-1)
        else:
            Gdk.beep()                          # in use by Windows or another shortcut
        return True


# ---- Change Icon (shell32 dialog 1060)
THEME = '/usr/share/icons/Win2K'
LIBRARY = '%SystemRoot%\\system32\\shell32.dll'


def _library():
    """every picture of our icon theme once: (name, picture)"""
    seen, out = set(), []
    top = os.path.join(THEME, '32x32')
    for d in ('places', 'devices', 'status', 'apps', 'categories', 'actions', 'mimetypes', 'emblems'):
        try:
            names = sorted(os.listdir(os.path.join(top, d)))
        except OSError:
            continue
        for n in names:
            p = os.path.join(top, d, n)
            if os.path.islink(p) or not n.endswith('.png'):
                continue
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file(p)
            except GLib.Error:
                continue
            key = hash(pb.get_pixels())
            if key not in seen:
                seen.add(key)
                out.append((n[:-4], pb))
    return out


class ChangeIcon(Gtk.Dialog):
    def __init__(self, parent, icon):
        super().__init__(title='Change Icon', transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_skip_taskbar_hint(True)
        f = Gtk.Fixed()
        X, Y = 1.5, 1.625
        f.set_size_request(int(211 * X), int(200 * Y))

        def put(w, x, y, cx, cy):
            w.set_size_request(int(cx * X), int(cy * Y))
            f.put(w, int(x * X), int(y * Y))
        self.name = Gtk.Entry(text=LIBRARY if not icon.startswith('/') else ns.win_path(Gio.File.new_for_path(icon).get_uri(), full=True))
        self.lib = self.name.get_text()
        for text, w, x, y, cx in (('_File name:', self.name, 7, 7, 43), ('_Current icon:', None, 7, 36, 79)):
            l = Gtk.Label(label=text, use_underline=True, xalign=0)
            if w is not None:
                l.set_mnemonic_widget(w)
            put(l, x, y, cx, 10)
        put(self.name, 7, 17, 197, 14)
        self.store = Gtk.ListStore(GdkPixbuf.Pixbuf, str)
        iv = self.iv = Gtk.IconView(model=self.store, pixbuf_column=0, item_orientation=Gtk.Orientation.VERTICAL, item_padding=2,
                                    column_spacing=0, row_spacing=0, margin=0, spacing=0)
        l.set_mnemonic_widget(iv)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.NEVER)
        sw.add(iv)
        put(sw, 7, 47, 197, 126)
        for text, r, x in (('OK', Gtk.ResponseType.OK, 46), ('Cancel', Gtk.ResponseType.CANCEL, 100), ('_Browse...', 1, 154)):
            b = Gtk.Button(label=text, use_underline=True)
            b.connect('clicked', lambda _b, r=r: self.response(r) if r != 1 else self._browse())
            put(b, x, 179, 50, 14)
            if text == 'OK':
                b.set_can_default(True)
                self.set_default(b)
        self.name.set_activates_default(True)
        iv.connect('item-activated', lambda *a: self.response(Gtk.ResponseType.OK))
        self.get_content_area().add(f)
        self.get_content_area().set_border_width(0)
        self._fill(icon)
        self.show_all()
        iv.grab_focus()

    def _fill(self, icon):
        self.store.clear()
        rows = _library() if self.lib == LIBRARY else self._file_icons(ns.path_of(ns.parse_address(self.lib) or '') or '')
        self.iv.set_columns(max(1, -(-len(rows) // 5)))
        real = lambda n: os.path.realpath(self._png(n) or n)
        at = 0
        for i, (n, pb) in enumerate(rows):
            self.store.append([pb, n])
            if n == icon or self.lib == LIBRARY and real(n) == real(icon):
                at = i
        if rows:
            p = Gtk.TreePath(at)
            self.iv.select_path(p)
            self.iv.set_cursor(p, None, False)
            GLib.idle_add(self.iv.scroll_to_path, p, False, 0, 0)
        return bool(rows)

    @staticmethod
    def _png(name):
        i = Gtk.IconTheme.get_default().lookup_icon(name, 32, 0)
        return i.get_filename() if i else None

    @staticmethod
    def _file_icons(p):
        """a picture or .ico file"""
        try:
            return [(p, GdkPixbuf.Pixbuf.new_from_file_at_size(p, 32, 32))]
        except (GLib.Error, TypeError):
            return []

    def _browse(self):
        d = Gtk.FileChooserNative.new('Change Icon', self, Gtk.FileChooserAction.OPEN, None, None)
        for text, pats in (('Icon Files', ('*.ico', '*.png', '*.svg', '*.xpm', '*.bmp')), ('All Files', ('*',))):
            ff = Gtk.FileFilter()
            ff.set_name(text)
            for q in pats:
                ff.add_pattern(q)
            d.add_filter(ff)
        if d.run() == Gtk.ResponseType.ACCEPT:
            self.name.set_text(ns.win_path(d.get_file().get_uri(), full=True))
            self._load()
        d.destroy()

    def _load(self):
        """the file of the File name box was changed: show its icons.  False: it has none"""
        t = self.name.get_text().strip()
        if t.lower() in (self.lib.lower(), ''):
            return True
        old, self.lib = self.lib, LIBRARY if t.lower().endswith('shell32.dll') else t
        if self._fill(''):
            return True
        from fileops import msgbox, OK
        msgbox(self, 'Change Icon', 'The file %s contains no icons.\n\nChoose an icon from the list or specify a different file.' % t,
               'dialog-warning', (OK,))                       # shell32 8721
        self.lib = LIBRARY
        self.name.set_text(LIBRARY)
        self._fill('')
        return False

    def pick(self):
        """the chosen icon (a theme name or a path), or None"""
        got = None
        while self.run() == Gtk.ResponseType.OK:
            before = self.lib
            if not self._load() or self.lib != before:
                continue                                      # Enter in the File name box only looks into the file
            sel = self.iv.get_selected_items()
            if sel:
                got = self.store[sel[0]][1]
            break
        self.destroy()
        return got
