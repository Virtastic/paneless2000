# Windows 2000 "Browse for Folder" (SHBrowseForFolder): used for "select folder" requests.
# Geometry measured on refs/ms-browseforfolder.gif (client 318x307).
import os
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Gio

from . import w2k
from .request import Result
import shellns as ns
import views as eviews


def _rows16(fn):
    """SHBrowseForFolder's tree view uses 16 px items (explorer's Folders pane uses 17)."""
    def wrapper(self, *a, **k):
        old = eviews.ROW_H
        eviews.ROW_H = 16
        try:
            return fn(self, *a, **k)
        finally:
            eviews.ROW_H = old
    return wrapper


class ShellTree(eviews.FolderTree):
    """Explorer's folder tree minus the non-file-system items (Recycle Bin, Control Panel)."""

    def _load(self, node):
        super()._load(node)
        node.children = [c for c in node.children if c.uri not in (ns.TRASH, ns.CONTROLPANEL)]


for _n in ('_draw', '_row_at', '_rebuild', 'select_uri', '_press', '_key', '_toggle'):
    if hasattr(eviews.FolderTree, _n):
        setattr(ShellTree, _n, _rows16(getattr(eviews.FolderTree, _n)))


def _fs_path(uri):
    if uri == ns.DESKTOP:
        return ns.DESKDIR
    if uri in (ns.MYCOMPUTER, ns.NETWORK) or uri.startswith(('network:', 'drive:', 'trash:')):
        return None
    return ns.path_of(uri)


class BrowseDialog(Gtk.Window):
    def __init__(self, req):
        super().__init__(title='Browse for Folder')
        w2k.install_css()
        self.req = req
        self.result = Result(False)
        self.loop = None
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_modal(req.modal)
        self.set_size_request(318, 307)
        w2k.set_transient_for_xid(self, req.parent)
        if not req.parent:
            self.set_position(Gtk.WindowPosition.CENTER)
        fx = Gtk.Fixed()
        fx.get_style_context().add_class('paneless-filedlg-face')
        self.add(fx)
        text = req.title if req.title and req.title not in ('Open', 'Select Folder', 'Browse for Folder') \
            else 'Select a folder:'
        lbl = Gtk.Label(label=text)
        lbl.set_xalign(0)
        lbl.set_yalign(0)
        lbl.set_line_wrap(True)
        lbl.set_size_request(296, 30)
        fx.put(lbl, 11, 11 + 1)
        self.tree = ShellTree()
        sw = Gtk.ScrolledWindow()
        sw.add(self.tree)
        frame = Gtk.Box()
        sw.set_margin_start(2)
        sw.set_margin_end(2)
        sw.set_margin_top(2)
        sw.set_margin_bottom(2)
        frame.pack_start(sw, True, True, 0)
        frame.connect('draw', self._frame)
        frame.set_size_request(296, 206)
        fx.put(frame, 11, 45)
        self.ok = w2k.push_button(req.accept_label or 'OK')
        self.cancel = w2k.push_button('Cancel')
        fx.put(self.ok, 150, 271)
        fx.put(self.cancel, 231, 271)
        self.ok.connect('clicked', lambda b: self.on_ok())
        self.cancel.connect('clicked', lambda b: self.finish(False))
        self.tree.connect('node-selected', lambda t, u: self._sel(u))
        self.connect('key-press-event', self._key)
        self.connect('delete-event', lambda *a: self.finish(False) or True)
        start = req.current_folder if req.current_folder and os.path.isdir(req.current_folder) else None
        if req.current_file:
            start = req.current_file if os.path.isdir(req.current_file) else os.path.dirname(req.current_file)
        if start:
            self.tree.select_uri(ns.norm_uri(Gio.File.new_for_path(start).get_uri()))
            GLib.timeout_add(300, lambda: self.tree.select_uri(
                ns.norm_uri(Gio.File.new_for_path(start).get_uri())) and False)
        self.show_all()
        self.set_default(self.ok)
        self.tree.grab_focus()
        self._sel(ns.norm_uri(self.tree.selected.uri) if self.tree.selected else ns.DESKTOP)

    def _frame(self, w, cr):
        a = w.get_allocation()
        w2k.D.fill(cr, 0, 0, a.width, a.height, w2k.D.WINDOW)
        w2k.D.sunken_field(cr, 0, 0, a.width, a.height)
        return False

    def _sel(self, uri):
        self.cur = uri
        self.ok.set_sensitive(_fs_path(uri) is not None)

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.finish(False)
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.on_ok()
            return True
        return False

    def on_ok(self):
        p = _fs_path(getattr(self, 'cur', ns.DESKTOP))
        if not p:
            return
        res = Result(True)
        res.set_paths([p])
        self.result = res
        self.finish(True)

    def finish(self, ok):
        if not ok:
            self.result = Result(False)
        self.hide()
        if self.loop:
            self.loop.quit()
        if getattr(self, 'on_done', None):
            cb, self.on_done = self.on_done, None
            cb(self.result)

    def run(self):
        self.loop = GLib.MainLoop()
        self.loop.run()
        self.destroy()
        return self.result
