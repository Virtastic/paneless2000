# Windows 2000 "Print" (PrintDlgEx: General / Layout / Paper/Quality) and "Page Setup"
# (PageSetupDlg) dialogs, backed by CUPS through lpstat/lpoptions.
# Geometry: refs/rk-print-general.gif (client 458x392) and refs/informit-pagesetup-wordpad.jpg.
import os
import re
import subprocess
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, GObject, Gio

from . import w2k
import w2kdraw as D
try:
    import paneless_helpbtn       # Win2K "?" caption button + What's This? (helpbtn/)
except ImportError:
    paneless_helpbtn = None


def _help(win, topics):
    if hasattr(paneless_helpbtn, 'set_topics'):
        paneless_helpbtn.enable(win)
        paneless_helpbtn.set_topics(win, topics)
    _join_labels(win)


def _join_labels(w):
    """A label belongs to the field at its right: Alt+letter goes there, and "?" on the label explains the field."""
    kids = w.get_children() if isinstance(w, Gtk.Container) else []
    if isinstance(w, Gtk.Fixed):
        at = {k: (w.child_get_property(k, 'x'), w.child_get_property(k, 'y')) for k in kids}
        for l in kids:
            if isinstance(l, Gtk.Label) and l.get_text().endswith(':') and not l.get_mnemonic_widget():
                x, y = at[l]
                right = [k for k in kids if at[k][0] > x and abs(at[k][1] - y) < 9 and not isinstance(k, GroupBox)]
                if right:
                    f = min(right, key=lambda k: at[k][0])
                    if not isinstance(f, Gtk.Label):
                        l.set_mnemonic_widget(getattr(f, 'entry', f))
                    t = getattr(f, '_paneless_help', None)
                    if t and paneless_helpbtn:
                        paneless_helpbtn.set_help(l, t)
    for k in kids:
        _join_labels(k)

# --------------------------------------------------------------------------------------- CUPS


def _run(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=5,
                              env=dict(os.environ, LC_ALL='C')).stdout
    except Exception:
        return ''


class Printer:
    def __init__(self, name, location='', comment='', status='Ready', is_default=False):
        self.name = name
        self.location = location
        self.comment = comment
        self.status = status
        self.is_default = is_default
        self._opts = None

    def options(self):
        """lpoptions -l -> {'PageSize': (default, [choices])...}"""
        if self._opts is None:
            self._opts = {}
            for line in _run(['lpoptions', '-p', self.name, '-l']).splitlines():
                m = re.match(r'^(\w+)/([^:]*):\s*(.*)$', line)
                if not m:
                    continue
                vals = m.group(3).split()
                default = next((v[1:] for v in vals if v.startswith('*')), vals[0] if vals else '')
                self._opts[m.group(1)] = (default, [v.lstrip('*') for v in vals], m.group(2))
        return self._opts


def list_printers():
    fake = os.environ.get('PANELESS_FILEDLG_FAKE_PRINTERS')
    if fake is not None:
        out = []
        for i, spec in enumerate(p for p in fake.split(';') if p):
            parts = (spec.split('|') + ['', ''])[:3]
            out.append(Printer(parts[0], parts[1], parts[2], 'Ready', i == 0))
        return out
    default = ''
    m = re.search(r'system default destination:\s*(\S+)', _run(['lpstat', '-d']))
    if m:
        default = m.group(1)
    printers = []
    cur = None
    for line in _run(['lpstat', '-l', '-p']).splitlines():
        m = re.match(r'^printer (\S+) (.*)$', line)
        if m:
            st = m.group(2)
            status = 'Ready' if 'idle' in st else ('Printing' if 'printing' in st else
                                                   ('Paused' if 'disabled' in st else 'Ready'))
            cur = Printer(m.group(1), status=status, is_default=m.group(1) == default)
            printers.append(cur)
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith('Description:'):
            cur.comment = s.split(':', 1)[1].strip()
        elif s.startswith('Location:'):
            cur.location = s.split(':', 1)[1].strip()
    printers.sort(key=lambda p: (not p.is_default, p.name.lower()))
    return printers


def add_printer(find=False, done=None):
    """the Add Printer Wizard, for Find Printer at its search for network printers; done() when it is closed"""
    for cmd in (['paneless-add-printer'] + ['browse'] * find, ['system-config-printer', '--add'], ['system-config-printer']):
        if GLib.find_program_in_path(cmd[0]):
            pid = GLib.spawn_async(cmd, flags=GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.DO_NOT_REAP_CHILD)[0]
            GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, lambda p, _s: (GLib.spawn_close_pid(p), done and done()))
            return True
    return False


def preferences(queue):
    """Properties of the selected printer: Printing Preferences (shellfolders/), else system-config-printer"""
    ours = queue and os.path.exists('/usr/lib/paneless/cpl2/printerprops.py') and GLib.find_program_in_path('paneless-cpl2')
    cmd = ['paneless-cpl2', 'printerprefs', queue] if ours else ['system-config-printer']
    if GLib.find_program_in_path(cmd[0]):
        GLib.spawn_async(cmd, flags=GLib.SpawnFlags.SEARCH_PATH)


# --------------------------------------------------------------------------------------- widgets
class GroupBox(Gtk.DrawingArea):
    """BS_GROUPBOX: etched frame, caption over the top edge at x+6 (refs: 'Select Printer')."""

    def __init__(self, title):
        super().__init__()
        self.title = title
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        a = w.get_allocation()
        lo = D.layout(w, self.title)
        tw, th = D.text_size(lo)
        y = th // 2
        # etched: shadow rect at (0,y) and highlight rect at (1,y+1)
        cr.set_line_width(1)
        for (dx, c) in ((1, D.HILIGHT), (0, D.SHADOW)):
            D.set_rgb(cr, c)
            cr.rectangle(0.5 + dx, y + 0.5 + dx, a.width - 2, a.height - y - 2)
            cr.stroke()
        D.fill(cr, 6, 0, tw + 2, th, D.FACE)
        D.draw_layout(cr, lo, 7, 0)
        return True


class PrinterList(Gtk.DrawingArea):
    """The 'Select Printer' list: small icons, Add Printer first (refs/rk-print-general.gif)."""
    __gsignals__ = {'selected': (GObject.SignalFlags.RUN_FIRST, None, (int,)),
                    'activated': (GObject.SignalFlags.RUN_FIRST, None, (int,))}
    ROW = 17

    def __init__(self):
        super().__init__()
        self.items = []     # (label, res icon)
        self.sel = -1
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK |
                        Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('key-press-event', self._key)
        self.connect('focus-in-event', lambda *a: self.queue_draw())
        self.connect('focus-out-event', lambda *a: self.queue_draw())

    def select(self, i):
        if 0 <= i < len(self.items):
            self.sel = i
            self.queue_draw()
            self.emit('selected', i)

    def _press(self, w, ev):
        self.grab_focus()
        i = int((ev.y - 2) // self.ROW)
        if 0 <= i < len(self.items):
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self.emit('activated', i)
            else:
                self.select(i)
        return True

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Down:
            self.select(min(len(self.items) - 1, self.sel + 1))
        elif ev.keyval == Gdk.KEY_Up:
            self.select(max(0, self.sel - 1))
        elif ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.sel == 0:
            self.emit('activated', 0)
            return False
        else:
            return False
        return True

    def _draw(self, w, cr):
        a = w.get_allocation()
        sc = w.get_scale_factor()
        D.fill(cr, 0, 0, a.width, a.height, D.WINDOW)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        cr.save()
        cr.rectangle(2, 2, a.width - 4, a.height - 4)
        cr.clip()
        for i, (label, icon) in enumerate(self.items):
            y = 2 + i * self.ROW
            sel = i == self.sel
            focused = self.has_focus()
            w2k.paint(cr, w2k.res_surface(icon, sc), 3, y)
            if sel and focused:
                cr.save()
                cr.rectangle(3, y, 16, 16)
                cr.clip()
                cr.set_source_rgba(D.SEL[0], D.SEL[1], D.SEL[2], 0.5)
                cr.mask_surface(w2k.res_surface(icon, sc), 3, y)
                cr.restore()
            lo = D.layout(w, label)
            tw, th = D.text_size(lo)
            lx = 3 + 16 + 2
            if sel:
                D.fill(cr, lx, y + 1, tw + 4, self.ROW - 2, D.SEL if focused else D.FACE)
            D.draw_layout(cr, lo, lx + 2, y + 2, D.SELTEXT if sel and focused else D.TEXT)
            if sel and focused:
                D.dotted_rect(cr, lx, y + 1, tw + 4, self.ROW - 2, (1, 1, 1))
        cr.restore()
        return True


class Spin(Gtk.Box):
    """Edit box + up/down control (UDS_ALIGNRIGHT), e.g. Number of copies."""

    def __init__(self, value=1, lo=1, hi=9999, width=47, height=20):
        super().__init__()
        self.lo, self.hi = lo, hi
        self.set_size_request(width, height)
        self.entry = Gtk.Entry()
        self.entry.set_has_frame(False)
        self.entry.set_width_chars(1)
        self.entry.get_style_context().add_class('paneless-filedlg-entry')
        self.entry.set_text(str(value))
        self.entry.set_margin_start(3)
        self.entry.set_margin_top(2)
        self.entry.set_margin_bottom(2)
        self.pack_start(self.entry, True, True, 0)
        self.arrows = Gtk.DrawingArea()
        self.arrows.set_size_request(16, -1)
        self.arrows.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.arrows.connect('draw', self._draw_arrows)
        self.arrows.connect('button-press-event', self._press)
        self.arrows.connect('button-release-event', self._release)
        self.pressed = 0
        self.pack_start(self.arrows, False, False, 0)
        self.connect('draw', self._draw)

    def value(self):
        try:
            return max(self.lo, min(self.hi, int(self.entry.get_text())))
        except ValueError:
            return self.lo

    def _draw(self, w, cr):
        a = w.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.WINDOW)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        return False

    def _draw_arrows(self, w, cr):
        a = w.get_allocation()
        h = (a.height - 4) // 2
        for k, (y, hh) in enumerate(((2, h), (2 + h, a.height - 4 - h))):
            x, ww = 0, a.width - 2
            D.fill(cr, x, y, ww, hh, D.FACE)
            if self.pressed == k + 1:
                D.edge(cr, x, y, ww, hh, D.SHADOW, D.SHADOW)
            else:
                D.raised_button(cr, x, y, ww, hh)
            cx = x + ww // 2 - 1
            cy = y + hh // 2 - 1
            D.set_rgb(cr, D.TEXT if self.get_sensitive() else D.SHADOW)
            for i in range(3):
                if k == 0:
                    cr.rectangle(cx - i, cy - 1 + i, 1 + 2 * i, 1)
                else:
                    cr.rectangle(cx - 2 + i, cy + i, 5 - 2 * i, 1)
            cr.fill()
        return True

    def _press(self, w, ev):
        a = w.get_allocation()
        self.pressed = 1 if ev.y < a.height / 2 else 2
        v = self.value() + (1 if self.pressed == 1 else -1)
        self.entry.set_text(str(max(self.lo, min(self.hi, v))))
        w.queue_draw()
        return True

    def _release(self, w, ev):
        self.pressed = 0
        w.queue_draw()
        return True


class Field(Gtk.Box):
    """Single-line edit in a sunken client edge (Pages:, margins)."""

    def __init__(self, text='', height=20):
        super().__init__()
        self.set_size_request(-1, height)
        self.entry = Gtk.Entry()
        self.entry.set_has_frame(False)
        self.entry.set_width_chars(1)
        self.entry.get_style_context().add_class('paneless-filedlg-entry')
        self.entry.set_text(text)
        self.entry.set_margin_start(3)
        self.entry.set_margin_end(2)
        self.entry.set_margin_top(2)
        self.entry.set_margin_bottom(2)
        self.pack_start(self.entry, True, True, 0)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        a = w.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.WINDOW if self.get_sensitive() else D.FACE)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        return False


class CollateIcon(Gtk.DrawingArea):
    """The two stacks of pages next to Collate (comdlg32 bitmap, refs/rk-print-general.gif)."""

    def __init__(self):
        super().__init__()
        self.collate = True
        self.set_size_request(100, 50)
        self.connect('draw', self._draw)

    def _page(self, cr, x, y, n, w):
        D.fill(cr, x, y, 17, 23, D.WINDOW)
        D.set_rgb(cr, D.SHADOW)
        cr.set_line_width(1)
        cr.rectangle(x + 0.5, y + 0.5, 16, 22)
        cr.stroke()
        D.fill(cr, x + 17, y + 1, 1, 23, D.TEXT)
        D.fill(cr, x + 1, y + 23, 17, 1, D.TEXT)
        lo = D.layout(w, str(n))
        tw, th = D.text_size(lo)
        D.draw_layout(cr, lo, x + 17 - tw - 4, y + 23 - th - 3)

    def _draw(self, w, cr):
        stacks = ((3, 2, 1), (3, 2, 1)) if self.collate else ((1, 1, 1), (2, 2, 2))
        for sx, labels in zip((5, 54), stacks):
            for k, n in enumerate(labels):        # back page first
                self._page(cr, sx + 24 - 12 * k, 15 + 6 * k, n, w)
        return True


# --------------------------------------------------------------------------------------- dialogs
def _radio(label, group=None):
    r = Gtk.RadioButton.new_with_mnemonic_from_widget(group, label)
    return r


def _check(label):
    return Gtk.CheckButton.new_with_mnemonic(label)


class _Base(Gtk.Window):
    def __init__(self, title, parent):
        super().__init__(title=title)
        w2k.install_css()
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_modal(True)
        self.loop = None
        self.result = None
        w2k.set_transient_for_xid(self, parent)
        if not parent:
            self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('delete-event', lambda *a: self.finish(None) or True)
        self.connect('key-press-event', self._esc)

    def _esc(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.finish(None)
            return True
        return False

    def finish(self, result):
        self.result = result
        self.hide()
        if self.loop:
            self.loop.quit()
        if getattr(self, 'on_done', None):
            cb, self.on_done = self.on_done, None
            cb(result)

    def run(self):
        self.loop = GLib.MainLoop()
        self.loop.run()
        self.destroy()
        return self.result


def _label(text, sens=True):
    l = Gtk.Label.new_with_mnemonic(text)
    l.set_xalign(0)
    l.set_sensitive(sens)
    return l


def ranges_to_gtk(text, n_pages=0):
    """'1-3, 5' (1-based) -> '0-2,4' (GtkPrintSettings page-ranges, 0-based)."""
    out = []
    for part in re.split(r'[,;\s]+', text.strip()):
        if not part:
            continue
        m = re.match(r'^(\d+)(?:-(\d*))?$', part)
        if not m:
            return None
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else (n_pages if m.group(2) == '' and n_pages else a)
        if a < 1 or b < a:
            return None
        out.append('%d-%d' % (a - 1, b - 1) if b != a else '%d' % (a - 1))
    return ','.join(out) if out else None


class PrintDialog(_Base):
    W, H = 458, 392

    def __init__(self, settings=None, title=None, parent=None, has_selection=False, current_page=-1,
                 n_pages=0):
        super().__init__('Print', parent)
        self.settings = dict(settings or {})
        self.n_pages = n_pages
        self.set_size_request(self.W, self.H)
        self.printers = list_printers()
        fx = Gtk.Fixed()
        fx.get_style_context().add_class('paneless-filedlg-face')
        self.add(fx)
        nb = self.nb = Gtk.Notebook()
        nb.set_size_request(446, 349)
        nb.get_style_context().add_class('paneless-filedlg-nb')
        fx.put(nb, 6, 7)
        nb.append_page(self._general(has_selection, current_page), Gtk.Label.new_with_mnemonic('General'))
        nb.append_page(self._layout_tab(), Gtk.Label.new_with_mnemonic('Layout'))
        nb.append_page(self._paper_tab(), Gtk.Label.new_with_mnemonic('Paper/Quality'))
        self.b_print = w2k.push_button('_Print')
        self.b_cancel = w2k.push_button('Cancel')
        self.b_apply = w2k.push_button('_Apply')
        self.b_apply.set_sensitive(False)
        fx.put(self.b_print, 215, 362)
        fx.put(self.b_cancel, 296, 362)
        fx.put(self.b_apply, 377, 362)
        self.b_print.connect('clicked', lambda b: self.on_print())
        self.b_cancel.connect('clicked', lambda b: self.finish(None))
        self.b_apply.connect('clicked', lambda b: self.b_apply.set_sensitive(False))
        _help(self, {
            'IDH_PRINT_CHOOSE_PRINTER': self.plist, 'IDH_PRINT_TO_FILE': self.to_file, 'IDH_PRINT_FIND_PRINTER': self.find,
            'IDH_PRINT_SETUP_DETAILS': [self.st_val, self.loc_val, self.com_val],
            'IDH_PRINT_RANGE': [self.r_all, self.r_sel, self.r_cur, self.r_pages, self.pages],
            'IDH_PRINT_COPIES': self.copies, 'IDH_PRINT_COLLATE': [self.collate, self.collate_icon],
            'IDH_PRINT_SETUP_ORIENT': [self.o_port, self.o_land, self.o_img],
            'IDH_PAGE_PAPER_SOURCE': self.source, 'IDH_PRINT_BTN': self.b_print, 'IDH_CANCEL': self.b_cancel,
            'IDH_COMM_APPLYNOW': self.b_apply})
        self.show_all()
        self.set_default(self.b_print)
        self.plist.grab_focus()

    # General -----------------------------------------------------------------------------------
    def _general(self, has_selection, current_page):
        fx = Gtk.Fixed()
        # notebook page origin = client (6+2, 28+?) ; coordinates below are client - (8, 30)
        ox, oy = 10, 33

        def put(w, x, y, ww=-1, hh=-1):
            if ww > 0 or hh > 0:
                w.set_size_request(ww, hh)
            fx.put(w, x - ox, y - oy)
        put(GroupBox('Select Printer'), 21, 41, 417, 169)
        self.plist = PrinterList()
        self.plist.items = [('Add Printer', 'addprinter16')] + [(p.name, 'printer16') for p in self.printers]
        put(self.plist, 31, 58, 396, 86)
        self.st_val = _label('')
        self.loc_val = _label('')
        self.com_val = _label('')
        for k, (t, v) in enumerate((('Status:', self.st_val), ('Location:', self.loc_val), ('Comment:', self.com_val))):
            put(_label(t), 33, 153 + 17 * k)
            put(v, 86, 153 + 17 * k)
        self.to_file = _check('Print to _file')
        put(self.to_file, 355, 152)
        self.to_file.connect('toggled', lambda c: self.b_print.set_sensitive(c.get_active() or self.plist.sel > 0))
        self.find = w2k.push_button('Fin_d Printer...')
        self.find.connect('clicked', lambda b: add_printer(True, self._reload))
        put(self.find, 352, 178, 75, 23)
        put(GroupBox('Page Range'), 21, 222, 224, 119)
        self.r_all = _radio('A_ll')
        self.r_sel = _radio('Selec_tion', self.r_all)
        self.r_cur = _radio('C_urrent Page', self.r_all)
        self.r_pages = _radio('Pa_ges:', self.r_all)
        self.r_sel.set_sensitive(has_selection)
        self.r_cur.set_sensitive(current_page >= 0)
        put(self.r_all, 31, 238)
        put(self.r_sel, 31, 259)
        put(self.r_cur, 108, 259)
        put(self.r_pages, 31, 282)
        self.pages = Field('1-%d' % self.n_pages if self.n_pages else '1-65535', 20)
        put(self.pages, 108, 282, 129, 20)
        self.pages.entry.connect('changed', lambda e: self.r_pages.set_active(True))
        hint = Gtk.Label(label='Enter either a single page number or a single\npage range.  For example, 5-12')
        hint.set_xalign(0)
        put(hint, 31, 304)
        put(GroupBox(''), 260, 222, 178, 119)
        put(_label('Number of _copies:'), 268, 241)
        self.copies = Spin(int(self.settings.get('n-copies', '1') or 1))
        put(self.copies, 360, 240, 47, 20)
        self.collate = _check('C_ollate')
        put(self.collate, 268, 283)
        self.collate_icon = CollateIcon()
        put(self.collate_icon, 330, 272, 100, 50)
        self.collate.set_active(self.settings.get('collate', 'true') != 'false')
        self.collate.connect('toggled', lambda c: self._collate_changed())
        self.copies.entry.connect('changed', lambda e: self._collate_changed())
        self.plist.connect('selected', lambda l, i: self._printer_changed(i))
        self.plist.connect('activated', lambda l, i: add_printer(done=self._reload) if i == 0 else self.on_print())
        # initial selection: settings' printer, else the default printer
        want = self.settings.get('printer')
        idx = next((i + 1 for i, p in enumerate(self.printers) if p.name == want), None)
        if idx is None:
            idx = next((i + 1 for i, p in enumerate(self.printers) if p.is_default), 1 if self.printers else 0)
        GLib.idle_add(lambda: self.plist.select(idx) and False)
        pp = self.settings.get('print-pages', 'all')
        {'selection': self.r_sel, 'current': self.r_cur, 'ranges': self.r_pages}.get(pp, self.r_all).set_active(True)
        self._collate_changed()
        return fx

    def _reload(self):
        """a printer may have been added; the new one is selected"""
        had = {p.name for p in self.printers}
        sel = self.printers[self.plist.sel - 1].name if 0 < self.plist.sel <= len(self.printers) else None
        new = list_printers()
        if not self.get_mapped() or {p.name for p in new} == had:
            return
        self.printers = new
        self.plist.items = [('Add Printer', 'addprinter16')] + [(p.name, 'printer16') for p in new]
        names = [p.name for p in new]
        want = next((n for n in names if n not in had), sel)
        self.plist.select(names.index(want) + 1 if want in names else 0)

    def _collate_changed(self):
        many = self.copies.value() > 1
        self.collate.set_sensitive(many)
        self.collate_icon.collate = self.collate.get_active()
        self.collate_icon.set_sensitive(many)
        self.collate_icon.queue_draw()

    def _printer_changed(self, i):
        if i == 0:
            self.st_val.set_text('')
            self.loc_val.set_text('')
            self.com_val.set_text('')
            self.b_print.set_sensitive(self.to_file.get_active())
            return
        p = self.printers[i - 1]
        self.st_val.set_text(p.status)
        self.loc_val.set_text(p.location)
        self.com_val.set_text(p.comment)
        self.b_print.set_sensitive(True)
        self._fill_paper(p)

    # Layout -----------------------------------------------------------------------------------
    def _layout_tab(self):
        fx = Gtk.Fixed()
        ox, oy = 10, 33

        def put(w, x, y, ww=-1, hh=-1):
            if ww > 0 or hh > 0:
                w.set_size_request(ww, hh)
            fx.put(w, x - ox, y - oy)
        put(GroupBox('Orientation'), 21, 41, 200, 90)
        self.o_port = _radio('_Portrait')
        self.o_land = _radio('_Landscape', self.o_port)
        put(self.o_port, 33, 62)
        put(self.o_land, 33, 90)
        self.o_img = Gtk.DrawingArea()
        self.o_img.connect('draw', self._draw_orient)
        put(self.o_img, 150, 58, 50, 50)
        put(GroupBox('Page Order'), 21, 141, 200, 76)
        self.po_front = _radio('Front to Back')
        self.po_back = _radio('Back to Front', self.po_front)
        put(self.po_front, 33, 162)
        put(self.po_back, 33, 186)
        put(_label('Pages Per _Sheet:'), 33, 236)
        self.nup = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        self.nup.set_items([(n, None, 0) for n in ('1', '2', '4', '6', '9', '16')], 0)
        put(self.nup, 130, 232, 70, 21)
        self.preview = Gtk.DrawingArea()
        self.preview.connect('draw', self._draw_preview)
        put(self.preview, 250, 60, 170, 200)
        self.adv1 = w2k.push_button('Ad_vanced...')
        put(self.adv1, 352, 314, 75, 23)
        self.adv1.connect('clicked', lambda b: self._advanced())
        land = self.settings.get('orientation') in ('landscape', 'reverse_landscape')
        (self.o_land if land else self.o_port).set_active(True)
        self.po_back.set_active(self.settings.get('reverse') == 'true')
        nu = self.settings.get('number-up', '1')
        opts = ['1', '2', '4', '6', '9', '16']
        if nu in opts:
            self.nup.set_active(opts.index(nu), emit=False)
        for w in (self.o_port, self.o_land):
            w.connect('toggled', lambda *a: (self.preview.queue_draw(), self._orient_icon()))
        self._orient_icon()
        return fx

    def _orient_icon(self):
        self.o_img.queue_draw()

    def _draw_orient(self, w, cr):
        """Win2K's orientation picture: a dog-eared page with a big 'A'."""
        port = self.o_port.get_active()
        pw, ph = (28, 36) if port else (36, 28)
        x, y = (50 - pw) // 2, (50 - ph) // 2
        D.fill(cr, x, y, pw, ph, D.WINDOW)
        D.set_rgb(cr, D.TEXT)
        cr.set_line_width(1)
        cr.move_to(x + 0.5, y + 0.5)
        cr.line_to(x + pw - 7.5, y + 0.5)
        cr.line_to(x + pw - 0.5, y + 7.5)
        cr.line_to(x + pw - 0.5, y + ph - 0.5)
        cr.line_to(x + 0.5, y + ph - 0.5)
        cr.close_path()
        cr.stroke()
        cr.move_to(x + pw - 7.5, y + 0.5)
        cr.line_to(x + pw - 7.5, y + 7.5)
        cr.line_to(x + pw - 0.5, y + 7.5)
        cr.stroke()
        fd = D.font_desc(w, bold=True, size_px=20, family='Times New Roman')
        lo = D.layout(w, 'A', fd)
        tw, th = D.text_size(lo)
        D.draw_layout(cr, lo, x + (pw - tw) // 2, y + (ph - th) // 2 + 1)
        return True

    def _draw_preview(self, w, cr):
        a = w.get_allocation()
        port = self.o_port.get_active()
        pw, ph = (85, 110) if port else (110, 85)
        x, y = (a.width - pw) // 2, (a.height - ph) // 2
        D.fill(cr, x + 4, y + 4, pw, ph, D.SHADOW)
        D.fill(cr, x, y, pw, ph, D.WINDOW)
        D.set_rgb(cr, D.TEXT)
        cr.set_line_width(1)
        cr.rectangle(x + 0.5, y + 0.5, pw - 1, ph - 1)
        cr.stroke()
        D.set_rgb(cr, D.SHADOW)
        for k in range(8, ph - 10, 6):
            cr.rectangle(x + 10, y + k, pw - 20 - (k * 7 % 23), 2)
        cr.fill()
        return True

    def _advanced(self):
        w2k.message_box(self, 'Advanced Options', 'Advanced printer options are set in the printer\'s Properties '
                        '(Printers folder).', 'info')

    # Paper/Quality ---------------------------------------------------------------------------
    def _paper_tab(self):
        fx = Gtk.Fixed()
        ox, oy = 10, 33

        def put(w, x, y, ww=-1, hh=-1):
            if ww > 0 or hh > 0:
                w.set_size_request(ww, hh)
            fx.put(w, x - ox, y - oy)
        put(GroupBox('Tray Selection'), 21, 41, 417, 90)
        put(_label('Paper _Source:'), 33, 66)
        self.source = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        put(self.source, 130, 62, 296, 21)
        put(_label('_Media:'), 33, 96)
        self.media = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        put(self.media, 130, 92, 296, 21)
        put(GroupBox(''), 21, 141, 417, 60)
        self.c_bw = _radio('Black & _White')
        self.c_col = _radio('C_olor', self.c_bw)
        put(self.c_bw, 33, 162)
        put(self.c_col, 200, 162)
        self.adv2 = w2k.push_button('Ad_vanced...')
        put(self.adv2, 352, 314, 75, 23)
        self.adv2.connect('clicked', lambda b: self._advanced())
        (self.c_bw if self.settings.get('use-color') == 'false' else self.c_col).set_active(True)
        return fx

    def _fill_paper(self, p):
        o = p.options() if p else {}
        src = o.get('InputSlot')
        self._src_keys = ['auto'] + ([v for v in src[1] if v.lower() != 'auto'] if src else [])
        self.source.set_items([('Automatically Select', None, 0)] + [(k, None, 0) for k in self._src_keys[1:]], 0)
        mt = o.get('MediaType')
        self._media_keys = (mt[1] if mt else ['Plain'])
        self.media.set_items([(k if k != 'Plain' else 'Plain Paper', None, 0) for k in self._media_keys], 0)
        cm = o.get('ColorModel')
        if cm and not any(v.lower() not in ('gray', 'grayscale', 'black', 'kgray') for v in cm[1]):
            self.c_col.set_sensitive(False)
            self.c_bw.set_active(True)

    # result ----------------------------------------------------------------------------------
    def on_print(self):
        i = self.plist.sel
        if i <= 0 and not self.to_file.get_active():
            return
        s = {}
        if i > 0:
            s['printer'] = self.printers[i - 1].name
        s['n-copies'] = str(self.copies.value())
        s['collate'] = 'true' if self.collate.get_active() else 'false'
        if self.r_sel.get_active():
            s['print-pages'] = 'selection'
        elif self.r_cur.get_active():
            s['print-pages'] = 'current'
        elif self.r_pages.get_active():
            r = ranges_to_gtk(self.pages.entry.get_text(), self.n_pages)
            if r is None:
                w2k.message_box(self, 'Print', 'Enter a page range, for example, 5-12.', 'warning')
                return
            s['print-pages'] = 'ranges'
            s['page-ranges'] = r
        else:
            s['print-pages'] = 'all'
        s['orientation'] = 'portrait' if self.o_port.get_active() else 'landscape'
        s['reverse'] = 'true' if self.po_back.get_active() else 'false'
        s['number-up'] = self.nup.items[self.nup.active][0]
        if getattr(self, '_src_keys', None) and self.source.active > 0:
            s['default-source'] = self._src_keys[self.source.active]
        if getattr(self, '_media_keys', None) and self.media.active >= 0:
            s['media-type'] = self._media_keys[self.media.active]
        s['use-color'] = 'true' if self.c_col.get_active() else 'false'
        if self.to_file.get_active():
            path = print_to_file_dialog(self)
            if not path:
                return
            s['output-uri'] = Gio.File.new_for_path(path).get_uri()
            s['output-file-format'] = 'pdf' if not path.lower().endswith('.ps') else 'ps'
            s['paneless-print-to-file'] = 'true'
        self.finish(s)


def print_to_file_dialog(parent):
    """Win2K 'Print to File': 'Output File Name:' edit, OK / Cancel."""
    dlg = _Base('Print to File', None)
    dlg.set_transient_for(parent)
    dlg.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    fx = Gtk.Fixed()
    fx.get_style_context().add_class('paneless-filedlg-face')
    dlg.add(fx)
    fx.put(_label('_Output File Name:'), 11, 11)
    fld = Field('', 20)
    fld.set_size_request(200, 20)
    fx.put(fld, 11, 28)
    ok = w2k.push_button('OK')
    cancel = w2k.push_button('Cancel')
    fx.put(ok, 222, 8)
    fx.put(cancel, 222, 37)
    dlg.set_size_request(308, 70)
    ok.connect('clicked', lambda b: dlg.finish(fld.entry.get_text().strip() or None))
    cancel.connect('clicked', lambda b: dlg.finish(None))
    fld.entry.connect('activate', lambda e: dlg.finish(fld.entry.get_text().strip() or None))
    dlg.show_all()
    dlg.set_default(ok)
    fld.entry.grab_focus()
    name = dlg.run()
    if not name:
        return None
    import shellns as ns
    if re.match(r'^[A-Za-z]:\\', name) or '%' in name or name.startswith('~'):
        u = ns.parse_address(name)       # C:\..., %USERPROFILE%\... -> the real path
        name = ns.path_of(u) if u else None
    elif not name.startswith('/'):
        name = os.path.join(ns.DOCS, name.replace('\\', '/'))
    return name


# --------------------------------------------------------------------------------------- page setup
PAPERS = [('Letter', 'na_letter', 8.5, 11), ('Legal', 'na_legal', 8.5, 14), ('Executive', 'na_executive', 7.25, 10.5),
          ('A4', 'iso_a4', 8.27, 11.69), ('A5', 'iso_a5', 5.83, 8.27), ('B5 (JIS)', 'jis_b5', 7.17, 10.12),
          ('Envelope #10', 'na_number-10', 4.125, 9.5), ('Envelope DL', 'iso_dl', 4.33, 8.66),
          ('Envelope C5', 'iso_c5', 6.38, 9.02), ('Envelope Monarch', 'na_monarch', 3.875, 7.5)]


class PageSetupDialog(_Base):
    """Win2K Page Setup (Notepad/WordPad): preview, Paper (Size, Source), Orientation, Margins (inches),
    OK / Cancel / Printer...  Layout from refs/informit-pagesetup-wordpad.jpg (scaled 1.3x there)."""
    W, H = 383, 434

    def __init__(self, paper=None, orientation=None, margins=None, parent=None, title=None):
        super().__init__(title or 'Page Setup', parent)
        self.set_size_request(self.W, self.H)
        self.printer = None
        fx = Gtk.Fixed()
        fx.get_style_context().add_class('paneless-filedlg-face')
        self.add(fx)
        self.preview = Gtk.DrawingArea()
        self.preview.set_size_request(120, 150)
        self.preview.connect('draw', self._draw_preview)
        fx.put(self.preview, 131, 10)
        g = GroupBox('Paper')
        g.set_size_request(363, 92)
        fx.put(g, 10, 172)
        fx.put(_label('Si_ze:'), 22, 210 - 6)
        self.size = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        self.size.set_size_request(247, 21)
        fx.put(self.size, 101, 199)
        fx.put(_label('_Source:'), 22, 243 - 6)
        self.source = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        self.source.set_size_request(247, 21)
        fx.put(self.source, 101, 232)
        self.source.set_items([('Automatically Select', None, 0)], 0)
        g2 = GroupBox('Orientation')
        g2.set_size_request(101, 92)
        fx.put(g2, 10, 280)
        self.port = _radio('P_ortrait')
        self.land = _radio('L_andscape', self.port)
        fx.put(self.port, 22, 309)
        fx.put(self.land, 22, 343)
        g3 = GroupBox('Margins (inches)')
        g3.set_size_request(250, 92)
        fx.put(g3, 123, 280)
        self.m = {}
        for key, label, x, y in (('left', '_Left:', 133, 312), ('right', '_Right:', 255, 312),
                                 ('top', '_Top:', 133, 346), ('bottom', '_Bottom:', 255, 346)):
            fx.put(_label(label), x, y - 2)
            f = Field('', 20)
            f.set_size_request(50, 20)
            fx.put(f, x + 56, y - 6)
            self.m[key] = f
        ok = w2k.push_button('OK')
        cancel = w2k.push_button('Cancel')
        prn = w2k.push_button('_Printer...')
        fx.put(ok, 129, 398)
        fx.put(cancel, 210, 398)
        fx.put(prn, 291, 398)
        ok.connect('clicked', lambda b: self.on_ok())
        cancel.connect('clicked', lambda b: self.finish(None))
        prn.connect('clicked', lambda b: self._printer())
        self.papers = list(PAPERS)
        names = [p[1] for p in self.papers]
        if paper and paper not in names:
            try:
                ps = Gtk.PaperSize.new(paper)
                self.papers.append((ps.get_display_name(), paper, ps.get_width(Gtk.Unit.INCH),
                                    ps.get_height(Gtk.Unit.INCH)))
                names.append(paper)
            except Exception:
                pass
        self.size.set_items([(p[0], None, 0) for p in self.papers], names.index(paper) if paper in names else 0)
        self.size.connect('changed', lambda *a: self.preview.queue_draw())
        (self.land if orientation == 'landscape' else self.port).set_active(True)
        for w in (self.port, self.land):
            w.connect('toggled', lambda *a: self.preview.queue_draw())
        mg = margins or [1.0, 1.0, 1.25, 1.25]       # top, bottom, left, right (Notepad defaults)
        for key, v in zip(('top', 'bottom', 'left', 'right'), mg):
            self.m[key].entry.set_text(('%.2f' % v).rstrip('0').rstrip('.'))
            self.m[key].entry.connect('changed', lambda *a: self.preview.queue_draw())
        _help(self, {
            'IDH_PAGE_SAMPLE': self.preview, 'IDH_PAGE_PAPER_SIZE': self.size, 'IDH_PAGE_PAPER_SOURCE': self.source,
            'IDH_PAGE_ORIENTATION': [self.port, self.land], 'IDH_PAGE_MARGINS': list(self.m.values()),
            'IDH_PAGE_PRINTER': prn, 'IDH_OK': ok, 'IDH_CANCEL': cancel})
        self.show_all()
        self.set_default(ok)

    def _margins(self):
        out = []
        for key in ('top', 'bottom', 'left', 'right'):
            try:
                out.append(max(0.0, float(self.m[key].entry.get_text())))
            except ValueError:
                out.append(0.0)
        return out

    def _draw_preview(self, w, cr):
        a = w.get_allocation()
        name, gname, pw, ph = self.papers[max(0, self.size.active)]
        if self.land.get_active():
            pw, ph = ph, pw
        sc = min((a.width - 10) / pw, (a.height - 10) / ph)
        W, H = int(pw * sc), int(ph * sc)
        x, y = (a.width - W - 6) // 2, (a.height - H - 6) // 2
        D.fill(cr, x + 6, y + 6, W, H, D.SHADOW)
        D.fill(cr, x, y, W, H, D.WINDOW)
        D.set_rgb(cr, D.TEXT)
        cr.set_line_width(1)
        cr.rectangle(x + 0.5, y + 0.5, W - 1, H - 1)
        cr.stroke()
        t, b, l, r = self._margins()
        mx, my = x + int(l * sc), y + int(t * sc)
        mw, mh = W - int((l + r) * sc), H - int((t + b) * sc)
        if mw > 2 and mh > 2:
            cr.save()
            cr.set_dash([1, 1])
            D.set_rgb(cr, D.SHADOW)
            cr.rectangle(mx + 0.5, my + 0.5, mw - 1, mh - 1)
            cr.stroke()
            cr.restore()
            # greeked text: words of varying length on 1 px lines, 4 px apart (like the comdlg sample)
            D.set_rgb(cr, D.TEXT)
            seed = 7
            for k in range(3, mh - 3, 4):
                xx = mx + 2
                end = mx + mw - 2 - (k * 5 % 13 if (k // 4) % 6 != 5 else mw // 2)
                while xx < end:
                    seed = (seed * 1103515245 + 12345) & 0x7fffffff
                    wl = 3 + seed % 9
                    cr.rectangle(xx, my + k, min(wl, end - xx), 1)
                    xx += wl + 2
            cr.fill()
        return True

    def _printer(self):
        printers = list_printers()
        dlg = _Base('Page Setup', None)
        dlg.set_transient_for(self)
        dlg.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        fx = Gtk.Fixed()
        fx.get_style_context().add_class('paneless-filedlg-face')
        dlg.add(fx)
        g = GroupBox('Printer')
        g.set_size_request(363, 132)
        fx.put(g, 10, 10)
        fx.put(_label('_Name:'), 22, 37)
        cb = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        cb.set_size_request(220, 21)
        fx.put(cb, 72, 33)
        cb.set_items([(p.name, None, 0) for p in printers],
                     next((i for i, p in enumerate(printers) if p.is_default), 0))
        vals = []
        for k, t in enumerate(('Status:', 'Type:', 'Where:', 'Comment:')):
            fx.put(_label(t), 22, 64 + 18 * k)
            v = _label('')
            fx.put(v, 82, 64 + 18 * k)
            vals.append(v)

        def upd(*a):
            if 0 <= cb.active < len(printers):
                p = printers[cb.active]
                vals[0].set_text(p.status)
                vals[1].set_text(p.comment)
                vals[2].set_text(p.location)
                vals[3].set_text('')
        cb.connect('changed', upd)
        upd()
        props = w2k.push_button('P_roperties...')
        props.connect('clicked', lambda b: preferences(printers[cb.active].name if 0 <= cb.active < len(printers) else ''))
        fx.put(props, 298, 32)
        net = w2k.push_button('Net_work...')
        fx.put(net, 10, 154)
        ok = w2k.push_button('OK')
        cancel = w2k.push_button('Cancel')
        fx.put(ok, 217, 154)
        fx.put(cancel, 298, 154)
        ok.connect('clicked', lambda b: dlg.finish(printers[cb.active].name if printers else None))
        cancel.connect('clicked', lambda b: dlg.finish(None))
        dlg.set_size_request(383, 188)
        dlg.show_all()
        dlg.set_default(ok)
        r = dlg.run()
        if r:
            self.printer = r

    def on_ok(self):
        name, gname, pw, ph = self.papers[max(0, self.size.active)]
        self.finish({'paper': gname, 'orientation': 'landscape' if self.land.get_active() else 'portrait',
                     'margins': self._margins(), 'printer': self.printer, 'width': pw, 'height': ph,
                     'display': name})
