# MENT2K shell2 - Windows 2000 Search Assistant: the "Search Results" Explorer window
# (Start > Search > For Files or Folders..., Win+F, F3, Explorer's Search button).
#
#   ment2k-search [FOLDER] [--named PATTERN] [--containing TEXT] [--now] | --computers [NAME]
#
# The window is drawn with explorer/'s chrome (rebar, Standard Buttons, Address bar, status bar)
# when /usr/lib/ment2k-explorer is installed, so it is the same window as Explorer's; the left
# "Search" explorer bar and the results list are ours.  explorer/ exposes no embeddable pane API
# yet, so this runs as its own process (single instance per FOLDER is not enforced, like Win2K).
import os
import re
import sys
import time
import calendar
import queue
import socket
import subprocess
import threading
from gi.repository import GObject

from w2kui import (Gtk, Gdk, GLib, Gio, Pango, button, label, sunken, message, Bitmap, FolderOptions,
                   explorer_modules, have, spawn, fmt_kb, fmt_date, win_path, type_name, link_label,
                   bitmap_surface, no_min_max)
import searchengine as se
sys.path.append('/usr/lib/ment2k')
import w2kclip                              # the real clips of shell32.dll

EXM = explorer_modules()
if EXM:
    chrome, D, ns = EXM
else:
    chrome = D = ns = None

from ment2k_scheme import color  # noqa: E402

FACE, WINDOW, TEXT, SEL = color('ButtonFace'), color('Window'), color('WindowText'), color('Hilight')
CSS = b"""
.ment2k-search menubar { padding: 0 0 0 1px; margin: 0; border: none; background: #d4d0c8; min-height: 22px; box-shadow: none; }
.ment2k-search menubar > menuitem { padding: 3px 8px; margin: 0; min-height: 14px; }
.ment2k-address, .ment2k-address:focus { border: none; box-shadow: none; background: #ffffff; padding: 2px 0 0 1px;
    margin: 0; min-height: 16px; outline: none; }
.ment2k-search label.ment2k-plain { padding: 0; }
.ment2k-search paned { padding: 0; margin: 0; }
.ment2k-search paned > separator { min-width: 4px; margin: 0; padding: 0; background-image: none; border-image: none; border: none; box-shadow: none; -gtk-icon-source: none; background-color: #d4d0c8; }
.ment2k-search-pane label, .ment2k-search-pane entry, .ment2k-search-pane button, .ment2k-search-pane cellview { font-family: "MENT2K MS Shell Dlg", Tahoma; font-size: 8pt; }
.ment2k-search-pane button.ment2k-button { padding-bottom: 2px; }
.ment2k-search-pane, .ment2k-search-pane viewport { background-color: #ffffff; }
.ment2k-search-frame { background-color: #d4d0c8; border: 1px solid; border-color: #808080 #ffffff #ffffff #808080;
  box-shadow: inset -1px -1px #808080; padding: 0 1px 1px 0; }
.ment2k-search-pane entry { min-height: 15px; padding-top: 1px; padding-bottom: 1px; }
/* there is no bold Microsoft Sans Serif: Windows draws every letter twice, 1 px apart */
.ment2k-search-pane label.ment2k-search-title { font-weight: normal; letter-spacing: 1px; text-shadow: 1px 0 #000000; }
.ment2k-banner-title { font-family: Verdana, Tahoma, sans-serif; font-weight: bold; font-size: 12pt; }
.ment2k-optbox-head label { color: #ffffff; }
treeview.ment2k-results { background-color: #ffffff; }
treeview.ment2k-results:selected { background-color: #0a246a; color: #ffffff; }
.ment2k-results-msg { background-color: #ffffff; }
"""

LOOK_IN = [('mydocs', 'My Documents', 'folder-documents'), ('desktop', 'Desktop', 'user-desktop'),
           ('mycomputer', 'My Computer', 'computer'), ('c', 'Local Harddrives (C:)', 'drive-harddisk'),
           ('browse', 'Browse...', None)]
TYPES = [('', 'All Files and Folders'), ('folder', 'File Folder'), ('text/plain', 'Text Document'),
         ('image/', 'Images'), ('audio/', 'Sound files'), ('video/', 'Video files'),
         ('application/pdf', 'PDF Document'), ('application/x-executable', 'Application'),
         ('application/vnd.oasis.opendocument.text', 'OpenDocument Text'),
         ('application/msword', 'Microsoft Word Document'), ('text/html', 'HTML Document'),
         ('application/zip', 'Compressed (zipped) Folder')]


def docs_dir():
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser('~')


def desktop_dir():
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')


def local_roots():
    """'My Computer' = C: plus mounted local disks (removable drives included)."""
    roots = ['/']
    for m in Gio.VolumeMonitor.get().get_mounts():
        r = m.get_root().get_path()
        if r and r != '/' and not r.startswith(('/proc', '/sys', '/run/user')):
            roots.append(r)
    return roots


def index_enabled():
    """The 'Indexing Service' is plocate's daily index of all file names: on while its timer is enabled."""
    return bool(se._which('plocate')) and os.path.islink(
        '/etc/systemd/system/timers.target.wants/plocate-updatedb.timer')


def band(cr, W, H):
    """A raised explorer-bar band: white above and at the left, grey below and at the right."""
    cr.set_source_rgb(*FACE)
    cr.paint()
    for rgb, rects in (((1, 1, 1), ((0, 0, W, 1), (0, 0, 1, H - 1))),
                       ((0.502, 0.502, 0.502), ((0, H - 1, W, 1),))):
        cr.set_source_rgb(*rgb)
        for r in rects:
            cr.rectangle(*r)
        cr.fill()


class BoldTitle(Gtk.DrawingArea):
    """Bold 8 point MS Shell Dlg as GDK makes it: the font has no bold letters, so every letter is drawn twice, 1 px apart, and takes 1 px more."""

    def __init__(self):
        super().__init__()
        self.text = ''
        self.connect('draw', self.draw)

    def set_title(self, text):
        self.text = text
        self.set_size_request(sum(w for _l, w in self.letters()), 13)
        acc = self.get_accessible()
        if acc:
            acc.set_name(text)
        self.queue_draw()

    def letters(self):
        fd = Pango.FontDescription('MENT2K MS Shell Dlg 8')
        for c in self.text:
            lo = self.create_pango_layout(c)
            lo.set_font_description(fd)
            yield lo, lo.get_pixel_size()[0] + 1

    def draw(self, w, cr):
        from gi.repository import PangoCairo
        Gdk.cairo_set_source_rgba(cr, self.get_style_context().get_color(self.get_state_flags()))
        x = 0
        for lo, adv in self.letters():
            for dx in (0, 1):
                cr.move_to(x + dx, 0)
                PangoCairo.show_layout(cr, lo)
            x += adv
        return True


class PaneHeader(Gtk.DrawingArea):
    """'Search' explorer-bar caption with the flat X close button (same as Explorer's)."""

    def __init__(self, title, on_close):
        super().__init__()
        self.title, self.on_close = title, on_close
        self.set_size_request(-1, 22)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.hot = self.down = False
        self.connect('draw', self._draw)
        self.connect('button-press-event', lambda w, e: self._set(down=self.hot) or True)
        self.connect('button-release-event', self._release)
        self.connect('motion-notify-event', lambda w, e: self._set(hot=self._in(e)))
        self.connect('leave-notify-event', lambda *a: self._set(hot=False))

    def _x(self):
        return self.get_allocated_width() - 19, 4, 16, 14

    def _in(self, e):
        x, y, w, h = self._x()
        return x <= e.x < x + w and y <= e.y < y + h

    def _set(self, hot=None, down=None):
        if hot is not None:
            self.hot = hot
        if down is not None:
            self.down = down
        self.queue_draw()

    def _release(self, w, e):
        if self.down:
            self.down = False
            self.queue_draw()
            if self.hot:
                self.on_close()
        return True

    def _draw(self, w, cr):
        band(cr, self.get_allocated_width(), self.get_allocated_height())
        lo = self.create_pango_layout(self.title)
        cr.set_source_rgb(0, 0, 0)
        cr.move_to(7, 4)
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lo)
        x, y, ww, hh = self._x()
        if D is not None:
            if self.down:
                D.sunken_thin(cr, x, y, ww, hh)
            elif self.hot:
                D.raised_thin(cr, x, y, ww, hh)
        o = 1 if self.down else 0
        cr.set_source_rgb(0, 0, 0)
        for i in range(7):
            for dx in (0, 1):
                cr.rectangle(x + 4 + i + dx + o, y + 3 + i + o, 1, 1)
                cr.rectangle(x + 10 - i + dx + o, y + 3 + i + o, 1, 1)
        cr.fill()
        return False


class Rule(Gtk.DrawingArea):
    """<hr> on the white page: a line in the button-face colour."""
    def __init__(self, height=1):
        super().__init__()
        self.set_size_request(-1, height)
        self.connect('draw', lambda w, cr: (cr.set_source_rgb(*FACE), cr.paint()) and False)


class PaneButton(Gtk.DrawingArea):
    """Flat button of the pane's toolbar (16x16 picture, optional text): raised under the pointer."""

    def __init__(self, bmp, text, tip, cb):
        super().__init__()
        self.bmp, self.cb = bmp, cb
        self.lay = self.create_pango_layout(text) if text else None
        self.set_size_request(24 + (self.lay.get_pixel_size()[0] + 7 if text else 0), 22)
        self.set_tooltip_text(tip)
        self.get_accessible().set_name(text or tip)
        self.hot = self.down = False
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw', self._draw)
        for sig, st in (('enter-notify-event', {'hot': True}), ('leave-notify-event', {'hot': False}),
                        ('button-press-event', {'down': True})):
            self.connect(sig, lambda w, e, st=st: (self.__dict__.update(st), self.queue_draw()) and True)
        self.connect('button-release-event', self._release)

    def _release(self, w, e):
        go, self.down = self.down and self.hot, False
        self.queue_draw()
        if go:
            self.cb()
        return True

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        o = 1 if self.down and self.hot else 0
        if self.hot and D is not None:
            (D.sunken_thin if o else D.raised_thin)(cr, 0, 0, W, H)
        surf = bitmap_surface(self.bmp, self.get_scale_factor())
        if surf is not None:
            cr.set_source_surface(surf, 4 + o, 3 + o)
            cr.paint()
        if self.lay:
            from gi.repository import PangoCairo
            cr.set_source_rgb(0, 0, 0)
            cr.move_to(23 + o, (H - self.lay.get_pixel_size()[1]) // 2 + o)
            PangoCairo.show_layout(cr, self.lay)
        return False


class Banner(Gtk.DrawingArea):
    """Right pane web-view header: search art, 'Search Results' (bold), blue rule, hint text."""
    H = 127

    def __init__(self):
        super().__init__()
        self.set_size_request(-1, self.H)
        self.hint = ''
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        from gi.repository import PangoCairo
        W = w.get_allocated_width()
        cr.set_source_rgb(*WINDOW)
        cr.paint()
        s = bitmap_surface('search-banner', w.get_scale_factor())
        if s:
            cr.set_source_surface(s, 0, 0)
            cr.paint()
        if D is not None:
            D.draw_title(cr, D.title_layout(w, 'Search Results')[0], 12, 50)
        cr.set_source_rgb(0x66 / 255., 0x99 / 255., 0xcc / 255.)
        cr.rectangle(0, 74, 160, 2)
        cr.fill()
        if self.hint:
            lo = w.create_pango_layout(self.hint)
            lo.set_width(min(110, max(40, W - 175)) * Pango.SCALE)
            lo.set_wrap(Pango.WrapMode.WORD)
            cr.set_source_rgb(*TEXT)
            cr.move_to(175, 14)
            PangoCairo.show_layout(cr, lo)
        return False


# =============================================================================================
class IndexingSettings(Gtk.Dialog):
    """Win2K 'Indexing Service Settings' (shell32 dialog 1110: 325x118 dialog units, original wording).
    Yes / No switch the timer that refreshes plocate's index; systemd asks for the administrator
    password.  Turned off, searches read the disk itself."""
    TIMER = 'plocate-updatedb.timer'

    def __init__(self, parent):
        super().__init__(title='Indexing Service Settings', transient_for=parent, modal=True)
        self.set_resizable(False)
        no_min_max(self)
        self.on = index_enabled()
        f = Gtk.Fixed()
        f.set_size_request(488, 192)

        def put(w, x, y, cx, cy):              # dialog units -> pixels, Tahoma 8: 6x13 base
            w.set_size_request(round(cx * 1.5), round(cy * 1.625))
            f.put(w, round(x * 1.5), round(y * 1.625))
            return w

        def text(t, cx):
            # break the lines here: a wrapping GtkLabel would make the dialog taller
            lay = self.create_pango_layout(t)
            lay.set_width(round(cx * 1.5) * Pango.SCALE)
            raw = t.encode()
            lb = label('\n'.join(raw[ln.start_index:ln.start_index + ln.length].decode().rstrip()
                                 for ln in lay.get_lines_readonly()))
            lb.set_valign(Gtk.Align.START)
            return lb
        put(text('When Indexing Service is enabled, the files on your computer are indexed and maintained so you '
                 'can perform faster searches.  Indexing Service also provides greater search capabilities.  '
                 'For more information, click Help.', 243), 7, 7, 243, 32)
        ready = os.path.exists('/var/lib/plocate/plocate.db')
        put(text('Status: ' + ('Indexing Service is currently disabled.' if not self.on else
                               'Indexing Service has finished building an index of all the files on your local '
                               'hard disks and is monitoring changes' if ready else
                               'Indexing Service is currently building an index of files on your local drives.'),
                 241), 7, 39, 241, 21)
        fr = Gtk.Frame(label='Do you want to enable Indexing Service?')
        fr.get_style_context().add_class('ment2k-group')
        put(fr, 7, 63, 242, 48)
        self.yes = Gtk.RadioButton.new_with_mnemonic(
            None, '_Yes, enable Indexing Service and run when my computer is idle.')
        self.no = Gtk.RadioButton.new_with_mnemonic_from_widget(self.yes, '_No, do not enable Indexing Service')
        put(self.yes, 13, 78, 230, 14)
        put(self.no, 13, 93, 149, 14)
        (self.yes if self.on else self.no).set_active(True)
        self.b_ok = put(button('OK', self.accept), 258, 7, 60, 14)
        put(button('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL)), 258, 24, 60, 14)
        put(button('_Advanced', self.advanced), 258, 41, 60, 14)
        put(button('_Help', parent.search_help), 258, 62, 60, 14)
        area = self.get_content_area()
        area.set_border_width(0)
        area.pack_start(f, False, False, 0)
        if not se._which('plocate'):
            self.yes.set_sensitive(False)
        self.b_ok.set_can_default(True)
        self.show_all()
        self.get_action_area().get_parent().hide()
        self.b_ok.grab_default()
        self.b_ok.grab_focus()

    def accept(self):
        want = self.yes.get_active()
        if want == self.on:
            self.response(Gtk.ResponseType.OK)
            return
        self.set_sensitive(False)
        try:
            p = Gio.Subprocess.new(['systemctl', 'enable' if want else 'disable', '--now', self.TIMER],
                                   Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_PIPE)
        except GLib.Error as e:
            self.failed(e.message)
            return

        def done(proc, res):
            try:
                _, _, err = proc.communicate_utf8_finish(res)
            except GLib.Error as e:
                err = e.message
            if index_enabled() == want:
                self.response(Gtk.ResponseType.OK)
            else:
                self.failed(err)
        p.communicate_utf8_async(None, None, done)

    def failed(self, err):
        self.set_sensitive(True)
        message(self, 'The Indexing Service setting could not be changed.\n\n%s' % (err or '').strip(),
                Gtk.MessageType.WARNING, 'Indexing Service Settings')

    def advanced(self):
        spawn(['compmgmt'] if have('compmgmt') else ['ment2k-cpl', 'compmgmt'])

    def run_dialog(self):
        self.run()
        self.destroy()


class ComputerSearch(threading.Thread):
    """Computers whose name has these letters: those that announce themselves (GVfs), and the one that answers to exactly this name.
    Looks like searchengine.Searcher from outside."""
    def __init__(self, name):
        super().__init__(daemon=True)
        self.name_, self.results, self.done, self.current, self.off = name, queue.Queue(), False, 'network', Gio.Cancellable()

    def cancel(self):
        self.off.cancel()

    def run(self):
        want = self.name_.strip().lstrip('\\').lower()
        seen = set()

        def found(name, uri):
            if name.upper() not in seen and not self.off.is_cancelled():
                seen.add(name.upper())
                self.results.put([(name, uri)])
        try:
            en = Gio.File.new_for_uri('network:///').enumerate_children('standard::*', 0, self.off)
            for info in en:
                uri = info.get_attribute_string('standard::target-uri') or ''
                if uri.startswith('smb://') and want.replace('*', '') in info.get_display_name().lower():
                    found(info.get_display_name(), uri)
        except GLib.Error:
            pass
        try:                                                     # GVfs forgets computers when one of several connections ends
            out = subprocess.run(['avahi-browse', '-rtpk', '_smb._tcp'], capture_output=True, text=True, timeout=8).stdout
        except (OSError, subprocess.SubprocessError):
            out = ''
        for f in (line.split(';') for line in out.splitlines()):
            if f[0] == '=' and len(f) > 8 and f[8] == '445' and re.fullmatch(r'[A-Za-z0-9.-]+', f[6]):
                name = re.sub(r'\\(\d{3})', lambda m: chr(int(m.group(1)) & 127), f[3]).replace('\\', '')
                if want.replace('*', '') in name.lower():
                    found(name, 'smb://%s/' % f[6])
        if want and re.fullmatch(r'[a-z0-9][a-z0-9.-]*|[0-9a-f:]*:[0-9a-f:]*', want):
            for host in (want,) if '.' in want or ':' in want else (want, want + '.local'):
                try:                                             # it is there when it speaks to other Windows computers
                    socket.create_connection((host, 445), 4).close()
                except OSError:
                    continue
                found(want.upper(), 'smb://%s/' % ('[%s]' % host if ':' in host else host))
                break
        self.done = True


class SearchWindow(Gtk.Window):
    mode = 'files'
    rest = []

    def __init__(self, start_dir=None, named='', containing='', now=False, computer=None):
        super().__init__(title='Search Results')
        self.get_style_context().add_class('ment2k-search')
        self.set_icon_name('system-search')
        self.set_default_size(766, 519)
        self.fo = FolderOptions()
        self.searcher = None
        self.timer = 0
        self.custom_dirs = []
        self.accel = Gtk.AccelGroup()
        self.add_accel_group(self.accel)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)
        self.status = None
        root.pack_start(self.build_rebar(), False, False, 0)

        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_wide_handle(False)
        root.pack_start(self.paned, True, True, 0)
        self.pane = self.build_pane()
        self.paned.pack1(self.pane, False, False)
        self.paned.pack2(self.build_results(), True, False)
        self.paned.set_position(251)

        if chrome:
            self.status = chrome.StatusBar()
            self.status.set_fixed_simple('0 object(s)')      # one part, until something is found (refs/gbg-search)
        else:
            self.status = Gtk.Statusbar()
        root.pack_start(self.status, False, False, 0)
        self.connect('key-press-event', self.on_key)
        self.connect('destroy', lambda *a: self.stop())
        self.show_all()
        self.opt_body.hide()
        for k in self.sub:
            self.sub[k].hide()
        self.set_mode('files')
        self.set_look_in(start_dir)
        if os.environ.get('MENT2K_SEARCH_OPTIONS'):
            self.toggle_options()
        if named:
            self.e_named.set_text(named)
        if containing:
            self.e_text.set_text(containing)
        self.b_now.grab_default()
        self.e_named.grab_focus()
        if chrome:
            self.address.entry.select_region(0, 0)
        self.set_status('0 object(s)')
        if computer is not None:
            self.search_computers()
            self.e_comp.set_text(computer)
            now = now or bool(computer)
        if now:
            GLib.idle_add(self.search_now)

    # ------------------------------------------------------------------ chrome
    def build_rebar(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        mb = self.build_menubar()
        if not chrome:
            box.pack_start(mb, False, False, 0)
            tb = Gtk.Toolbar()
            for icon, text, cb in (('go-previous', 'Back', None), ('go-next', None, None), ('go-up', None, None),
                                   ('system-search', 'Search', self.toggle_pane), ('folder', 'Folders', None),
                                   ('document-open-recent', 'History', None)):
                b = Gtk.ToolButton(icon_name=icon, label=text)
                b.set_sensitive(cb is not None)
                if cb:
                    b.connect('clicked', lambda *a, c=cb: c())
                tb.insert(b, -1)
            box.pack_start(tb, False, False, 0)
            return box

        def face(**kw):
            b = Gtk.Box(**kw)
            b.connect('draw', lambda w, cr: (cr.set_source_rgb(*FACE), cr.paint()) and False)
            return b
        rebar = face(orientation=Gtk.Orientation.VERTICAL)
        rebar.pack_start(chrome.Etched(), False, False, 0)
        band = face()
        band.pack_start(chrome.Grip(), False, False, 0)
        band.pack_start(mb, True, True, 0)
        band.pack_start(chrome.Etched(vertical=True), False, False, 0)
        self.throbber = chrome.Throbber()
        band.pack_start(self.throbber, False, False, 0)
        rebar.pack_start(band, False, False, 0)
        rebar.pack_start(chrome.Etched(), False, False, 0)
        tb = face()
        tb.pack_start(chrome.Grip(), False, False, 0)
        tb.pack_start(chrome.Spacer(2), False, False, 0)
        self.tb = {}

        def add(key, *a, **kw):
            b = chrome.TbButton(*a, **kw)
            b.connect('status-text', lambda b, t: self.status and self.status.set_simple(t or None))
            tb.pack_start(b, False, False, 0)
            self.tb[key] = b
            return b
        add('back', 'back', 'Back', tip='Back', split=True).set_sensitive_(False)
        add('fwd', 'forward', None, tip='Forward', split=True).set_sensitive_(False)
        add('up', 'up', None, tip='Up').set_sensitive_(False)
        tb.pack_start(chrome.TbSeparator(), False, False, 0)
        s = add('search', 'search', 'Search', tip='Search', toggle=True)
        s.set_checked(True)
        s.connect('clicked', lambda b: self.toggle_pane())
        add('folders', 'folders', 'Folders', tip='Folders', dx=-1).connect('clicked', lambda b: self.open_explorer(True))
        add('history', 'history', 'History', tip='History', dw=-2).set_sensitive_(False)
        tb.pack_start(chrome.TbSeparator(7), False, False, 0)
        add('moveto', 'moveto', None, tip='Move To').set_sensitive_(False)
        add('copyto', 'copyto', None, tip='Copy To', dw=-1).set_sensitive_(False)
        add('delete', 'delete', None, tip='Delete').connect('clicked', lambda b: self.delete_selected())
        add('undo', 'undo', None, tip='Undo').set_sensitive_(False)
        tb.pack_start(chrome.TbSeparator(7), False, False, 0)
        add('views', 'views', None, tip='Views', arrow=True).set_sensitive_(False)
        rebar.pack_start(tb, False, False, 0)
        rebar.pack_start(chrome.Etched(), False, False, 0)
        ab = face()
        ab.pack_start(chrome.Grip(), False, False, 0)
        self.address = chrome.AddressBar()
        self.address.entry.set_text('Search Results')
        self.address.iconw.connect_after('draw', self._addr_icon)
        self.address.connect('go-text', lambda a, t: t.strip() and t.strip() != 'Search Results'
                             and spawn(['ment2k-explorer', t.strip()]))
        self.address.connect('navigate', lambda a, u: spawn(['ment2k-explorer', u]))
        ab.pack_start(self.address, True, True, 0)
        rebar.pack_start(ab, False, False, 0)
        rebar.pack_start(chrome.Etched(), False, False, 0)
        for b in (band, tb, ab):
            b.set_margin_end(2)
        rebar.connect_after('draw', lambda w, cr: D.etched_v(cr, w.get_allocated_width() - 2, 0,
                                                              w.get_allocated_height()) and False)
        box.pack_start(rebar, False, False, 0)
        gap = face()
        gap.set_size_request(-1, 3)
        box.pack_start(gap, False, False, 0)
        self.selfreplace_tb = tb
        self.update_tb()
        return box

    def _addr_icon(self, w, cr):
        s = bitmap_surface('search-files-16', w.get_scale_factor())
        if s:
            cr.set_source_surface(s, 1, 1)
            cr.paint()
        return False

    def _mi(self, menu, text, cb=None, accel=None, sensitive=True, check=None, help=''):
        mi = Gtk.CheckMenuItem.new_with_mnemonic(text) if check is not None else Gtk.MenuItem.new_with_mnemonic(text)
        if check is not None:
            mi.set_active(check)
        if cb:
            mi.connect('activate', lambda m: cb())
        if accel:
            k, m = Gtk.accelerator_parse(accel)
            mi.add_accelerator('activate', self.accel, k, m, Gtk.AccelFlags.VISIBLE)
        if help:
            mi.connect('select', lambda m: self.status and hasattr(self.status, 'set_simple')
                       and self.status.set_simple(help))
            mi.connect('deselect', lambda m: self.status and hasattr(self.status, 'set_simple')
                       and self.status.set_simple(None))
        mi.set_sensitive(sensitive)
        menu.append(mi)
        return mi

    def build_menubar(self):
        mb = Gtk.MenuBar()
        for title, fill in (('_File', self.fill_file), ('_Edit', self.fill_edit), ('_View', self.fill_view),
                            ('F_avorites', self.fill_fav), ('_Tools', self.fill_tools), ('_Help', self.fill_help)):
            mi = Gtk.MenuItem.new_with_mnemonic(title)
            m = Gtk.Menu()
            m.set_accel_group(self.accel)
            mi.set_submenu(m)
            fill(m)
            m.show_all()
            mb.append(mi)
        return mb

    def fill_file(self, m):
        self._mi(m, '_Open', self.open_selected, help='Opens the selected items.')
        self._mi(m, 'Open Containing _Folder', self.open_folder, help='Opens the folder that contains the item.')
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_Save Search...', None, sensitive=False)
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_Delete', self.delete_selected, help='Deletes the selected items.')
        self._mi(m, 'P_roperties', self.properties, help='Displays the properties of the selected items.')
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_Close', self.destroy, help='Closes the window.')

    def fill_edit(self, m):
        self._mi(m, '_Copy', self.copy_selected, '<Control>c', help='Copies the selected items to the Clipboard.')
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, 'Select _All', lambda: self.tv.get_selection().select_all(), '<Control>a',
                 help='Selects all items in the window.')
        self._mi(m, '_Invert Selection', self.invert_selection, help='Reverses which items are selected.')

    def fill_view(self, m):
        eb = Gtk.MenuItem.new_with_mnemonic('_Explorer Bar')
        sub = Gtk.Menu()
        eb.set_submenu(sub)
        self._mi(sub, '_Search', self.toggle_pane, '<Control>e', help='Shows the Search bar.')
        m.append(eb)
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_Refresh', self.search_now, 'F5', help='Refreshes the contents of the current page.')

    def fill_fav(self, m):
        self._mi(m, '_Add to Favorites...', None, sensitive=False)
        self._mi(m, '_Organize Favorites...', lambda: spawn(['ment2k-cpl2', 'organizefavorites']))

    def fill_tools(self, m):
        self._mi(m, 'Map _Network Drive...', lambda: spawn(['ment2k-cpl2', 'mapdrive']))
        self._mi(m, '_Disconnect Network Drive...', lambda: spawn(['ment2k-cpl2', 'disconnectdrive']))
        self._mi(m, '_Synchronize...', lambda: spawn(['ment2k-cpl2', 'sync']))
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, 'Folder _Options...', lambda: spawn(['ment2k-folderoptions']),
                 help='Enables you to change settings.')

    def fill_help(self, m):
        self._mi(m, '_Help Topics', lambda: spawn(['ment2k-help']) if have('ment2k-help') else None)
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_About Windows', lambda: spawn(['winver']),
                 help='Displays program information, version number and copyright.')

    def update_tb(self):
        if getattr(self, 'tb', None):
            self.tb['delete'].set_sensitive_(bool(getattr(self, 'tv', None) and
                                                  self.tv.get_selection().count_selected_rows()))

    # ------------------------------------------------------------------ Search pane
    def build_pane(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class('ment2k-search-frame')
        outer.pack_start(PaneHeader('Search', self.toggle_pane), False, False, 0)
        # fixed toolbar: New | Help on searching (shell32's own tooltips)
        tr = Gtk.Box(spacing=0)
        tr.connect('draw', lambda w, cr: band(cr, w.get_allocated_width(), w.get_allocated_height()))
        tr.set_size_request(-1, 26)
        for n, w in enumerate((PaneButton('search-new-16', 'New', 'Clear the current search and start over',
                                          self.new_search),
                               None,
                               PaneButton('search-help-16', None, 'Help on searching', self.search_help))):
            if w is None:
                w = Gtk.DrawingArea()
                w.set_size_request(2, 18)
                w.connect('draw', lambda w, cr: [(cr.set_source_rgb(c, c, c), cr.rectangle(x, 0, 1, 18), cr.fill())
                                                 for x, c in ((0, 0.502), (1, 1))] and False)
            w.set_valign(Gtk.Align.CENTER)
            w.set_margin_start(4 if n == 0 else 5 if n == 2 else 2)
            tr.pack_start(w, False, False, 0)
        outer.pack_start(tr, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.get_style_context().add_class('ment2k-search-pane')
        outer.pack_start(sw, True, True, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        v.set_margin_start(12)
        v.set_margin_end(11)
        sw.add(v)
        # title
        th = Gtk.Box(spacing=8)
        th.set_margin_top(6)
        self.glass = w2kclip.Clip('find-files', play=False)      # moves while the search runs (shell32 dialog 1105)
        self.glass.set_valign(Gtk.Align.CENTER)
        th.pack_start(self.glass, False, False, 0)
        tl = self.title_label = BoldTitle()
        tl.set_title('Search for Files and Folders')
        tl.set_margin_start(1)
        th.pack_start(tl, False, False, 0)
        v.pack_start(th, False, False, 0)
        e2 = Rule(2)
        e2.set_margin_top(4)
        v.pack_start(e2, False, False, 0)

        self.files_box, self.comp_box = (Gtk.Box(orientation=Gtk.Orientation.VERTICAL) for _ in range(2))
        v.pack_start(self.files_box, False, False, 0)
        v.pack_start(self.comp_box, False, False, 0)

        def field(text, widget, top=7, gap=4, v=self.files_box):
            l = Gtk.Label(xalign=0)
            l.set_text_with_mnemonic(text)
            l.set_mnemonic_widget(widget)
            l.set_margin_top(top)
            v.pack_start(l, False, False, 0)
            widget.set_margin_top(gap)
            v.pack_start(widget, False, False, 0)
        self.e_named = Gtk.Entry()
        self.e_named.connect('activate', lambda e: self.search_now())
        field('Search for files or folders _named:', self.e_named, 14, 5)
        self.e_text = Gtk.Entry()
        self.e_text.connect('activate', lambda e: self.search_now())
        field('Containing te_xt:', self.e_text, 8, 5)
        self.look = Gtk.ComboBox()
        self.look_store = Gtk.ListStore(str, str, str)     # icon, label, key/path
        self.look.set_model(self.look_store)
        pr = Gtk.CellRendererPixbuf(xalign=0)
        pr.set_fixed_size(20, -1)
        tr2 = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        self.look.pack_start(pr, False)
        self.look.pack_start(tr2, True)
        self.look.add_attribute(pr, 'icon-name', 0)
        self.look.add_attribute(tr2, 'text', 1)
        for key, text, ic in LOOK_IN:
            self.look_store.append([ic or '', text, key])
        self.look.connect('changed', self.on_look)
        field('_Look in:', self.look, 8, 5)
        self.e_comp = Gtk.Entry()                        # shell32's own dialog "Search for Computers"
        self.e_comp.connect('activate', lambda e: self.search_now())
        field('Computer Na_me:', self.e_comp, 14, 5, self.comp_box)
        br = Gtk.Box(spacing=18)
        br.set_margin_top(14)
        self.b_now = button('Search _Now', self.search_now)
        self.b_stop = button('Sto_p Search', self.stop)
        self.b_now.set_size_request(75, 24)
        self.b_stop.set_size_request(75, 24)
        self.b_stop.set_sensitive(False)
        self.b_now.set_can_default(True)
        br.pack_start(self.b_now, False, False, 0)
        br.pack_start(self.b_stop, False, False, 0)
        v.pack_start(br, False, False, 0)
        # Search Options >> / box
        self.opt_link = link_label('Search Options  >>', self.toggle_options)
        self.opt_link.set_margin_top(9)
        v.pack_start(self.opt_link, False, False, 0)
        self.opt_body = self.build_options()
        self.opt_body.set_margin_top(13)
        v.pack_start(self.opt_body, False, False, 0)
        e3 = Rule()
        e3.set_margin_top(10)
        v.pack_start(e3, False, False, 0)
        l = label('Search for other items:')
        l.set_margin_top(4)
        v.pack_start(l, False, False, 0)
        self.others = {}
        for text, cb, here in (('Files or Folders', self.search_files, True), ('Files or Folders', self.search_files, False),
                               ('Computers', self.search_computers, False), ('Computers', self.search_computers, True),
                               ('People', self.search_people, False)):
            ll = link_label(text, None if here else cb, not here)      # the kind that is searched for now is grey
            ll.set_margin_top(5)
            self.others[text, here] = ll
            v.pack_start(ll, False, False, 0)
        e4 = Rule()
        e4.set_margin_top(7)
        v.pack_start(e4, False, False, 0)
        il = link_label('Internet', self.search_internet)
        il.set_margin_top(2)
        il.set_margin_bottom(4)
        v.pack_start(il, False, False, 0)
        outer.set_size_request(200, -1)
        return outer

    def build_options(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class('ment2k-optbox')
        head = Gtk.EventBox()
        head.get_style_context().add_class('ment2k-optbox-head')
        hl = Gtk.Label(xalign=0)
        hl.set_markup('<span foreground="white">Search Options  &lt;&lt;</span>')
        hl.set_margin_start(3)               # an EventBox ignores CSS padding
        hl.set_margin_top(1)
        hl.set_margin_bottom(1)
        head.add(hl)
        head.connect('button-release-event', lambda *a: self.toggle_options() or True)
        head.set_visible_window(False)

        def draw_box(w, cr):
            a = w.get_allocation()
            hh = head.get_allocated_height()
            cr.set_source_rgb(*SEL)
            cr.rectangle(0, 0, a.width, a.height)
            cr.fill()
            cr.set_source_rgb(*WINDOW)
            cr.rectangle(1, hh, a.width - 2, a.height - hh - 1)
            cr.fill()
            return False
        box.connect('draw', draw_box)
        box.pack_start(head, False, False, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        body.set_margin_start(14)
        body.set_margin_end(6)
        body.set_margin_top(9)
        body.set_margin_bottom(8)
        box.pack_start(body, False, False, 0)
        self.sub = {}
        self.opt = {}
        for key, text in (('date', '_Date'), ('type', '_Type'), ('size', 'Si_ze'), ('adv', 'Advanced Options')):
            cb = Gtk.CheckButton.new_with_mnemonic(text)
            body.pack_start(cb, False, False, 0)
            sb = getattr(self, 'build_' + key)()
            sb.set_margin_start(4)
            sb.set_margin_bottom(4)
            body.pack_start(sb, False, False, 0)
            cb.connect('toggled', lambda c, s=sb: s.set_visible(c.get_active()))
            self.sub[key] = sb
            self.opt[key] = cb
        idx = Gtk.Box()
        idx.set_margin_top(2)
        idx.set_margin_start(-2)
        idx.pack_start(link_label('Indexing Service', self.indexing_settings), False, False, 0)
        self.idx_state = label('')
        idx.pack_start(self.idx_state, False, False, 0)
        self.show_index_state()
        body.pack_start(idx, False, False, 0)
        return box

    def build_date(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.date_field = Gtk.ComboBoxText()
        for k, t in (('mtime', 'files Modified'), ('ctime', 'files Created'), ('atime', 'files Last Accessed')):
            self.date_field.append(k, t)
        self.date_field.set_active(0)
        v.pack_start(self.date_field, False, False, 0)
        self.r_months = Gtk.RadioButton.new_with_mnemonic(None, 'in the last')
        self.r_days = Gtk.RadioButton.new_with_mnemonic_from_widget(self.r_months, 'in the last')
        self.r_between = Gtk.RadioButton.new_with_mnemonic_from_widget(self.r_months, 'between')
        self.s_months = Gtk.SpinButton.new_with_range(1, 999, 1)
        self.s_days = Gtk.SpinButton.new_with_range(1, 999, 1)
        self.s_months.set_value(3)
        for r, s, u in ((self.r_months, self.s_months, 'months'), (self.r_days, self.s_days, 'days')):
            h = Gtk.Box(spacing=4)
            h.pack_start(r, False, False, 0)
            s.set_width_chars(3)
            h.pack_start(s, False, False, 0)
            h.pack_start(label(u), False, False, 0)
            v.pack_start(h, False, False, 0)
        t = time.localtime()
        today = '%d/%d/%d' % (t.tm_mon, t.tm_mday, t.tm_year)
        t0 = time.localtime(time.time() - 30 * 86400)
        before = '%d/%d/%d' % (t0.tm_mon, t0.tm_mday, t0.tm_year)
        self.d_from, self.d_to = Gtk.Entry(), Gtk.Entry()
        self.d_from.set_text(before)
        self.d_to.set_text(today)
        for e in (self.d_from, self.d_to):
            e.set_width_chars(10)
        h = Gtk.Box(spacing=4)
        h.pack_start(self.r_between, False, False, 0)
        h.pack_start(self.d_from, False, False, 0)
        v.pack_start(h, False, False, 0)
        h = Gtk.Box(spacing=4)
        l = label('and')
        l.set_margin_start(22)
        h.pack_start(l, False, False, 0)
        h.pack_start(self.d_to, False, False, 8)
        v.pack_start(h, False, False, 0)
        return v

    def build_type(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.type_combo = Gtk.ComboBoxText()
        for k, t in TYPES:
            self.type_combo.append(k or '*', t)
        self.type_combo.set_active(0)
        v.pack_start(self.type_combo, False, False, 0)
        return v

    def build_size(self):
        h = Gtk.Box(spacing=4)
        self.size_op = Gtk.ComboBoxText()
        self.size_op.append('min', 'at least')
        self.size_op.append('max', 'at most')
        self.size_op.set_active(0)
        self.size_val = Gtk.SpinButton.new_with_range(0, 99999999, 1)
        self.size_val.set_width_chars(6)
        h.pack_start(self.size_op, False, False, 0)
        h.pack_start(self.size_val, False, False, 0)
        h.pack_start(label('KB'), False, False, 0)
        return h

    def build_adv(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.c_sub = Gtk.CheckButton.new_with_mnemonic('Search _subfolders')
        self.c_sub.set_active(True)
        self.c_case = Gtk.CheckButton.new_with_mnemonic('_Case sensitive')
        self.c_slow = Gtk.CheckButton.new_with_mnemonic('Search s_low files')
        for c in (self.c_sub, self.c_case, self.c_slow):
            v.pack_start(c, False, False, 0)
        return v

    def toggle_options(self):
        show = not self.opt_body.get_visible()
        self.opt_body.set_visible(show)
        self.opt_link.set_visible(not show)

    def show_index_state(self):
        self.idx_state.set_text(' is enabled.' if index_enabled() else ' is currently disabled.')

    def indexing_settings(self):
        IndexingSettings(self).run_dialog()
        self.show_index_state()

    def search_help(self):
        if have('ment2k-help'):
            spawn(['ment2k-help', 'search.htm'])

    # ------------------------------------------------------------------ results
    def build_results(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.banner = Banner()
        v.pack_start(self.banner, False, False, 0)
        # icon, name, folder, relevance, size, type, modified, path, size#, mtime#
        self.store = Gtk.ListStore(Gio.Icon, str, str, str, str, str, str, str, GObject.TYPE_INT64, float)
        self.tv = Gtk.TreeView(model=self.store)
        self.tv.get_style_context().add_class('ment2k-results')
        self.tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.tv.set_rubber_banding(True)
        for i, (title, w, col, sort) in enumerate((('Name', 120, 1, 1), ('In Folder', 120, 2, 2),
                                                   ('Relevance', 60, 3, 3), ('Size', 60, 4, 8),
                                                   ('Type', 120, 5, 5), ('Modified', 120, 6, 9))):
            c = Gtk.TreeViewColumn(title)
            if i == 0:
                pr = Gtk.CellRendererPixbuf()
                pr.set_property('stock-size', Gtk.IconSize.MENU)
                c.pack_start(pr, False)
                c.add_attribute(pr, 'gicon', 0)
            tr = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
            if title == 'Size':
                tr.set_property('xalign', 1.0)
            c.pack_start(tr, True)
            c.add_attribute(tr, 'text', col)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            c.set_sort_column_id(sort)
            if title == 'Size':
                c.set_alignment(1.0)
            self.tv.append_column(c)
            if D is not None:                       # a heading that does not fit ends in three dots ("Releva...")
                hl = Gtk.Label(label=title)
                hl.show()
                hl.set_margin_start(2 if i == 0 else 0)
                c.set_widget(hl)
                c.connect('notify::width', lambda c, p, hl=hl, t=title: GLib.idle_add(
                    lambda: hl.set_text(D.win_ellipsize(hl, t, None, c.get_width() - 12)) or False))
        self.tv.connect('row-activated', lambda *a: self.open_selected())
        self.tv.connect('button-press-event', self.on_button)
        self.tv.get_selection().connect('changed', self.on_selection)
        self.list_sw = Gtk.ScrolledWindow()
        self.list_sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.list_sw.add(self.tv)
        ov = Gtk.Overlay()
        ov.add(self.list_sw)
        self.msg = Gtk.Label(xalign=0, yalign=0)
        self.msg.set_margin_start(4)
        self.msg.set_margin_top(22)
        self.msg.set_text('Enter your search criteria to begin.')
        self.msg.set_halign(Gtk.Align.START)
        self.msg.set_valign(Gtk.Align.START)
        ov.add_overlay(self.msg)
        ov.set_overlay_pass_through(self.msg, True)
        v.pack_start(ov, True, True, 0)
        v.connect('draw', lambda w, cr: (cr.set_source_rgb(*WINDOW), cr.rectangle(0, 0, w.get_allocated_width(), w.get_allocated_height()),
                                         cr.fill()) and False)      # not paint(): it would reach over the client edge
        if chrome:
            # Explorer's client edge around the right side
            frame = Gtk.Box()
            v.set_margin_start(2); v.set_margin_end(2); v.set_margin_top(2); v.set_margin_bottom(2)
            frame.pack_start(v, True, True, 0)
            frame.connect('draw', lambda w, cr: (D.fill(cr, 0, 0, w.get_allocated_width(),
                                                        w.get_allocated_height(), D.WINDOW),
                                                 D.sunken_field(cr, 0, 0, w.get_allocated_width(),
                                                                w.get_allocated_height())) and False)
            return frame
        return sunken(v, white=True)

    # ------------------------------------------------------------------ look in
    def on_look(self, combo):
        it = combo.get_active_iter()
        if it is None:
            return
        if self.look_store[it][2] == 'browse':
            fc = Gtk.FileChooserDialog(title='Browse For Folder', transient_for=self,
                                       action=Gtk.FileChooserAction.SELECT_FOLDER)
            fc.add_buttons('OK', Gtk.ResponseType.ACCEPT, 'Cancel', Gtk.ResponseType.CANCEL)
            path = fc.get_filename() if fc.run() == Gtk.ResponseType.ACCEPT else None
            fc.destroy()
            self.set_look_in(path, keep=True)

    def set_look_in(self, path, keep=False):
        if not path:
            if not keep:
                self.look.set_active(3)
            else:
                self.look.set_active(getattr(self, '_last_look', 3))
            self._last_look = self.look.get_active()
            return
        path = os.path.realpath(os.path.expanduser(path))
        known = {docs_dir(): 0, desktop_dir(): 1, '/': 3}
        if path in known:
            self.look.set_active(known[path])
        else:
            name = win_path(path, ns) if path.startswith(os.path.expanduser('~')) or path == '/' else \
                (os.path.basename(path) or path)
            name = os.path.basename(path) or name
            pos = len(self.look_store) - 1
            self.look_store.insert(pos, ['folder', name, path])
            self.look.set_active(pos)
        self._last_look = self.look.get_active()

    def roots(self):
        it = self.look.get_active_iter()
        key = self.look_store[it][2] if it else 'c'
        return {'mydocs': [docs_dir()], 'desktop': [desktop_dir()], 'mycomputer': local_roots(),
                'c': ['/'], 'browse': ['/']}.get(key, [key])

    # ------------------------------------------------------------------ searching
    def build_query(self):
        date = size = ctype = None
        if self.opt['date'].get_active():
            field = self.date_field.get_active_id() or 'mtime'
            now = time.time()
            if self.r_months.get_active():
                date = (field, now - self.s_months.get_value() * 30.44 * 86400, now + 86400)
            elif self.r_days.get_active():
                date = (field, now - self.s_days.get_value() * 86400, now + 86400)
            else:
                def parse(t, end=False):
                    try:
                        m, d, y = (int(x) for x in t.strip().split('/'))
                        return time.mktime((y, m, d, 23 if end else 0, 59 if end else 0, 59 if end else 0, 0, 0, -1))
                    except (ValueError, OverflowError):
                        return 0 if not end else now + 86400
                date = (field, parse(self.d_from.get_text()), parse(self.d_to.get_text(), True))
        if self.opt['size'].get_active():
            size = (self.size_op.get_active_id() or 'min', int(self.size_val.get_value()) * 1024)
        if self.opt['type'].get_active():
            want = self.type_combo.get_active_id()
            if want and want != '*':
                def ctype(path, isdir, want=want):
                    if want == 'folder':
                        return isdir
                    if isdir:
                        return False
                    ct = Gio.content_type_guess(path, None)[0] or ''
                    return ct.startswith(want) if want.endswith('/') else Gio.content_type_is_a(ct, want)
        subfolders = self.c_sub.get_active() if self.opt['adv'].get_active() else True
        case = self.c_case.get_active() if self.opt['adv'].get_active() else False
        return se.Query(self.roots(), use_index=index_enabled(),
                        named=self.e_named.get_text(), containing=self.e_text.get_text(),
                        case=case, subfolders=subfolders, show_hidden=self.fo.get('view', 'show_hidden'),
                        date=date, size=size, ctype=ctype)

    def search_now(self):
        self.stop()
        self.store.clear()
        if self.mode == 'computers':
            self.searcher = ComputerSearch(self.e_comp.get_text())
        else:
            q = self.build_query()
            if not q.named and not q.containing and not q.date and not q.size and not q.ctype:
                # Win2K lists everything below "Look in" when no criteria are given
                q.named = '*'
            self.fo = FolderOptions()
            self.searcher = se.Searcher(q)
        self.searcher.start()
        self.b_now.set_sensitive(False)
        self.b_stop.set_sensitive(True)
        self.msg.set_text('')
        self.banner.hint = ''
        self.banner.queue_draw()
        if chrome:
            self.throbber.start()
        self.glass.start()
        self.t0 = time.monotonic()
        self.rest = []
        self.timer = GLib.timeout_add(60, self.poll, priority=GLib.PRIORITY_DEFAULT_IDLE)
        return False

    def poll(self):
        s = self.searcher
        if s is None:
            return False
        self.take(s, 0.05)                               # not longer, or the window stands still while thousands of files are found
        if s.done and s.results.empty() and not self.rest:
            self.finish()
            return False
        cur = s.current if self.mode == 'files' else ''
        self.set_status('Searching %s...' % win_path(cur, ns) if cur else 'Searching...')
        return True

    def take(self, s, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if not self.rest:
                try:
                    self.rest = s.results.get_nowait()[::-1]
                except queue.Empty:
                    break
            for _ in range(min(25, len(self.rest))):
                self.add_row(*self.rest.pop())

    def add_row(self, path, st):
        if self.mode == 'computers':
            self.store.append([Gio.ThemedIcon.new('network-server'), path, 'Entire Network', '', '', '', '', st, 0, 0.0])
            return
        import stat as S
        name = os.path.basename(path) or path
        isdir = S.ISDIR(st.st_mode) if hasattr(S, 'ISDIR') else S.S_ISDIR(st.st_mode)
        ct = 'inode/directory' if isdir else (Gio.content_type_guess(name, None)[0] or 'application/octet-stream')
        disp = name
        if not isdir and self.fo.get('view', 'hide_extensions'):
            stem, ext = os.path.splitext(name)
            if ext and stem and not Gio.content_type_is_unknown(ct):
                disp = stem
        icon = Gio.ThemedIcon.new('folder') if isdir else Gio.content_type_get_icon(ct)
        self.store.append([icon, disp, win_path(os.path.dirname(path), ns), '',
                           '' if isdir else fmt_kb(st.st_size), type_name(ct, name, isdir, ns),
                           fmt_date(st.st_mtime), path, -1 if isdir else st.st_size, st.st_mtime])

    def finish(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        self.b_now.set_sensitive(True)
        self.b_stop.set_sensitive(False)
        if chrome:
            self.throbber.stop()
        self.glass.stop()
        n = len(self.store)
        if n == 0:
            self.msg.set_text('Search is complete. There are no results to display.')
        else:
            self.banner.hint = 'Select an item to view its description.'
            self.banner.queue_draw()
        self.set_status(self.found(n))
        self.searcher = None

    def found(self, n):
        return '%d computer(s) found' % n if self.mode == 'computers' else '%d file(s) found' % n

    def set_mode(self, mode):
        self.mode = mode
        comp = mode == 'computers'
        self.title_label.set_title('Search for Computers' if comp else 'Search for Files and Folders')
        self.comp_box.set_visible(comp)
        self.files_box.set_visible(not comp)
        self.opt_link.set_visible(not comp)
        self.opt_body.set_visible(False)
        for (text, here), w in self.others.items():
            w.set_visible(here == ((text[0] == 'C') == comp) if text[0] != 'P' else True)
        for c in self.tv.get_columns()[2:]:
            c.set_visible(not comp)
        self.tv.get_column(0).set_fixed_width(200 if comp else 120)

    def switch(self, mode):
        if self.mode != mode:
            self.stop()
            self.set_mode(mode)
            self.new_search()

    def search_files(self):
        self.switch('files')

    def stop(self):
        if self.searcher is not None:
            self.searcher.cancel()
            p = getattr(self.searcher, 'proc', None)
            if p is not None:
                try:
                    p.kill()
                except OSError:
                    pass
            # drain what is already there, then finish
            self.searcher.join(0.5)
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0
            self.take(self.searcher, 0.3)
            self.rest = []
            self.finish()

    def new_search(self):
        self.stop()
        self.store.clear()
        self.e_named.set_text('')
        self.e_comp.set_text('')
        self.e_text.set_text('')
        for c in self.opt.values():
            c.set_active(False)
        self.msg.set_text('Enter your search criteria to begin.')
        self.banner.hint = ''
        self.banner.queue_draw()
        self.set_status('0 object(s)')
        (self.e_comp if self.mode == 'computers' else self.e_named).grab_focus()

    def set_status(self, text, size=''):
        if chrome and isinstance(self.status, chrome.StatusBar):
            self.status.set_fixed_simple(None if size else text)
            self.status.set(text, size, 'My Computer' if size else '')
        elif self.status is not None:
            self.status.remove_all(0)
            self.status.push(0, text)

    # ------------------------------------------------------------------ selection actions
    def selected_paths(self):
        if self.mode == 'computers':                     # nothing there can be copied or deleted
            return []
        m, paths = self.tv.get_selection().get_selected_rows()
        return [m[p][7] for p in paths]

    def on_selection(self, sel):
        n = sel.count_selected_rows()
        self.update_tb()
        if self.searcher is not None:
            return
        if n == 0:
            self.set_status(self.found(len(self.store)) if len(self.store) else '0 object(s)')
        else:
            total = 0
            for p in self.selected_paths():
                try:
                    st = os.lstat(p)
                    total += 0 if os.path.isdir(p) else st.st_size
                except OSError:
                    pass
            from w2kui import fmt_kb as _k
            sz = (ns.fmt_bytes(total) if ns and hasattr(ns, 'fmt_bytes') else _k(total))
            self.set_status('%d object(s) selected' % n, sz)

    def on_button(self, tv, ev):
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == 3:
            hit = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if hit:
                if not tv.get_selection().path_is_selected(hit[0]):
                    tv.get_selection().unselect_all()
                    tv.get_selection().select_path(hit[0])
                self.popup(ev)
            return True
        return False

    def popup(self, ev):
        m = Gtk.Menu()
        it = Gtk.MenuItem.new_with_mnemonic('_Open')
        it.get_child().set_markup('<b>Open</b>')
        it.connect('activate', lambda *a: self.open_selected())
        m.append(it)
        if self.mode == 'computers':
            m.show_all()
            m.attach_to_widget(self.tv, None)
            m.popup_at_pointer(ev)
            return
        self._mi(m, 'Open Containing _Folder', self.open_folder)
        self._mi(m, 'Open Wit_h...', self.open_with)
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_Copy', self.copy_selected)
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, '_Delete', self.delete_selected)
        m.append(Gtk.SeparatorMenuItem())
        self._mi(m, 'P_roperties', self.properties)
        m.show_all()
        m.attach_to_widget(self.tv, None)
        m.popup_at_pointer(ev)

    def open_selected(self):
        ctx = Gdk.Display.get_default().get_app_launch_context()
        ctx.set_timestamp(Gtk.get_current_event_time())      # else the window opens unfocused
        if self.mode == 'computers':
            m, rows = self.tv.get_selection().get_selected_rows()
            for p in rows:
                spawn(['ment2k-explorer', m[p][7]])
            return
        for p in self.selected_paths():
            if os.path.isdir(p) and have('ment2k-explorer'):
                spawn(['ment2k-explorer', p])
                continue
            try:
                Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(p).get_uri(), ctx)
            except GLib.Error:
                spawn(['ment2k-openwith', p])

    def _fm1(self, method, paths):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            bus.call_sync('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1',
                          'org.freedesktop.FileManager1', method,
                          GLib.Variant('(ass)', ([Gio.File.new_for_path(p).get_uri() for p in paths], '')),
                          None, Gio.DBusCallFlags.NONE, 2000, None)
            return True
        except GLib.Error:
            return False

    def open_folder(self):
        ps = self.selected_paths()
        if ps and not self._fm1('ShowItems', ps[:1]):
            spawn(['ment2k-explorer' if have('ment2k-explorer') else 'thunar', os.path.dirname(ps[0])])

    def open_with(self):
        ps = self.selected_paths()
        if ps:
            spawn(['ment2k-openwith'] + ps[:1])

    def properties(self):
        ps = self.selected_paths()
        if ps and not self._fm1('ShowItemProperties', ps):
            spawn(['thunar', '--quit'])  # no-op safety; Thunar has no CLI properties

    def copy_selected(self):
        ps = self.selected_paths()
        if not ps:
            return
        uris = '\n'.join(Gio.File.new_for_path(p).get_uri() for p in ps)
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(uris, -1)

    def delete_selected(self):
        ps = self.selected_paths()
        if not ps:
            return
        q = ("Are you sure you want to send '%s' to the Recycle Bin?" % os.path.basename(ps[0]) if len(ps) == 1
             else 'Are you sure you want to send these %d items to the Recycle Bin?' % len(ps))
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, text=q)
        d.set_title('Confirm File Delete' if len(ps) == 1 else 'Confirm Multiple File Delete')
        r = d.run()
        d.destroy()
        if r != Gtk.ResponseType.YES:
            return
        for p in ps:
            try:
                Gio.File.new_for_path(p).trash(None)
            except GLib.Error as e:
                message(self, e.message, Gtk.MessageType.ERROR, 'Error Deleting File')
                continue
            for row in self.store:
                if row[7] == p:
                    self.store.remove(row.iter)
                    break

    def invert_selection(self):
        sel = self.tv.get_selection()
        for row in self.store:
            if sel.iter_is_selected(row.iter):
                sel.unselect_iter(row.iter)
            else:
                sel.select_iter(row.iter)

    # ------------------------------------------------------------------ other
    def toggle_pane(self):
        vis = not self.pane.get_visible()
        self.pane.set_visible(vis)
        if getattr(self, 'tb', None):
            self.tb['search'].set_checked(vis)

    def open_explorer(self, folders=False):
        spawn(['ment2k-explorer', '/e,', os.path.expanduser('~')] if have('ment2k-explorer') else ['thunar'])

    def search_computers(self):
        self.switch('computers')

    def search_people(self):
        if have('thunderbird'):
            spawn(['thunderbird', '-addressbook'])
        else:
            message(self, 'No address book program is installed.', title='Find People')

    def search_internet(self):
        url = 'https://duckduckgo.com/'
        try:
            import configparser
            cp = configparser.ConfigParser(interpolation=None)
            cp.read(['/etc/ment2k/startmenu.conf', os.path.join(GLib.get_user_config_dir(), 'ment2k', 'startmenu.conf')])
            url = cp.get('menu', 'search_url', fallback=url) or url
        except Exception:  # noqa: BLE001
            pass
        try:
            Gio.AppInfo.launch_default_for_uri(url, None)
        except GLib.Error:
            spawn(['xdg-open', url])

    def on_key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape and self.searcher is not None:
            self.stop()
            return True
        if ev.keyval == Gdk.KEY_F3:
            (self.e_comp if self.mode == 'computers' else self.e_named).grab_focus()
            return True
        return False


def main(argv):
    start, named, containing, now, computer = None, '', '', False, None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ('--named', '-n') and args:
            named = args.pop(0)
        elif a in ('--containing', '-c') and args:
            containing = args.pop(0)
        elif a == '--computers':
            computer = args.pop(0) if args else ''
        elif a == '--now':
            now = True
        elif a == '--options':
            os.environ['MENT2K_SEARCH_OPTIONS'] = '1'
        elif a.startswith('--path='):
            start = a[7:]
        elif a.startswith('file://'):
            start = Gio.File.new_for_uri(a).get_path()
        elif not a.startswith('-'):
            start = a
    w = SearchWindow(start, named, containing, now, computer)
    w.connect('destroy', Gtk.main_quit)
    Gtk.main()
    return 0
