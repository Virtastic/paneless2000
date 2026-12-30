"""Object Packager - a replica of Windows 2000 packager.exe: a file with an icon and a label, to be put into a document.

  paneless-packager [FILE]                      on its own: File > Import, Edit > Copy Package, then Paste in WordPad
  paneless-packager --object FILE DOCUMENT      WordPad's Edit Package: FILE holds the object as RTF, Update writes it back
Menu, texts and the Label box are those of packager.exe. A command line instead of a file is not offered: a document that
runs commands is nothing to be made here."""
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import GdkPixbuf, Gio  # noqa: E402

from w2k.common import Gtk, Gdk, MenuBuilder, about, help_topics, app_window, message, draw_text, fill, edge, WHITE, BLACK, FACE, SHADOW, HILIGHT  # noqa: E402
from w2k import filetools  # noqa: E402
from . import ole, rich  # noqa: E402

APP, ICON = "Object Packager", "package-x-generic"
HEAD = 27                                                  # the strip with the name of a window and its button


class Pane(Gtk.Box):
    """One of the two windows: its name (pressed while it is the active one), a control beside it, and what it shows"""

    def __init__(self, app, name, extra):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app, self.name = app, name
        top = Gtk.Box(spacing=6, border_width=2)
        self.title = Gtk.ToggleButton(label=name)
        self.title.set_can_focus(False)
        self.title.connect("button-press-event", lambda *_: app.activate(self) or True)
        top.pack_start(self.title, True, True, 0)
        top.pack_start(extra, False, False, 0)
        top.set_size_request(-1, HEAD)
        self.pack_start(top, False, False, 0)
        self.da = Gtk.DrawingArea(can_focus=True)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.da.set_size_request(230, 150)
        self.da.get_accessible().set_name(name)
        self.da.connect("draw", self.draw)
        self.da.connect("button-press-event", lambda *_: app.activate(self) or True)
        self.da.connect("focus-in-event", lambda *_: app.activate(self, False))
        self.pack_start(self.da, True, True, 0)

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WHITE)
        edge(cr, 0, 0, W, H, SHADOW, HILIGHT)
        o, on = self.app.obj, self.app.active is self
        if self.name == "Appearance":
            pb = self.app.shown
            if pb is None:
                return
            x, y, pw, ph = (W - pb.get_width()) // 2, (H - pb.get_height()) // 2, pb.get_width(), pb.get_height()
            Gdk.cairo_set_source_pixbuf(cr, pb, x, y)
            cr.paint()
        elif o is None:
            return
        else:
            text = "Copy of %s" % o.name
            lay = w.create_pango_layout(text)
            pw, ph = lay.get_pixel_size()
            x, y = (W - pw) // 2, (H - ph) // 2
            draw_text(cr, w, text, x, y, BLACK)
        if on:                                             # what Cut, Copy and Delete take
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(1)
            cr.set_dash([1, 1])
            cr.rectangle(x - 3.5, y - 3.5, pw + 7, ph + 7)
            cr.stroke()


class Packager:
    def __init__(self, path=None, back=None, document=None):
        self.obj = self.icon = self.shown = self.old = None
        self.back, self.document, self.dirty = back, document, False
        self.clip = rich.Clip()
        self.win = app_window(APP + (" - Package in %s" % document if document else ""), ICON, True)
        self.win.set_wmclass("packager", APP)
        self.win.set_default_size(500, 260)
        self.win.connect("delete-event", self.on_close)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        self.mb = MenuBuilder(self.win)
        bar = self.mb.build([
            ("_File", [("_New", None, self.new), ("_Update", None, self.update), ("_Import...", None, self.import_),
                       ("_Save Contents...", None, self.save_contents), "-", ("E_xit", None, self.quit)]),
            ("_Edit", [("_Undo", "<Control>z", self.undo), "-", ("Cu_t", "<Control>x", self.cut), ("_Copy", "<Control>c", self.copy),
                       ("_Delete", "Delete", self.delete), ("_Paste", "<Control>v", self.paste), ("Paste _Link", None, None),
                       ("Copy Pac_kage", None, self.copy_package), "-", ("Li_nks...", None, None), ("La_bel...", None, self.label),
                       ("Co_mmand Line...", None, None), ("_Object", None, None)]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self.win, "wordpad")), "-",
                       ("_About Object Packager...", None, lambda: about(self.win, APP, ICON))])])
        for t in ("File", "Edit"):
            self.mb.items[t].connect("select", lambda *_: self.menus())
        vb.pack_start(bar, False, False, 0)
        b = Gtk.Button.new_with_mnemonic("Insert _Icon...")
        b.connect("clicked", lambda *_: self.insert_icon())
        view = Gtk.Box(spacing=6)
        view.pack_start(Gtk.Label(label="View:"), False, False, 0)
        d = Gtk.RadioButton.new_with_mnemonic(None, "_Description")
        p = Gtk.RadioButton.new_with_mnemonic_from_widget(d, "_Picture")
        p.set_sensitive(False)                             # a file has no picture of its contents
        view.pack_start(d, False, False, 0)
        view.pack_start(p, False, False, 0)
        self.look, self.content = Pane(self, "Appearance", b), Pane(self, "Content", view)
        self.active = self.content
        split = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        split.pack1(self.look, True, False)
        split.pack2(self.content, True, False)
        split.set_position(249)
        vb.pack_start(split, True, True, 0)
        if back and os.path.getsize(back):
            with open(back, encoding="latin-1") as f:
                raw = f.read()
            self.obj, self.shown = ole.read(raw), ole.picture_of(raw)
        self.win.show_all()
        self.activate(self.content)
        self.menus()
        if path:
            self.take(path)

    # ------------------------------------------------------------ state
    def activate(self, pane, grab=True):
        self.active = pane
        for p in (self.look, self.content):
            p.title.set_active(p is pane)
            p.da.queue_draw()
        if grab:
            pane.da.grab_focus()
        return False

    def menus(self):
        """packager.exe greys what has nothing to work on; accelerators obey the same"""
        it, has, look = self.mb.items, self.obj is not None, self.active is self.look
        names = rich.offers(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD))
        for n, on in (("Update", self.back and has), ("Save Contents...", has), ("Undo", self.old), ("Cut", has), ("Copy", has), ("Delete", has),
                      ("Paste", names & ({"image"} if look else {"files", "wave", "rtf"})), ("Copy Package", has), ("Label...", has)):
            it[n].set_sensitive(bool(on))

    def set(self, obj, icon=None):
        """Another content; the icon stays when it was chosen by hand"""
        self.old = (self.obj, self.icon, self.shown, self.dirty)
        self.obj, self.icon, self.dirty = obj, icon, True
        self.shown = None if obj is None else ole.picture(icon or ole.icon_of(obj.name, obj.data), obj.label)
        self.look.da.queue_draw()
        self.content.da.queue_draw()
        self.menus()

    def undo(self):
        if self.old:
            now = (self.obj, self.icon, self.shown, self.dirty)
            self.obj, self.icon, self.shown, self.dirty = self.old
            self.old = now
            self.look.da.queue_draw()
            self.content.da.queue_draw()
            self.menus()

    def raw(self):
        return ole.write(self.obj, self.shown)

    # ------------------------------------------------------------ File
    def new(self):
        if self.ask():
            self.set(None)
            self.old, self.dirty = None, False
            self.menus()

    def update(self):
        with open(self.back + ".new", "w", encoding="latin-1") as f:
            f.write(self.raw())
        os.replace(self.back + ".new", self.back)
        self.dirty = False

    def take(self, path):
        try:
            obj = ole.from_file(path)
        except ole.TooLarge:
            message(self.win, APP, "%s is too large to be put into a document." % filetools.shown_path(path), "warning")
            return
        except OSError:
            message(self.win, APP, "Access to the specified device, path or file is denied.", "warning")
            return
        if not obj.data:
            message(self.win, APP, "Packager cannot package empty files.", "warning")
            return
        self.set(ole.Obj("Package", ole.safe_name(obj.name), obj.name, obj.data))

    def import_(self):
        a = filetools.file_dialog(self.win, False, [("All Files (*.*)", ["*"])], title="Import")
        if a:
            self.take(a.path)

    def save_contents(self):
        a = filetools.file_dialog(self.win, True, [("All Files (*.*)", ["*"])], title="Save Contents", name=self.obj.name)
        if a:
            try:
                filetools.write_file(a.path, self.obj.data)
            except OSError:
                message(self.win, APP, "The package contents could not be saved to the filename '%s'.\n\nMake sure that there is enough free space on the "
                        "volume, deleting some files if necessary, and try again." % filetools.shown_path(a.path), "warning")

    def ask(self):
        """Nothing gets lost unasked -> go on?"""
        if not (self.dirty and self.back and self.obj):
            return True
        r = message(self.win, APP, "This object has been changed.\nUpdate document before proceeding?", "question", ("Yes", "No", "Cancel"))
        if r == "Yes":
            self.update()
        return r in ("Yes", "No")

    def on_close(self, *_):
        if not self.ask():
            return True
        self.clip.keep()
        Gtk.main_quit()
        return False

    def quit(self):
        if not self.on_close():
            self.win.destroy()

    # ------------------------------------------------------------ Edit
    def copy_package(self):
        self.clip.put("{\\rtf1\\ansi " + self.raw() + "}", "")

    def copy(self):
        if self.active is self.look:
            self.clip.put("{\\rtf1\\ansi " + rich.encode(self.shown) + "}", "", self.shown)
        else:
            self.copy_package()

    def delete(self):
        self.set(None)

    def cut(self):
        self.copy()
        self.delete()

    def paste(self):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if self.active is self.look:
            pb = cb.wait_for_image()
            if pb is not None and self.obj is not None:
                k = min(1, 64 / max(pb.get_width(), pb.get_height()))
                self.set(self.obj, pb.scale_simple(max(1, int(pb.get_width() * k)), max(1, int(pb.get_height() * k)), GdkPixbuf.InterpType.BILINEAR))
            return
        has = rich.offers(cb)
        files = [f for f in rich.read_files(cb) if os.path.isfile(f)] if "files" in has else []
        if files:
            self.take(files[0])
            return
        doc = rich.read_rtf(cb) if "rtf" in has else None
        for p in doc.paras if doc else ():
            for t, _f in p.runs:
                o = ole.read(getattr(t, "raw", ""))
                if o is not None and o.cls == "Package":
                    self.set(o)
                    return
        d = rich.read_wave(cb) if "wave" in has else None
        if d and len(d) <= ole.LIMIT:
            self.set(ole.Obj("Package", "Wave Sound.wav", "Wave Sound", d))

    def label(self):
        from w2k.res import dialog
        d = dialog(self.win, "packager", 300)
        e = next(w for w in d.page.w.values() if isinstance(w, Gtk.Entry))
        e.set_max_length(80)
        e.set_text(self.obj.label)
        e.grab_focus()
        d.show_all()
        r, t = d.run(), e.get_text().strip()
        d.destroy()
        if r == Gtk.ResponseType.OK:
            self.set(ole.Obj(self.obj.cls, self.obj.name, t, self.obj.data), self.icon)

    def insert_icon(self):
        if self.obj is None:
            self.win.get_display().beep()
            return
        sys.path.append("/usr/lib/paneless-explorer")
        import launching
        ctype = Gio.content_type_guess(self.obj.name, None)[0]
        new = launching.ChangeIcon(self.win, Gio.content_type_get_generic_icon_name(ctype) or "").pick()
        if new:
            g = Gio.FileIcon.new(Gio.File.new_for_path(new)) if new.startswith("/") else Gio.ThemedIcon.new(new)
            self.set(self.obj, ole.icon_of(g))


def main(argv=None):
    a = (argv or sys.argv)[1:]
    if a[:1] == ["--object"] and len(a) == 3:
        Packager(back=a[1], document=a[2])
    else:
        a = [filetools.real_path(x) for x in a[:1]]
        Packager(a[0] if a else None)
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
