"""Shared Win2K widgets for the MENT2K network/Bluetooth tools (GTK3).

Conventions follow apps/ment2k-cpl: the MENT2K GTK theme draws the classic controls,
this module adds the few Win2K details the theme cannot know about (client edges,
group boxes, 75x23 buttons, property-sheet layout, Wizard97 pages).
"""
import os
import shlex
import subprocess

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib, GObject, GdkPixbuf, Pango  # noqa: E402

SHARE = os.environ.get('MENT2K_NET_SHARE', '/usr/share/ment2k/network')
MOCK = os.environ.get('MENT2K_NET_MOCK') == '1'
READONLY = os.environ.get('MENT2K_NET_READONLY') == '1'

CSS = b"""
.ment2k-sunken {
  margin: 0; padding: 0;
  border-style: solid; border-width: 1px; border-image: none; border-radius: 0;
  border-color: #808080 #ffffff #ffffff #808080;
  box-shadow: inset 1px 1px #404040, inset -1px -1px #d4d0c8;
  background-color: #ffffff; }
.ment2k-white, .ment2k-white text, .ment2k-white viewport { background-color: #ffffff; }
treeview.ment2k-white:selected, treeview.ment2k-white:selected:backdrop { background-color: #0a246a; color: #ffffff; }
iconview.ment2k-white:selected, iconview.ment2k-white:selected:backdrop { background-color: transparent; color: #ffffff; }
.ment2k-button { min-width: 69px; min-height: 17px; padding: 2px 3px; }
.ment2k-sheet > stack { padding: 6px; }
frame.ment2k-group > border {
  border-style: solid; border-width: 1px; border-image: none; border-radius: 0;
  border-color: #808080; box-shadow: inset 1px 1px #ffffff, 1px 1px #ffffff; }
.ment2k-etched { min-height: 2px; background: none; border-style: solid; border-width: 1px 0;
  border-color: #808080 transparent #ffffff transparent; }
.ment2k-wizard-header { background-color: #ffffff; }
.ment2k-wizard-title { font-weight: bold; }
.ment2k-title12 { font-family: Verdana, Tahoma; font-size: 12pt; }
.ment2k-title13 { font-family: Tahoma; font-size: 13pt; font-weight: bold; }
.ment2k-webview { background-color: #ffffff; }
.ment2k-webview-title { font-family: Verdana, Tahoma; font-size: 13pt; font-weight: bold; }
.ment2k-wvline { min-height: 2px; background-color: #6699cc; }
.ment2k-statusbar { border-style: solid; border-width: 1px; border-color: #808080 #ffffff #ffffff #808080; padding: 1px 3px; }
.ment2k-address { padding: 1px 3px; }
"""

_css_done = False


def dialog_frame(win, resize=False):
    """Win2K dialogs have a Close box only (no Minimize/Maximize): set MWM functions."""
    def realize(w):
        gw = w.get_window()
        if gw:
            f = Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE
            if resize:
                f |= Gdk.WMFunction.RESIZE
            gw.set_functions(f)
    win.connect('realize', realize)


def setup_css():
    global _css_done
    if _css_done:
        return
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done = True


def spawn(cmd):
    if isinstance(cmd, str):
        cmd = shlex.split(cmd)
    try:
        subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError as e:
        message(None, "Windows cannot find '%s'. %s" % (cmd[0], e.strerror), Gtk.MessageType.ERROR)
        return False


KIND_ICON = {Gtk.MessageType.INFO: 'dialog-information', Gtk.MessageType.WARNING: 'dialog-warning',
             Gtk.MessageType.ERROR: 'dialog-error', Gtk.MessageType.QUESTION: 'dialog-question'}


class MessageBox(Gtk.Window):
    """Win2K MessageBox: 32px icon at the left, text, buttons centred ([Yes] [No] order)."""

    def __init__(self, parent, text, kind=Gtk.MessageType.INFO, title=None, buttons=('OK',),
                 on_response=None, extra=None):
        super().__init__(title=title or (parent.get_title() if parent else
                                         'Network and Dial-up Connections'))
        setup_css()
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        dialog_frame(self)
        self.set_skip_taskbar_hint(parent is not None)
        if parent:
            self.set_transient_for(parent)
            self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        else:
            self.set_position(Gtk.WindowPosition.CENTER)
        self.result = None
        self.on_response = on_response
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        v.set_border_width(11)
        h = Gtk.Box(spacing=12)
        img = icon(KIND_ICON.get(kind, 'dialog-information'), 32)
        img.set_valign(Gtk.Align.START)
        h.pack_start(img, False, False, 0)
        tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        l = label(text, wrap=True, width=56)
        l.set_margin_top(2)
        tv.pack_start(l, False, False, 0)
        if extra:
            tv.pack_start(extra, False, False, 0)
        h.pack_start(tv, True, True, 0)
        v.pack_start(h, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.CENTER)
        self.btns = []
        for i, b in enumerate(buttons):
            bt = button(b, lambda r=b: self.respond(r))
            row.pack_start(bt, False, False, 0)
            self.btns.append(bt)
        v.pack_start(row, False, False, 0)
        self.add(v)
        self.connect('delete-event', lambda *_: self.respond(buttons[-1]) or True)
        self.connect('key-press-event', self._key)
        self.show_all()
        if self.btns:
            self.btns[0].grab_focus()

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.respond(self.btns[-1].get_label().replace('_', ''))
            return True
        if ev.state & Gdk.ModifierType.MOD1_MASK:
            for b in self.btns:
                t = b.get_label()
                if '_' in t and t[t.index('_') + 1].lower() == chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower():
                    b.clicked()
                    return True
        return False

    def respond(self, r):
        self.result = r.replace('_', '')
        cb, self.on_response = self.on_response, None
        self.destroy()
        if cb:
            cb(self.result)
        if getattr(self, '_loop', None):
            self._loop.quit()

    def run(self):
        self.set_modal(True)
        self._loop = GLib.MainLoop()
        self._loop.run()
        return self.result


def message(parent, text, kind=Gtk.MessageType.INFO, title=None, buttons=('OK',)):
    from ment2k_words import plain
    text = plain(text)
    return MessageBox(parent, text, kind, title, buttons).run()


def ask(parent, text, title=None):
    return message(parent, text, Gtk.MessageType.QUESTION, title, ('_Yes', '_No')) == 'Yes'


def readonly_refused(parent=None):
    """Called before every state-changing action; True = refuse (test mode)."""
    if READONLY:
        message(parent, 'This action is disabled in read-only test mode.\n'
                        '(MENT2K_NET_READONLY=1: nothing on this computer was changed.)',
                Gtk.MessageType.WARNING)
        return True
    return False


def icon(name, size=32):
    img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DIALOG if size >= 32 else Gtk.IconSize.MENU)
    img.set_pixel_size(size)
    return img


def art(widget_scale, name):
    """Crisp 1x/2x bitmap from SHARE (name.png / name@2.png) as a cairo surface."""
    scale = 2 if widget_scale >= 2 else 1
    p = os.path.join(SHARE, name + ('@2' if scale == 2 else '') + '.png')
    if not os.path.exists(p):
        p = os.path.join(SHARE, name + '.png')
        scale = 1
    pb = GdkPixbuf.Pixbuf.new_from_file(p)
    return Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)


EXPLORER_BANNER = '/usr/lib/ment2k-explorer/res/webview-banner.png'


def webview_banner(icon_name):
    """Win2K Web-view header: the colour watermark Explorer uses (134x51) with the
    folder's 32 px icon at (12, 11), as in ment2k-explorer's chrome.py. Falls back to
    the old network bitmap when Explorer's resource is absent."""
    if not os.path.exists(EXPLORER_BANNER):
        return art_image('webview-header')
    src = GdkPixbuf.Pixbuf.new_from_file(EXPLORER_BANNER)
    da = Gtk.DrawingArea()
    da.set_size_request(src.get_width(), src.get_height())

    def draw(w, cr):
        s = w.get_scale_factor()
        pb = src if s == 1 else src.scale_simple(src.get_width() * s, src.get_height() * s,
                                                  GdkPixbuf.InterpType.NEAREST)
        cr.set_source_surface(Gdk.cairo_surface_create_from_pixbuf(pb, s, None), 0, 0)
        cr.paint()
        info = Gtk.IconTheme.get_default().lookup_icon_for_scale(
            icon_name, 32, s, Gtk.IconLookupFlags.FORCE_SIZE)
        if info is not None:
            try:
                cr.set_source_surface(Gdk.cairo_surface_create_from_pixbuf(info.load_icon(), s, None), 12, 11)
                cr.paint()
            except GLib.Error:
                pass
        return False
    da.connect('draw', draw)
    return da


def art_image(name, scale_hint=None):
    img = Gtk.Image()

    def realize(w):
        w.set_from_surface(art(w.get_scale_factor(), name))
    img.connect('realize', realize)
    try:
        img.set_from_surface(art(scale_hint or Gdk.Display.get_default()
                                 .get_monitor(0).get_scale_factor(), name))
    except Exception:
        pass
    return img


def label(text, bold=False, wrap=False, xalign=0.0, selectable=False, width=None, mnemonic=False):
    l = Gtk.Label(xalign=xalign, yalign=0.5)
    if mnemonic:
        l.set_text_with_mnemonic(text)
    elif bold:
        l.set_markup('<b>%s</b>' % GLib.markup_escape_text(text))
    else:
        l.set_text(text)
    if wrap:
        l.set_line_wrap(True)
        l.set_line_wrap_mode(Pango.WrapMode.WORD)
        l.set_max_width_chars(width or 50)
        l.set_yalign(0.0)
    l.set_selectable(selectable)
    return l


def big_title(text, size=12, width=None):
    """Win2K wizard/Web-view titles: Verdana Bold (Tahoma Bold where Verdana is absent)."""
    l = Gtk.Label(label=text, xalign=0.0)
    l.get_style_context().add_class('ment2k-title%d' % size)
    if width:
        l.set_line_wrap(True)
        l.set_max_width_chars(width)
    return l


def button(text, cb=None, sensitive=True):
    b = Gtk.Button.new_with_mnemonic(text)
    b.get_style_context().add_class('ment2k-button')
    if text in ('< _Back', '_Next >'):
        b.get_style_context().add_class('ment2k-wizard-button')        # 75 px, not 77
    b.set_sensitive(sensitive)
    if cb:
        b.connect('clicked', lambda *_: cb())
    return b


def group(title, child):
    f = Gtk.Frame(label=title)
    f.get_style_context().add_class('ment2k-group')
    child.set_margin_start(9)
    child.set_margin_end(9)
    child.set_margin_top(6)
    child.set_margin_bottom(9)
    f.add(child)
    return f


def sunken(child, white=True):
    sw = Gtk.ScrolledWindow()
    sw.set_shadow_type(Gtk.ShadowType.NONE)
    sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sw.get_style_context().add_class('ment2k-sunken')
    if white:
        child.get_style_context().add_class('ment2k-white')
    sw.add(child)
    return sw


def etched():
    s = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
    s.get_style_context().add_class('ment2k-etched')
    return s


def fmt_int(n):
    return '{:,}'.format(int(n))


def fmt_duration(sec):
    sec = max(0, int(sec))
    d, sec = divmod(sec, 86400)
    h, sec = divmod(sec, 3600)
    m, s = divmod(sec, 60)
    t = '%02d:%02d:%02d' % (h, m, s)
    return ('%d day%s %s' % (d, '' if d == 1 else 's', t)) if d else t


def fmt_speed_kbit(kbit):
    """as netshell.dll writes a speed: one decimal, the rest cut off; bps, Kbps, Mbps, Gbps or Tbps (its strings 23030 to 23034)"""
    if not kbit:
        return ''
    n, rest, unit = int(kbit) * 1000, 0, 0
    while n >= 1000 and unit < 4:
        n, rest, unit = n // 1000, n % 1000, unit + 1
    return '%d.%d %s' % (n, rest // 100, ('bps', 'Kbps', 'Mbps', 'Gbps', 'Tbps')[unit])


class Bars(Gtk.DrawingArea):
    """Vendor-utility signal meter: five green bars of rising height (ORiNOCO style)."""

    def __init__(self, level=0, width=46, height=14):
        super().__init__()
        self.level = level            # 0..5
        self.set_size_request(width, height)
        self.connect('draw', self.on_draw)

    def set_level(self, level):
        if level != self.level:
            self.level = level
            self.queue_draw()

    def on_draw(self, w, cr):
        draw_bars(cr, 0, 0, self.get_allocated_width(), self.get_allocated_height(), self.level)


def draw_bars(cr, x, y, w, h, level, n=5):
    bw = max(3, (w - (n - 1) * 2) // n)
    for i in range(n):
        bh = max(3, round(h * (i + 1) / n))
        bx = x + i * (bw + 2)
        by = y + h - bh
        cr.set_source_rgb(0, 0, 0)                     # 1px black frame
        cr.rectangle(bx, by, bw, bh)
        cr.fill()
        if i < level:
            cr.set_source_rgb(0, 1, 0)                 # lit: Win2K bright green
        else:
            cr.set_source_rgb(0.75, 0.75, 0.75)        # unlit: silver
        cr.rectangle(bx + 1, by + 1, bw - 2, bh - 2)
        cr.fill()


def strength_to_bars(pct):
    if pct is None or pct <= 0:
        return 0
    return min(5, 1 + int(pct) // 20) if pct > 5 else 1


class BarsRenderer(Gtk.CellRenderer):
    """List-view cell with the signal bars (vector drawn: crisp at 2x)."""
    level = GObject.Property(type=int, default=0)

    def do_get_size(self, widget, cell_area):
        return (0, 0, 40, 14)

    def do_render(self, cr, widget, background_area, cell_area, flags):
        h = 12
        y = cell_area.y + (cell_area.height - h) // 2
        draw_bars(cr, cell_area.x + 3, y, 33, h, self.level)


def list_view(columns, icon_col=False):
    """Report-style TreeView. columns: [(title, width)]; model = [icon-name?] + str* + object."""
    types = ([str] if icon_col else []) + [str] * len(columns) + [object]
    store = Gtk.ListStore(*types)
    tv = Gtk.TreeView(model=store)
    tv.set_headers_visible(True)
    off = 1 if icon_col else 0
    for i, (title, width) in enumerate(columns):
        col = Gtk.TreeViewColumn(title)
        if i == 0 and icon_col:
            pr = Gtk.CellRendererPixbuf()
            col.pack_start(pr, False)
            col.add_attribute(pr, 'icon-name', 0)
        tr = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        col.pack_start(tr, True)
        col.add_attribute(tr, 'text', i + off)
        col.set_resizable(True)
        col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        col.set_fixed_width(width)
        tv.append_column(col)
    return tv, store


class Sheet(Gtk.Window):
    """Win2K property sheet. buttons: list of (label, callback); last ones right-aligned."""

    def __init__(self, title, icon_name, width=None, buttons=(('Close', None),), parent=None,
                 app=None):
        super().__init__(title=title)
        setup_css()
        if app:
            self.set_application(app)
        self.set_icon_name(icon_name)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(False)
        dialog_frame(self)
        if parent:
            self.set_transient_for(parent)
            self.set_modal(True)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.set_border_width(6)
        self.add(outer)
        self.notebook = Gtk.Notebook()
        self.notebook.get_style_context().add_class('ment2k-sheet')
        if width:
            self.notebook.set_size_request(width - 12, -1)
        outer.pack_start(self.notebook, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.END)
        self.buttons = {}
        for text, cb in buttons:
            b = button(text, cb or self.destroy)
            row.pack_start(b, False, False, 0)
            self.buttons[text.replace('_', '')] = b
        outer.pack_start(row, False, False, 0)
        self.connect('key-press-event', self._on_key)

    def _on_key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def page(self, title, child=None):
        box = child or Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(6)
        self.notebook.append_page(box, Gtk.Label(label=title))
        return box


def grid_rows(rows, col_spacing=12, row_spacing=6):
    """Label/value grid; rows: [(caption, widget-or-str)]. Returns (grid, {caption: widget})."""
    g = Gtk.Grid(column_spacing=col_spacing, row_spacing=row_spacing)
    widgets = {}
    for r, (cap, val) in enumerate(rows):
        g.attach(label(cap), 0, r, 1, 1)
        w = label(val) if isinstance(val, str) else val
        if isinstance(w, Gtk.Label):
            w.set_hexpand(True)
        g.attach(w, 1, r, 1, 1)
        widgets[cap] = w
    return g, widgets


def popup_menu(items, event=None, widget=None):
    """items: [(label, callback, sensitive, bold)] or None for separator."""
    m = Gtk.Menu()
    for it in items:
        if it is None:
            m.append(Gtk.SeparatorMenuItem())
            continue
        text, cb, sens, bold = (list(it) + [True, False])[:4]
        mi = Gtk.MenuItem.new_with_mnemonic(text)
        if bold:
            mi.get_child().set_markup('<b>%s</b>' % GLib.markup_escape_text(text.replace('_', '')))
        mi.set_sensitive(bool(sens) and cb is not None)
        if cb:
            mi.connect('activate', lambda _w, c=cb: GLib.idle_add(lambda: (c(), False)[1]))
        m.append(mi)
    m.show_all()
    return m


def fill_again(bar):
    """One block more, and from the start when the bar is full: for work whose length nobody knows.
    Windows 2000 has no bar whose blocks run to and fro (that came with XP)."""
    f = bar.get_fraction()
    bar.set_fraction(0.0 if f >= 0.999 else min(1.0, f + 0.05))
    return True
