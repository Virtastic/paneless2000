# The pane of Word 2000's comments, at the bottom of the window: a border that can be dragged, "Comments From:" with the list of the reviewers, Close, and below them the comments,
# each after its mark ([MS1]).  Only the texts can be written in.  The work in the document is done by paneless_comments.py.
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from paneless_previewart import colors, edge, fill, safe

BORDER, HEAD, LEAST = 6, 27, 60
CSS = b"""
textview, textview text { background-color: @theme_base_color; color: @theme_text_color; font-family: "Times New Roman"; font-size: 13.333px; }
textview text selection { background-color: @theme_selected_bg_color; color: @theme_selected_fg_color; }
"""
EVERYONE = "All Reviewers"


class Pane(Gtk.Box):
    def __init__(self, owner):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.owner, self.rows, self.quiet, self.drag = owner, [], False, None
        self.set_name("paneless-preview")                       # not LibreOffice's: see window() in paneless_preview.py
        line = Gtk.EventBox()
        line.set_size_request(-1, BORDER)
        line.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        line.connect("draw", safe(self.border))
        line.connect("realize", safe(lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), "ns-resize"))))
        line.connect("button-press-event", safe(lambda _w, ev: self.hold(ev)))
        line.connect("motion-notify-event", safe(lambda _w, ev: self.pull(ev)))
        line.connect("button-release-event", safe(lambda _w, _ev: self.hold(None)))
        self.pack_start(line, False, False, 0)
        head = Gtk.Fixed()
        head.set_size_request(-1, HEAD)
        label = Gtk.Label()
        label.set_text_with_mnemonic("Comments F_rom:")
        self.who = Gtk.ComboBoxText()
        self.who.set_size_request(180, 21)
        label.set_mnemonic_widget(self.who)
        self.who.connect("changed", safe(self.picked))
        self.shut = Gtk.Button.new_with_mnemonic("_Close")
        self.shut.set_size_request(60, 21)
        self.shut.set_focus_on_click(False)
        self.shut.connect("clicked", safe(lambda _b: GLib.idle_add(lambda: safe(owner.close)() and False)))
        head.put(label, 8, 6)
        head.put(self.who, 98, 3)
        head.put(self.shut, 290, 3)
        self.pack_start(head, False, False, 0)
        self.text = Gtk.TextView()
        self.text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        for side in ("left", "right"):
            getattr(self.text, "set_%s_margin" % side)(8)
        self.text.set_top_margin(3)
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        self.text.get_style_context().add_provider(css, 900)
        self.text.set_accepts_tab(False)
        self.buf = self.text.get_buffer()
        self.fixed = self.buf.create_tag("fixed", editable=False)
        self.buf.connect("changed", safe(self.changed))
        self.buf.connect("mark-set", safe(self.moved))
        self.buf.connect("insert-text", self.clean)
        self.text.connect("key-press-event", safe(self.key))
        self.text.connect("focus-out-event", safe(lambda *_: owner.settle() and False))
        self.text.connect("populate-popup", safe(self.menu))
        well = Gtk.ScrolledWindow()
        well.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        well.set_shadow_type(Gtk.ShadowType.IN)
        well.set_overlay_scrolling(False)
        well.add(self.text)
        self.well = well
        self.pack_start(well, True, True, 0)
        well.set_size_request(-1, 110)

    # -- the border
    def border(self, w, g):
        c, (W, H) = colors(), (w.get_allocated_width(), w.get_allocated_height())
        fill(g, 0, 0, W, H, c["ButtonFace"])
        edge(g, 0, 0, W, H, c["ButtonHilight"], c["ButtonDkShadow"])
        fill(g, 1, H - 2, W - 2, 1, c["ButtonShadow"])
        return True

    def hold(self, ev):
        self.drag = (ev.y_root, self.well.get_allocated_height()) if ev is not None else None
        return True

    def pull(self, ev):
        if self.drag is not None:
            y, h = self.drag
            most = self.owner.inside.get_allocated_height() + self.well.get_allocated_height() - 150
            self.well.set_size_request(-1, int(max(LEAST, min(most, h + y - ev.y_root))))
        return True

    # -- the comments
    def show_all_of(self, cs, changed=None):
        self.quiet = True
        try:
            offset = self.buf.get_iter_at_mark(self.buf.get_insert()).get_offset()
            names = [EVERYONE] + sorted({c.who for c in self.owner.all})
            self.who.remove_all()
            for n in names:
                self.who.append_text(n or "Unknown Author")
            self.names = names
            self.who.set_active(names.index(self.owner.who) if self.owner.who in names else 0)
            b = self.buf
            b.set_text("")
            self.rows = []
            for n, c in enumerate(self.owner.all, 1):
                if c not in cs:
                    continue
                if self.rows:
                    b.insert_with_tags(b.get_end_iter(), "\n", self.fixed)
                begin = b.create_mark(None, b.get_end_iter(), True)
                b.insert_with_tags(b.get_end_iter(), "[%s%d]" % (c.short, n), self.fixed)
                a = b.create_mark(None, b.get_end_iter(), True)
                b.insert(b.get_end_iter(), c.text)
                self.rows.append([c, a, None, begin])
            for i, r in enumerate(self.rows):                   # its end is where the line break before the next mark is
                r[2] = self.rows[i + 1][3] if i + 1 < len(self.rows) else None
            ro = self.owner.doc.isReadonly()
            self.text.set_editable(not ro and bool(self.rows))
            self.text.set_cursor_visible(bool(self.rows))
            r = next((r for r in self.rows if r[0] is changed), None)
            b.place_cursor(self.span(r)[1] if r else b.get_iter_at_offset(min(offset, b.get_char_count())))
        finally:
            self.quiet = False

    def span(self, r):
        a = self.buf.get_iter_at_mark(r[1])
        if r[2] is None:
            return a, self.buf.get_end_iter()
        e = self.buf.get_iter_at_mark(r[2])
        e.backward_char()
        return a, e

    def now(self):
        """the row the insertion point is in"""
        i = self.buf.get_iter_at_mark(self.buf.get_insert())
        for r in reversed(self.rows):
            if i.compare(self.buf.get_iter_at_mark(r[3])) >= 0:
                return r
        return None

    def go(self, c):
        r = next((r for r in self.rows if r[0] is c), None) or (self.rows[0] if self.rows else None)
        if r is not None:
            self.quiet = True
            self.buf.place_cursor(self.span(r)[1])
            self.quiet = False
            self.last = r[0]
            GLib.idle_add(lambda: self.text.scroll_to_mark(self.buf.get_insert(), 0, False, 0, 0) and False)
        self.text.grab_focus()

    last = None

    def moved(self, _b, _i, mark):
        if self.quiet or mark is not self.buf.get_insert() and mark.get_name() != "insert":
            return
        r = self.now()
        if r is not None and r[0] is not self.last:
            self.last = r[0]
            self.owner.goto(r[0])

    def clean(self, b, i, text, n):
        """nothing can be typed in front of a mark; text from elsewhere brings no foreign line ends"""
        try:
            if self.quiet:
                return
            r = self.now()
            if r is None or i.compare(self.span(r)[0]) < 0:
                b.stop_emission_by_name("insert-text")
        except Exception:
            pass

    def changed(self, b):
        if self.quiet:
            return
        for r in self.rows:
            a, e = self.span(r)
            t = b.get_text(a, e, True) if e.compare(a) > 0 else ""
            if t != r[0].text:
                self.owner.write(r[0], t)

    def picked(self, w):
        if not self.quiet and w.get_active() >= 0:
            self.owner.settle()
            self.owner.who = self.names[w.get_active()]
            self.show_all_of(self.owner.shown())

    def key(self, _w, ev):
        S = Gdk.ModifierType
        ctrl, alt, shift = bool(ev.state & S.CONTROL_MASK), bool(ev.state & S.MOD1_MASK), bool(ev.state & S.SHIFT_MASK)
        name = Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)) or ""
        o = self.owner
        if alt and shift and name == "c":
            GLib.idle_add(lambda: safe(o.close)() and False)
            return True
        if name == "F6":
            o.frame.getComponentWindow().setFocus()
            return True
        what = {"s": "Save", "z": "Undo", "y": "Redo", "p": "Print"}.get(name) if ctrl and not alt and not shift else None
        if what:
            o.settle()
            o.run(what)
            return True
        return False

    def menu(self, _w, menu):
        """only what works on a plain text"""
        for m in menu.get_children():
            t = (m.get_label() or "").replace("_", "").lower() if isinstance(m, Gtk.MenuItem) else ""
            if not any(t.startswith(x) for x in ("cut", "cu", "copy", "paste")):
                menu.remove(m)
