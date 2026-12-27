"""What Chat, Whiteboard, File Transfer and Sharing have in common: one window each, kept until NetMeeting closes."""
from .ui import Gtk, small


class Tool:
    def __init__(self, app):
        self.app, self.win = app, None

    def build(self):
        raise NotImplementedError

    def make(self):
        if not self.win:
            self.build()
            self.win.connect("delete-event", lambda *_: self.close_window() or True)
            self.meeting_changed()

    def open(self):
        self.make()
        self.win.show()
        self.win.present()

    def appear(self):
        """something came from the others: the window is there, but the keyboard stays where it is"""
        if not self.win or not self.win.get_visible():
            self.make()
            self.win.set_focus_on_map(False)
            self.win.show()
            self.win.set_focus_on_map(True)

    def shown(self):
        return bool(self.win and self.win.get_visible())

    def close_window(self):
        if self.win:
            self.win.hide()

    def finish(self):
        """NetMeeting closes. False: not now"""
        if self.win:
            self.win.destroy()
            self.win = None

    def meeting_changed(self):
        pass

    def newcomer(self, i):
        pass

    def gone(self, i):
        pass

    def on_message(self, who, name, h, blob):
        pass


class People(Gtk.ComboBox):
    """Everyone, or one of them"""

    def __init__(self, everyone, pictures=True):
        self.rows, self.everyone = Gtk.ListStore(object, str, str), everyone
        super().__init__(model=self.rows)
        p, t = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        if pictures:
            self.pack_start(p, False)
            self.set_cell_data_func(p, lambda _c, r, m, it, *_d: r.set_property("surface", m[it][0]))
            p.set_fixed_size(21, 16)
            p.set_alignment(0, .5)
        self.pack_start(t, True)
        self.add_attribute(t, "text", 1)
        t.set_property("ellipsize", 3)
        self.fill({})

    def fill(self, people):
        now = self.get_active_id_() or ""
        self.rows.clear()
        self.rows.append([small("conf-175", 3), self.everyone, ""])
        for i, p in people.items():
            self.rows.append([small("conf-175", 1), p["name"], i])
        self.set_active(next((n for n, r in enumerate(self.rows) if r[2] == now), 0))
        return self.get_active_id_() == now

    def get_active_id_(self):
        it = self.get_active_iter()
        return self.rows[it][2] or None if it else None
