# The file list of Open and Save As is Explorer's in Windows 2000: the same right-click menus, keys, clipboard and dragging.
# So the commands here ARE Explorer's own methods, run with this window as their owner.
import os
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Gio
from paneless_menu import popup_at

import shellns as ns
import fileops
import views as eviews

SHELL = ('org.paneless.Explorer', '/org/paneless/Shell', 'org.paneless.Shell')


def tell_explorer(method, args):
    """for what must outlive this window, or belongs to Explorer (opening programs, the SendTo entries)"""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync(*SHELL, method, args, None, 0, 5000, None)
    except GLib.Error:
        pass


class _App:
    """what the borrowed methods ask of Explorer's application"""
    show_hidden = False

    def __init__(self):
        self.ops, self.clip = fileops.Ops(), fileops.Clip()

    def open_files_with(self, uri, uris, win):
        tell_explorer('SendTo', GLib.Variant('(sas)', (Gio.File.new_for_uri(uri).get_path() or uri, uris)))


class _Status:
    def set_simple(self, *a):
        pass


def _borrow(name):
    def call(self, *a, **k):
        import explorer
        return getattr(explorer.ExplorerWindow, name)(self, *a, **k)
    call.__name__ = name
    return call


class FileCommands:
    vf = _tree_it = None                    # no virtual folders, no Folders tree here
    folders_on = False
    for _n in ('_mi', '_sep', '_sub', '_can_modify', '_targets', '_acting', 'cut', 'copy', 'paste', 'paste_shortcut', 'create_shortcut',
               'delete_selected', '_delete_items', 'rename_selected', '_rename', '_fill_new', '_new_file', 'new_shortcut', '_drop'):
        locals()[_n] = _borrow(_n)
    del _n

    def files_init(self):
        self.app = _App()
        self.ops, self.status = self.app.ops, _Status()
        self.app.clip.changed = self._clip_changed
        self.ops.connect('undo-changed', lambda o: self.refresh(keep=True))
        # modal is meant for the program that asked; GTK would also keep keys and mouse from our own Properties and progress windows
        self.connect('show', lambda w: GLib.idle_add(lambda: w.has_grab() and w.grab_remove() or False))
        self.view.connect('drop-files', lambda v, uris, dest, act: self._drop(uris, dest, act))
        self.view.connect('rename-item', lambda v, it, new: self._rename(it, new))
        self.view.connect('context-menu', lambda v, ev, it: self._ctx_menu(ev, it))
        self.view.connect('key-press-event', self._file_key)

    def _clip_changed(self):
        self.view.set_cut(self.app.clip.cut_uris)

    def files_leave(self):
        """the window closes: jobs run to their end, and what was cut or copied can still be pasted"""
        while self.ops.jobs:
            Gtk.main_iteration()
        uris, cut = self.app.clip._uris, self.app.clip._cut
        if uris:
            tell_explorer('Clipboard', GLib.Variant('(asb)', (uris, cut)))

    def _is_fs(self):
        return bool(self.uri) and (self.uri.startswith('file:') or self.uri == ns.DESKTOP)

    def _select_then_rename(self, uri):
        self._pending_edit = uri
        self.refresh()

    def new_folder(self):
        if self._is_fs():
            t = self.ops.new_folder(self.uri if self.uri != ns.DESKTOP else Gio.File.new_for_path(ns.DESKDIR).get_uri())
            if t:
                self._select_then_rename(t.get_uri())

    def properties(self, items=None):
        from props import PropertiesDialog
        items = self.view.selected() if items is None else items
        if items:
            PropertiesDialog(self, items, self.uri)
            return
        path = ns.DESKDIR if self.uri == ns.DESKTOP else ns.path_of(self.uri)
        if path:
            from model import item_from_info
            gf = Gio.File.new_for_path(path)
            PropertiesDialog(self, [item_from_info(gf.get_parent() or gf, gf.query_info('standard::*,time::*,access::*', 0, None))], self.uri)

    # ---- menus
    def _views(self, m):
        grp = []
        for label, mode in (('Lar_ge Icons', eviews.LARGE), ('S_mall Icons', eviews.SMALL), ('_List', eviews.LIST),
                            ('_Details', eviews.DETAILS), ('T_humbnails', eviews.THUMBS)):
            mi = self._mi(m, label, None, radio_group=grp)
            mi.set_active(self.view.mode == mode)
            mi.connect('activate', lambda w, md=mode: w.get_active() and self.set_mode(md))

    def _ctx_menu(self, ev, it):
        m = Gtk.Menu()
        sel = self.view.selected()
        fs = self._is_fs()
        if it is None:
            self._views(self._sub(m, '_View'))
            self._sep(m)
            ar = self._sub(m, 'Arrange _Icons')
            for label, key in (('by _Name', 'name'), ('by _Type', 'type'), ('by Si_ze', 'size'), ('by _Date', 'date')):
                self._mi(ar, label, lambda k=key: self.view.resort(k))
            self._mi(m, '_Line Up Icons', lambda: self.view.resort())
            self._sep(m)
            self._mi(m, 'R_efresh', lambda: self.refresh(keep=True))
            if fs:
                has = self.app.clip.has()
                self._sep(m)
                self._mi(m, '_Paste', self.paste, sensitive=has)
                self._mi(m, 'Paste _Shortcut', self.paste_shortcut, sensitive=has)
                if self.ops.undo:
                    self._mi(m, '_' + self.ops.undo[0], lambda: self.ops.do_undo(self))
                self._sep(m)
                self._fill_new(self._sub(m, 'Ne_w'))
                self._sep(m)
                self._mi(m, 'P_roperties', lambda: self.properties([]))
        else:
            own = fs and self._can_modify(sel)
            self._mi(m, 'Se_lect' if not it.is_dir and it.kind not in ('special', 'drive') else '_Open',
                     lambda: self._activate(sel or [it]), bold=True)
            loc = it.location if it.is_dir or it.kind in ('special', 'drive') else None
            if loc:
                self._mi(m, 'E_xplore', lambda: self._run('/e,' + loc))
            elif it.kind == 'file':
                self._mi(m, 'Open Wit_h...', lambda: self._chooser(it))
            if it.gfile is not None and it.kind in ('file', 'launcher'):
                uris = [i.gfile.get_uri() for i in sel if i.gfile is not None]
                self._sep(m)
                st = self._sub(m, 'Se_nd To')
                import sendto
                for name, icon, entry in sendto.entries():
                    self._mi(st, name.replace('_', '__'), icon=icon,
                             cb=lambda e=entry: tell_explorer('SendTo', GLib.Variant('(sas)', (e, uris))))
                self._sep(m)
                self._mi(m, 'Cu_t', self.cut, sensitive=own)
                self._mi(m, '_Copy', self.copy)
                if loc and len(sel) == 1:
                    self._mi(m, '_Paste', lambda: self.paste(loc), sensitive=self.app.clip.has())
                self._sep(m)
                self._mi(m, 'Create _Shortcut', self.create_shortcut, sensitive=fs)
                self._mi(m, '_Delete', self.delete_selected, sensitive=own)
                self._mi(m, 'Rena_me', self.rename_selected, sensitive=own and len(sel) == 1)
            if it.gfile is not None:
                self._sep(m)
                self._mi(m, 'P_roperties', self.properties)
        m.show_all()
        m.attach_to_widget(self.view, None)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            popup_at(m, self.view, Gdk.Gravity.CENTER, Gdk.Gravity.NORTH_WEST, None)
        self._menu = m

    def _run(self, arg):
        Gio.Subprocess.new(['paneless-explorer', arg], 0)

    def _chooser(self, it):
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION, None).call(
                'org.xfce.FileManager', '/org/xfce/FileManager', 'org.xfce.FileManager', 'DisplayChooserDialog',
                GLib.Variant('(sbss)', (it.gfile.get_uri(), True, '', '')), None, 0, -1, None, None)
        except GLib.Error:
            pass

    # ---- keys
    def _file_key(self, w, ev):
        if self.view._editing:
            return False
        k = Gdk.keyval_to_lower(ev.keyval)
        C, S, A = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK
        mods = ev.state & (C | S | A)
        sel = self.view.selected()
        if k == Gdk.KEY_F2 and not mods:
            self.rename_selected()
        elif k in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and mods in (0, S):
            self.delete_selected(bool(mods))
        elif mods == C and k == Gdk.KEY_z:
            self.ops.do_undo(self)
        elif mods == C and k == Gdk.KEY_x or mods == S and k == Gdk.KEY_Delete:
            self.cut()
        elif mods == C and k in (Gdk.KEY_c, Gdk.KEY_Insert):
            self.copy()
        elif (mods == C and k == Gdk.KEY_v or mods == S and k == Gdk.KEY_Insert) and self._is_fs():
            self.paste()
        elif mods == A and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and sel:
            self.properties()
        else:
            return False
        return True
