# PANELESS Explorer - dropping files: what Windows 2000 does with them, shared by the file list and the Folders tree
import os, re
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Gio
import shellns as ns

URI_LIST = 'text/uri-list'
INSET, STEP_MS = 11, 50            # DD_DEFSCROLLINSET, DD_DEFSCROLLINTERVAL
PROGRAM = re.compile(r'\.(exe|com|pif|bat|cmd)$', re.I)
NO_FILES = (ns.MYCOMPUTER, ns.NETWORK, ns.CONTROLPANEL, ns.ENTIRENET)


def accepts(uri):
    return bool(uri) and uri not in NO_FILES


def item_dest(it):
    """(the item takes the pointer, where files dropped on it go).  'open:<uri>': a program opens them.
    A document is no target at all: the files go to the folder it lies in."""
    if it.kind in ('trashitem', 'virtual'):
        return False, None
    if it.is_dir:          # also the shortcut to a folder
        u = it.location if it.kind != 'drive' or it.gfile is not None else it.uri        # 'drive:G': not in use yet
        return True, u if accepts(u) else None
    if it.kind == 'launcher':
        if it.extra.get('type') == 'Link':
            u = it.extra.get('url') or ''
            p = ns.path_of(u) if u.startswith('file:') else None
            return (True, ns.norm_uri(u)) if p and os.path.isdir(p) else (False, None)
        # Exec= without a field code: the program could not be given the files
        return True, 'open:' + it.gfile.get_uri() if re.search(r'%[fFuU]', it.extra.get('exec') or '') else None
    p = it.path
    if p and PROGRAM.search(os.path.realpath(p) if it.link else p):
        return True, 'open:' + it.gfile.get_uri()
    return False, None


def _dev(path):
    try:
        return os.stat(path).st_dev
    except OSError:
        return None


def is_root(uri):
    """a drive as a whole"""
    p = ns.path_of(uri) if uri.startswith('file:') else None
    return bool(p) and (p == '/' or os.path.ismount(p) and ns.DRIVES.for_path(p)[1] == p)


def into_briefcase(dest, uris):
    """files from outside go into a Briefcase: they get sync copies there"""
    import briefcase
    p = ns.path_of(dest) if dest and dest.startswith('file:') else None
    home = briefcase.home_of(p) if p else None
    return bool(home) and not any(briefcase.home_of(ns.path_of(u) or '/') == home for u in uris or () if u.startswith('file:'))


def default_action(dest, uris):
    """no key held: a shortcut for a drive or My Documents, moved on the same drive, copied to another"""
    A = Gdk.DragAction
    if into_briefcase(dest, uris):
        return A.COPY
    if dest.startswith('trash:'):
        return A.MOVE
    if uris and all(is_root(u) or ns.path_of(u) == ns.DOCS for u in uris if u.startswith('file:')) and uris[0].startswith('file:'):
        return A.LINK
    if uris and re.match(r'(https?|ftp|mailto):', uris[0]):
        return A.LINK
    if uris and uris[0].startswith('trash:'):
        return A.MOVE
    if dest.startswith('drive:'):
        return A.COPY
    dp = ns.path_of(dest)
    sp = ns.path_of(uris[0]) if uris and uris[0].startswith('file:') else None
    if dp and sp:
        a, b = _dev(dp), _dev(os.path.dirname(sp) or sp)
        return A.MOVE if a is not None and a == b else A.COPY
    return A.MOVE if dp and not uris else A.COPY


class DropSide:
    """The receiving half of drag and drop for a Gtk.Layout.  The widget says what lies under the pointer (_dnd_at) and paints
    the mark (_dnd_mark); the 'drop-files' signal carries (uris, dest, action)."""

    def drop_side_init(self, choose):
        self._choose = choose
        self._drop_action = 0
        self._peek_ctx, self._peek, self._dropping = None, None, None
        self._edge = (0, 0)
        self._edge_timer = self._hover_timer = 0
        self._hover_on = None
        A = Gdk.DragAction
        import scraps
        scraps.install(self)                           # text: before the handlers for files
        self.drag_dest_set(0, [Gtk.TargetEntry.new(URI_LIST, 0, 0)], A.COPY | A.MOVE | A.LINK | A.ASK)
        self.connect('drag-motion', self._drag_motion)
        self.connect('drag-leave', self._drag_leave)
        self.connect('drag-drop', self._drag_drop)
        self.connect('drag-data-received', self._drag_received)

    def _dnd_bin(self, x, y):
        """GTK gives the place in the window: what lies there depends on how far it is scrolled"""
        return x + self.get_hadjustment().get_value(), y + self.get_vadjustment().get_value()

    def _dnd_uris(self, ctx, time):
        src = Gtk.drag_get_source_widget(ctx)
        if src is not None and hasattr(src, 'drag_uris'):
            return src.drag_uris()
        if self._peek_ctx is not ctx:                  # from another program: ask what it is, the drive decides move or copy
            self._peek_ctx, self._peek = ctx, None
            self.drag_get_data(ctx, Gdk.Atom.intern(URI_LIST, False), time)
        return self._peek

    def _drag_motion(self, w, ctx, x, y, time):
        t = self.drag_dest_find_target(ctx, None)
        if t is None or t.name() == 'NONE':
            Gdk.drag_status(ctx, 0, time)
            return False
        uris = self._dnd_uris(ctx, time)
        bx, by = self._dnd_bin(x, y)
        mark, dest = self._dnd_at(bx, by, ctx)
        self._dnd_mark(mark)
        self._drop_action = act = 0
        if dest:
            act = Gdk.DragAction.COPY if dest.startswith('open:') else self._choose(ctx, dest, uris)
            if mark == -1 and self._dnd_own(ctx) and not accepts(dest):                       # My Computer and the like: icons only move
                act = Gdk.DragAction.MOVE
            elif mark == -1 and self._dnd_own(ctx) and act == Gdk.DragAction.LINK and not self._link_keys(ctx):
                act = Gdk.DragAction.MOVE
            if self._dnd_allowed(ctx, mark, dest, act):
                self._drop_action = act
        Gdk.drag_status(ctx, act, time)         # over its own folder the pointer still says Move, as in Windows
        if mark != self._hover_on:
            self._hover_stop()
            self._hover_on = mark
            if mark not in (None, -1):
                ms = 2 * Gtk.Settings.get_default().get_property('gtk-double-click-time')
                self._hover_timer = GLib.timeout_add(ms, self._hover_fire)
        page = self.get_vadjustment().get_page_size()
        wide = self.get_hadjustment().get_page_size()
        self._edge = (-1 if x < INSET else 1 if x > wide - INSET else 0, -1 if y < INSET else 1 if y > page - INSET else 0)
        if self._edge != (0, 0) and not self._edge_timer:
            self._edge_timer = GLib.timeout_add(STEP_MS, self._edge_fire)
        return True

    def _dnd_allowed(self, ctx, mark, dest, act):
        return True

    def _dnd_own(self, ctx):
        return False

    @staticmethod
    def _link_keys(ctx):
        try:
            st = ctx.get_dest_window().get_device_position(ctx.get_device())[3]
        except (AttributeError, TypeError):
            return False
        return bool(st & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK))

    def _dnd_hover(self, mark):
        pass

    def _hover_stop(self):
        if self._hover_timer:
            GLib.source_remove(self._hover_timer)
        self._hover_timer = 0
        self._hover_on = None

    def _hover_fire(self):
        self._hover_timer = 0
        self._dnd_hover(self._hover_on)
        return False

    def _edge_fire(self):
        if self._edge == (0, 0):
            self._edge_timer = 0
            return False
        for adj, d in zip((self.get_hadjustment(), self.get_vadjustment()), self._edge):
            adj.set_value(max(0, min(adj.get_upper() - adj.get_page_size(), adj.get_value() + d * 17)))
        return True

    def _drag_leave(self, w, ctx, time):
        self._edge = (0, 0)
        self._hover_stop()
        self._dnd_mark(None)

    def _drag_drop(self, w, ctx, x, y, time):
        bx, by = self._dnd_bin(x, y)          # GTK sends drag-leave first: look again
        mark, dest = self._dnd_at(bx, by, ctx)
        if not self._drop_action or not dest:
            Gtk.drag_finish(ctx, False, False, time)
            return True
        self._dropping = (dest, self._drop_action, bx, by)
        self.drag_get_data(ctx, Gdk.Atom.intern(URI_LIST, False), time)
        return True

    def _drag_received(self, w, ctx, x, y, data, info, time):
        uris = data.get_uris() or []
        if self._dropping is None:
            self._peek = uris
            return
        (dest, act, bx, by), self._dropping = self._dropping, None
        Gtk.drag_finish(ctx, bool(uris), False, time)
        if uris and Gtk.drag_get_source_widget(ctx) is not self:
            self.get_toplevel().present_with_time(time)         # its questions must not hide behind the other window
        if uris and not self._dnd_place(ctx, dest, act, bx, by, uris):
            self.emit('drop-files', uris, dest, int(act))

    def _dnd_place(self, ctx, dest, act, x, y, uris):
        """the widget did it itself (icons moved about in their own window)"""
        return False
