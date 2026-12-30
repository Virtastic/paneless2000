"""Shared base for paneless-cpl2: loads the apps/ framework (/usr/local/bin/paneless-cpl) as a module
so every cpl2 applet uses the same Sheet / button / group / sunken / list_view widgets and CSS,
and adds the safe system-change layer (dry-run aware) and the Win2K bitmap loader.

Environment (testing only):
  PANELESS_CPL          path of the apps/ paneless-cpl script (default /usr/local/bin/paneless-cpl)
  PANELESS_CPL2_SHARE   asset dir (default /usr/share/paneless/cpl2)
  PANELESS_CPL_DRYRUN=1 never change the system: every write is logged to stderr instead
"""
import importlib.machinery
import importlib.util
import os
import shlex
import subprocess
import sys

_path = os.environ.get('PANELESS_CPL', '/usr/local/bin/paneless-cpl')
_loader = importlib.machinery.SourceFileLoader('paneless_cpl', _path)
_spec = importlib.util.spec_from_loader('paneless_cpl', _loader)
cpl = importlib.util.module_from_spec(_spec)
sys.modules['paneless_cpl'] = cpl
_loader.exec_module(cpl)

import gi  # noqa: E402
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Pango  # noqa: E402  (paneless-cpl did require_version)
import cairo  # noqa: E402

SHARE = os.environ.get('PANELESS_CPL2_SHARE', '/usr/share/paneless/cpl2')
DRY = bool(os.environ.get('PANELESS_CPL_DRYRUN'))

# the framework's helpers, re-exported
Sheet, button, group, sunken, list_view, label, icon = cpl.Sheet, cpl.button, cpl.group, cpl.sunken, cpl.list_view, cpl.label, cpl.icon
spawn, run, read, message, xfq, xfq_list = cpl.spawn, cpl.run, cpl.read, cpl.message, cpl.xfq, cpl.xfq_list


def log(*a):
    print('[paneless-cpl2%s]' % (' dry-run' if DRY else ''), *a, file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------- system changes
def act(argv, root=False, timeout=120, input=None):
    """Run a command that changes the system. root=True goes through pkexec (polkit asks for
    the password itself; nothing is stored). Returns (rc, output)."""
    if root and os.geteuid() != 0:
        argv = ['pkexec'] + list(argv)
    if DRY:
        log('would run:', ' '.join(shlex.quote(a) for a in argv))
        return 0, ''
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, input=input)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


def run_live(argv, input='', timeout=60):
    """Run a command that changes the theme and keep painting meanwhile: a program that only waits sees the theme's name go and
    come back at once, and keeps its old colours. Clicks and keys wait."""
    try:
        p = subprocess.Popen(argv, stdin=subprocess.PIPE, text=True)
        p.stdin.write(input)
        p.stdin.close()
    except OSError as e:
        return log(argv[0], e)
    block, end = Gtk.Invisible(), GLib.get_monotonic_time() + timeout * 1000000
    block.show()
    block.grab_add()
    while p.poll() is None and GLib.get_monotonic_time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        GLib.usleep(10000)
    block.grab_remove()
    block.destroy()


def xset(channel, prop, typ, value):
    """xfconf write; typ 'bool' accepts Python bools. Lists become xfconf arrays."""
    if isinstance(value, bool):
        value = 'true' if value else 'false'
    if isinstance(value, (list, tuple)):
        argv = ['xfconf-query', '-c', channel, '-p', prop, '--create', '--force-array']
        for v in value:
            argv += ['-t', typ, '-s', str(v)]
    else:
        argv = ['xfconf-query', '-c', channel, '-p', prop, '--create', '-t', typ, '-s', str(value)]
    if DRY:
        log('would set', channel, prop, '=', value)
        return
    run(argv, 3)


def xbool(channel, prop, default=False):
    v = xfq(channel, prop, '')
    return default if v == '' else v.strip().lower() == 'true'


def xint(channel, prop, default=0):
    try:
        return int(float(xfq(channel, prop, str(default)).strip()))
    except ValueError:
        return default


def dry_spawn(cmd):
    """Hand-off to another program (opening a window is not a system change, but keep tests quiet)."""
    if DRY and os.environ.get('PANELESS_CPL_NOSPAWN'):
        log('would open:', cmd)
        return True
    return spawn(cmd)


# ----------------------------------------------------------------------------- Win2K bitmaps
def scale_factor():
    """Device scale for the Win2K bitmaps: GDK_SCALE if set, else the window scale the session
    sets through xsettings (Gdk/WindowScalingFactor). Reading GDK_SCALE alone gave 1 in the real
    session, so every bitmap was drawn 1x and blown up bilinear at 2x (hidpi2)."""
    try:
        env = int(os.environ.get('GDK_SCALE', '0'))
        if env > 0:
            return env
    except ValueError:
        pass
    try:
        scr = Gdk.Screen.get_default()
        return max(1, scr.get_monitor_scale_factor(0)) if scr else 1
    except Exception:
        return 1


_pix = {}


def pixbuf(name, folder='img', sf=1):
    """Original Win2K bitmap as a pixbuf. sf=1 (default): the 1x bitmap, for window icons and
    list/icon views; sf>=2: the @2 file (nearest-neighbour double), or the 1x bitmap doubled
    nearest-neighbour when there is no @2 file."""
    key = (name, folder, sf)
    if key not in _pix:
        base = os.path.join(SHARE, folder, name)
        pb = None
        try:
            if sf >= 2 and os.path.exists(base + '@2.png'):
                pb = GdkPixbuf.Pixbuf.new_from_file(base + '@2.png')
            else:
                pb = GdkPixbuf.Pixbuf.new_from_file(base + '.png')
                if sf >= 2:
                    pb = pb.scale_simple(pb.get_width() * sf, pb.get_height() * sf, GdkPixbuf.InterpType.NEAREST)
        except GLib.Error:
            pb = None
        _pix[key] = pb
    return _pix[key]


def surface(name, folder='img'):
    """The bitmap as a cairo surface at device resolution (crisp at 2x)."""
    sf = scale_factor()
    pb = pixbuf(name, folder, sf)
    if pb is None:
        return None
    return Gdk.cairo_surface_create_from_pixbuf(pb, sf, None)


def image(name, folder='img'):
    s = surface(name, folder)
    if s is None:
        return Gtk.Image()
    return Gtk.Image.new_from_surface(s)


def win_icon(name, size=32):
    """Original Win2K icon from the applet binaries (ico/<module>-<id>-<size>), else theme icon."""
    if os.path.exists(os.path.join(SHARE, 'ico', '%s-%d.png' % (name, size))):
        return image('%s-%d' % (name, size), 'ico')
    return icon(name, size)


def paint(cr, name, x, y, folder='img'):
    """Paint a bitmap at logical x,y (1x coordinates)."""
    s = surface(name, folder)
    if s is not None:
        cr.set_source_surface(s, x, y)
        cr.paint()


def logical_size(name, folder='img'):
    pb = pixbuf(name, folder)
    if pb is None:
        return 0, 0
    return pb.get_width(), pb.get_height()


# ----------------------------------------------------------------------------- 3D edges (Win2K)
from paneless_scheme import color  # noqa: E402

FACE, SHADOW, DKSHADOW, LIGHT, HILIGHT = [color(n, 255) for n in (
    'ButtonFace', 'ButtonShadow', 'ButtonDkShadow', 'ButtonLight', 'ButtonHilight')]
SELBG, WINDOW = color('Hilight', 255), color('Window', 255)
TEXT, SELTEXT, WINTEXT, GRAY = [color(n, 255) for n in ('ButtonText', 'HilightText', 'WindowText', 'GrayText')]


def rgb(cr, c):
    cr.set_source_rgb(c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)


def fill(cr, x, y, w, h, c):
    rgb(cr, c)
    cr.rectangle(x, y, w, h)
    cr.fill()


def edge(cr, x, y, w, h, kind='sunken'):
    """Win2K DrawEdge: 'sunken' (EDGE_SUNKEN, client edge), 'raised' (button), 'etched', 'thin' (static)."""
    pairs = {'sunken': ((SHADOW, HILIGHT), (DKSHADOW, LIGHT)),
             'raised': ((LIGHT, DKSHADOW), (HILIGHT, SHADOW)),
             'etched': ((SHADOW, HILIGHT), (HILIGHT, SHADOW)),
             'thin': ((SHADOW, HILIGHT),),
             'pressed': ((DKSHADOW, HILIGHT), (SHADOW, LIGHT))}[kind]
    for i, (tl, br) in enumerate(pairs):
        fill(cr, x + i, y + i, w - 2 * i, 1, tl)
        fill(cr, x + i, y + i, 1, h - 2 * i, tl)
        fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, br)
        fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, br)


def hide_page(sheet, page, name):
    """Group Policy (gpedit.msc) can take a page out of a sheet: it is built as ever, but it has no tab"""
    import paneless_policy
    box = next((b for b in sheet.notebook.get_children() if page is b or page.is_ancestor(b)), None)
    if box is not None and paneless_policy.on(name):
        Gtk.Widget.hide(box)                 # a DlgPage has a hide() of its own
        box.set_no_show_all(True)


def pick_tab(sheet, arg):
    """Open on a tab given as 0-based index or title."""
    if arg is None or arg == '':
        return
    n = sheet.notebook.get_n_pages()
    if str(arg).isdigit():
        sheet.notebook.set_current_page(min(int(arg), n - 1))
        return
    for i in range(n):
        lab = sheet.notebook.get_tab_label_text(sheet.notebook.get_nth_page(i)) or ''
        if lab.lower().replace(' ', '') == str(arg).lower().replace(' ', ''):
            sheet.notebook.set_current_page(i)


def no_aa(cr):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    return cr
