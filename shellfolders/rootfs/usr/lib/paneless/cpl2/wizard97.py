"""The Windows 2000 wizard frame (Wizard97) and small dialogs with fixed positions, shared by the Add Printer, TCP/IP port and
Network Connection wizards. Positions are pixels inside the window's client area, measured on real screenshots
(refs/digi-addprinter-*.jpg, snapgear-ncw-*.png). The pictures of the Add Printer and the Network Connection wizard are the
CD's own (printui.dll 426 and 427, netshell.dll 21201 and 21202); the other line drawings are made here."""
import math
import threading

from cplbase import Gtk, Gdk, GLib, message, paint, pixbuf
from hdwwiz import text, _area, _white, NAVY, DARK, WHITE
from w2kdlg import Etched, _box_css

W, H = 497, 313

css = Gtk.CssProvider()
# the templates of these wizards say "MS Shell Dlg": Microsoft Sans Serif in Windows 2000
css.load_from_data(b'.w97-face, .w97-face * { font-family: "PANELESS MS Shell Dlg", Tahoma; font-size: 8pt; } '
                   b'treeview.w2k-list { -GtkTreeView-vertical-separator: 0; -GtkTreeView-expander-size: 14; } '
                   # the heading of a list on a wizard page: 17 px, its text 4 px below the edge, 1 px of the list's own colour under it (measured)
                   b'.w97-page treeview.w2k-list header button { padding-top: 1px; padding-bottom: 4px; margin-bottom: 2px; min-height: 0; } '
                   b'.w97-page treeview.w2k-list:disabled, .w97-page treeview.w2k-list:disabled header button, .w97-page treeview.w2k-list:disabled header button * { color: #000000; text-shadow: none; } .w97-page treeview.w2k-list:disabled, .w97-page treeview.w2k-list:disabled header { background-color: #d4d0c8; } '
                   b'treeview.w2k-labels:selected, treeview.w2k-labels:selected:focus { background-color: transparent; background-image: none; } '
                   b'textview.w2k-grey text { background-color: #d4d0c8; } '
                   # as in w2kdlg: the button fills its 75 x 23 px, the 13 px box of a choice lies at the control's left edge
                   b'.w97-face button.paneless-cpl2-sized { margin-bottom: 0; padding-bottom: 1px; } '
                   b'.w97-page checkbutton > check, .w97-page radiobutton > radio { min-width: 13px; min-height: 13px; margin: 0; padding: 0; } '
                   + _box_css().replace(b'.paneless-dlgpage', b'.w97-page'))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


def poly(cr, pts, close=True):
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    if close:
        cr.close_path()


def art_printer(cr, c):
    cr.set_source_rgb(*c)
    cr.set_line_width(1.7)
    poly(cr, ((22.5, 8.5), (7.5, 23), (24.5, 31.5), (39, 17.5)), False); cr.stroke()
    poly(cr, ((7.5, 23), (7.5, 33), (24.5, 42.5)), False); cr.stroke()
    poly(cr, ((24.5, 31.5), (40, 17), (40, 29), (25, 43))); cr.fill()
    poly(cr, ((25.5, 5.8), (36.3, 11.2), (36, 15.5), (28.5, 24.5), (17, 19.5), (23.5, 9.5))); cr.stroke()
    poly(cr, ((24, 25), (28, 27), (24.8, 30), (20.8, 28))); cr.fill()


def art_plug(cr, c):
    cr.set_source_rgb(*c)
    cr.set_line_width(2)
    poly(cr, ((6.5, 23), (15.5, 14), (21, 9.5), (28, 12.5), (31, 16), (27, 27), (17, 36.5), (6.5, 30))); cr.stroke()
    cr.move_to(15.5, 14); cr.line_to(27, 20.5); cr.stroke()
    poly(cr, ((27, 20), (33, 12), (31, 22), (17, 36.5), (16, 31))); cr.fill()
    for k in range(4):                                         # contacts
        cr.move_to(8.5 + 2.6 * k, 24 + 1.6 * k); cr.line_to(12 + 2.6 * k, 20.5 + 1.6 * k)
    cr.stroke()
    cr.set_line_width(1.8)                                     # cable
    cr.move_to(27, 11); cr.curve_to(31, 4, 41, 5, 42, 17); cr.curve_to(43, 28, 41, 36, 37.5, 41.5); cr.line_to(32, 39.5)
    cr.curve_to(36, 33, 37.5, 26, 34.5, 13.5); cr.stroke()


def art_port(cr, c):
    cr.set_source_rgb(*c)
    poly(cr, ((18, 4), (33, 4), (33, 14), (43, 21), (43, 24), (36, 23), (30.5, 19), (26, 24.5), (17, 19), (20, 14))); cr.fill()
    poly(cr, ((5, 19), (18, 27), (18, 33), (5, 26))); cr.fill()
    poly(cr, ((5.5, 30), (18, 37.5), (18, 42), (6.5, 34))); cr.fill()
    cr.set_line_width(1.6)
    for a, b in (((9, 18.5), (20, 25)), ((18, 27), (43, 23)), ((18, 38), (43, 32)), ((18, 42), (43, 36))):
        cr.move_to(*a); cr.line_to(*b)
    cr.stroke()


def art_globe(cr, c):
    cr.set_source_rgb(*c)
    cr.set_line_width(1.6)
    for rx in (21, 13, 4):
        cr.save(); cr.translate(24, 24); cr.rotate(0.35); cr.scale(rx, 21); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore(); cr.stroke()
    for y in (-13, 0, 13):
        h = math.sqrt(21 * 21 - y * y)
        cr.save(); cr.translate(24, 24); cr.rotate(0.35); cr.move_to(-h, y); cr.curve_to(-h / 2, y + 5, h / 2, y + 5, h, y); cr.restore(); cr.stroke()


def px(fixed, w, x, y, cx=None, cy=None):
    fixed.put(w, x, y)
    if cx:
        w.set_size_request(cx, cy or -1)
        if isinstance(w, Gtk.Label):
            w.set_line_wrap(True); w.set_max_width_chars(1)
        elif isinstance(w, Gtk.Entry):
            w.set_width_chars(1)
    return w


class PPage(Gtk.Fixed):
    def at(self, *a):
        return px(self, *a)

    def choice(self, w, x, y):
        """a check box or radio button at its place in the template (16 px high)"""
        return px(self, w, x, y, -1, 16)


class FixedPage(PPage):
    """a property page of exactly this size, whatever its children would like"""
    font_class = 'w2k-tahoma'                               # add_page() asks every page of a sheet for its font

    def __init__(self, w, h):
        super().__init__()
        self.pw, self.ph = w, h

    def do_get_preferred_width(self):
        return self.pw, self.pw

    def do_get_preferred_height(self):
        return self.ph, self.ph


# the CD's bitmaps of a wizard: the drawing they stand for -> (left side of the first page, corner of the others)
PICTURES = {art_printer: 'wizard-printer', art_plug: 'wizard-network'}


class Exterior(PPage):
    def __init__(self, title, art, big):
        super().__init__()
        self.get_style_context().add_class('w97-page')

        cd = PICTURES.get(art)
        cd = cd if cd and pixbuf(cd) else None

        def mark(w, cr):
            if cd:
                paint(cr, cd, 0, 0)
                return True
            cr.set_source_rgb(*DARK); cr.paint()
            cr.save(); cr.rectangle(0, 0, 164, H); cr.clip()
            if big is art:
                cr.translate(-122, -6); cr.scale(7.8, 7.8)
            else:
                cr.translate(10, 54); cr.scale(6.6, 6.6)
            big(cr, NAVY); cr.restore()
            cr.set_source_rgb(*WHITE); cr.rectangle(88, 16, 60, 60); cr.fill()
            cr.set_source_rgb(0, 0, 0); cr.rectangle(91, 19, 54, 54); cr.fill()
            cr.translate(94, 21); art(cr, WHITE)
            return True
        self.put(_area(W, H, _white), 0, 0)
        self.put(_area(164, H, mark), 0, 0)
        self.at(text('', 300, markup='<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288" line_height="18432">%s</span>' % GLib.markup_escape_text(title)), 173, 13)


class Interior(PPage):
    def __init__(self, title, sub, art):
        super().__init__()
        self.get_style_context().add_class('w97-page')

        cd = PICTURES.get(art, '') + '-head'
        cd = cd if pixbuf(cd) else None

        def head(w, cr):
            if cd:
                paint(cr, cd, 0, 0)
                return True
            cr.set_source_rgb(*DARK); cr.paint(); art(cr, WHITE)
            return True
        self.put(_area(W, 58, _white), 0, 0)
        self.put(text(title, bold=True), 22, 10)
        self.put(text(sub, 380), 44, 25)
        self.put(_area(49, 49, head), W - 54, 5)
        e = Etched('horz'); e.set_size_request(W, 2); self.put(e, 0, 58)


def sized(label, cb, w=75, h=23):
    b = Gtk.Button.new_with_mnemonic(label)
    for c in ('paneless-button', 'paneless-cpl2-sized'):
        b.get_style_context().add_class(c)
    b.set_size_request(w, h)
    if cb:
        b.connect('clicked', lambda *_: cb())
    else:
        b.set_sensitive(False)
    return b


def radio(label, group=None, bold=False):
    r = Gtk.RadioButton.new_with_mnemonic_from_widget(group, label)
    if bold:
        l = r.get_child()
        l.set_markup_with_mnemonic('<b>%s</b>' % GLib.markup_escape_text(label))
    return r


def enter(win, ev):
    """Enter in a closed drop-down list, a list, a radio button, a check box, a slider or nothing at all presses the default button, as in
    Win2K (IsDialogMessage); GTK opens the list, ticks its line or does nothing"""
    f = win.get_focus()
    if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (
            f is None or isinstance(f, (Gtk.CheckButton, Gtk.TreeView, Gtk.IconView, Gtk.Scale, Gtk.Label)) or f.get_ancestor(Gtk.ComboBox) is not None and not isinstance(f, Gtk.Entry)):
        b = win.get_default_widget()                   # not activate_default(): that opens the list when the button is grey
        if b is not None and b.is_sensitive():
            b.activate()
        return True
    return False


class Wizard(Gtk.Window):
    """Subclasses fill self.stack in pages() and answer next_page(name) -> name | None (stay). 'finish' is the last page."""
    title, art, big, icon_name = '', None, None, None
    close_button = False

    def __init__(self, parent=None):
        super().__init__(title=self.title)
        self.get_style_context().add_class('w97-face')
        if self.icon_name:
            self.set_icon_name(self.icon_name)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_deletable(self.close_button)
        self.set_resizable(False)
        self.parent = parent
        if parent is not None:
            self.set_transient_for(parent); self.set_modal(True)
            self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        else:
            self.set_position(Gtk.WindowPosition.CENTER)
            self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', self._key)
        f = Gdk.WMFunction.MOVE | (Gdk.WMFunction.CLOSE if self.close_button else 0)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction(f)))
        self.history, self.working, self.alive = [], 0, True
        self.connect('destroy', lambda *_: setattr(self, 'alive', False))
        root = Gtk.Fixed(); self.add(root)
        self.stack = Gtk.Stack(); self.stack.set_size_request(W, H); root.put(self.stack, 0, 0)
        e = Etched('horz'); e.set_size_request(W, 2); root.put(e, 0, H)
        self.back = sized('< _Back', self.go_back)
        self.next = sized('_Next >', self.go_next)
        self.cancel = sized('Cancel', self.on_cancel)
        for b, x in ((self.back, 252), (self.next, 327), (self.cancel, 412)):
            root.put(b, x, H + 14)
        pad = Gtk.Box(); pad.set_size_request(W, 1); root.put(pad, 0, H + 46)
        self.next.set_can_default(True)
        self.pages()
        self.show_all()
        self.set_default(self.next)
        self.show_page('welcome')

    # ---- for subclasses
    def pages(self):
        pass

    def next_page(self, name):
        return None

    def ready(self, name):
        """may Next be used on this page?"""
        return True

    def entered(self, name):
        """called when a page is shown -> widget that gets the focus"""

    def on_cancel(self):
        self.destroy()

    # ---- building
    def exterior(self, name, title):
        p = Exterior(title, self.art.__func__ if hasattr(self.art, '__func__') else self.art, self._big()); self.stack.add_named(p, name)
        return p

    def _big(self):
        b = self.big or self.art
        return b.__func__ if hasattr(b, '__func__') else b

    def interior(self, name, title, sub):
        p = Interior(title, sub, self.art.__func__ if hasattr(self.art, '__func__') else self.art); self.stack.add_named(p, name)
        return p

    # ---- navigation
    @property
    def page(self):
        return self.stack.get_visible_child_name()

    def show_page(self, name):
        self.stack.set_visible_child_name(name)
        f = self.entered(name)
        self.update()
        f = f or (self.next if self.next.get_sensitive() else self.cancel)
        f.grab_focus()
        if isinstance(f, Gtk.Entry):
            f.select_region(0, -1)

    def update(self, *_):
        p = self.page
        self.next.set_label('Finish' if p == 'finish' else '_Next >')
        self.next.set_sensitive(not self.working and bool(self.ready(p)))
        self.back.set_sensitive(not self.working and bool(self.history))
        self.stack.set_sensitive(not self.working)

    def goto(self, name, remember=True):
        if remember:
            self.history.append(self.page)
        self.show_page(name)

    def go_back(self):
        if self.history and not self.working:
            self.show_page(self.history.pop())

    def go_next(self):
        if self.working or not self.next.get_sensitive():
            return
        n = self.next_page(self.page)
        if n:
            self.goto(n)

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape and self.cancel.get_sensitive():
            self.on_cancel()
            return True
        return enter(w, ev)

    def work(self, fn, done):
        """fn() in a thread, done(result) in the main loop unless the wizard was closed meanwhile"""
        self.working += 1
        gw = self.get_window()
        gw and gw.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'wait'))
        self.update()

        def finish(res, err):
            if not self.alive:
                return False
            self.working -= 1
            g = self.get_window()
            g and g.set_cursor(None)
            self.update()
            if err is not None:
                message(self, str(err), Gtk.MessageType.ERROR)
            else:
                done(res)
            return False

        def run():
            try:
                r, e = fn(), None
            except Exception as ex:
                r, e = None, ex
            GLib.idle_add(finish, r, e)
        threading.Thread(target=run, daemon=True).start()


class PDialog(Gtk.Dialog):
    """modal dialog with a fixed layout; OK and Cancel are placed by the caller"""

    def __init__(self, parent, title, w, h, check=None):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.get_style_context().add_class('w97-face')
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.connect('realize', lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.f = FixedPage(w, h); self.f.set_size_request(w, h)
        a = self.get_content_area(); a.set_border_width(0); a.set_spacing(0); a.pack_start(self.f, False, False, 0)
        self.get_action_area().hide(); self.get_action_area().set_no_show_all(True)
        self.check = check
        self.connect('key-press-event', enter)

    def at(self, *a):
        return px(self.f, *a)

    def buttons(self, x1, y1, x2, y2, ok='OK'):
        self.ok = self.at(sized(ok, lambda: self.response(Gtk.ResponseType.OK)), x1, y1)
        self.at(sized('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL)), x2, y2)
        self.ok.set_can_default(True); self.set_default(self.ok)

    def _focus(self, box):
        """the first field or list, in the order they were placed"""
        for c in box.get_children():
            if isinstance(c, Gtk.ScrolledWindow):
                c = c.get_child()
            if isinstance(c, (Gtk.Entry, Gtk.TreeView, Gtk.ComboBox)) and c.is_sensitive() and (not isinstance(c, Gtk.Entry) or c.get_editable()):
                c.grab_focus()
                return True
            if isinstance(c, (Gtk.Notebook, Gtk.Fixed)) and self._focus(c):
                return True
        return False

    def ask(self):
        """-> True for OK. check() returns an error text; the dialog stays open then."""
        self.show_all()
        self._focus(self.f)
        while True:
            if self.run() != Gtk.ResponseType.OK:
                self.destroy()
                return False
            err = self.check() if self.check else ''
            if not err:
                return True
            message(self, err, Gtk.MessageType.WARNING)
