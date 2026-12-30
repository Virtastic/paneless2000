"""The arrow keys of a Windows 2000 tree: Right opens a branch, then goes into it; Left closes it, then goes to its parent."""
from gi.repository import Gdk


def attach(tv):
    def key(_w, ev):
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SHIFT_MASK):
            return False
        path = tv.get_cursor()[0]
        if path is None:
            return False
        if ev.keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right):
            if tv.row_expanded(path):
                path.down()
                tv.set_cursor(path, None, False)
            else:
                tv.expand_row(path, False)
            return True
        if ev.keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left):
            if tv.row_expanded(path):
                tv.collapse_row(path)
            elif path.get_depth() > 1 and path.up():
                tv.set_cursor(path, None, False)
            return True
        return False
    tv.connect('key-press-event', key)
