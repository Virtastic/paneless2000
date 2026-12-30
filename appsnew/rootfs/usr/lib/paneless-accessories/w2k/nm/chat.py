"""Chat (nmchat.dll)."""
import datetime
import html
import os

from . import store
from .tool import People, Tool
from .ui import OK, Gdk, GLib, Gtk, Pango, S, Status, Strip, choose, menu_help, message, nm_dialog, pic, tool_window, types
from ..common import MenuBuilder, about, help_topics

C = {"m": "nmchat"}
LONGEST = 4000                                                          # letters of one message
MOST = 5000                                                             # messages kept in the window
DEFAULT = {"name": True, "date": False, "time": False, "form": 2, "fonts": ["Tahoma 8"] * 4, "bar": True, "edit": True}
# fonts: received, received private, sent, sent private


class Chat(Tool):
    def __init__(self, app):
        super().__init__(app)
        self.o = dict(DEFAULT, **{k: v for k, v in app.set["chat"].items() if k in DEFAULT and type(v) is type(DEFAULT[k])})
        if len(self.o["fonts"]) != 4:
            self.o["fonts"] = DEFAULT["fonts"]
        self.log, self.path, self.dirty, self.active = [], None, False, False

    def build(self):
        w = self.win = tool_window("", "paneless-nm-chat")
        w.set_default_size(322, 275)
        w.set_size_request(230, 190)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        w.add(box)
        mb = self.mb = MenuBuilder(w)
        box.pack_start(mb.build([
            ("_File", [("S_end Message", None, self.send), "-", ("_Save", None, self.save), ("Save _As...", None, lambda: self.save(True)), "-", ("_Print", None, self.print_), "-", ("E_xit", None, self.close_window)]),
            ("_Edit", [("Cu_t", None, lambda: self.clip("cut")), ("_Copy", None, lambda: self.clip("copy")), ("_Paste", None, lambda: self.clip("paste")), "-", ("C_lear All", None, self.clear)]),
            ("_View", [("check", "_Status Bar", None, lambda on: self.opt("bar", on), self.o["bar"]), ("check", "_Edit Window", None, lambda on: self.opt("edit", on), self.o["edit"]), ("_Options...", None, self.options)]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(w, "nmchat")), "-", ("_About Chat", None, lambda: about(w, "Chat", "paneless-nm-chat"))])]), False, False, 0)
        for t, k in (("Send Message", "Enter"), ("Cut", "Ctrl+X"), ("Copy", "Ctrl+C"), ("Paste", "Ctrl+V")):
            mb.items[t].get_child().set_accel(*Gtk.accelerator_parse({"Enter": "Return"}.get(k, k.replace("Ctrl+", "<Control>"))))      # shown only: the field itself knows them
        self.view = v = Gtk.TextView(editable=False, cursor_visible=False)
        v.set_accepts_tab(False)
        v.set_left_margin(2)
        self.buf = v.get_buffer()
        self.tags = [self.buf.create_tag("f%d" % i) for i in range(4)] + [self.buf.create_tag("ind", left_margin=26)]
        self.text = t = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        t.set_accepts_tab(False)
        t.connect("key-press-event", self.key)
        t.get_buffer().connect("changed", self.typed)
        t.get_accessible().set_name("Message")
        v.get_accessible().set_name("Chat")
        self.sv, self.st = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN), Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.sv.add(v)
        self.st.add(t)
        self.st.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.st.set_size_request(-1, 46)
        self.button = Strip("nmchat-270", 46, 46, S(283, **C), self.send)
        self.to = People(S(205, **C).strip())
        self.status = Status(grip=True)
        self.status.say(S(218, **C))
        top = Gtk.Box()
        top.set_border_width(2)
        top.pack_start(self.sv, True, True, 0)
        box.pack_start(top, True, True, 0)
        self.low = g = Gtk.Grid(row_spacing=3, column_spacing=8)
        g.set_border_width(4)
        l1, l2 = Gtk.Label(label="_Message:", use_underline=True, xalign=0), Gtk.Label(label="Send _To:", use_underline=True, xalign=0)
        l1.set_mnemonic_widget(t)
        l2.set_mnemonic_widget(self.to)
        self.st.set_hexpand(True)
        for x, a in ((l1, (0, 0, 2, 1)), (self.st, (0, 1, 1, 1)), (self.button, (1, 1, 1, 1)), (l2, (0, 2, 2, 1)), (self.to, (0, 3, 2, 1))):
            g.attach(x, *a)
        box.pack_start(g, False, False, 0)
        box.pack_start(self.status, False, False, 0)
        menu_help(mb, self.status, {"File": 335, "Edit": 339, "View": 336, "Help": 338, "Send Message": 329, "Save": 330, "Save As...": 331, "Print": 332, "Exit": 333, "Cut": 294, "Copy": 295,
                                    "Paste": 296, "Clear All": 300, "Status Bar": 328, "Edit Window": 341, "Options...": 298, "Help Topics": 293, "About Chat": 299}, "nmchat")
        box.show_all()
        self.look()
        self.typed()
        t.grab_focus()

    def look(self):
        for i, f in enumerate(self.o["fonts"]):
            self.tags[i].set_property("font", f)
        self.view.set_wrap_mode(Gtk.WrapMode.NONE if self.o["form"] == 0 else Gtk.WrapMode.WORD_CHAR)
        self.sv.set_policy(Gtk.PolicyType.AUTOMATIC if self.o["form"] == 0 else Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.status.set_visible(self.o["bar"])
        self.low.set_visible(self.o["edit"])
        self.buf.set_text("")
        for r in self.log:
            self.show_row(r)

    def opt(self, k, on):
        self.o[k] = on
        self.keep()
        self.status.set_visible(self.o["bar"])
        self.low.set_visible(self.o["edit"])

    def keep(self):
        self.app.set["chat"] = self.o
        self.app.set.save()

    # ---------------------------------------------------------------- messages
    def key(self, _w, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not ev.state & (Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.CONTROL_MASK):
            self.send()
            return True
        return False

    def typed(self, *_):
        b = self.text.get_buffer()
        if b.get_char_count() > LONGEST:
            b.delete(b.get_iter_at_offset(LONGEST), b.get_end_iter())
        on = bool(self.app.phone.in_call()) and bool(b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip())
        self.button.set_sensitive(on)
        self.mb.items["Send Message"].set_sensitive(on)

    def send(self):
        b = self.text.get_buffer()
        t = store.clean(b.get_text(b.get_start_iter(), b.get_end_iter(), False), LONGEST, lines=True).strip()
        if not t or not self.app.phone.in_call():
            return
        to = self.to.get_active_id_()
        if to and to not in self.app.phone.people:
            return
        self.app.phone.chat(t, to)
        self.add(self.app.set.name, t, 3 if to else 2, self.app.name_of(to) if to else "")
        b.set_text("")

    def on_message(self, who, name, h, _blob):
        t = store.clean(h.get("text", ""), LONGEST, lines=True).strip()
        if t:
            self.appear()
            self.add(name, t, 1 if h.get("priv") or h.get("to") else 0)

    def add(self, name, text, kind, to=""):
        self.make()
        r = (name, text, kind, to, datetime.datetime.now())
        self.log.append(r)
        if len(self.log) > MOST:
            del self.log[:MOST // 10]
            self.buf.set_text("")
            for x in self.log[:-1]:
                self.show_row(x)
        self.dirty = self.active = True
        self.status.say(S(217, **C))
        self.show_row(r)

    def head(self, r):
        """what stands before a message, as chosen in the Options"""
        name, _t, kind, to, when = r
        a = [when.strftime("%-m/%-d/%Y")] if self.o["date"] else []
        a += [when.strftime("%-I:%M:%S %p")] if self.o["time"] else []
        a += [name] if self.o["name"] else []
        p = S(345, **C) if kind == 1 else S(344, to, **C) if kind == 3 else ""
        return (p + " ".join(a)).strip()

    def show_row(self, r):
        b, form = self.buf, self.o["form"]
        tag = self.tags[r[2]]
        head = self.head(r)
        t = r[1] if form else r[1].replace("\n", " ")
        if b.get_char_count():
            b.insert(b.get_end_iter(), "\n")
        if head:
            b.insert_with_tags(b.get_end_iter(), head + ("\n" if form == 2 else ": "), tag)
        b.insert_with_tags(b.get_end_iter(), t, tag, *([self.tags[4]] if form == 2 and head else []))
        GLib.idle_add(self.end)

    def end(self):
        if self.win:
            a = self.sv.get_vadjustment()
            a.set_value(a.get_upper())
        return False

    def meeting_changed(self):
        if not self.win:
            return
        ph = self.app.phone
        n = len(ph.people) if ph.in_call() else 0
        self.win.set_title(S(214, n, **C) if n else S(213, **C))
        if not self.to.fill(ph.people if n else {}) and self.text.get_buffer().get_char_count():
            self.text.get_buffer().set_text("")                         # written for one who has left: never sent to all of them
        self.typed()
        if not n:
            self.status.say(S(218, **C))
            if self.active and self.shown():
                GLib.idle_add(self.over)
            self.active = False

    def over(self):
        """the call has ended: the log can be kept"""
        if self.dirty and self.win and self.shown():
            if message(self.win, S(351, **C), S(350, **C), "question", ("_Yes", "_No")) == "_Yes":
                self.save()
        return False

    # ---------------------------------------------------------------- the menus
    def clip(self, what):
        w = self.win.get_focus()
        if isinstance(w, Gtk.TextView):
            c, b = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD), w.get_buffer()
            if what == "copy":
                b.copy_clipboard(c)
            elif w is self.text:
                b.cut_clipboard(c, True) if what == "cut" else b.paste_clipboard(c, None, True)

    def clear(self):
        """"Saves and clears the current messages": asks first"""
        if self.log and self.dirty:
            r = message(self.win, S(351, **C), S(358, **C), "question", ("_Yes", "_No", "Cancel"))
            if r not in ("_Yes", "_No") or r == "_Yes" and not self.save():
                return
        self.log, self.dirty, self.path = [], False, None
        self.buf.set_text("")

    def as_text(self):
        out = [S(342, **C), ""]
        for r in self.log:
            h = self.head(r)
            out.append((h + (":\n\t" if self.o["form"] == 2 else ": ") if h else "") + r[1].replace("\n", "\n\t"))
        return "\r\n".join(x.replace("\n", "\r\n") for x in out) + "\r\n"

    def as_html(self):
        rows = ["<P><B>%s</B>%s%s</P>" % (html.escape(self.head(r)), "<BR>" if self.o["form"] == 2 else " ", html.escape(r[1]).replace("\n", "<BR>")) for r in self.log]
        t = html.escape(S(342, **C))
        return "<HTML><HEAD><META HTTP-EQUIV=\"Content-Type\" CONTENT=\"text/html; charset=utf-8\"><TITLE>%s</TITLE></HEAD>\r\n<BODY>\r\n<H3>%s</H3>\r\n%s\r\n</BODY></HTML>\r\n" % (t, t, "\r\n".join(rows))

    def save(self, ask=False):
        p = self.path
        if ask or not p:
            d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
            p = choose(self.win, "Save As", save=True, name="Untitled.htm", types=types(S(241, **C)), start=d)
            if not p:
                return False
            if not os.path.splitext(p)[1]:
                p += ".htm"
                if os.path.lexists(p) and message(self.win, "Save As", "%s already exists.\nDo you want to replace it?" % p, "warning", ("_Yes", "_No"), "_No") != "_Yes":
                    return False
        try:
            store.write(p, (self.as_html() if p.lower().endswith((".htm", ".html")) else self.as_text()).encode())
        except OSError:
            message(self.win, S(351, **C), S(349, p, **C), "error")
            return False
        self.path, self.dirty = p, False
        return True

    def print_(self):
        op = Gtk.PrintOperation()
        op.set_job_name(S(342, **C))
        lines = [x.replace("\r", "").replace("\t", "    ") for x in self.as_text().split("\n")]
        pages = []

        def begin(o, ctx):
            lay = ctx.create_pango_layout()
            lay.set_font_description(Pango.FontDescription("Tahoma 10"))
            lay.set_width(int(ctx.get_width() * Pango.SCALE))
            lay.set_wrap(Pango.WrapMode.WORD_CHAR)
            lay.set_text("\n".join(lines), -1)
            y, page, top = 0, [], 0
            for i in range(lay.get_line_count()):
                h = lay.get_line_readonly(i).get_extents()[1].height / Pango.SCALE
                if y + h - top > ctx.get_height() and page:
                    pages.append(page)
                    page, top = [], y
                page.append((i, y - top))
                y += h
            pages.append(page)
            o.set_n_pages(len(pages))
            self._lay = lay

        def draw(_o, ctx, n):
            from gi.repository import PangoCairo
            cr = ctx.get_cairo_context()
            for i, y in pages[n]:
                ln = self._lay.get_line_readonly(i)
                cr.move_to(0, y - ln.get_extents()[1].y / Pango.SCALE)
                PangoCairo.show_layout_line(cr, ln)
        op.connect("begin-print", begin)
        op.connect("draw-page", draw)
        try:
            op.run(Gtk.PrintOperationAction.PRINT_DIALOG, self.win)
        except GLib.Error as e:
            message(self.win, S(351, **C), e.message, "error")

    def options(self):
        def show(f):
            d = Pango.FontDescription(f)
            return S(354, d.get_size() // Pango.SCALE, d.get_family() or "", **C)
        o, fonts = self.o, list(self.o["fonts"])
        d = nm_dialog(self.win, 108, "Options", m="nmchat", custom={i: (lambda _c, n=n: Gtk.Image.new_from_surface(pic("nmchat-%d-32" % n))) for i, n in ((1003, 237), (1004, 236), (1005, 235))})
        p = d.page
        for i, k in ((402, "name"), (403, "date"), (404, "time")):
            p.check(i, o[k])
        p.check(406 + o["form"], True)
        for b, e, k in ((1017, 1021, 0), (1019, 1022, 1), (1016, 1023, 2), (1018, 1024, 3)):
            p.text(e, show(fonts[k]))

            def pick(e=e, k=k):
                f = Gtk.FontChooserDialog(title="Font", transient_for=d)
                f.set_font(fonts[k])
                if f.run() == OK and f.get_font():
                    fonts[k] = f.get_font()
                    p.text(e, show(fonts[k]))
                f.destroy()
            p.click(b, pick)
        d.show_all()
        if d.run() == OK:
            o.update(name=p.check(402), date=p.check(403), time=p.check(404), form=next(i for i in range(3) if p.check(406 + i)), fonts=fonts)
            self.keep()
            self.look()
        d.destroy()

    def close_window(self):
        if self.win and self.shown():
            if self.dirty and self.log:
                r = message(self.win, S(351, **C), S(358, **C), "question", ("_Yes", "_No", "Cancel"))
                if r not in ("_Yes", "_No") or r == "_Yes" and not self.save():
                    return False
            self.log, self.dirty, self.path = [], False, None
            self.buf.set_text("")
            self.win.hide()
        return None

    def finish(self):
        if self.close_window() is False:
            return False
        return super().finish()
