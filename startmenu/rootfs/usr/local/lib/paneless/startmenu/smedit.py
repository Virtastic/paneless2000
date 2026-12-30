"""Changing the Start menu in the Start menu, as in Windows 2000: right-click menus, dragging, letter keys.

Used by paneless-startmenu only.  G is that program's own module, SM its StartMenu object.

What the user changes is his alone.  A shared item (one the system put there) is never touched: the first time it is
deleted, renamed or moved, it gets a shortcut of its own in "~/Start Menu/..." and the shared one is no longer shown to
this user.  From then on it is an ordinary file: Explorer, the Recycle Bin and the clipboard all work with it, and
restoring it from the Recycle Bin brings it back into the menu.

~/.config/paneless/startmenu-layout.json
   hidden   paths of shared items that are not shown ("Programs/Accessories/Paint")
   order    folder path -> labels in the order the user dragged them into; new items go to the end; Sort by Name drops it
"""
import json
import paneless_scheme
import os
import re
import shlex
import shutil
import sys

from gi.repository import Gdk, Gio, GLib, Gtk
from paneless_menu import popup_at

TRUST = "metadata::xfce-exe-checksum"
BAD_NAME = re.compile(r'[\\/:*?"<>|]')


def plain(label):
    """The text of a menu label without its mnemonic marks."""
    return label.replace("__", "\0").replace("_", "").replace("\0", "_")


def mark(name):
    return name.replace("_", "__")


# ----------------------------------------------------------------------------------
# The user's own arrangement
# ----------------------------------------------------------------------------------
class Layout:
    def __init__(self, conf_dir):
        self.file = os.path.join(conf_dir, "startmenu-layout.json")
        self.read()

    def read(self):
        """Program Manager changes the same file: always read before a change, or its changes would be lost."""
        self.hidden, self.order = set(), {}
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            self.hidden = {str(p) for p in d.get("hidden", [])}
            self.order = {str(k): [str(x) for x in v] for k, v in d.get("order", {}).items()}
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.file), exist_ok=True)
            with open(self.file + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"hidden": sorted(self.hidden), "order": self.order}, f, indent=1)
            os.replace(self.file + ".tmp", self.file)
        except OSError as e:
            print("paneless-startmenu: layout: %s" % e, file=sys.stderr)

    def arrange(self, path, entries):
        """Put ENTRIES (sorted by name) into the user's order."""
        want = {n: i for i, n in enumerate(self.order.get(path, ()))}
        if want:
            entries.sort(key=lambda e: want.get(plain(e.label), len(want)))
        return entries

    def arrange_all(self, folder, path):
        self.arrange(path, folder.children)
        for c in folder.children:
            if getattr(c, "children", None) and not c.builder:
                self.arrange_all(c, path + "/" + plain(c.label))

    def drop_hidden(self, folder, path, folders):
        """Take out the shared items this user deleted, moved or renamed.  FOLDERS: build_programs' table."""
        keep = []
        for c in folder.children:
            p = path + "/" + plain(c.label)
            if hasattr(c, "children"):
                self.drop_hidden(c, p, folders)
                if p in self.hidden and not c.children and not c.builder:
                    for k in [k for k, v in folders.items() if v is c]:
                        del folders[k]
                    continue
            elif p in self.hidden:
                continue
            keep.append(c)
        folder.children[:] = keep

    def renamed(self, folder_path, old, new):
        o = self.order.get(folder_path)
        if o and old in o:
            o[o.index(old)] = new


# ----------------------------------------------------------------------------------
# Shortcut files
# ----------------------------------------------------------------------------------
class Files:
    def __init__(self, g, layout):
        self.g, self.layout = g, layout

    def dir_of(self, folder):
        """The folder on the disk behind a menu folder (made if it is not there yet)."""
        f = getattr(folder, "file", None)
        if not f:
            f = os.path.join(self.g.USER_MENU, *[p.replace("/", "-") for p in getattr(folder, "names", [])])
        os.makedirs(f, exist_ok=True)
        return f

    def shared(self, e):
        """The All Users shortcut of a shared item, or None."""
        names = [n.replace("/", "-") for n in e.names]
        p = os.path.join(self.g.ALL_MENU, *names)
        return p if hasattr(e, "children") and os.path.isdir(p) else p + ".desktop" if os.path.isfile(p + ".desktop") else None

    def own(self, e):
        return bool(getattr(e, "file", None))

    def text(self, e):
        """Text of a shortcut for a shared item."""
        name, src = plain(e.label), self.shared(e)
        if src is None and e.target is not None and e.target.app is not None:
            src = e.target.app.get_filename()
        out, on = [], False
        if src:
            with open(src, encoding="utf-8", errors="replace") as f:
                for ln in f.read().splitlines():
                    if ln.startswith("["):
                        if on:
                            break
                        on = ln.strip() == "[Desktop Entry]"
                    elif on and "=" in ln and not ln.startswith("#"):
                        k = ln.split("=", 1)[0].strip().split("[")[0]
                        if k not in ("Name", "NoDisplay", "Hidden", "Actions", "OnlyShowIn", "NotShowIn", self.g.AUTO_KEY) and \
                                not k.startswith("X-PANELESS"):
                            out.append(ln)
        else:
            t = e.target
            if t is None or not (t.argv or t.uri):
                return None
            cmd = shlex.join(t.argv) if t.argv else "xdg-open " + shlex.quote(t.uri)
            out = ["Type=Application", "Exec=" + cmd.replace("%", "%%"), "StartupNotify=true"]
            if e.tooltip:
                out.append("Comment=" + e.tooltip.replace("\n", " "))
            names = [i for i in e.icons if i and not str(i).startswith(("bundled:", "file:"))] if isinstance(e.icons, (list, tuple)) else []
            th = Gtk.IconTheme.get_default()
            out.append("Icon=" + (next((i for i in names if th.has_icon(i)), None) or "application-x-executable"))
        return "\n".join(["[Desktop Entry]", "Name=" + name] + out + [""])

    def take(self, e):
        """Give the item (a folder: everything in it) files of its own.  Returns (path, undo)."""
        if self.own(e):
            return e.file, None
        self.layout.read()
        made, hid = [], []

        def one(x):
            if self.own(x):
                return
            p = os.path.join(self.g.USER_MENU, *[n.replace("/", "-") for n in x.names])
            if hasattr(x, "children"):
                if not os.path.isdir(p):
                    os.makedirs(p)
                    made.append(p)
                for c in x.children:
                    one(c)
            else:
                t = self.text(x)
                if t is None:
                    return
                p += ".desktop"
                os.makedirs(os.path.dirname(p), exist_ok=True)
                if not os.path.lexists(p):
                    write(p, t)
                    made.append(p)
            path = "/".join(x.names)
            if path not in self.layout.hidden:
                self.layout.hidden.add(path)
                hid.append(path)
            if x is e:
                e.file = p
        try:
            one(e)
        except OSError as err:
            print("paneless-startmenu: %s" % err, file=sys.stderr)
        if not self.own(e):
            return None, None
        self.layout.save()

        def undo():
            for p in reversed(made):
                try:
                    os.rmdir(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)
                except OSError:
                    pass
            self.layout.hidden.difference_update(hid)
            self.layout.save()
            e.file = None
        return e.file, undo

    def label_of(self, p):
        """What the menu calls this file."""
        it = self.g.disk_item(os.path.basename(p), p) if not os.path.isdir(p) else None
        return plain(it.label) if it is not None else os.path.basename(p)

    def add(self, uri, d):
        """A file, folder, program or address from outside: a shortcut to it in D.  A shortcut is copied; the original stays
        where it is.  Returns its label or None."""
        gf = Gio.File.new_for_uri(uri)
        p = gf.get_path()
        try:
            if p is None or uri.startswith("trash:"):
                name = gf.get_basename() or uri
                if uri.startswith(("http:", "https:", "ftp:", "mailto:")):
                    cmd, icon, name = "xdg-open", "text-html", re.sub(r"^\w+:/*", "", uri).rstrip("/").replace("/", "-")
                else:
                    cmd, icon = "paneless-explorer", "user-trash" if uri.startswith("trash:") else "folder"
                    name = "Recycle Bin" if uri.rstrip("/") == "trash:" else name
                to = free(d, name, ".desktop")
                write(to, "[Desktop Entry]\nType=Application\nName=%s\nExec=%s %s\nIcon=%s\n" % (
                    name, cmd, shlex.quote(uri).replace("%", "%%"), icon))
            elif not os.path.exists(p):
                return None
            elif p.endswith(".desktop"):
                kf = GLib.KeyFile()
                kf.load_from_file(p, GLib.KeyFileFlags.KEEP_TRANSLATIONS | GLib.KeyFileFlags.KEEP_COMMENTS)
                name = kf.get_locale_string("Desktop Entry", "Name", None)
                try:
                    kf.remove_key("Desktop Entry", self.g.AUTO_KEY)
                except GLib.Error:
                    pass
                if kf.get_string("Desktop Entry", "Type") == "Link":       # Explorer's own shortcuts: the menu starts programs
                    url = kf.get_string("Desktop Entry", "URL")
                    kf.set_string("Desktop Entry", "Type", "Application")
                    kf.set_string("Desktop Entry", "Exec", "xdg-open " + shlex.quote(url).replace("%", "%%"))
                to = free(d, name, ".desktop")
                write(to, kf.to_data()[0])
            else:
                if os.path.dirname(os.path.realpath(p)) == os.path.realpath(d):
                    return self.label_of(p)
                stem, ext = os.path.splitext(os.path.basename(p))
                to = free(d, stem, ext) if ext and stem and not os.path.isdir(p) else free(d, os.path.basename(p), "")
                os.symlink(os.path.realpath(p) if os.path.islink(p) else p, to)
        except (OSError, GLib.Error) as e:
            print("paneless-startmenu: shortcut: %s" % e, file=sys.stderr)
            return None
        return self.label_of(to)

    def relocate(self, src, d, copy):
        """Move or copy one of the menu's own files to folder D.  Returns the new path."""
        stem, ext = os.path.splitext(os.path.basename(src))
        if os.path.isdir(src) or ext != ".desktop":
            to = free(d, os.path.basename(src), "")
        else:
            to = free(d, stem, ext)
        if copy:
            if os.path.isdir(src) and not os.path.islink(src):
                shutil.copytree(src, to, symlinks=True)
            else:
                shutil.copy2(src, to, follow_symlinks=False)
        else:
            shutil.move(src, to)
        return to


def write(path, text):
    with open(path + ".tmp~", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp~", path)


def free(d, name, ext):
    name = name.replace("/", "-")
    for i in range(1, 1000):
        p = os.path.join(d, name + (" (%d)" % i if i > 1 else "") + ext)
        if not os.path.lexists(p):
            return p
    return p


def set_name(path, name):
    """Rename a shortcut: the name the menu shows is in the file.  Returns the new path."""
    d = os.path.dirname(path)
    if path.endswith(".desktop"):
        kf = GLib.KeyFile()
        kf.load_from_file(path, GLib.KeyFileFlags.KEEP_TRANSLATIONS | GLib.KeyFileFlags.KEEP_COMMENTS)
        for k in kf.get_keys("Desktop Entry")[0]:
            if k.startswith("Name["):
                kf.remove_key("Desktop Entry", k)
        kf.set_string("Desktop Entry", "Name", name)
        to = os.path.join(d, name + ".desktop")
        if to != path and os.path.lexists(to):
            raise FileExistsError(to)
        write(to, kf.to_data()[0])             # a link to the program's own file becomes a file of the user's
        if to != path:
            os.unlink(path)
        return to
    stem, ext = os.path.splitext(os.path.basename(path))
    to = os.path.join(d, name + (ext if stem and not os.path.isdir(path) else ""))
    if to != path:
        if os.path.lexists(to):
            raise FileExistsError(to)
        os.rename(path, to)
    return to


# ----------------------------------------------------------------------------------
# Explorer
# ----------------------------------------------------------------------------------
def fm(iface, method, sig, args, done=None, over=0):
    """over: the window (X id) a question of Explorer's belongs to"""
    t = Gtk.get_current_event_time()
    disp = Gdk.Display.get_default().get_name()
    v = GLib.Variant("(" + sig + "ss)", tuple(args) + (disp, "startmenu%s_TIME%d" % ("_OVER%d" % over if over else "", t)))

    def reply(bus, res):
        try:
            bus.call_finish(res)
        except GLib.Error as e:
            print("paneless-startmenu: %s: %s" % (method, e.message), file=sys.stderr)
        if done:
            done()
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call(
            "org.xfce.FileManager", "/org/xfce/FileManager", iface, method, v, None, Gio.DBusCallFlags.NONE, GLib.MAXINT, None, reply)
    except GLib.Error as e:
        print("paneless-startmenu: %s" % e.message, file=sys.stderr)


class Menu(Gtk.Menu):
    """A menu that stays open while something is dragged out of it (GTK closes menus when anybody else takes the pointer)."""
    __gtype_name__ = "PanelessStartMenuShell"
    hold = False

    def do_grab_notify(self, was_grabbed):
        if not Menu.hold:
            Gtk.Menu.do_grab_notify(self, was_grabbed)


# ----------------------------------------------------------------------------------
# Mouse and keyboard
# ----------------------------------------------------------------------------------
class Editor:
    DRAG = 4                       # SM_CXDRAG

    def __init__(self, g, sm):
        self.g, self.sm = g, sm
        self.layout = Layout(g.CONF_DIR)
        self.files = Files(g, self.layout)
        self.press = None          # (item, entry, x, y, button)
        self.drag = None           # entry that is being dragged
        self.mark = None           # (item, below) of the insertion mark
        self.hover = (None, 0)
        self.manual = []           # menus shown without a grab, for a drag
        self.watch = 0
        self.src = None
        self.after = None
        self.open_context = None

    # -- a menu of ours ------------------------------------------------------------
    def hook(self, menu):
        for sig, cb in (("button-press-event", self.on_press), ("button-release-event", self.on_release),
                        ("motion-notify-event", self.on_motion)):
            menu.connect(sig, cb)
        menu.drag_dest_set(0, [Gtk.TargetEntry.new("text/uri-list", 0, 0)],
                           Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK | Gdk.DragAction.ASK)
        menu.connect("drag-motion", self.on_drag_motion)
        menu.connect("drag-leave", self.on_drag_leave)
        menu.connect("drag-drop", self.on_drag_drop)
        menu.connect("drag-data-received", self.on_drag_data)

    def hook_item(self, it, entry):
        it.entry = entry
        it.connect_after("draw", self.draw_mark)

    @staticmethod
    def item_at(ev):
        w = Gtk.get_event_widget(ev)
        while w is not None and not isinstance(w, Gtk.MenuItem):
            w = w.get_parent()
        return w if getattr(w, "entry", None) is not None else None

    def on_press(self, menu, ev):
        it = self.item_at(ev)
        if self.g.policy_on("NoChangeStartMenu"):              # no right-click menus, nothing is dragged
            self.press = None
            return ev.button == 3
        if it is None:
            self.press = None
            return False
        e = it.entry
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1 and hasattr(e, "children"):
            d = self.folder_path(e)
            if d:
                self.close()
                self.explore(d, False)
                return True
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return ev.button == 3
        if ev.button in (1, 3):
            self.press = (it, e, ev.x_root, ev.y_root, ev.button)
        if ev.button == 3:
            it.get_parent().select_item(it)
            return True
        return False

    def on_release(self, menu, ev):
        p, self.press = self.press, None
        if ev.button != 3:
            return False
        it = self.item_at(ev)
        if it is not None and p is not None and p[0] is it:
            self.context(it, it.entry, ev)
        return True                                  # the right button never starts anything

    def on_motion(self, menu, ev):
        p = self.press
        if p is None or not ev.state & (Gdk.ModifierType.BUTTON1_MASK | Gdk.ModifierType.BUTTON3_MASK):
            return False
        if abs(ev.x_root - p[2]) <= self.DRAG and abs(ev.y_root - p[3]) <= self.DRAG:
            return False
        self.press = None
        if not self.movable(p[1]):
            return False
        self.begin(p[0], p[1], p[4], ev)
        return True

    # -- what can be done with an entry ----------------------------------------------
    def movable(self, e):
        return bool(getattr(e, "names", None)) and (self.files.own(e) or e.names != ["Programs"]) and not getattr(e, "fixed", False)

    def folder_path(self, e):
        """The folder to open for a menu folder, or None (Documents, Settings, Search)."""
        if getattr(e, "file", None):
            return e.file
        if not getattr(e, "names", None):
            return None
        u = os.path.join(self.g.USER_MENU, *e.names)
        a = os.path.join(self.g.ALL_MENU, *e.names)
        # the user's own, unless only the shared one has something in it
        if e.names != ["Programs"] and not (os.path.isdir(u) and os.listdir(u)) and os.path.isdir(a):
            return a
        os.makedirs(u, exist_ok=True)
        return u

    def explore(self, d, tree):
        self.launch(["paneless-explorer", ("/e," if tree else "") + d])

    def launch(self, argv):
        cmd = shlex.join(argv).replace("%", "%%")
        try:
            ai = Gio.AppInfo.create_from_commandline(cmd, argv[0], Gio.AppInfoCreateFlags.SUPPORTS_STARTUP_NOTIFICATION)
            ai.launch([], self.g.launch_context())
        except GLib.Error as e:
            print("paneless-startmenu: %s" % e.message, file=sys.stderr)

    # -- the right-click menu --------------------------------------------------------
    def context(self, it, e, ev=None):
        m = Gtk.Menu()
        folder = hasattr(e, "children")
        owner = getattr(it.get_parent(), "owner", None)

        def add(label, cb=None, bold=False, on=True, to=None):
            mi = Gtk.MenuItem.new_with_mnemonic(label)
            if bold:
                mi.get_child().set_markup_with_mnemonic("<b>%s</b>" % label)
            mi.set_sensitive(on)
            if cb:
                mi.connect("activate", lambda *_: self.choose(cb))
            (to or m).append(mi)
            return mi

        def sep():
            m.append(Gtk.SeparatorMenuItem())
        names = getattr(e, "names", None)
        if folder and names:
            allu = os.path.join(self.g.ALL_MENU, *names)
            has_all = not self.files.own(e) and os.path.isdir(allu)
            user = os.path.join(self.g.USER_MENU, *names)
            own = getattr(e, "file", None) or user

            def there(d):
                os.makedirs(d, exist_ok=True)
                return d
            add("_Open", lambda: self.explore(there(own), False), bold=True)
            if has_all:
                add("O_pen All Users", lambda: self.explore(allu, False))
            add("_Explore", lambda: self.explore(there(own), True))
            if has_all:
                add("E_xplore All Users", lambda: self.explore(allu, True))
            if self.movable(e):
                sep()
                add("_Delete", lambda: self.delete(e))
                add("Rena_me", lambda: self.rename(e, owner))
            sep()
            add("Sort _by Name", lambda: self.sort(owner))
            sep()
            add("P_roperties", lambda: self.properties(own if os.path.isdir(own) else allu))
        elif names:
            add("_Open", lambda: self.activate(it), bold=True)
            sep()
            s = add("Se_nd To")
            sm = Gtk.Menu()
            add("Desktop (create shortcut)", lambda: self.send(e, GLib.UserDirectory.DIRECTORY_DESKTOP), to=sm)
            add("Mail Recipient", lambda: self.mail(e), to=sm, on=self.g.have("xdg-email"))
            add("My Documents", lambda: self.send(e, GLib.UserDirectory.DIRECTORY_DOCUMENTS), to=sm)
            s.set_submenu(sm)
            sep()
            add("Cu_t", lambda: self.clip(e, True))
            add("_Copy", lambda: self.clip(e, False))
            sep()
            add("Create _Shortcut", lambda: self.duplicate(e, owner))
            add("_Delete", lambda: self.delete(e))
            add("Rena_me", lambda: self.rename(e, owner))
            sep()
            add("Sort _by Name", lambda: self.sort(owner))
            sep()
            add("P_roperties", lambda: self.properties(getattr(e, "file", None) or self.files.shared(e) or self.files.take(e)[0]))
        elif getattr(e, "recent", None):
            f = e.recent
            add("_Open", lambda: self.activate(it), bold=True)
            sep()
            add("_Copy", lambda: self.to_clip(f, False))
            sep()
            add("_Delete", lambda: self.forget(f))
            sep()
            add("P_roperties", lambda: self.properties(f))
        elif getattr(e, "real", None):                      # a file or folder in Favorites, My Documents, ...
            f = e.real
            uri = Gio.File.new_for_path(f).get_uri()

            def link():
                fm("org.xfce.FileManager", "LinkInto", "sass",
                   ("", [uri], Gio.File.new_for_path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or self.g.HOME).get_uri()))
            add("_Open", (lambda: self.explore(f, False)) if folder else (lambda: self.activate(it)), bold=True)
            if folder:
                add("E_xplore", lambda: self.explore(f, True))
            sep()
            s = add("Se_nd To")
            sm = Gtk.Menu()
            add("Desktop (create shortcut)", link, to=sm)
            add("Mail Recipient", lambda: self.launch(["xdg-email", "--attach", f]), to=sm, on=not folder and self.g.have("xdg-email"))
            s.set_submenu(sm)
            sep()
            add("Cu_t", lambda: self.to_clip(f, True))
            add("_Copy", lambda: self.to_clip(f, False))
            sep()
            add("_Delete", lambda: fm("org.xfce.Trash", "MoveToTrash", "as", ([uri],)))
            add("Rena_me", lambda: self.rename(e, None))
            sep()
            add("P_roperties", lambda: self.properties(f))
        elif getattr(e, "place", None):
            add("_Open", lambda: self.explore(e.place, False), bold=True)
            add("E_xplore", lambda: self.explore(e.place, True))
            sep()
            add("P_roperties", lambda: self.properties(e.place))
        else:
            m.destroy()
            return False
        m.show_all()
        self.chosen = False
        sub = it.get_submenu()
        if sub is not None and not sub.get_visible():       # it would open a moment later, on top of this menu
            it.get_parent().deselect()
            self.at_once(lambda: it.get_parent().select_item(it))
        m.item = it                     # attached to it GTK would take this menu for one of its submenus (keys)
        m.connect("hide", self.context_done)        # not "deactivate": Esc closes it with popdown(), which emits none
        self.open_context = m
        m.connect("key-press-event", lambda w, k: k.keyval == Gdk.KEY_Escape and (m.popdown(), True)[1])
        it.set_has_tooltip(False)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            popup_at(m, it, Gdk.Gravity.CENTER, Gdk.Gravity.NORTH_WEST, None)
            m.select_first(False)
        return True

    def choose(self, cb):
        """A line was chosen: the Start menu closes first (and gives the pointer back), then it happens."""
        self.chosen = True
        t = Gtk.get_current_event_time()

        def go():
            self.close()
            cb()
            return False
        self.time = t
        GLib.idle_add(go)

    def context_done(self, m):
        if self.open_context is not m:
            return
        self.open_context = None

        def later():
            it = m.item
            if getattr(it, "entry", None) is not None and it.entry.tooltip:
                it.set_has_tooltip(True)
            m.destroy()
            if not self.chosen:
                self.regrab()
            return False
        GLib.idle_add(later)

    def regrab(self):
        """The Start menu is open but another menu or a drag took the pointer and the keyboard from it."""
        menu = self.sm.menu
        if menu is None or not menu.get_visible() or menu.get_window() is None:
            return
        seat = Gdk.Display.get_default().get_default_seat()
        if seat.grab(menu.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) != Gdk.GrabStatus.SUCCESS:
            self.close()

    def close(self):
        self.end_manual()
        m = self.sm.menu
        if m is not None and m.get_visible():
            m.popdown()

    def activate(self, it):
        self.sm._on_activate(it, it.entry.target, getattr(it.entry, "path", None))

    # -- commands ------------------------------------------------------------------
    def delete(self, e, over=0):
        p, undo = self.files.take(e)
        if not p:
            return

        tries = []

        def look():
            tries.append(1)
            self.sm.dirty = True
            if not os.path.lexists(p):
                return False
            if len(tries) < 20:                # the answer is there, but Explorer moves the file a moment later
                return True
            if undo:
                undo()                         # "No" was the answer
            return False

        def done():
            GLib.timeout_add(200, look)
        fm("org.xfce.Trash", "MoveToTrash", "as", ([Gio.File.new_for_path(p).get_uri()],), done, over)

    def properties(self, p):
        if p:
            fm("org.xfce.FileManager", "DisplayFileProperties", "s", (Gio.File.new_for_path(p).get_uri(),))

    def forget(self, f):
        try:
            Gtk.RecentManager.get_default().remove_item(Gio.File.new_for_path(f).get_uri())
        except GLib.Error as err:
            print("paneless-startmenu: %s" % err.message, file=sys.stderr)

    def send(self, e, where):
        d = GLib.get_user_special_dir(where) or self.g.HOME
        name = plain(e.label)
        own = getattr(e, "file", None)
        if own and not own.endswith(".desktop"):
            fm("org.xfce.FileManager", "LinkInto" if where == GLib.UserDirectory.DIRECTORY_DESKTOP else "CopyInto", "sass",
               ("", [Gio.File.new_for_path(own).get_uri()], Gio.File.new_for_path(d).get_uri()))
            return
        to = free(d, name, ".desktop")
        try:
            if own:
                with open(own, encoding="utf-8") as f:
                    write(to, f.read())
            else:
                write(to, self.files.text(e))
            os.chmod(to, 0o755)
            if where == GLib.UserDirectory.DIRECTORY_DESKTOP:       # else xfdesktop asks before it starts the program
                with open(to, "rb") as f:
                    s = GLib.compute_checksum_for_data(GLib.ChecksumType.SHA256, f.read())
                Gio.File.new_for_path(to).set_attribute_string(TRUST, s, Gio.FileQueryInfoFlags.NONE, None)
        except (OSError, TypeError, GLib.Error) as err:
            print("paneless-startmenu: send to: %s" % err, file=sys.stderr)

    def mail(self, e):
        p = getattr(e, "file", None) or self.files.shared(e) or self.files.take(e)[0]
        if p:
            self.launch(["xdg-email", "--attach", p])

    def clip(self, e, cut):
        """Cut: the shortcut leaves the menu when it is pasted somewhere, as with any file."""
        p = self.files.take(e)[0]
        if p:
            self.to_clip(p, cut)
        self.sm.dirty = True

    def to_clip(self, p, cut):
        uri = Gio.File.new_for_path(p).get_uri()
        try:
            self.clipper(("cut" if cut else "copy") + "\n" + uri, uri)
        except (OSError, GLib.Error) as err:
            print("paneless-startmenu: clipboard: %s" % err, file=sys.stderr)

    def clipper(self, text, uri):
        """PyGObject has no gtk_clipboard_set_with_data: a widget of ours owns the CLIPBOARD selection."""
        w = getattr(self, "clip_owner", None)
        if w is None:
            w = self.clip_owner = Gtk.Invisible()
            w.realize()
            Gtk.selection_add_target(w, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern("x-special/gnome-copied-files", False), 0)
            Gtk.selection_add_target(w, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern("text/uri-list", False), 1)

            def get(_w, sd, info, _t):
                a, b = self.clip_data
                if info == 0:
                    sd.set(sd.get_target(), 8, a.encode())
                else:
                    sd.set_uris([b])
            w.connect("selection-get", get)
        self.clip_data = (text, uri)
        Gtk.selection_owner_set(w, Gdk.SELECTION_CLIPBOARD, Gtk.get_current_event_time() or self.time)

    def duplicate(self, e, owner):
        """Create Shortcut: a second one beside it, "Calculator (2)", as Windows names it."""
        d = self.files.dir_of(owner) if owner is not None else None
        name = plain(e.label)
        taken = {plain(c.label) for c in self.children(owner)}
        n = next(i for i in range(2, 1000) if "%s (%d)" % (name, i) not in taken)
        name = "%s (%d)" % (name, n)
        try:
            if self.files.own(e) and not e.file.endswith(".desktop"):
                ext = "" if os.path.isdir(e.file) else os.path.splitext(e.file)[1]
                os.symlink(os.path.realpath(e.file), free(d, name, ext))
            else:
                if self.files.own(e):
                    with open(e.file, encoding="utf-8") as f:
                        text = f.read()
                else:
                    text = self.files.text(e)
                to = free(d, name, ".desktop")
                write(to, text)
                set_name(to, name)
        except (OSError, TypeError, GLib.Error) as err:
            print("paneless-startmenu: create shortcut: %s" % err, file=sys.stderr)
        self.sm.dirty = True

    def children(self, owner):
        if owner is None:
            return []
        return owner.children if not owner.builder else owner.builder()

    def sort(self, owner):
        self.layout.read()
        if owner is not None and self.layout.order.pop("/".join(owner.names), None) is not None:
            self.layout.save()
        self.again(owner)

    def again(self, owner):
        """Show the changed menu: built anew and opened down to the same folder."""
        self.close()
        self.sm.dirty = True

        def show():
            self.sm.show(self.sm.keyboard)
            if self.sm.menu is not None and self.sm.menu.get_visible() and owner is not None:
                self.open_to(list(owner.names))
            return False
        GLib.timeout_add(60, show)

    def at_once(self, f):
        """Submenus open without the usual pause while F runs."""
        s = Gtk.Settings.get_default()
        s.set_property("gtk-menu-popup-delay", 0)
        f()
        s.set_property("gtk-menu-popup-delay", self.g.CONF.getint("popup_delay", 400))

    def open_to(self, names):
        menu = self.sm.menu
        for i in range(len(names)):
            it = next((c for c in menu.get_children() if getattr(getattr(c, "entry", None), "names", None) == names[:i + 1]
                       and c.get_submenu() is not None and c.get_visible()), None)
            if it is None:
                break
            self.at_once(lambda: menu.select_item(it))
            menu = it.get_submenu()

    # -- Rename (browselc.dll dialog 258) ----------------------------------------------
    def rename(self, e, owner):
        d = Gtk.Dialog(title="Rename")
        d.set_resizable(False)
        d.set_keep_above(True)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_skip_taskbar_hint(True)
        fx = Gtk.Fixed()
        fx.set_size_request(341, 90)               # 227 x 55 dialog units
        lab = Gtk.Label.new_with_mnemonic("_New name:")
        lab.set_xalign(0)
        ent = Gtk.Entry()
        ent.set_text(plain(e.label))
        ent.set_size_request(245, 23)
        ent.set_width_chars(1)
        lab.set_mnemonic_widget(ent)
        fx.put(lab, 11, 15)
        fx.put(ent, 84, 11)
        ok = Gtk.Button(label="OK")
        cancel = Gtk.Button(label="Cancel")
        for b, x in ((ok, 174), (cancel, 255)):
            b.set_size_request(75, 23)
            fx.put(b, x, 54)
        d.get_content_area().set_border_width(0)
        d.get_content_area().pack_start(fx, True, True, 0)
        ok.set_can_default(True)
        ent.set_activates_default(True)

        def go(*_):
            new, old = ent.get_text().strip(), plain(e.label)
            if new == old:
                d.destroy()
                return
            if not new:
                return
            if BAD_NAME.search(new):
                self.error(d, "Rename", "A file name cannot contain any of the following characters:\n\\ / : * ? \" < > |")
                return
            real = getattr(e, "real", None)
            if real and not real.endswith(".desktop"):       # a hidden extension stays
                ext = os.path.splitext(real)[1] if os.path.basename(real) != old else ""
                to = os.path.join(os.path.dirname(real), new + ext)
                taken = os.path.lexists(to) and not (to.casefold() == real.casefold() and os.path.samefile(to, real))
            else:
                taken = any(plain(c.label).casefold() == new.casefold() and c is not e for c in self.children(owner)) if not real else False
            if taken:
                self.error(d, "Error Renaming File or Folder", "Cannot rename %s: A file with the name you specified already exists. "
                           "Specify a different filename." % old)
                return
            p, undo = (real, None) if real else self.files.take(e)
            try:
                if real and not real.endswith(".desktop"):
                    os.rename(real, to)
                else:
                    set_name(p, new)
            except (OSError, TypeError, GLib.Error) as err:
                print("paneless-startmenu: rename: %s" % err, file=sys.stderr)
                if undo:
                    undo()
                self.error(d, "Error Renaming File or Folder", "Cannot rename %s: Access is denied." % old)
                return
            if owner is not None and not real:
                self.layout.read()
                self.layout.renamed("/".join(owner.names), old, new)
                self.layout.save()
            self.sm.dirty = True
            d.destroy()
        ok.connect("clicked", go)
        cancel.connect("clicked", lambda *_: d.destroy())
        d.connect("key-press-event", lambda w, ev: ev.keyval == Gdk.KEY_Escape and (d.destroy(), True)[1])
        d.show_all()
        d.get_action_area().hide()
        ok.grab_default()
        ent.grab_focus()
        d.present_with_time(self.time)

    def error(self, parent, title, text):
        b = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK, text=text)
        b.set_title(title)
        b.run()
        b.destroy()

    # -- dragging out of the menu ------------------------------------------------------
    def begin(self, it, e, button, ev):
        if self.src is None:
            self.src = Gtk.Invisible()
            self.src.show()
            self.src.connect("drag-begin", self.on_begin)
            self.src.connect("drag-data-get", self.on_get)
            self.src.connect("drag-end", self.on_end)
            self.src.connect("drag-failed", lambda *_: True)      # no picture flying back
        self.drag, self.drag_item, self.drag_button = e, it, button
        self.dropped = False
        self.after = None
        self.files_undo = self.files.take(e)[1]
        acts = Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK
        if button == 3:
            acts |= Gdk.DragAction.ASK
        Menu.hold = True
        tl = Gtk.TargetList.new([Gtk.TargetEntry.new("text/uri-list", 0, 0)])
        self.src.drag_begin_with_coordinates(tl, acts, button, ev, -1, -1)

    def on_begin(self, w, ctx):
        box = self.drag_item.get_child()
        img = box.get_children()[0] if isinstance(box, Gtk.Box) else None
        a = img.get_allocation() if img is not None else None
        if a is None:
            return
        k = w.get_scale_factor()
        s = self.drag_item.get_window().create_similar_image_surface(0, a.width * k, a.height * k, k)
        import cairo
        cr = cairo.Context(s)
        # only the icon: the row's own colours stay in the menu
        cr.translate(0, 0)
        img.draw(cr)
        s.set_device_offset(-a.width / 2 * k, -a.height / 2 * k)
        Gtk.drag_set_icon_surface(ctx, s)

    def on_get(self, w, ctx, data, info, t):
        if self.drag is not None and getattr(self.drag, "file", None):
            data.set_uris([Gio.File.new_for_path(self.drag.file).get_uri()])

    def on_end(self, w, ctx):
        """The drag is over.  Dropped in the menu: on_drag_drop did it.  Dropped elsewhere: the file went the way of any
        file (Explorer moves, the desktop copies, the Recycle Bin takes it).  Dropped nowhere: nothing has changed."""
        e, self.drag = self.drag, None
        undo, self.files_undo = self.files_undo, None
        ok = self.dropped or ctx.get_dest_window() is not None and ctx.get_selected_action() != 0
        self.set_mark(None)
        self.stop_hover()
        after, self.after = self.after, None

        def later():
            Menu.hold = False
            if after:
                after()
            elif ok:
                self.close()
                self.sm.dirty = True
            else:
                if undo:
                    undo()
                self.close()
            return False
        GLib.idle_add(later)

    # -- dragging over the menu ----------------------------------------------------------
    @staticmethod
    def items(menu):
        return [c for c in menu.get_children() if c.get_visible() and getattr(c, "entry", None) is not None]

    def spot(self, menu, x, y):
        """(item under the pointer, 'on' or 'above' or 'below', may something be dropped there)."""
        owner = getattr(menu, "owner", None)
        for it in self.items(menu):
            r = it.translate_coordinates(menu, 0, 0)
            if r is None:
                continue
            a = it.get_allocation()
            if r[0] <= x < r[0] + a.width and r[1] <= y < r[1] + a.height:
                e, dy = it.entry, y - r[1]
                part = "above" if dy < a.height / 2 else "below"
                sub = hasattr(e, "children")
                if sub and a.height / 4 <= dy < a.height * 3 / 4:
                    part = "on"
                if owner is not None and not owner.names and not getattr(e, "names", None):
                    return it, "on" if sub else part, False     # Documents ... Shut Down: a fixed part of the menu
                if owner is not None and not owner.names and e.names == ["Programs"]:
                    return it, "on", self.takes(e)
                return it, part, self.takes(owner) if part != "on" else self.takes(e)
        return None, "", self.takes(owner) and not self.items(menu)

    @staticmethod
    def chevron_at(menu, x, y):
        for it in menu.get_children():
            if getattr(it, "chevron_of", None) is not None and it.get_visible():
                r, a = it.translate_coordinates(menu, 0, 0), it.get_allocation()
                if r and r[0] <= x < r[0] + a.width and r[1] <= y < r[1] + a.height:
                    return it
        return None

    def takes(self, folder):
        return folder is not None and getattr(folder, "names", None) is not None and not getattr(folder, "readonly", False)

    def set_mark(self, m):
        old, self.mark = self.mark, m
        for x in (old, m):
            if x is not None and x != (old if x is m else None):
                x[0].queue_draw()

    def draw_mark(self, it, cr):
        if self.mark is None or self.mark[0] is not it:
            return False
        a = it.get_allocation()
        y = a.height - 2 if self.mark[1] else 0
        paneless_scheme.paint(cr, "MenuText")
        cr.rectangle(1, y, a.width - 2, 2)              # browseui: a line with a foot at both ends
        for x in (1, a.width - 3):
            cr.rectangle(x, y - 2 if self.mark[1] else y, 2, 4)
        cr.fill()
        return False

    def on_drag_motion(self, menu, ctx, x, y, t):
        it, part, ok = self.spot(menu, x, y)
        if self.drag is not None and it is not None and part == "on" and it.entry is self.drag:
            ok = False
        e = self.drag
        if e is not None and ok and hasattr(e, "children") and self.inside(e, it.entry if part == "on" else menu.owner):
            ok = False
        self.set_mark((it, part == "below") if ok and it is not None and part != "on" else None)
        self.hover_item(menu, it or self.chevron_at(menu, x, y))
        act = self.action(ctx) if ok else Gdk.DragAction(0)
        Gdk.drag_status(ctx, act, t)
        return True

    @staticmethod
    def inside(e, folder):
        n = getattr(folder, "names", None) or []
        return n[:len(e.names)] == e.names

    def action(self, ctx):
        acts = ctx.get_actions()
        if self.drag is None:
            return Gdk.DragAction.LINK if acts & Gdk.DragAction.LINK else Gdk.DragAction.COPY if acts & Gdk.DragAction.COPY \
                else acts & Gdk.DragAction.MOVE
        if self.drag_button == 3:
            return Gdk.DragAction.MOVE
        seat = Gdk.Display.get_default().get_default_seat()
        state = Gdk.get_default_root_window().get_device_position(seat.get_pointer())[3]
        return Gdk.DragAction.COPY if state & Gdk.ModifierType.CONTROL_MASK else Gdk.DragAction.MOVE

    def on_drag_leave(self, menu, ctx, t):
        self.set_mark(None)
        self.stop_hover()

    def stop_hover(self):
        if self.hover[1]:
            GLib.source_remove(self.hover[1])
        self.hover = (None, 0)

    def hover_item(self, menu, it):
        """Resting on a folder opens it, on the double arrow shows everything."""
        if it is self.hover[0]:
            return
        self.stop_hover()
        if it is None:
            return

        def go():
            self.hover = (it, 0)
            self.open_sub(menu, it)
            return False
        self.hover = (it, GLib.timeout_add(self.g.CONF.getint("popup_delay", 400), go))

    def open_sub(self, menu, it):
        sub = it.get_submenu()
        for c in menu.get_children():                    # the folder that was open beside it closes
            s = c.get_submenu() if isinstance(c, Gtk.MenuItem) else None
            if s is not None and s is not sub and s.get_visible():
                self.hide_tree(s)
        pm = getattr(it, "chevron_of", None)
        if pm is not None:
            pm._expand()
            return
        if sub is None or sub.get_visible():
            return
        e = it.entry
        if e.builder:
            self.sm._fill_dynamic(it, sub, e)
        self.show_free(sub, it)

    def show_free(self, menu, it=None, rect=None):
        """Show a menu without taking the pointer (the drag has it)."""
        top = menu.get_toplevel()
        menu.show()
        size = menu.get_preferred_size()[1]
        disp = menu.get_display()
        if it is not None:
            o = it.get_window().get_origin()
            r = it.translate_coordinates(it.get_parent(), 0, 0)
            a, pa = it.get_allocation(), it.get_parent().get_allocation()
            po = it.get_parent().get_window().get_origin()
            x, y = po[1] + r[0] + a.width, po[2] + r[1] - 3
            x = max(x, po[1] + pa.width - 6)
            geo = disp.get_monitor_at_point(x, y).get_workarea()
            if x + size.width > geo.x + geo.width:
                x = po[1] - size.width + 6
        else:
            x, y = ((rect.x, rect.y - size.height), (rect.x, rect.y + rect.height), (rect.x + rect.width, rect.y),
                    (rect.x - size.width, rect.y))[self.sm.edge]
            geo = disp.get_monitor_at_point(rect.x, rect.y).get_geometry()
        y = max(geo.y, min(y, geo.y + geo.height - size.height))
        top.set_size_request(-1, -1)
        top.resize(size.width, min(size.height, geo.height))
        top.move(x, y)
        top.show()
        self.manual.append(menu)

    def hide_tree(self, menu):
        for c in menu.get_children():
            s = c.get_submenu() if isinstance(c, Gtk.MenuItem) else None
            if s is not None and s.get_visible():
                self.hide_tree(s)
        if menu in self.manual:
            self.manual.remove(menu)
            menu.get_toplevel().hide()
            menu.hide()
        else:
            menu.popdown()

    def end_manual(self):
        for m in reversed(self.manual):
            m.get_toplevel().hide()
            m.hide()
        self.manual = []
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = 0

    # -- something dragged from elsewhere rests on the Start button ------------------------
    def drag_open(self):
        sm = self.sm
        if sm.menu is not None and sm.menu.get_visible():
            return
        sm.keyboard = False
        sm.refresh()
        rect = sm.button_rect()
        sm.show_overlay(rect)
        self.show_free(sm.menu, rect=rect)
        self.idle = 0
        self.busy = False
        if self.watch:
            GLib.source_remove(self.watch)
        self.watch = GLib.timeout_add(100, self.watch_pointer)

    def watch_pointer(self):
        """The mouse button came up somewhere else: the drag is over, the menu closes."""
        seat = Gdk.Display.get_default().get_default_seat()
        state = Gdk.get_default_root_window().get_device_position(seat.get_pointer())[3]
        down = state & (Gdk.ModifierType.BUTTON1_MASK | Gdk.ModifierType.BUTTON3_MASK)
        self.idle = 0 if down else self.idle + 1
        if self.idle < 6 or self.busy:
            return True
        self.watch = 0
        self.end_manual()
        self.sm.hide_overlay()
        return False

    def drop_on_button(self, uris):
        """Dropped on the Start button itself: a shortcut at the top of the Start menu."""
        d = self.g.USER_MENU
        os.makedirs(d, exist_ok=True)
        for u in uris[:32]:
            self.files.add(u, d)
        self.sm.dirty = True
        self.end_manual()
        self.sm.hide_overlay()

    # -- the drop ------------------------------------------------------------------------
    def on_drag_drop(self, menu, ctx, x, y, t):
        it, part, ok = self.spot(menu, x, y)
        if not ok:
            Gtk.drag_finish(ctx, False, False, t)
            return True
        self.where = (it.entry, None, False) if part == "on" else (menu.owner, it.entry if it else None, part == "below")
        if self.drag is None:
            self.busy = True
            menu.drag_get_data(ctx, Gdk.Atom.intern("text/uri-list", False), t)
            return True
        self.dropped = True
        e, src, undo = self.drag, self.drag_item.get_parent().owner, self.files_undo
        copy = self.action(ctx) == Gdk.DragAction.COPY
        where = self.where
        if self.drag_button == 3:
            self.after = lambda: self.ask(e, src, where, undo)
        else:
            self.after = lambda: self.place(e, src, where, copy, undo)
        Gtk.drag_finish(ctx, True, False, t)
        return True

    def ask(self, e, src, where, undo):
        """Right button: shell32's menu 200."""
        m = Gtk.Menu()
        done = []

        def add(label, cb, bold=False):
            mi = Gtk.MenuItem.new_with_mnemonic(label)
            if bold:
                mi.get_child().set_markup_with_mnemonic("<b>%s</b>" % label)
            mi.connect("activate", lambda *_: (done.append(1), GLib.idle_add(lambda: (cb(), False)[1])))
            m.append(mi)

        def nothing():
            if undo:
                undo()
            self.close()
        add("_Move Here", lambda: self.place(e, src, where, False, undo), True)
        add("_Copy Here", lambda: self.place(e, src, where, True, undo))
        add("Create _Shortcut(s) Here", lambda: self.place(e, src, where, True, undo))
        m.append(Gtk.SeparatorMenuItem())
        add("Cancel", nothing)
        m.show_all()
        m.connect("deactivate", lambda *_: GLib.timeout_add(80, lambda: (None if done else nothing(), False)[1]))
        root = Gdk.get_default_root_window()
        at = Gdk.Rectangle()
        at.x, at.y = root.get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer())[1:3]
        at.width = at.height = 1
        m.popup_at_rect(root, at, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_WEST, self.sm._trigger_event(root, False))
        if not m.get_visible():
            nothing()

    def place(self, e, src, where, copy, undo):
        """Move or copy the entry E of the menu folder SRC to WHERE = (folder, neighbour or None, below it)."""
        folder, near, below = where
        name = plain(e.label)
        same = folder.names == src.names
        if same and not copy:
            if undo:
                undo()                                   # only the order changes: a shared item stays shared
        else:
            try:
                to = self.files.relocate(e.file, self.files.dir_of(folder), copy)
                if copy and to.endswith(".desktop"):
                    taken = {plain(c.label) for c in self.children(folder)}
                    if name in taken:
                        n = next(i for i in range(2, 1000) if "%s (%d)" % (name, i) not in taken)
                        to = set_name(to, "%s (%d)" % (name, n))
                name = self.files.label_of(to)
            except (OSError, shutil.Error, GLib.Error) as err:
                print("paneless-startmenu: move: %s" % err, file=sys.stderr)
                if undo:
                    undo()
                self.again(src)
                return
            if copy and undo:
                undo()
        self.put(folder, name, near, below)
        self.again(folder)

    def put(self, folder, name, near, below):
        """Write down where NAME now stands in FOLDER."""
        if near is None:
            return
        names = [plain(c.label) for c in self.children(folder) if getattr(c, "names", None)]
        ref = plain(near.label)
        if ref == name:
            return
        names = [n for n in names if n != name]
        i = names.index(ref) + (1 if below else 0) if ref in names else len(names)
        names.insert(i, name)
        self.layout.read()
        self.layout.order["/".join(folder.names)] = names
        self.layout.save()

    def on_drag_data(self, menu, ctx, x, y, data, info, t):
        uris = data.get_uris() or []
        folder, near, below = self.where
        got = []
        if uris:
            d = self.files.dir_of(folder)
            got = [n for n in (self.files.add(u, d) for u in uris[:32]) if n]
        Gtk.drag_finish(ctx, bool(got), False, t)
        for n in got if below or near is None else got:
            self.put(folder, n, near, below)
            if below and near is not None:
                near = type("N", (), {"label": mark(n)})
        self.busy = False
        GLib.idle_add(lambda: (self.set_mark(None), self.end_manual(), self.sm.hide_overlay(), self.again(folder), False)[4])

    # -- keyboard ------------------------------------------------------------------------
    def deepest(self):
        """The open menus, outermost first."""
        out, m = [], self.sm.menu
        while m is not None and m.get_visible():
            out.append(m)
            it = m.get_selected_item()
            s = it.get_submenu() if it is not None else None
            m = s if s is not None and s.get_visible() else None
        return out

    def key(self, ev):
        """Keys GTK does not handle as Windows does.  True: done."""
        c = self.open_context
        if c is not None and c.get_visible():            # the right-click menu is on top: the keys are for it
            return c.event(ev)
        chain = self.deepest()
        if not chain:
            return False
        mods = ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK)
        k = ev.keyval
        if k in (Gdk.KEY_Escape, Gdk.KEY_Left, Gdk.KEY_KP_Left) and not mods:
            if len(chain) < 2:
                return False
            chain[-1].popdown()                          # one step back, the folder stays selected
            return True
        cur = chain[-1]
        if cur.get_selected_item() is None and len(chain) > 1:
            cur = chain[-2] if k in (Gdk.KEY_Menu, Gdk.KEY_F10) else cur
        if k == Gdk.KEY_Menu or k == Gdk.KEY_F10 and ev.state & Gdk.ModifierType.SHIFT_MASK:
            it = cur.get_selected_item()
            if it is not None and getattr(it, "entry", None) is not None:
                self.context(it, it.entry)
            return True
        ch = Gdk.keyval_to_unicode(k)
        if mods or not ch or chr(ch) <= " ":
            return False
        ch = chr(ch).casefold()
        its = [i for i in self.items(cur) if i.get_sensitive()]
        for i in its:                                    # an underlined letter: GTK does that
            if i.entry.mnemonic and "_" + ch in i.entry.label.replace("__", "").casefold():
                return False
        hits = [i for i in its if not i.entry.mnemonic and plain(i.entry.label).casefold().startswith(ch)]
        if not hits:
            Gdk.beep()
            return True
        if len(hits) == 1:
            it = hits[0]
            cur.select_item(it)
            if it.get_submenu() is not None:
                cur.emit("move-current", Gtk.MenuDirectionType.CHILD)
            else:
                cur.activate_item(it, True)
            return True
        sel = cur.get_selected_item()
        n = hits.index(sel) + 1 if sel in hits else 0
        if sel is not None and sel not in hits and sel in its:
            after = [i for i in hits if its.index(i) > its.index(sel)]
            n = hits.index(after[0]) if after else 0
        cur.select_item(hits[n % len(hits)])
        return True
