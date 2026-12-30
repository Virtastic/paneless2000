"""Dialogs laid out from the original Win2K dialog templates (dialog units).

Windows 2000 dialogs that use "MS Shell Dlg" 8 (= MS Sans Serif 8) have base units 6x13 px,
so 1 DLU = 1.5 px horizontally and 1.625 px vertically.
"""
from w2k.common import Gtk, Gdk

DX, DY = 1.5, 1.625


def px(x, y):
    return int(round(x * DX)), int(round(y * DY))


class DluDialog(Gtk.Dialog):
    def __init__(self, parent, title, w, h):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        area = self.get_content_area()
        area.set_border_width(0)
        area.set_spacing(0)
        aa = self.get_action_area() if hasattr(self, "get_action_area") else None
        if aa is not None:
            aa.hide()
            aa.set_no_show_all(True)
        self.fixed = Gtk.Fixed()
        W, H = px(w, h)
        self.fixed.set_size_request(W, H)
        area.pack_start(self.fixed, True, True, 0)
        self.default_btn = None
        self.connect("key-press-event", self._key)

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.response(Gtk.ResponseType.CANCEL)
            return True
        return False

    def put(self, widget, x, y, w, h):
        X, Y = px(x, y)
        W, H = px(w, h)
        widget.set_size_request(W, H)
        self.fixed.put(widget, X, Y)
        return widget

    def label(self, text, x, y, w, h, mnemonic_widget=None):
        lab = Gtk.Label.new_with_mnemonic(text)
        lab.set_xalign(0)
        lab.set_yalign(0)
        if mnemonic_widget is not None:
            lab.set_mnemonic_widget(mnemonic_widget)
        return self.put(lab, x, y, w, h)

    def group(self, text, x, y, w, h):
        fr = Gtk.Frame(label=text)
        fr.set_shadow_type(Gtk.ShadowType.ETCHED_IN)
        lw = fr.get_label_widget()
        if lw is not None:
            lw.set_use_underline(True)
        return self.put(fr, x, y, w, h)

    def entry(self, x, y, w, h, text=""):
        e = Gtk.Entry()
        e.set_text(text)
        e.set_activates_default(True)
        e.set_width_chars(1)
        return self.put(e, x, y, w, h)

    def check(self, text, x, y, w, h, active=False):
        c = Gtk.CheckButton.new_with_mnemonic(text)
        c.set_active(active)
        return self.put(c, x, y, w, h)

    def radio(self, text, x, y, w, h, group=None, active=False):
        r = Gtk.RadioButton.new_with_mnemonic_from_widget(group, text)
        r.set_active(active)
        return self.put(r, x, y, w, h)

    def button(self, text, x, y, w, h, response=None, default=False, cb=None):
        b = Gtk.Button.new_with_mnemonic(text)
        b.get_style_context().add_class("w2k-dlu")
        if cb is not None:
            b.connect("clicked", lambda *_: cb())
        elif response is not None:
            b.connect("clicked", lambda *_: self.response(response))
        if default:
            b.set_can_default(True)
            self.default_btn = b
        self.put(b, x, y, w, h)
        if default:
            self.set_default(b)
        return b

    def listbox(self, items, x, y, w, h, selected=0):
        store = Gtk.ListStore(str)
        for it in items:
            store.append([it])
        tv = Gtk.TreeView(model=store)
        tv.set_headers_visible(False)
        tv.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=0))
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        self.put(sw, x, y, w, h)
        if items:
            tv.get_selection().select_path(Gtk.TreePath(selected))
        tv.connect("row-activated", lambda *_: self.response(Gtk.ResponseType.OK))
        return tv

    def combo(self, items, x, y, w, h, active=0):
        c = Gtk.ComboBoxText()
        for it in items:
            c.append_text(it)
        c.set_active(active)
        # a Win2K drop-down list's template height includes the open list; the closed box is 1 line
        self.put(c, x, y, w, 14)
        return c

    def run_modal(self):
        self.show_all()
        if self.default_btn is not None:
            self.default_btn.grab_default()
        r = self.run()
        return r


def selected_row(tv):
    model, it = tv.get_selection().get_selected()
    if it is None:
        return None
    return model.get_path(it).get_indices()[0]
