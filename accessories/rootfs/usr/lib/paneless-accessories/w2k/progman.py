"""Program Manager - a replica of Windows 2000's progman.exe in GTK3.

A group is a folder of Start > Programs, an item is a shortcut in it: both programs work on the same files (smedit.py of the Start menu), so
what is made, moved or deleted here is so in the Start menu too. A shared item (one for all users) is never touched: this user gets one of
his own and no longer sees the shared one, as in the Start menu. Menus, texts and boxes come from progman.exe."""
import importlib.machinery
import importlib.util
import json
import os
import shlex
import subprocess
import sys

from .common import Gtk, Gdk, GLib, MenuBuilder, about, app_window, load_ini, message, save_ini
from .res import dialog, w2kdlg
from . import filetools
from gi.repository import GdkPixbuf, Gio, Pango

for d in (os.environ.get("PANELESS_ADMIN_LIB", "/usr/local/lib/paneless/admintools"), "/usr/lib/paneless-explorer"):
    if d not in sys.path:
        sys.path.append(d)
import mdi  # noqa: E402

APP, MOD, ICON, GROUP = "Program Manager", "progman", "software-properties", "applications-other"
TARGET = "application/x-paneless-progitem"


def start_menu():
    """The Start menu's own code: what is in Programs, and how it is changed"""
    ld = importlib.machinery.SourceFileLoader("paneless_startmenu", "/usr/local/bin/paneless-startmenu")
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("paneless_startmenu", ld))
    ld.exec_module(m)
    return m


SM = start_menu()
smedit = SM.smedit


class Group(Gtk.ScrolledWindow):
    """The icons of one group"""

    def __init__(self, app, folder):
        super().__init__()
        self.app, self.folder = app, folder
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, object)
        iv = self.iv = Gtk.IconView(model=self.store, item_width=71, item_padding=1, margin=4, column_spacing=2, row_spacing=2, spacing=1)
        pic = Gtk.CellRendererPixbuf()
        txt = Gtk.CellRendererText(wrap_width=71, wrap_mode=Pango.WrapMode.WORD_CHAR, alignment=Pango.Alignment.CENTER, xalign=.5, yalign=0)
        iv.pack_start(pic, False)
        iv.add_attribute(pic, "pixbuf", 0)
        iv.pack_start(txt, True)
        iv.add_attribute(txt, "text", 1)
        iv.set_selection_mode(Gtk.SelectionMode.BROWSE)
        iv.connect("item-activated", lambda _w, p: app.open(self.store[p][2]))
        iv.connect("button-press-event", lambda *_: app.touch(self) and False)
        tl = [Gtk.TargetEntry.new(TARGET, Gtk.TargetFlags.SAME_APP, 0)]
        iv.enable_model_drag_source(Gdk.ModifierType.BUTTON1_MASK, tl, Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
        iv.connect("drag-begin", self.begin)
        iv.connect("drag-data-get", lambda _w, _c, data, *_: data.set(Gdk.Atom.intern(TARGET, False), 8, b"item"))
        self.add(iv)
        self.fill()

    @property
    def path(self):
        return "/".join(self.folder.names)

    def entries(self):
        f = self.folder
        kids = f.builder() if f.builder else f.children
        return [k for k in kids if not hasattr(k, "children") and getattr(k, "target", None) is not None]

    def fill(self):
        sel = self.selected()
        old = smedit.plain(sel.label) if sel is not None else None
        self.store.clear()
        for e in self.entries():
            self.store.append([picture(self, e), smedit.plain(e.label), e])
        self.pick(old)

    def pick(self, name=None):
        if len(self.store):
            i = next((i for i, r in enumerate(self.store) if r[1] == name), 0)
            self.iv.select_path(Gtk.TreePath(i))
            self.want = i
            GLib.timeout_add(40, self.settle, i)           # the cursor only when the icons have their places: GTK would scroll them out of sight

    def settle(self, i):
        if i == self.want and i < len(self.store) and self.iv.get_realized():
            self.iv.set_cursor(Gtk.TreePath(i), None, False)
            if i == 0:
                self.get_vadjustment().set_value(0)
            self.iv.queue_draw()
        return False

    def selected(self):
        p = self.iv.get_selected_items()
        return self.store[p[0]][2] if p else None

    def begin(self, w, ctx):
        e = self.selected()
        self.app.dragged = (e, self) if e is not None else None
        if e is not None:
            Gtk.drag_set_icon_pixbuf(ctx, picture(self, e), 16, 16)

    def dropped(self, _w, ctx, _x, _y, _data, _info, _t):
        e, src = self.app.dragged or (None, None)
        self.app.dragged = None
        if e is not None and src is not self:
            ctrl = Gdk.Keymap.get_for_display(self.get_display()).get_modifier_state() & Gdk.ModifierType.CONTROL_MASK
            GLib.idle_add(self.app.put, e, self.folder, bool(ctrl))       # GTK itself would copy without a key; Windows moves


def picture(w, e):
    names, th = SM.resolve_icon(e.icons), Gtk.IconTheme.get_default()
    for n in list(names) + ["application-x-executable"]:
        try:
            if n.startswith("/"):
                return GdkPixbuf.Pixbuf.new_from_file_at_size(n, 32, 32)
            if n.startswith(". "):                              # a list of names in one text
                info = th.lookup_by_gicon(Gio.Icon.new_for_string(n), 32, Gtk.IconLookupFlags.FORCE_SIZE)
                if info:
                    return info.load_icon()
            elif th.has_icon(n):
                return th.load_icon(n, 32, Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            continue
    pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 32, 32)
    pb.fill(0)
    return pb


class ProgMan:
    def __init__(self):
        self.S = w2kdlg().strings(MOD)
        self.cfg = load_ini("progman")
        get = self.cfg["progman"].get
        self.minimize, self.keep = get("minimize", "0") == "1", get("save", "1") == "1"
        try:
            self.places = json.loads(get("groups", "") or "{}")
        except ValueError:
            self.places = {}
        self.first = not self.places
        self.dragged, self.listed, self.stamp = None, [], None
        self.win = app_window(APP, ICON, True)
        self.win.set_wmclass("progman", APP)
        self.mb = MenuBuilder(self.win)
        bar = self.mb.build([
            ("_File", [("_New...", None, self.new), ("_Open", None, self.open), ("_Move...", "F7", lambda: self.move(False)),
                       ("_Copy...", "F8", lambda: self.move(True)), ("_Delete", None, self.delete), ("_Properties...", "<Alt>Return", self.properties), "-",
                       ("_Run...", None, lambda: self.spawn(["paneless-startmenu", "--run"])), "-", ("E_xit", None, self.quit)]),
            ("_Options", [("check", "_Auto Arrange", None, None, True), ("check", "_Minimize on Use", None, lambda v: setattr(self, "minimize", v), self.minimize),
                          ("check", "_Save Settings on Exit", None, lambda v: setattr(self, "keep", v), self.keep), "-",
                          ("Save Settings _Now", None, self.save)]),
            ("_Window", [("_Cascade", "<Shift>F5", lambda: self.desk.cascade()), ("_Tile", "<Shift>F4", lambda: self.desk.tile()),
                         ("_Arrange Icons", None, lambda: self.desk.arrange()), "-"]),
            ("_Help", [("_Contents", None, lambda: self.spawn(["paneless-help", "progman.htm"])), ("_Search for Help on...", None, lambda: self.spawn(["paneless-help", "--index", "programs"])),
                       ("_How to Use Help", None, lambda: self.spawn(["paneless-help"])), "-",
                       ("_About Program Manager...", None, lambda: about(self.win, APP, ICON))])])
        self.mb.items["Auto Arrange"].set_sensitive(False)      # the icons always lie in rows here
        for n, k in (("Open", "Return"), ("Delete", "Delete")):
            self.mb.items[n].get_child().set_accel(*Gtk.accelerator_parse(k))
        self.mb.items["File"].connect("select", lambda *_: self.menus())
        sc = mdi.w2kicons._scale()                         # the captions take their icons from the consoles' folder: this one is the theme's
        try:
            mdi.w2kicons._cache[GROUP, 16, None, False, sc] = Gdk.cairo_surface_create_from_pixbuf(
                Gtk.IconTheme.get_default().load_icon_for_scale(GROUP, 16, sc, Gtk.IconLookupFlags.FORCE_SIZE), sc, None)
        except GLib.Error:
            pass
        self.desk = mdi.Desk(self)
        self.maxbuttons = mdi.MaxButtons(self.desk)
        row = Gtk.Box()
        row.pack_start(bar, True, True, 0)
        row.pack_end(self.maxbuttons, False, False, 2)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(row, False, False, 0)
        fr = Gtk.Frame(shadow_type=Gtk.ShadowType.IN)
        fr.add(self.desk)
        box.pack_start(fr, True, True, 0)
        self.win.add(box)
        try:
            w, h = (int(v) for v in get("size", "640,440").split(","))
        except ValueError:
            w, h = 640, 440
        self.win.set_default_size(max(300, w), max(200, h))
        self.win.connect("delete-event", lambda *_: self.quit() or True)
        self.win.connect("key-press-event", self.key)
        self.win.connect("focus-in-event", lambda *_: self.look() and False)
        self.win.show_all()
        self.maxbuttons.hide()
        GLib.timeout_add(60, self.load)

    def spawn(self, argv):
        SM.spawn(argv)

    # ---- the groups
    def folders(self):
        out = []

        def walk(f):
            if f.children or f.builder or f is not self.root:
                out.append(f)
            for c in f.children:
                if hasattr(c, "children"):
                    if not hasattr(c, "names"):
                        c.names = f.names + [smedit.plain(c.label)]
                    walk(c)
        walk(self.root)
        return out

    def title(self, f):
        own = getattr(f, "file", None) or os.path.isdir(os.path.join(SM.USER_MENU, *f.names)) or f.names[-1] == "Startup"
        return smedit.plain(f.label) + ("" if own else self.S.get(167, " (Common)"))

    def load(self, show=None):
        """Read Programs anew and make the windows agree with it. show: the group and item to bring up"""
        self.stamp = SM.disk_stamp()
        self.root = SM.build_programs(SM.UserLinks())
        self.ed = smedit.Files(SM, smedit.Layout(SM.CONF_DIR))
        have = {c.body.path: c for c in self.desk.kids}
        now = {"/".join(f.names): f for f in self.folders()}
        for p in [p for p in have if p not in now]:
            self.desk.drop(have[p])
        for i, (p, f) in enumerate(now.items()):
            c = have.get(p)
            if c is None:
                c = mdi.Child(self.desk, self.title(f), GROUP, Group(self, f))
                at = self.places.get(p)
                c.state = "normal" if at and at[4] == "normal" or not at and (p == "Programs" and self.first or show and show[0] == p) else "min"
                c.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new(TARGET, Gtk.TargetFlags.SAME_APP, 0)], Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
                c.connect("drag-data-received", c.body.dropped)      # also on the group while it is only an icon
                self.desk.add_child(c, at[:4] if at else [22 * (i % 8), 22 * (i % 8), 420, 260])
            else:
                c.body.folder = f
                c.retitle(self.title(f))
                c.body.fill()
        top = show[0] if show else None if have else next((p for p, a in self.places.items() if len(a) > 5 and a[5]), "Programs")
        c = next((c for c in self.desk.kids if c.body.path == top), None)
        if c is not None:
            if show and c.state == "min":
                c.set(c.before)
            self.desk.activate(c)
            if show and show[1]:
                c.body.pick(show[1])
        self.desk.arrange()
        self.window_menu()
        return False

    def look(self):
        """Something changed in the Start menu meanwhile"""
        if self.stamp is not None and self.stamp != SM.disk_stamp():
            self.stamp = None
            GLib.idle_add(self.load)
        return True

    @property
    def cur(self):
        c = self.desk.active
        return c.body if c is not None else None

    def item(self):
        """The chosen item; None when the active group is only an icon: then the commands mean the group"""
        c = self.desk.active
        return c.body.selected() if c is not None and c.state != "min" else None

    def touch(self, body):
        c = next((c for c in self.desk.kids if c.body is body), None)
        if c is not None:
            self.desk.activate(c)
        return True

    # ---- what the desk asks
    def closable(self, _c):
        return True

    def close_child(self, c):
        """Closing a group makes it an icon"""
        if c.state != "min":
            if c.state == "max":
                c.set("normal")
            c.set("min")

    def sysmenu(self, c):
        m, s = Gtk.Menu(), c.state
        for label, fn, on in (("_Restore", lambda: c.set("normal" if s == "max" else c.before), s != "normal"), ("Mi_nimize", lambda: c.set("min"), s != "min"),
                              ("Ma_ximize", lambda: c.set("max"), s != "max"), (None, None, None), ("_Close", lambda: self.close_child(c), s != "min"),
                              (None, None, None), ("Nex_t", self.desk.next, len(self.desk.kids) > 1)):
            if label is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            it = Gtk.MenuItem.new_with_mnemonic(label)
            it.set_sensitive(on)
            it.connect("activate", lambda _i, f=fn: f())
            if label in ("_Close", "Nex_t"):
                it.get_child().set_accel(*Gtk.accelerator_parse("<Control>F4" if label == "_Close" else "<Control>F6"))
            m.append(it)
        m.show_all()
        return m

    def activated(self, c):
        self.arranged()
        self.window_menu()
        if c.state != "min":
            GLib.idle_add(lambda: c in self.desk.kids and c.body.iv.grab_focus() and False)

    def arranged(self):
        c = self.desk.active
        big = c is not None and c.state == "max"
        self.maxbuttons.set_visible(big)
        self.win.set_title("%s - [%s]" % (APP, c.title) if big else APP)

    def key(self, _w, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if ctrl and ev.keyval in (Gdk.KEY_F6, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_F4):
            if ev.keyval == Gdk.KEY_F4:
                if self.desk.active:
                    self.close_child(self.desk.active)
            else:
                self.desk.next(-1 if ev.state & Gdk.ModifierType.SHIFT_MASK else 1)
            return True
        if ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            return True                                    # Ctrl+Tab goes to the next group; Tab alone does nothing
        if ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            self.delete()
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not ev.state & Gdk.ModifierType.MOD1_MASK:
            self.open()
            return True
        return False

    def window_menu(self):
        m = self.mb.items["Window"].get_submenu()
        for i in self.listed:
            i.destroy()
        self.listed = []
        for k, c in enumerate(self.desk.kids, 1):
            i = Gtk.CheckMenuItem.new_with_mnemonic(("_%d " % k if k < 10 else "") + c.title.replace("_", "__"))
            i.set_active(c is self.desk.active)
            i.connect("activate", lambda _i, c=c: GLib.idle_add(self.go, c))
            m.append(i)
            self.listed.append(i)
        m.show_all()

    def go(self, c):
        if c.state == "min":
            c.set(c.before if c.before != "min" else "normal")
        self.desk.activate(c)
        self.window_menu()
        return False

    # ---- File
    def menus(self):
        c, e, it = self.desk.active, self.item(), self.mb.items
        fixed = c is not None and (c.body.folder is self.root or getattr(c.body.folder, "fixed", False) or c.body.folder.names[-1] == "Accessories")
        it["Open"].set_sensitive(c is not None and (e is not None or c.state == "min"))
        it["Move..."].set_sensitive(e is not None)
        it["Copy..."].set_sensitive(e is not None)
        it["Delete"].set_sensitive(e is not None or c is not None and not fixed)
        it["Properties..."].set_sensitive(e is not None or c is not None and not fixed)

    def open(self, e=None):
        e = e or self.item()
        c = self.desk.active
        if e is None:
            if c is not None and c.state == "min":
                self.go(c)
            return
        if e.target() is False:
            message(self.win, self.S.get(60, "Application Execution Error"), self.S.get(
                63, "Cannot find file %s (or one of its components); check to ensure the path and filename are correct and that all required libraries are available.")
                % smedit.plain(e.label), "error")
        elif self.minimize:
            self.win.iconify()

    def failed(self, e):
        print("paneless-progman: %s" % e, file=sys.stderr)
        message(self.win, APP, self.S.get(133, "Access to the specified device, path or file is denied."), "warning")

    def help_button(self, p):
        """Help in the boxes: the page of the Program Manager; the box stays open"""
        p.sensitive(127, True)
        p.w[127].connect("clicked", lambda _b: self.spawn(["paneless-help", "progman.htm"]))

    def new(self):
        d = dialog(self.win, MOD, 3)
        p = d.page
        p.sensitive(118, False)                            # a group for all users is made with the rights of an administrator, in Explorer
        self.help_button(p)
        p.check(116 if self.item() is not None or self.desk.active and self.desk.active.state != "min" else 117, True)
        d.show_all()
        r, group = d.run(), p.check(117)
        d.destroy()
        if r == Gtk.ResponseType.OK:
            self.group_box() if group else self.item_box()

    def group_box(self, f=None):
        d = dialog(self.win, MOD, 5)
        p = d.page
        self.help_button(p)
        if f is not None:
            p.text(100, smedit.plain(f.label))
        d.show_all()
        p.w[100].grab_focus()
        while d.run() == Gtk.ResponseType.OK:
            name = p.text(100).strip()
            if not name or smedit.BAD_NAME.search(name) or name in (".", "..") or name.startswith("."):
                message(d, self.S.get(113, "Group Properties Error"), self.S.get(114, "Cannot rename the program group information."), "warning")
                continue
            try:
                if f is None:
                    os.makedirs(os.path.join(SM.USER_MENU, "Programs", name))
                elif name != smedit.plain(f.label):
                    smedit.set_name(self.folder_file(f), name)
            except FileExistsError:
                message(d, self.S.get(113, "Group Properties Error"), self.S.get(119, "This program group is already loaded."), "warning")
                continue
            except (OSError, GLib.Error) as e:
                self.failed(e)
            d.destroy()
            self.load(("/".join((["Programs"] if f is None else f.names[:-1]) + [name]), None))
            return
        d.destroy()

    def folder_file(self, f):
        """The user's own folder of a group; a shared one is copied first (OSError: it could not be)"""
        own = getattr(f, "file", None)
        d = os.path.join(SM.USER_MENU, *f.names)
        if not own and os.path.isdir(d) and not self.ed.shared(f) and all(self.ed.own(c) or hasattr(c, "children") for c in f.children):
            return d
        p = self.ed.take(f)[0]
        if not p:
            raise OSError("no folder")
        return p

    def move(self, copy):
        e, g = self.item(), self.cur
        if e is None:
            return
        d = dialog(self.win, MOD, 8)
        p = d.page
        self.help_button(p)
        if copy:
            d.set_title(self.S.get(70, "Copy Program Item"))
            p.text(115, self.S.get(71, "Copy Program Item:"))
        p.text(116, smedit.plain(e.label))
        p.text(128, self.desk.active.title)
        to = [c for c in self.desk.kids if copy or c.body is not g]
        p.combo(119, [c.title for c in to])
        p.w[119].set_active(0)
        d.show_all()
        p.w[119].grab_focus()
        r, i = d.run(), p.w[119].get_active()
        d.destroy()
        if r == Gtk.ResponseType.OK and i >= 0:
            self.put(e, to[i].body.folder, copy)

    def where(self, f):
        """The folder on the disk new items of a group go to"""
        if f.names[-1] == "Startup" and len(f.names) == 2:
            d = os.path.join(GLib.get_user_config_dir(), "autostart")
            os.makedirs(d, exist_ok=True)
            return d
        return self.ed.dir_of(f)

    def put(self, e, f, copy):
        try:
            d, name = self.where(f), smedit.plain(e.label)
            if copy and not self.ed.own(e):
                text = self.ed.text(e)
                if text is None:
                    raise OSError("nothing to copy")
                smedit.write(smedit.free(d, name, ".desktop"), text)
            else:
                p, undo = (e.file, None) if copy else self.ed.take(e)
                if not p:
                    raise OSError("no file")
                try:
                    self.ed.relocate(p, d, copy)
                except OSError:
                    undo and undo()
                    raise
        except (OSError, GLib.Error) as err:
            self.failed(err)
            return False
        self.load(("/".join(f.names), name))
        return False

    def delete(self):
        e, c = self.item(), self.desk.active
        self.menus()
        if c is None or not self.mb.items["Delete"].get_sensitive():
            return
        what = e if e is not None else c.body.folder
        name = smedit.plain(what.label)
        if message(self.win, self.S.get(40, "Delete"), self.S.get(41 if e is not None else 42, "Are you sure you want to delete item '%s'?") % name, "question",
                   ("Yes", "No")) != "Yes":
            return
        undo = None
        try:
            p, undo = self.ed.take(e) if e is not None else (self.folder_file(what), None)
            if not p:
                raise OSError("no file")
            Gio.File.new_for_path(p).trash(None)            # it can be fetched back from the Recycle Bin
        except (OSError, GLib.Error) as err:
            undo and undo()
            self.failed(err)
        self.load()

    # ---- an item
    def properties(self):
        e, c = self.item(), self.desk.active
        self.menus()
        if not self.mb.items["Properties..."].get_sensitive():
            return
        if e is None:
            self.group_box(c.body.folder)
        elif getattr(e, "file", None) and not e.file.endswith(".desktop"):
            smedit.fm("org.xfce.FileManager", "DisplayFileProperties", "s", (Gio.File.new_for_path(e.file).get_uri(),))
        else:
            self.item_box(e)

    def item_box(self, e=None):
        import launching
        import props
        import shellns
        kf, sec = GLib.KeyFile(), "Desktop Entry"
        if e is not None:
            text = open(e.file, encoding="utf-8").read() if self.ed.own(e) else self.ed.text(e)
            if text is None:
                message(self.win, APP, self.S.get(141, "There is no association for %s.") % smedit.plain(e.label), "warning")
                return
            kf.load_from_data(text, len(text.encode()), GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)

        def val(k):
            try:
                return kf.get_string(sec, k)
            except GLib.Error:
                return ""
        run, cmd = launching.split_run(val("Exec"))
        shown, codes = windows_command(cmd, props, shellns)
        path = e.file if e is not None and self.ed.own(e) else ""
        d = dialog(self.win, MOD, 7, custom={124: lambda _c: launching.KeyBox(val(launching.KEY), path)})
        p, icon = d.page, []
        self.help_button(p)
        p.sensitive(134, False)                            # every program has its own memory here
        p.text(100, smedit.plain(e.label) if e is not None else "")
        p.text(101, shown)
        p.text(122, filetools.shown_path(val("Path")) if val("Path") else "")
        p.check(105, run == "min")
        pic = Gtk.Image()
        if e is not None:
            pic.set_from_pixbuf(picture(self.win, e))
        else:
            pic.set_from_icon_name("application-x-executable", Gtk.IconSize.DND)
        x, y = p.ctrl[126].px()[:2]
        p.hide(126)
        p.put(pic, x, y)

        def browse():
            a = filetools.file_dialog(d, False, [("Programs", ["*.exe", "*.pif", "*.com", "*.bat", "*.cmd"]), ("All Files (*.*)", ["*"])], title="Browse")
            if a:
                w = filetools.shown_path(a.path)
                p.text(101, '"%s"' % w if " " in w else w)

        def change():
            new = launching.ChangeIcon(d, icon[0] if icon else val("Icon")).pick()
            if new:
                icon[:] = [new]
                g = Gio.FileIcon.new(Gio.File.new_for_path(new)) if new.startswith("/") else Gio.ThemedIcon.new(new)
                pic.set_from_gicon(g, Gtk.IconSize.DND)
                pic.set_pixel_size(32)
        p.click(112, browse)
        p.click(102, change)
        d.show_all()
        p.w[100].grab_focus()
        while d.run() == Gtk.ResponseType.OK:
            line, name, folder = p.text(101).strip(), p.text(100).strip(), p.text(122).strip()
            words = props._words(line)
            real = None if line == shown and e is not None else props.real_command(words) if words else []
            if real == [] or real is None and (line != shown or e is None):
                message(d, self.S.get(60, "Application Execution Error"), self.S.get(
                    63, "Cannot find file %s (or one of its components); check to ensure the path and filename are correct and that all required libraries are available.")
                    % (words[0] if words else line), "warning")
                p.w[101].grab_focus()
                continue
            if folder and not os.path.isdir(filetools.real_path(folder)):
                message(d, APP, self.S.get(142, "The working directory is invalid."), "warning")
                p.w[122].grab_focus()
                continue
            if not name:
                stem = words[0].replace("/", "\\").rsplit("\\", 1)[-1]
                name = os.path.splitext(stem)[0].capitalize()
            if smedit.BAD_NAME.search(name):
                message(d, APP, self.S.get(133, "Access to the specified device, path or file is denied."), "warning")
                p.w[100].grab_focus()
                continue
            mini, key, old = p.check(105), p.w[124].accel, val(launching.KEY)
            try:
                if e is None:
                    kf.set_string(sec, "Type", "Application")
                    kf.set_string(sec, "Icon", icon_for(real))
                    to = smedit.free(self.where(self.cur.folder), name, ".desktop")
                else:
                    to = self.ed.take(e)[0]
                    if not to:
                        raise OSError("no file")
                for k in list(kf.get_keys(sec)[0]) if e is not None else ():
                    if k.startswith("Name["):
                        kf.remove_key(sec, k)
                kf.set_string(sec, "Name", name)
                base = cmd if real is None else " ".join([props._exec_word(w) for w in real] + codes)
                kf.set_string(sec, "Exec", launching.join_run("min" if mini else "normal" if run == "min" else run, base))
                for k, v in (("Path", filetools.real_path(folder)), (launching.KEY, key), ("Icon", icon[0] if icon else val("Icon"))):
                    if v:
                        kf.set_string(sec, k, v)
                    elif val(k):
                        kf.remove_key(sec, k)
                smedit.write(to, kf.to_data()[0])
                if e is not None and name != smedit.plain(e.label):
                    to = smedit.set_name(to, name)
                if key != old:
                    launching.set_key(to, old, key)
            except (OSError, GLib.Error) as err:
                self.failed(err)
            d.destroy()
            self.load((self.cur.path, name))
            return
        d.destroy()

    # ---- leaving
    def save(self):
        out = {}
        for c in self.desk.kids:
            out[c.body.path] = list(c.rect) + ["min" if c.state == "min" else "normal", c is self.desk.active]
        s = self.cfg["progman"]
        s["groups"], s["size"] = json.dumps(out), "%d,%d" % self.win.get_size()
        self.options()

    def options(self):
        s = self.cfg["progman"]
        s["minimize"], s["save"] = str(int(self.minimize)), str(int(self.keep))
        try:
            save_ini("progman", self.cfg)
        except OSError as e:
            print("paneless-progman: %s" % e, file=sys.stderr)

    def quit(self):
        self.save() if self.keep else self.options()
        Gtk.main_quit()


def windows_command(cmd, props, ns):
    """An Exec= line -> (as Windows writes it, its field codes)"""
    try:
        argv = shlex.split(cmd)
    except ValueError:
        argv = cmd.split()
    codes = [w for w in argv if len(w) == 2 and w[0] == "%" and w[1] != "%"]
    argv = [w.replace("%%", "%") for w in argv if w not in codes]
    if not argv:
        return "", codes
    found = props._windows_name(argv)
    if found:
        head, rest = props._windows_path(found[0]), argv[found[1]:]
    else:
        p = argv[0] if argv[0].startswith("/") else GLib.find_program_in_path(argv[0]) or argv[0]
        head, rest = p if props.OURS in p else ns.to_win(p) if p.startswith("/") else p, argv[1:]
        head = os.path.basename(argv[0]).replace(props.OURS + "-", "") + ".exe" if props.OURS in head else '"%s"' % head if " " in head else head
    return " ".join([head] + ['"%s"' % w if " " in w or not w else w for w in rest]), codes


def icon_for(argv):
    """The icon of the program a new item starts"""
    name = os.path.basename(argv[0])
    for a in Gio.AppInfo.get_all():
        if os.path.basename((a.get_executable() or "").split(" ")[0]) == name and a.get_icon():
            return a.get_icon().to_string() if not a.get_icon().to_string().startswith(". ") else a.get_icon().get_names()[0]
    if name in ("exo-open", "xdg-open") and len(argv) > 1 and os.path.isfile(argv[1]):
        return Gio.content_type_get_icon(Gio.content_type_guess(argv[1], None)[0]).get_names()[0]
    return "application-x-executable"


def main(_argv=None):
    ProgMan()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
