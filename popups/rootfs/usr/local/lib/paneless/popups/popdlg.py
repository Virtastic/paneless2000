"""Small Win2K dialog kit for windows that appear by themselves (popups/).

Controls sit on a Gtk.Fixed at dialog-unit positions, as Windows places them: MS Shell Dlg 8 has base units 6 x 13 px,
so x px = MulDiv(x, 6, 4) and y px = MulDiv(y, 13, 8).  Colours, bevels and fonts come from the PANELESS GTK theme.
Message boxes are plain Gtk.MessageDialogs: theme-fixes' libpaneless-msgbox.so lays those out like user32's MessageBox.
Imported only when a dialog is needed, so the resident programs that use it pay nothing until then.
"""
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk, Pango  # noqa: E402

ICONS = {'warning': 'dialog-warning', 'error': 'dialog-error', 'info': 'dialog-information', 'question': 'dialog-question'}

PLAIN = 'application-x-executable'         # IDI_APPLICATION: what the taskbar shows for a window without an icon


def mx(v):
    return (v * 6 + 2) // 4


def my(v):
    return (v * 13 + 4) // 8


def rect(x, y, w, h):
    left, top = mx(x), my(y)
    return left, top, mx(x + w) - left, my(y + h) - top


class Text(Gtk.Label):
    """STATIC control: wraps inside a fixed box and never asks for more room than the template gives it."""

    def __init__(self, w, h):
        super().__init__(xalign=0, yalign=0)
        self.box = (w, h)
        self.set_line_wrap(True)
        self.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.CONSTANT_SIZE

    def do_get_preferred_width(self):
        return self.box[0], self.box[0]

    def do_get_preferred_height(self):
        return self.box[1], self.box[1]

    def do_get_preferred_width_for_height(self, _h):
        return self.box[0], self.box[0]

    def do_get_preferred_height_for_width(self, _w):
        return self.box[1], self.box[1]


_css = None


def exact_buttons():
    """Dialog templates give buttons their exact size; the theme's 75 px minimum is for message boxes."""
    global _css
    if _css is None:
        _css = Gtk.CssProvider()
        _css.load_from_data(b'.paneless-dlg button { min-width: 0; min-height: 0; padding: 0 2px; }')
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), _css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def big_icon(name, size=32):
    im = Gtk.Image()
    if isinstance(name, str):
        im.set_from_icon_name(ICONS.get(name, name), Gtk.IconSize.DIALOG)
        im.set_pixel_size(size)
    elif name is not None:                                # a pixbuf: nearest-doubled at 2x like the theme's icons
        try:
            import paneless_crisp
            return paneless_crisp.image(name)
        except (ImportError, AttributeError):
            im.set_from_pixbuf(name)
    return im


def no_letters(w):
    """keys/: a box that opens by itself while someone types is never answered by a plain letter (Alt+letter works)"""
    w.get_style_context().add_class('paneless-no-letter-keys')


class Dialog(Gtk.Window):
    """Fixed-size dialog of w x h dialog units.  on_answer(id) runs once: 'ok', 'cancel', ... or 'close'."""

    def __init__(self, title, w, h, on_answer=None, icon=None, above=False):
        super().__init__(title=title)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name(icon or PLAIN)
        if above:
            self.set_keep_above(True)
            no_letters(self)
        self.on_answer, self.answered, self.cancel_id = on_answer, False, 'close'
        exact_buttons()
        self.fixed = Gtk.Fixed()
        self.fixed.get_style_context().add_class('paneless-dlg')
        self.connect('realize', self._frame)
        self.fixed.set_size_request(mx(w), my(h))
        self.add(self.fixed)
        self.connect('delete-event', lambda *_: self.answer(self.cancel_id) or True)
        self.connect('key-press-event', self._key)

    @staticmethod
    def _frame(w):                                        # WS_CAPTION | WS_SYSMENU: only the close button
        gw = w.get_window()
        gw.set_decorations(Gdk.WMDecoration.BORDER | Gdk.WMDecoration.TITLE | Gdk.WMDecoration.MENU)
        gw.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)

    def _key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.answer(self.cancel_id)
            return True
        return False

    def answer(self, what):
        if self.answered:
            return
        self.answered = True
        cb = self.on_answer
        self.destroy()
        if cb:
            cb(what)

    def put(self, widget, x, y, w, h):
        left, top, pw, ph = rect(x, y, w, h)
        widget.set_size_request(pw, ph)
        self.fixed.put(widget, left, top)
        return widget

    def icon(self, name, x=7, y=7):
        self.fixed.put(big_icon(name), mx(x), my(y))

    def text(self, x, y, w, h, s, mnemonic_for=None):
        _l, _t, pw, ph = rect(x, y, w, h)
        lab = Text(pw, ph)
        lab.set_text_with_mnemonic(s) if mnemonic_for is not None else lab.set_text(s)
        if mnemonic_for is not None:
            lab.set_mnemonic_widget(mnemonic_for)
        return self.put(lab, x, y, w, h)

    def button(self, x, y, w, h, label, what, default=False, action=None):
        b = Gtk.Button.new_with_mnemonic(label)
        b.connect('clicked', lambda *_: action() if action else self.answer(what))
        self.put(b, x, y, w, h)
        if default:
            b.set_can_default(True)
            self.set_default(b)
            b.grab_focus()
        return b

    def check(self, x, y, w, h, label, active=False):
        c = Gtk.CheckButton.new_with_mnemonic(label)
        c.set_active(active)
        return self.put(c, x, y, w, h)

    def line(self, x, y, w):
        return self.put(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), x, y, w, 1)

    def table(self, x, y, w, h, columns=(), rows=(), tree=False):
        """SysListView32/SysTreeView32 stand-in: rows of (icon name, text)."""
        store = Gtk.TreeStore(str, str, object)
        view = Gtk.TreeView(model=store, headers_visible=bool(columns))
        view.set_show_expanders(tree)
        col = Gtk.TreeViewColumn(columns[0] if columns else '')
        ic, tx = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        ic.set_property('stock-size', Gtk.IconSize.MENU)
        col.pack_start(ic, False)
        col.add_attribute(ic, 'icon-name', 0)
        col.pack_start(tx, True)
        col.add_attribute(tx, 'text', 1)
        view.append_column(col)
        for r in rows:
            store.append(None, list(r) + [None] * (3 - len(r)))
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(view)
        self.put(sw, x, y, w, h)
        return view

    def popup(self):
        self.show_all()
        self.present_with_time(Gdk.CURRENT_TIME)
        return self


def safe_to_remove(text, on_answer=None, parent=None):
    """hotplug.dll dialog 601"""
    d = Dialog('Safe To Remove Hardware', 264, 65, on_answer)
    if parent:
        d.set_transient_for(parent)
        d.set_modal(True)
        d.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    d.icon('info', 6, 8)
    d.text(35, 9, 211, 27, text)
    d.button(106, 45, 50, 14, 'OK', 'ok', default=True)
    return d.popup()


def message(title, text, kind='warning', buttons=(('OK', 'ok'),), default=0, on_answer=None, above=False, parent=None, said=None):
    """A user32 MessageBox that does not block: returns the dialog; on_answer(id) runs when it closes. said: a person's own words below the text, never changed"""
    from paneless_words import plain
    text = plain(text, asks=kind in ('question', 'info')) + ('' if said is None else '\n\n' + said)
    d = Gtk.MessageDialog(transient_for=parent, message_type=getattr(Gtk.MessageType, kind.upper()),
                          buttons=Gtk.ButtonsType.NONE, text=text)
    d.set_title(title)
    if not parent:
        d.set_icon_name(PLAIN)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_skip_taskbar_hint(False)
    if above:
        d.set_keep_above(True)
    for i, (label, _what) in reversed(list(enumerate(buttons))):         # GTK's order: libpaneless-msgbox.so turns it round
        d.add_button(label, i + 1)
    no_letters(d)
    d.set_default_response(default + 1)

    def done(dlg, resp):
        what = buttons[resp - 1][1] if 1 <= resp <= len(buttons) else 'close'
        dlg.destroy()
        if on_answer:
            on_answer(what)
    d.connect('response', done)
    d.show_all()
    d.present_with_time(Gdk.CURRENT_TIME)
    return d
