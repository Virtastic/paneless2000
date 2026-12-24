"""Shared code of the MENT2K System Tools (Disk Cleanup, Disk Defragmenter, Backup, Magnifier).

The look comes from the admintools framework (mmc.py / w2kui.py, vendored here so the tools also run
without admintools) on top of the MENT2K GTK theme.  Icons are loaded through `sticons`, which always
reads this package's own icon directory (also when a module is imported into Computer Management).

MENT2K_SYSTOOLS_MOCK=1: every privileged / destructive backend is simulated (tests, screenshots).
"""
import os
import re
import pwd
import shlex
import subprocess
import sys
import threading
import time

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Gdk  # noqa: E402

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.append(LIB)

import sticons  # noqa: E402
import w2kui  # noqa: E402

MOCK = bool(os.environ.get('MENT2K_SYSTOOLS_MOCK'))
HELPER = os.environ.get('MENT2K_SYSTOOLS_HELPER', '/usr/libexec/ment2k-systools-helper')
UID = os.getuid()
HOME = os.path.expanduser('~')


def icon(name, size=16):
    return sticons.image(name, size)


def window_icons(name):
    return sticons.window_icons(name)


def fmt_kb(nbytes):
    """Win2K Disk Cleanup style: '53,064 KB' (rounded up like Windows)."""
    return '{:,} KB'.format((int(nbytes) + 1023) // 1024)


def fmt_mb(nbytes):
    return '{:,} MB'.format(int(round(nbytes / 1048576.0)))


def fmt_bytes(n):
    return '{:,}'.format(int(n))


def now_label():
    t = time.localtime()
    return '%d/%d/%d at %d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12,
                                        t.tm_min, 'AM' if t.tm_hour < 12 else 'PM')


# ------------------------------------------------------------------------------ volumes
REAL_FS = {'ext2', 'ext3', 'ext4', 'btrfs', 'xfs', 'vfat', 'exfat', 'ntfs', 'ntfs3', 'f2fs', 'fuseblk'}
HIDDEN_MOUNTS = ('/boot', '/efi', '/snap/', '/var/snap', '/run/', '/sys', '/proc')


class Volume:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    @property
    def name(self):
        if self.label:
            return '%s (%s:)' % (self.label, self.letter)
        return '(%s:)' % self.letter

    @property
    def fs_display(self):
        return {'vfat': 'FAT32', 'ntfs3': 'NTFS', 'fuseblk': 'NTFS'}.get(self.fs, self.fs.upper())


def _unescape(s):
    return s.encode().decode('unicode_escape') if '\\' in s else s


def _disk_of(dev):
    """/dev/nvme0n1p3 -> nvme0n1 (sysfs parent), dm/loop stay themselves."""
    name = os.path.basename(os.path.realpath(dev))
    p = os.path.realpath('/sys/class/block/%s' % name)
    if os.path.exists(os.path.join(p, 'partition')):
        return os.path.basename(os.path.dirname(p))
    slaves = os.path.join(p, 'slaves')                       # LUKS / LVM: first backing disk
    if os.path.isdir(slaves) and os.listdir(slaves):
        return _disk_of('/dev/' + sorted(os.listdir(slaves))[0])
    return name


def is_ssd(dev):
    try:
        with open('/sys/block/%s/queue/rotational' % _disk_of(dev)) as f:
            return f.read().strip() == '0'
    except OSError:
        return False


def _letters_from_run():
    """branding/'s udev helper keeps /run/ment2k-drives/<L> = kernel name."""
    out = {}
    d = '/run/ment2k-drives'
    try:
        for L in os.listdir(d):
            if len(L) == 1:
                with open(os.path.join(d, L)) as f:
                    out[f.read().strip()] = L
    except OSError:
        pass
    return out


def _label(dev):
    try:
        for n in os.listdir('/dev/disk/by-label'):
            if os.path.realpath(os.path.join('/dev/disk/by-label', n)) == os.path.realpath(dev):
                return _unescape(n.replace('\\x20', ' '))
    except OSError:
        pass
    return ''


MOCK_VOLUMES = [   # test harness: a Pixelbook-like layout (128 GB NVMe, ext4) + a USB stick
    dict(dev='/dev/nvme0n1p3', mount='/', fs='ext4', size=125023449088, free=71865212928, ssd=True,
         label='', letter='C'),
    dict(dev='/dev/sda1', mount='/media/User/USBDISK', fs='vfat', size=8004304896, free=5133828096,
         ssd=False, label='USBDISK', letter='D'),
]


def volumes():
    """Mounted local volumes with Win2K drive letters (C: = /)."""
    if MOCK and not os.environ.get('MENT2K_SYSTOOLS_REAL_VOLUMES'):
        return [Volume(**d) for d in MOCK_VOLUMES]
    seen = {}
    try:
        with open('/proc/self/mounts') as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    for ln in lines:
        parts = ln.split()
        if len(parts) < 3:
            continue
        dev, mnt, fs = parts[0], _unescape(parts[1]), parts[2]
        # the live session's / is an overlay (dev "/cow"): still C:, or Disk Cleanup,
        # Disk Defragmenter and Backup find no drive at all and exit without a window
        if (fs not in REAL_FS or not dev.startswith('/dev/')) and mnt != '/':
            continue
        if mnt != '/' and not mnt.startswith('/run/media/') and any(mnt == h.rstrip('/') or mnt.startswith(h) for h in HIDDEN_MOUNTS):
            continue
        key = os.path.realpath(dev)
        if key in seen and len(seen[key][1]) <= len(mnt):
            continue                                         # btrfs subvolumes: keep shortest path
        seen[key] = (dev, mnt, fs)
    run = _letters_from_run()
    vols = []
    for key, (dev, mnt, fs) in seen.items():
        try:
            st = os.statvfs(mnt)
        except OSError:
            continue
        vols.append(Volume(dev=dev, mount=mnt, fs=fs, size=st.f_blocks * st.f_frsize,
                           free=st.f_bavail * st.f_frsize, ssd=is_ssd(dev), label=_label(dev),
                           letter=('C' if mnt == '/' else run.get(os.path.basename(key)))))
    used = {v.letter for v in vols if v.letter}
    nxt = (L for L in 'DEFGHIJKLMNOPQRSTUVWXYZ' if L not in used)
    for v in sorted(vols, key=lambda v: v.mount):
        if not v.letter:
            v.letter = next(nxt)
    vols.sort(key=lambda v: v.letter)
    return vols


def volume_of(path):
    """The Volume that contains path (longest mount prefix)."""
    best = None
    for v in volumes():
        m = v.mount.rstrip('/') + '/'
        if (path.rstrip('/') + '/').startswith(m) and (best is None or len(v.mount) > len(best.mount)):
            best = v
    return best


# ------------------------------------------------------------------------------ privileged helper
class HelperJob:
    """Runs the root helper (pkexec, polkit prompt) and streams its stdout lines to on_line in the GTK
    main loop.  control('pause'|'resume'|'stop') is sent on stdin; the helper acts on the child.
    In MOCK mode the helper is started without pkexec and with --mock (it then only simulates)."""

    def __init__(self, args, on_line, on_done):
        self.args = list(args)
        self.on_line = on_line
        self.on_done = on_done
        self.proc = None

    def start(self):
        if MOCK:
            argv = [sys.executable, HELPER, '--mock'] + self.args
            if not os.path.exists(HELPER):
                argv[1] = os.path.join(LIB, 'helper-dev.py')
        else:
            argv = ['pkexec', HELPER] + self.args
        try:
            self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True, bufsize=1)
        except OSError as e:
            GLib.idle_add(self.on_done, 127, str(e))
            return
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        for line in self.proc.stdout:
            GLib.idle_add(self.on_line, line.rstrip('\n'))
        rc = self.proc.wait()
        # pkexec: 126 = authorization dismissed, 127 = not authorized
        GLib.idle_add(self.on_done, rc, '')

    def control(self, word):
        try:
            self.proc.stdin.write(word + '\n')
            self.proc.stdin.flush()
        except (OSError, ValueError, AttributeError):
            pass


def run_helper_sync(args, timeout=600):
    """Blocking helper call (use from a worker thread).  Returns (rc, output)."""
    if MOCK:
        argv = [sys.executable, HELPER if os.path.exists(HELPER) else os.path.join(LIB, 'helper-dev.py'),
                '--mock'] + list(args)
    else:
        argv = ['pkexec', HELPER] + list(args)
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout + p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def launch(argv):
    try:
        subprocess.Popen(argv, start_new_session=True)
        return True
    except OSError:
        return False


def have(cmd):
    from shutil import which
    return which(cmd) is not None


def open_folder(path):
    for argv in (['ment2k-explorer', path], ['thunar', path], ['xdg-open', path]):
        if have(argv[0]) and launch(argv):
            return True
    return False


def open_text(path):
    for argv in (['ment2k-notepad', path], ['mousepad', path], ['xdg-open', path]):
        if have(argv[0]) and launch(argv):
            return True
    return False


def data_dir(app):
    d = os.path.join(GLib.get_user_data_dir(), 'ment2k', app)
    os.makedirs(d, exist_ok=True)
    return d


def _shell():
    """Explorer's own path table (C:\\Documents and Settings\\...); None without Explorer."""
    if '/usr/lib/ment2k-explorer' not in sys.path:
        sys.path.append('/usr/lib/ment2k-explorer')
    try:
        import shellns
        return shellns
    except Exception as e:
        print('st_common: no Windows paths:', e, file=sys.stderr)
        return None


def win(path):
    """Real path -> the path that Windows shows for it."""
    m = _shell()
    return m.to_win(path) if m and path else path


def unix(text):
    """Typed path, Windows or Linux -> real path. A bare name goes to the user's folder; '' stays ''."""
    text = text.strip()
    if not text or text.startswith('/'):
        return text
    if not re.search(r'[\\/:]', text):
        return os.path.join(HOME, text)
    m = _shell()
    return (m.from_win(text) if m else None) or text


def user_name():
    try:
        return pwd.getpwuid(UID).pw_name
    except KeyError:
        return str(UID)


# ------------------------------------------------------------------------------ widgets
def bold(text):
    lab = Gtk.Label(xalign=0)
    lab.set_markup('<b>%s</b>' % GLib.markup_escape_text(text))
    return lab


def wrap_label(text, width=50, xalign=0.0):
    lab = Gtk.Label(label=text, xalign=xalign)
    lab.set_line_wrap(True)
    lab.set_max_width_chars(width)
    lab.set_width_chars(width)
    return lab


class W2KProgress(Gtk.DrawingArea):
    """Win2K progress bar: sunken white-less well with navy blocks (8 px wide, 2 px gap)."""

    def __init__(self, height=15, blocks=True):
        super().__init__()
        self.frac = 0.0
        self.blocks = blocks
        self.set_size_request(-1, height)
        self.connect('draw', self._draw)

    def set_fraction(self, f):
        self.frac = max(0.0, min(1.0, f))
        self.queue_draw()

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cr.set_source_rgb(0xd4 / 255., 0xd0 / 255., 0xc8 / 255.)
        cr.paint()
        # 1px sunken edge (Win2K progress uses a thin client edge)
        cr.set_line_width(1)
        cr.set_source_rgb(0.5, 0.5, 0.5)
        cr.move_to(0.5, H - 0.5)
        cr.line_to(0.5, 0.5)
        cr.line_to(W - 0.5, 0.5)
        cr.stroke()
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(W - 0.5, 0.5)
        cr.line_to(W - 0.5, H - 0.5)
        cr.line_to(0.5, H - 0.5)
        cr.stroke()
        inner = W - 4
        fill = int(inner * self.frac)
        cr.set_source_rgb(0x0a / 255., 0x24 / 255., 0x6a / 255.)
        if self.blocks:
            bw, gap = max(6, int((H - 4) * 0.75)), 2
            x = 2
            while x < 2 + fill:
                cr.rectangle(x, 2, min(bw, 2 + fill - x), H - 4)
                x += bw + gap
        else:
            cr.rectangle(2, 2, fill, H - 4)
        cr.fill()
        return False


def close_only(win, help_button=False):
    """Win2K dialogs have only the Close (and maybe '?') caption button: drop minimize/maximize."""
    def realized(w):
        gw = w.get_window()
        if gw is not None:
            gw.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)
            gw.set_decorations(Gdk.WMDecoration.BORDER | Gdk.WMDecoration.TITLE | Gdk.WMDecoration.MENU)
    win.connect('realize', realized)


def dialog(parent, title, icon_name=None, modal=True):
    d = Gtk.Window(title=title)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    if parent is not None:
        d.set_transient_for(parent)
    d.set_modal(modal)
    d.set_resizable(False)
    d.set_skip_taskbar_hint(parent is not None)
    if icon_name:
        d.set_icon_list(window_icons(icon_name))
    close_only(d)
    d.set_position(Gtk.WindowPosition.CENTER_ON_PARENT if parent else Gtk.WindowPosition.CENTER)
    return d


def msgbox(parent, text, title, kind='info', buttons=('OK',), default=0):
    return w2kui.msgbox(parent, text, title, kind, buttons, default)


def button(label, cb=None, width=75):
    return w2kui.button(label, cb, width)


def button_row(*buttons, halign=Gtk.Align.END, spacing=6):
    row = Gtk.Box(spacing=spacing)
    row.set_halign(halign)
    for b in buttons:
        row.pack_start(b, False, False, 0)
    return row


def swatch(rgb, size=10):
    a = Gtk.DrawingArea()
    a.set_size_request(size, size)
    a.set_valign(Gtk.Align.CENTER)

    def draw(w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cr.set_source_rgb(0, 0, 0)
        cr.rectangle(0, 0, W, H)
        cr.fill()
        cr.set_source_rgb(*rgb)
        cr.rectangle(1, 1, W - 2, H - 2)
        cr.fill()
        return False
    a.connect('draw', draw)
    return a


CHECK_OFF, CHECK_ON, CHECK_PARTIAL = 0, 1, 2


def draw_checkbox(cr, x, y, state, enabled=True, size=13):
    """Win2K 13x13 check box: sunken 2px edge, white (grey if disabled/partial) well, black tick."""
    def line(c, x0, y0, x1, y1):
        cr.set_source_rgb(*c)
        cr.move_to(x0 + 0.5, y0 + 0.5)
        cr.line_to(x1 + 0.5, y1 + 0.5)
        cr.stroke()
    cr.save()
    cr.set_line_width(1)
    s = size - 1
    face = (0xd4 / 255., 0xd0 / 255., 0xc8 / 255.)
    cr.set_source_rgb(*((1, 1, 1) if enabled and state != CHECK_PARTIAL else face))
    cr.rectangle(x + 2, y + 2, size - 4, size - 4)
    cr.fill()
    line((0.5, 0.5, 0.5), x, y, x + s - 1, y)
    line((0.5, 0.5, 0.5), x, y, x, y + s - 1)
    line((0.25, 0.25, 0.25), x + 1, y + 1, x + s - 2, y + 1)
    line((0.25, 0.25, 0.25), x + 1, y + 1, x + 1, y + s - 2)
    line((1, 1, 1), x + s, y, x + s, y + s)
    line((1, 1, 1), x, y + s, x + s, y + s)
    line(face, x + s - 1, y + 1, x + s - 1, y + s - 1)
    line(face, x + 1, y + s - 1, x + s - 1, y + s - 1)
    if state != CHECK_OFF:
        c = (0, 0, 0) if enabled and state == CHECK_ON else (0.5, 0.5, 0.5)
        cr.set_source_rgb(*c)
        # the Win2K tick: 7 px wide, 3 px thick
        pts = [(3, 5), (4, 6), (5, 7), (6, 6), (7, 5), (8, 4), (9, 3)]
        for px, py in pts:
            cr.rectangle(x + px, y + py, 1, 3)
        cr.fill()
    cr.restore()


def init_app(name, title):
    GLib.set_prgname(name)
    GLib.set_application_name(title)
    w2kui.init_css()
    prov = Gtk.CssProvider()
    prov.load_from_data(b"""
    .st-white { background-color: #ffffff; }
    .st-header { background-color: #ffffff; border-bottom: 1px solid #808080;
                 box-shadow: 0 1px #ffffff; }
    .st-big { font-size: 13pt; }
    .st-flat button { min-height: 0; }
    """)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def autotest_hook():
    """MENT2K_SYSTOOLS_AUTOTEST=<python file>: exec'd in the main loop (tests drive the UI)."""
    path = os.environ.get('MENT2K_SYSTOOLS_AUTOTEST')
    if not path:
        return

    def run():
        code = open(path).read()
        exec(compile(code, path, 'exec'), {'Gtk': Gtk, 'GLib': GLib, 'os': os})
        return False
    GLib.timeout_add(int(os.environ.get('MENT2K_SYSTOOLS_AUTOTEST_DELAY', '1200')), run)


def quote(argv):
    return ' '.join(shlex.quote(a) for a in argv)


def tree_text_highlight(tv, col, text_renderer, text_col):
    """Win2K tree views highlight only the item's label (w2kui's version with a text column index)."""
    tv.get_style_context().add_class('w2k-tree')

    def func(c, cell, model, it, data):
        text = model[it][text_col] or ''
        if not tv.get_selection().iter_is_selected(it):
            cell.set_property('text', text)
            return
        focused = tv.has_focus()
        cell.set_property('markup', '<span background="%s" foreground="%s"> %s </span>' % (
            '#000080' if focused else '#d4d0c8', '#ffffff' if focused else '#000000',
            GLib.markup_escape_text(text)))
    col.set_cell_data_func(text_renderer, func)
    tv.connect('focus-in-event', lambda *_: tv.queue_draw())
    tv.connect('focus-out-event', lambda *_: tv.queue_draw())
