"""System Configuration Editor - a replica of Windows 2000's sysedit.exe in GTK3.

Menus, texts and dialogs come from sysedit.exe. The four files are the ones Windows programs use on this machine: WIN.INI and SYSTEM.INI of
their own C:\\WINNT, and AUTOEXEC.BAT and CONFIG.SYS in the root of their C:\\. As in Windows 2000, the SET and PATH lines of AUTOEXEC.BAT are
given to the programs (paneless-wine reads them), and CONFIG.SYS is only kept for old setup programs."""
import os
import subprocess
import sys

from .common import Gtk, Gdk, GLib, MenuBuilder, app_window, message
from .res import dialog, w2kdlg
from . import filetools

sys.path.insert(0, os.environ.get("PANELESS_ADMIN_LIB", "/usr/local/lib/paneless/admintools"))
import mdi  # noqa: E402

APP, MOD, ICON = "System Configuration Editor", "sysedit", "paneless-sysedit"
WINE = "/usr/lib/paneless/wine/paneless-wine"
FILES = [("C:\\WINNT\\SYSTEM.INI", "windows/system.ini"), ("C:\\WINNT\\WIN.INI", "windows/win.ini"), ("C:\\CONFIG.SYS", "CONFIG.SYS"),
         ("C:\\AUTOEXEC.BAT", "AUTOEXEC.BAT")]
CSS = b".sysedit, .sysedit text { font-family: 'PANELESS System'; font-size: 16px; }"


def S(n, *a):
    s = w2kdlg().strings(MOD).get(n, "")
    return s % a if a else s


def prefix():
    return os.environ.get("PANELESS_WINEPREFIX") or os.environ.get("WINEPREFIX") or os.path.expanduser("~/.wine")


def on_disk(name):
    """the file as it is written on the disk: Windows does not care about capital letters"""
    d, base = os.path.split(os.path.join(prefix(), "drive_c", name))
    try:
        return next((os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower() == base.lower()), os.path.join(d, base))
    except OSError:
        return os.path.join(d, base)


class Text(Gtk.ScrolledWindow):
    """one file's edit box, with the one step of Undo that an edit box of Windows has"""

    def __init__(self, title, path):
        super().__init__()
        self.title, self.path, self.fmt = title, path, ("cp1252", "\r\n")
        self.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.ALWAYS)
        self.set_overlay_scrolling(False)
        self.view = Gtk.TextView()
        self.view.get_style_context().add_class("sysedit")
        self.view.set_left_margin(3)
        self.buf = self.view.get_buffer()
        self.old, self.was, self.kind, self.busy = None, "", None, False
        if os.path.exists(path):
            with open(path, "rb") as f:
                text, *self.fmt = filetools.decode_text(f.read())
            self.buf.set_text(text)
        self.was = self.text()
        self.buf.set_modified(False)
        self.buf.place_cursor(self.buf.get_start_iter())
        self.buf.connect("insert-text", lambda b, i, t, n: self.before("type" if len(t) == 1 else "paste"))
        self.buf.connect("delete-range", lambda b, i, j: self.before("delete" if abs(j.get_offset() - i.get_offset()) == 1 else "cut"))
        self.add(self.view)

    def text(self):
        return self.buf.get_text(*self.buf.get_bounds(), True)

    def before(self, kind):
        """keep the text as it was before this stretch of typing"""
        if not self.busy and (kind != self.kind or kind in ("paste", "cut")):
            self.old = self.text()
        if not self.busy:
            self.kind = kind

    def undo(self):
        if self.old is not None:
            now, self.busy = self.text(), True
            self.buf.set_text(self.old)
            self.busy, self.old, self.kind = False, now, None

    def save(self, win):
        """-> is the file written? The old text stays in a .SYD file next to it."""
        stem, ext = os.path.splitext(self.path)
        base = stem + "." + (S(11).lower() if ext.islower() else S(11))
        if os.path.exists(self.path):
            if filetools.read_only(self.path):
                message(win, APP, S(5, self.title), "warning")
                return False
            try:
                with open(self.path, "rb") as f:
                    old = f.read()
                filetools.write_file(base, old)
            except OSError:
                message(win, APP, S(12, os.path.splitext(self.title)[0] + "." + S(11)), "warning")
                return False
        try:
            filetools.write_file(self.path, filetools.encode_text(self.text(), *self.fmt))
        except OSError:
            message(win, APP, S(4, self.title), "warning")
            return False
        self.buf.set_modified(False)
        return True


class SysEdit:
    def __init__(self):
        self.win = app_window(APP, ICON, True)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5)
        self.what, self.case, self.page, self.print_set = "", False, None, None
        self.mb = MenuBuilder(self.win)
        ed = lambda sig: (lambda: self.cur and self.cur.view.emit(sig))          # noqa: E731
        bar = self.mb.build([
            ("_File", [("_Save", None, lambda: self.cur and self.cur.save(self.win)), "-", ("_Print...", None, self.print_file),
                       ("P_rint Setup...", None, self.print_setup), "-", ("E_xit", None, self.quit), ("_About...", None, self.about)]),
            ("_Edit", [("_Undo", "<Control>z", lambda: self.cur and self.cur.undo()), "-", ("Cu_t", None, ed("cut-clipboard")),
                       ("_Copy", None, ed("copy-clipboard")), ("_Paste", None, ed("paste-clipboard")),
                       ("C_lear", None, lambda: self.cur and self.cur.buf.delete_selection(True, True)), "-", ("_Select all", None, self.select_all)]),
            ("_Search", [("_Find...", None, self.find_box), ("_Next", "F3", lambda: self.find(1)), ("_Previous", "F4", lambda: self.find(-1))]),
            ("_Window", [("_Tile", None, self.tile), ("_Cascade", None, lambda: self.desk.cascade()), ("Arrange _Icons", None, lambda: self.desk.arrange()), "-"])])
        for name, key in (("Cut", "<Control>x"), ("Copy", "<Control>c"), ("Paste", "<Control>v"), ("Clear", "Delete")):
            self.mb.items[name].get_child().set_accel(*Gtk.accelerator_parse(key))   # shown only: the edit box has these keys itself
        self.mb.items["Edit"].connect("activate", self.edit_menu)
        self.listed = []
        self.desk = mdi.Desk(self)
        self.maxbuttons = mdi.MaxButtons(self.desk)
        row = Gtk.Box()
        row.pack_start(bar, True, True, 0)
        row.pack_end(self.maxbuttons, False, False, 2)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(row, False, False, 0)
        fr = Gtk.Frame()
        fr.set_shadow_type(Gtk.ShadowType.IN)
        fr.add(self.desk)
        box.pack_start(fr, True, True, 0)
        self.win.add(box)
        self.win.set_default_size(640, 480)
        self.win.connect("delete-event", lambda *_: not self.may_quit())
        self.win.connect("destroy", lambda *_: Gtk.main_quit())
        self.win.connect("key-press-event", self.key)
        self.win.show_all()
        self.maxbuttons.hide()
        GLib.timeout_add(60, self.open_files)

    @property
    def cur(self):
        c = self.desk.active
        return c.body if c is not None else None

    def open_files(self):
        if not os.path.exists(os.path.join(prefix(), "system.reg")):          # no Windows program was started yet: their C:\ is made now
            self.win.get_window().set_cursor(Gdk.Cursor.new_from_name(self.win.get_display(), "wait"))
            try:
                p = subprocess.Popen([WINE, "path", "C:\\", APP], stdout=subprocess.DEVNULL, start_new_session=True)
                GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda *_: self.show_files())
                return False
            except OSError:
                pass
        self.show_files()
        return False

    def show_files(self):
        self.win.get_window().set_cursor(None)
        for title, name in FILES:
            path = on_disk(name)
            try:
                if not os.path.isdir(os.path.dirname(path)):
                    raise FileNotFoundError(path)
                body = Text(title, path)
            except OSError:
                message(self.win, APP, S(1, title), "warning")
                continue
            self.desk.add_child(mdi.Child(self.desk, title, "sysedit-file", body))
        if self.cur:
            self.cur.view.grab_focus()

    # ---- what the desk asks
    def closable(self, _c):
        return True

    def close_child(self, c):
        if self.saved(c):
            self.desk.drop(c)
            self.window_menu()

    def sysmenu(self, c):
        m, s = Gtk.Menu(), c.state
        for label, fn, on in self._sys(c, s):
            if label is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            it = Gtk.MenuItem.new_with_mnemonic(label)
            it.set_sensitive(on)
            it.connect("activate", lambda _i, f=fn: f())
            if label == "_Close":
                it.get_child().set_accel(*Gtk.accelerator_parse("<Control>F4"))
            elif label == "Nex_t":
                it.get_child().set_accel(*Gtk.accelerator_parse("<Control>F6"))
            m.append(it)
        m.show_all()
        return m

    def _sys(self, c, s):
        sep = (None, None, None)
        return [("_Restore", lambda: c.set("normal" if s == "max" else c.before), s != "normal"), ("Mi_nimize", lambda: c.set("min"), s != "min"),
                ("Ma_ximize", lambda: c.set("max"), s != "max"), sep, ("_Close", lambda: self.close_child(c), True), sep,
                ("Nex_t", self.desk.next, len(self.desk.kids) > 1)]

    def activated(self, c):
        self.arranged()
        self.window_menu()
        GLib.idle_add(lambda: (self.cur and self.cur.view.grab_focus(), False)[1])

    def arranged(self):
        c = self.desk.active
        big = c is not None and c.state == "max"
        self.maxbuttons.set_visible(big)
        self.win.set_title("%s - [%s]" % (APP, c.title) if big else APP)

    def key(self, _w, ev):
        if ev.state & Gdk.ModifierType.CONTROL_MASK and ev.keyval in (Gdk.KEY_F6, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_F4):
            if ev.keyval == Gdk.KEY_F4:
                if self.desk.active:
                    self.close_child(self.desk.active)
            else:
                self.desk.next(-1 if ev.state & Gdk.ModifierType.SHIFT_MASK else 1)
            return True
        return False

    # ---- menus
    def edit_menu(self, *_):
        c, it = self.cur, self.mb.items
        sel = bool(c and c.buf.get_has_selection())
        for n in ("Cut", "Copy", "Clear"):
            it[n].set_sensitive(sel)
        it["Undo"].set_sensitive(True)
        it["Paste"].set_sensitive(bool(c) and Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_text_available())
        it["Select all"].set_sensitive(bool(c))

    def window_menu(self):
        """the files in the Window menu: made anew whenever one becomes active or goes, never while the menu opens (it would have the old size)"""
        m = self.mb.items["Window"].get_submenu()
        for i in self.listed:
            i.destroy()
        self.listed = []
        for k, c in enumerate(self.desk.kids, 1):
            i = Gtk.CheckMenuItem.new_with_mnemonic("_%d %s" % (k, c.title.replace("_", "__")))
            i.set_active(c is self.desk.active)
            i.connect("activate", lambda _i, c=c: GLib.idle_add(self.go, c))
            m.append(i)
            self.listed.append(i)
        m.show_all()

    def go(self, c):
        if c.state == "min":
            c.set(c.before)
        self.desk.activate(c)
        self.window_menu()                            # the tick, when it was clicked itself
        return False

    def select_all(self):
        if self.cur:
            self.cur.buf.select_range(*self.cur.buf.get_bounds())

    def tile(self):
        """side by side and one above the other: four files make two rows of two"""
        kids = [c for c in reversed(self.desk.order) if c.state != "min"]
        if not kids:
            return
        W, H = self.desk.size()
        if any(c.state == "min" for c in self.desk.kids):
            H -= mdi.CAP + 2 * mdi.B
        n = len(kids)
        cols = int(n ** .5)
        at = 0
        for k in range(cols):
            rows = n // cols + (k >= cols - n % cols)
            for r in range(rows):
                kids[at].state = "normal"
                kids[at].rect = [W * k // cols, H * r // rows, W * (k + 1) // cols - W * k // cols, H * (r + 1) // rows - H * r // rows]
                at += 1
        self.desk.arrange()

    def find_box(self):
        d = dialog(self.win, MOD, 400, closers=(402,))
        d.page.text(401, self.what)
        d.page.check(403, self.case)
        d.page.w[401].grab_focus()
        d.show_all()
        r = d.run()
        self.what, self.case = d.page.text(401), d.page.check(403)
        d.destroy()
        if r in (Gtk.ResponseType.OK, 402) and self.what:
            self.find(-1 if r == 402 else 1)

    def find(self, way):
        c = self.cur
        if not c:
            return
        if not self.what:
            return self.find_box()
        flags = Gtk.TextSearchFlags.TEXT_ONLY | (0 if self.case else Gtk.TextSearchFlags.CASE_INSENSITIVE)
        a, z = c.buf.get_selection_bounds() or (c.buf.get_iter_at_mark(c.buf.get_insert()),) * 2
        r = z.forward_search(self.what, flags, None) if way > 0 else a.backward_search(self.what, flags, None)
        if r is None:
            message(self.win, APP, S(9, self.what), "info")
            return
        c.buf.select_range(r[1], r[0])
        c.view.scroll_to_mark(c.buf.get_insert(), .1, False, 0, 0)

    def print_setup(self):
        self.print_set = self.print_set or Gtk.PrintSettings()
        self.page = Gtk.print_run_page_setup_dialog(self.win, self.page, self.print_set)

    def print_file(self):
        from .notepad_dlg import print_operation
        c = self.cur
        if not c:
            return
        op = print_operation(c.text(), "PANELESS System 10", self.page or Gtk.PageSetup(), "", "", c.title, S(24) + c.title)
        if self.print_set:
            op.set_print_settings(self.print_set)
        try:
            op.run(Gtk.PrintOperationAction.PRINT_DIALOG, self.win)
        except GLib.Error:
            message(self.win, APP, S(25, c.title), "warning")

    def about(self):
        def pic(_c):
            i = Gtk.Image.new_from_icon_name(ICON, Gtk.IconSize.DIALOG)
            i.set_pixel_size(32)
            return i
        d = dialog(self.win, MOD, 300, custom={9001: pic})
        d.show_all()
        d.run()
        d.destroy()

    # ---- the end
    def saved(self, c):
        """asks for a changed file -> may it go?"""
        if not c.body.buf.get_modified():
            return True
        self.desk.activate(c)
        r = message(self.win, APP, S(8, c.title), "warning", ("Yes", "No", "Cancel"))
        return r == "No" or r == "Yes" and c.body.save(self.win)

    def may_quit(self):
        return all(self.saved(c) for c in list(self.desk.kids))

    def quit(self):
        if self.may_quit():
            self.win.destroy()


def main(_argv):
    SysEdit()
    Gtk.main()
