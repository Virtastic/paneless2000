# PANELESS shell2 - Windows 2000 Search Assistant: the Search bar of Explorer (Start > Search > For Files or Folders..., Win+F, F3,
# the Search button).
#
#   paneless-search [FOLDER | SEARCH.fnd] [--named PATTERN] [--containing TEXT] [--now] | --computers [NAME]
#
# SearchPane is the bar and does the searching; Explorer (searchbar.py) puts it into its window and shows what is found as
# ordinary files in "Search Results".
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
import paneless_a11y as a11y  # noqa: E402

from w2kui import (Gtk, Gdk, GLib, Gio, Pango, button, label, sunken, message, Bitmap, FolderOptions,
                   explorer_modules, have, spawn, fmt_kb, fmt_date, win_path, type_name, link_label,
                   bitmap_surface, no_min_max)
import paneless_region as region
import searchengine as se
sys.path.append('/usr/lib/paneless')
import w2kclip                              # the real clips of shell32.dll

EXM = explorer_modules()
if EXM:
    chrome, D, ns = EXM
else:
    chrome = D = ns = None

from paneless_scheme import color  # noqa: E402

FACE, WINDOW, TEXT, SEL = color('ButtonFace'), color('Window'), color('WindowText'), color('Hilight')
CSS = b"""
.paneless-search menubar { padding: 0 0 0 1px; margin: 0; border: none; background: #d4d0c8; min-height: 22px; box-shadow: none; }
.paneless-search menubar > menuitem { padding: 3px 8px; margin: 0; min-height: 14px; }
.paneless-address, .paneless-address:focus { border: none; box-shadow: none; background: #ffffff; padding: 2px 0 0 1px;
    margin: 0; min-height: 16px; outline: none; }
.paneless-search label.paneless-plain { padding: 0; }
.paneless-search paned { padding: 0; margin: 0; }
.paneless-search paned > separator { min-width: 4px; margin: 0; padding: 0; background-image: none; border-image: none; border: none; box-shadow: none; -gtk-icon-source: none; background-color: #d4d0c8; }
.paneless-search-pane label, .paneless-search-pane entry, .paneless-search-pane button, .paneless-search-pane cellview { font-family: "PANELESS MS Shell Dlg", Tahoma; font-size: 8pt; }
.paneless-search-pane button.paneless-button { padding: 0 2px 2px 2px; min-width: 0; }
.paneless-search-pane, .paneless-search-pane viewport { background-color: #ffffff; }
.paneless-search-frame { background-color: #d4d0c8; border: none;
  box-shadow: inset 1px 1px #808080, inset -2px -2px #808080, inset -1px -1px #ffffff; padding: 1px 2px 2px 1px; }
.paneless-search-pane combobox arrow { background-position: 1px 2px; }
.paneless-search-pane combobox > box > button.combo:active arrow { background-position: 2px 3px; }
.paneless-search-pane entry { min-height: 15px; padding-top: 1px; padding-bottom: 1px; }
/* there is no bold Microsoft Sans Serif: Windows draws every letter twice, 1 px apart */
.paneless-search-pane label.paneless-search-title { font-weight: normal; letter-spacing: 1px; text-shadow: 1px 0 #000000; }
.paneless-banner-title { font-family: Verdana, Tahoma, sans-serif; font-weight: bold; font-size: 12pt; }
.paneless-optbox-head label { color: #ffffff; }
.paneless-link { color: #0000ff; }
.paneless-link-disabled { color: #808080; }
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


def local_roots(slow=False):
    """'My Computer' = C: plus mounted local disks (removable drives included); with "Search slow files" the network drives, too"""
    roots = ['/']
    for m in Gio.VolumeMonitor.get().get_mounts():
        r = m.get_root().get_path()
        if r and r != '/' and not r.startswith(('/proc', '/sys') if slow else ('/proc', '/sys', '/run/user')):
            roots.append(r)
    return roots


def index_enabled():
    """The 'Indexing Service' is plocate's daily index of all file names: on while its timer is enabled."""
    return bool(se._which('plocate')) and os.path.islink(
        '/etc/systemd/system/timers.target.wants/plocate-updatedb.timer')


def band(cr, W, H):
    """A raised explorer-bar band: white above and at the left, grey below and at the right."""
    for rgb, rects in ((FACE, ((0, 0, W, H),)), ((1, 1, 1), ((0, 0, W, 1),)),
                       ((0.502, 0.502, 0.502), ((0, H - 1, W, 1),)), ((1, 1, 1), ((0, 0, 1, H),))):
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
        fd = Pango.FontDescription('PANELESS MS Shell Dlg 8')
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
        a11y.items(self, lambda: [a11y.item('text', 'label', self.title, 0, 0, max(1, self.get_allocated_width() - 22), 22),
                                  a11y.item('close', 'push button', 'Close', self.get_allocated_width() - 20, 3, 16, 14, 'p')], lambda k: k == 'close' and self.on_close(), 'panel', 'Search')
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
        cr.set_source_rgb(*color("ButtonText"))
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
        cr.set_source_rgb(*color("ButtonText"))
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
        a11y.decor(self)
        self.set_size_request(-1, height)
        self.connect('draw', lambda w, cr: (cr.set_source_rgb(*FACE), cr.paint()) and False)


class PaneButton(Gtk.DrawingArea):
    """Flat button of the pane's toolbar (16x16 picture, optional text): raised under the pointer."""

    def __init__(self, bmp, text, tip, cb):
        super().__init__()
        a11y.live(self, lambda: ('push button', None, 'p'), lambda: self.cb())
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
            cr.set_source_rgb(*color("ButtonText"))
            cr.move_to(24 + o, (H - self.lay.get_pixel_size()[1]) // 2 + o)
            PangoCairo.show_layout(cr, self.lay)
        return False


class Banner(Gtk.DrawingArea):
    """Right pane web-view header: search art, 'Search Results' (bold), blue rule, hint text."""
    H = 128

    def __init__(self):
        super().__init__()
        a11y.live(self, lambda: ('panel', ' '.join(str(t) for t in ['Search Results', self.bold or ''] + self.lines).strip(), ''))
        self.set_size_request(-1, self.H)
        self.bold, self.lines = None, []
        self.connect('draw', self._draw)

    def set_item(self, bold, lines):
        self.bold, self.lines = bold, [x for x in lines if x]
        self.queue_draw()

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
            D.draw_title(cr, D.title_layout(w, 'Search Results')[0], 14, 50)
        cr.set_source_rgb(0x66 / 255., 0x99 / 255., 0xcc / 255.)
        cr.rectangle(2, 74, 160, 2)
        cr.fill()
        if self.bold or self.lines:
            lo = w.create_pango_layout('')
            esc = GLib.markup_escape_text
            lo.set_markup('\n'.join((['<b>%s</b>' % esc(self.bold)] if self.bold else []) + [esc(x) for x in self.lines]), -1)
            lo.set_width(max(40, W - 183 if self.bold else min(110, W - 175)) * Pango.SCALE)
            lo.set_wrap(Pango.WrapMode.WORD_CHAR)
            lo.set_height((self.H - 20) * Pango.SCALE)
            lo.set_ellipsize(Pango.EllipsizeMode.END)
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
                               'Indexing Service has finished building an index of the names of all the files on your local '
                               'hard disks and renews it every day.' if ready else
                               'Indexing Service is currently building an index of files on your local drives.'),
                 241), 7, 39, 241, 21)
        fr = Gtk.Frame(label='Do you want to enable Indexing Service?')
        fr.get_style_context().add_class('paneless-group')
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
        spawn(['compmgmt'] if have('compmgmt') else ['paneless-cpl', 'compmgmt'])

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


class SearchPane(Gtk.Box):
    """The Search bar. on_close: the X of its caption."""
    __gsignals__ = {
        'begin': (GObject.SignalFlags.RUN_FIRST, None, ()),                 # a new search starts: forget what was found
        'found': (GObject.SignalFlags.RUN_FIRST, None, (object,)),          # [(path, lstat)], or [(name, uri)] of computers
        'progress': (GObject.SignalFlags.RUN_FIRST, None, (str,)),          # text for the status bar
        'done': (GObject.SignalFlags.RUN_FIRST, None, ()),
        'mode': (GObject.SignalFlags.RUN_FIRST, None, ()),                  # files or computers
    }
    mode = 'files'
    rest = ()

    def __init__(self, on_close):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.on_close = on_close
        self.searcher = None
        self.timer = 0
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.pack_start(self.build_pane(), True, True, 0)
        self.connect('destroy', lambda *a: self.stop())
        self.show_all()
        self.opt_body.hide()
        for k in self.sub:
            self.sub[k].hide()
        self.set_mode('files')
        self.set_look_in(None)
        if os.environ.get('PANELESS_SEARCH_OPTIONS'):
            self.toggle_options()

    def opened(self):
        self.show_index_state()
        self.b_now.grab_default()
        (self.e_comp if self.mode == 'computers' else self.e_named).grab_focus()

    def set_up(self, folder=None, named='', containing='', now=False, computers=None):
        """what the command line or a menu asks for"""
        if folder and folder.lower().endswith('.fnd') and os.path.isfile(folder):
            self.load(folder)
            now = True
        elif folder:
            self.set_look_in(folder)
        if named:
            self.e_named.set_text(named)
        if containing:
            self.e_text.set_text(containing)
        if computers is not None:
            self.search_computers()
            self.e_comp.set_text(computers)
            now = now or bool(computers)
        self.opened()
        if now:
            GLib.idle_add(self.search_now)

    # ------------------------------------------------------------------ File > Save Search
    def save(self, path):
        k = GLib.KeyFile()
        o = lambda key, v: k.set_string('Search', key, str(v))
        it = self.look.get_active_iter()
        o('Named', self.e_named.get_text())
        o('Containing', self.e_text.get_text())
        o('LookIn', self.look_store[it][2] if it else 'c')
        for key, cb in self.opt.items():
            k.set_boolean('Options', key, cb.get_active())
        o('Date', '|'.join([self.date_field.get_active_id() or 'mtime',
                            'months' if self.r_months.get_active() else 'days' if self.r_days.get_active() else 'between',
                            str(int(self.s_months.get_value())), str(int(self.s_days.get_value())), self.d_from.get_text(), self.d_to.get_text()]))
        o('Type', self.type_combo.get_active_id() or '*')
        o('Size', '%s|%d' % (self.size_op.get_active_id() or 'min', self.size_val.get_value()))
        for key, cb in (('Subfolders', self.c_sub), ('Case', self.c_case), ('Slow', self.c_slow)):
            k.set_boolean('Search', key, cb.get_active())
        k.save_to_file(path)

    def load(self, path):
        k = GLib.KeyFile()
        try:
            k.load_from_file(path, GLib.KeyFileFlags.NONE)
            g = lambda key: k.get_string('Search', key)
            self.search_files()
            self.e_named.set_text(g('Named'))
            self.e_text.set_text(g('Containing'))
            where = g('LookIn')
            keys = [r[2] for r in self.look_store]
            if where in keys and where != 'browse':
                self.look.set_active(keys.index(where))
            elif where.startswith('/'):
                self.set_look_in(where)
            any_on = False
            for key, cb in self.opt.items():
                cb.set_active(k.get_boolean('Options', key))
                any_on = any_on or cb.get_active()
            field, how, months, days, a, b = g('Date').split('|')
            self.date_field.set_active_id(field)
            {'months': self.r_months, 'days': self.r_days}.get(how, self.r_between).set_active(True)
            self.s_months.set_value(int(months))
            self.s_days.set_value(int(days))
            self.d_from.set_text(a)
            self.d_to.set_text(b)
            self.type_combo.set_active_id(g('Type'))
            op, kb = g('Size').split('|')
            self.size_op.set_active_id(op)
            self.size_val.set_value(int(kb))
            for key, cb in (('Subfolders', self.c_sub), ('Case', self.c_case), ('Slow', self.c_slow)):
                cb.set_active(k.get_boolean('Search', key))
            if any_on != self.opt_body.get_visible():
                self.toggle_options()
        except (GLib.Error, ValueError) as e:
            print('paneless-search: %s: %s' % (path, e), file=sys.stderr)

    # ------------------------------------------------------------------ Search pane
    def build_pane(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class('paneless-search-frame')
        outer.pack_start(PaneHeader('Search', self.on_close), False, False, 0)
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
            w.set_margin_start(3 if n == 0 else 4)
            tr.pack_start(w, False, False, 0)
        outer.pack_start(tr, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.get_style_context().add_class('paneless-search-pane')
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
        pr.set_fixed_size(19, -1)
        tr2 = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, yalign=0.7)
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
        box.get_style_context().add_class('paneless-optbox')
        head = Gtk.EventBox()
        head.get_style_context().add_class('paneless-optbox-head')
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
        today, before = region.short_date(), region.short_date(time.time() - 30 * 86400)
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
        IndexingSettings(self.get_toplevel()).run_dialog()
        self.show_index_state()

    def search_help(self):
        if have('paneless-help'):
            spawn(['paneless-help', 'search.htm'])

    # ------------------------------------------------------------------ look in
    def on_look(self, combo):
        it = combo.get_active_iter()
        if it is None:
            return
        if self.look_store[it][2] == 'browse':
            fc = Gtk.FileChooserDialog(title='Browse For Folder', transient_for=self.get_toplevel(),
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

    def slow(self):
        return self.opt['adv'].get_active() and self.c_slow.get_active()

    def roots(self):
        it = self.look.get_active_iter()
        key = self.look_store[it][2] if it else 'c'
        return {'mydocs': [docs_dir()], 'desktop': [desktop_dir()], 'mycomputer': local_roots(self.slow()),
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
                        y, m, d = region.parse_date(t) or ()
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
                        case=case, subfolders=subfolders, show_hidden=FolderOptions().get('view', 'show_hidden'),
                        date=date, size=size, ctype=ctype, slow=self.slow())

    def search_now(self):
        self.stop()
        if self.mode == 'computers':
            self.searcher = ComputerSearch(self.e_comp.get_text())
        else:
            q = self.build_query()
            if not q.named and not q.containing and not q.date and not q.size and not q.ctype:
                # Win2K lists everything below "Look in" when no criteria are given
                q.named = '*'
            self.searcher = se.Searcher(q)
        self.searcher.start()
        self.b_now.set_sensitive(False)
        self.b_stop.set_sensitive(True)
        self.emit('begin')
        self.glass.start()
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
        self.emit('progress', 'Searching %s...' % win_path(cur, ns) if cur else 'Searching...')
        return True

    def take(self, s, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if not self.rest:
                try:
                    self.rest = s.results.get_nowait()[::-1]
                except queue.Empty:
                    break
            n = max(0, len(self.rest) - 50)
            some, self.rest = self.rest[n:][::-1], self.rest[:n]
            self.emit('found', some)

    def finish(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        self.b_now.set_sensitive(True)
        self.b_stop.set_sensitive(False)
        self.glass.stop()
        self.searcher = None
        self.emit('done')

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
        self.emit('mode')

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
        self.e_named.set_text('')
        self.e_comp.set_text('')
        self.e_text.set_text('')
        for c in self.opt.values():
            c.set_active(False)
        self.emit('mode')
        (self.e_comp if self.mode == 'computers' else self.e_named).grab_focus()

    def search_computers(self):
        self.switch('computers')

    def search_people(self):
        if have('thunderbird'):
            spawn(['paneless-outlook-express', '-oe-people'])
        else:
            message(self.get_toplevel(), 'No address book program is installed.', title='Find People')

    def search_internet(self):
        url = 'https://duckduckgo.com/'
        try:
            import configparser
            cp = configparser.ConfigParser(interpolation=None)
            cp.read(['/etc/paneless/startmenu.conf', os.path.join(GLib.get_user_config_dir(), 'paneless', 'startmenu.conf')])
            url = cp.get('menu', 'search_url', fallback=url) or url
        except Exception:  # noqa: BLE001
            pass
        try:
            Gio.AppInfo.launch_default_for_uri(url, None)
        except GLib.Error:
            spawn(['xdg-open', url])
