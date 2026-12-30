"""The program's own lines at the end of its system menu (About Magnifier..., About Utility Manager...), as Windows' AppendMenu(GetSystemMenu()) does.

    import paneless_sysmenu
    paneless_sysmenu.add(window, [("_About Magnifier...", about)])        before the window is realized

marco (patch 1013) leaves the menu to a window with _PANELESS_OWN_SYSTEM_MENU and asks for it with _PANELESS_SYSTEM_MENU: time, x, y, button (0 =
Alt+Space). With another window manager nothing changes. A window that can neither be made small nor large has Move and Close only, as in Windows."""
import ctypes

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk                   # noqa: E402

OWN, ASK = b'_PANELESS_OWN_SYSTEM_MENU', '_PANELESS_SYSTEM_MENU'
_lib = None


def _gdk():
    global _lib
    if _lib is None:
        _lib = lib = ctypes.CDLL('libgdk-3.so.0')
        lib.gdk_atom_intern.restype = ctypes.c_void_p
        lib.gdk_atom_intern.argtypes = [ctypes.c_char_p, ctypes.c_int]
        lib.gdk_property_change.restype = None
        lib.gdk_property_change.argtypes = [ctypes.c_void_p] * 3 + [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        lib.gdk_property_get.argtypes = [ctypes.c_void_p] * 3 + [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int] + [ctypes.c_void_p] * 4
        lib.g_free.argtypes = [ctypes.c_void_p]
    return _lib


def add(window, entries, minimize=False, resize=False):
    try:
        lib = _gdk()
    except (OSError, AttributeError):
        return
    atom = lambda n: lib.gdk_atom_intern(n, 0)

    def announce(w):
        one = (ctypes.c_ulong * 1)(1)
        lib.gdk_property_change(hash(w.get_window()), atom(OWN), atom(b'CARDINAL'), 32, 0, one, 1)

    def notify(w, e):
        if e.atom.name() != ASK or e.state != Gdk.PropertyState.NEW_VALUE:
            return False
        data, size = ctypes.c_void_p(), ctypes.c_int()
        if lib.gdk_property_get(hash(e.window), atom(ASK.encode()), atom(b'CARDINAL'), 0, 16, 0, None, None, ctypes.byref(size), ctypes.byref(data)) and data.value:
            v = list((ctypes.c_ulong * 4).from_address(data.value)) if size.value >= 4 * ctypes.sizeof(ctypes.c_ulong) else None
            lib.g_free(data)
            if v:
                popup(w, e.time, *v[1:])
        return True

    def popup(w, when, x, y, button):
        old = getattr(w, '_sysmenu', None)
        if old is not None and old.get_visible():
            old.popdown()
            return
        m = w._sysmenu = Gtk.Menu()
        g = w.get_window()
        small = bool(g.get_state() & Gdk.WindowState.ICONIFIED)
        now = Gtk.get_current_event_time

        def item(text, cb, on=True):
            it = Gtk.MenuItem.new_with_mnemonic(text)
            it.set_sensitive(on)
            it.connect('activate', lambda *_: cb())
            m.append(it)
            return it
        if minimize:
            item('_Restore', lambda: w.present_with_time(now()), small)
        item('_Move', lambda: w.begin_move_drag(0, 0, 0, now()), not small)
        if minimize:
            item('_Size', lambda: w.begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, 0, 0, 0, now()), resize and not small)
            item('Mi_nimize', w.iconify, not small)
            item('Ma_ximize', lambda: None, False)
            m.append(Gtk.SeparatorMenuItem())
        it = item('_Close', w.close)
        lab = it.get_child()
        if isinstance(lab, Gtk.Label):
            lab.set_markup_with_mnemonic('<b>_Close</b>')
        if isinstance(lab, Gtk.AccelLabel):
            lab.set_accel(Gdk.KEY_F4, Gdk.ModifierType.MOD1_MASK)        # the words only: the window manager has the key
        m.append(Gtk.SeparatorMenuItem())
        for text, cb in entries:
            item(text, cb)
        m.attach_to_widget(w, None)
        m.show_all()
        s = w.get_scale_factor()
        if button == 0:
            r = g.get_frame_extents()
            x, y = r.x + 4, r.y + 22
        else:
            x, y = x // s, y // s

        def place(_m, *_a):
            return x, y, True

        def show():
            if not m.get_visible():
                m.popup(None, None, place, None, 0, when)
                if button == 0:
                    m.select_first(False)
            return False
        show()
        GLib.timeout_add(120, show)             # the keyboard still belonged to the window manager: once more

    window.add_events(Gdk.EventMask.PROPERTY_CHANGE_MASK)
    window.connect('realize', announce)
    window.connect('property-notify-event', notify)
    if window.get_realized():
        announce(window)
