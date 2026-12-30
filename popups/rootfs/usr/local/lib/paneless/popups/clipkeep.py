"""What was copied stays on the clipboard when its program is closed, as in Windows (hosted in paneless-tray).

Xfce's settings daemon keeps it (libxfce4ui, xfce-clipboard-manager-x11.c).  Its claim to the clipboard fails without a word when another program copied
in the same moment; it then thinks for the rest of the session that it holds something and turns every program away that asks it to keep a copy
(found 2026-12-28).  The message with which the X server tells it "the clipboard is not yours any more" puts that right, and is true whenever we send it:
only while somebody else owns the clipboard, or nobody.
"""
import ctypes as c
import sys

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

WAIT = 2000             # ms after the last change: a program that hands its copy over does so at once
SELECTION_CLEAR = 29


class Clear(c.Structure):
    _fields_ = [('type', c.c_int), ('serial', c.c_ulong), ('send_event', c.c_int), ('display', c.c_void_p), ('window', c.c_ulong), ('selection', c.c_ulong), ('time', c.c_ulong)]


class Event(c.Union):
    _fields_ = [('clear', Clear), ('pad', c.c_long * 24)]


def remind():
    """tells the keeper that the clipboard is not its own, if that is so; True if it was told"""
    X = c.CDLL('libX11.so.6')
    X.XOpenDisplay.restype = c.c_void_p
    X.XOpenDisplay.argtypes = [c.c_char_p]
    X.XInternAtom.restype = X.XGetSelectionOwner.restype = c.c_ulong
    X.XInternAtom.argtypes = [c.c_void_p, c.c_char_p, c.c_int]
    X.XGetSelectionOwner.argtypes = [c.c_void_p, c.c_ulong]
    X.XSendEvent.argtypes = [c.c_void_p, c.c_ulong, c.c_int, c.c_long, c.c_void_p]
    X.XCloseDisplay.argtypes = [c.c_void_p]
    d = X.XOpenDisplay(None)                                # a connection of its own, closed at once (first thread only)
    if not d:
        return False
    try:
        board = X.XInternAtom(d, b'CLIPBOARD', 0)
        keeper = X.XGetSelectionOwner(d, X.XInternAtom(d, b'CLIPBOARD_MANAGER', 0))
        if not keeper or X.XGetSelectionOwner(d, board) == keeper:
            return False
        e = Event()
        e.clear.type, e.clear.window, e.clear.selection = SELECTION_CLEAR, keeper, board
        X.XSendEvent(d, keeper, 0, 0, c.byref(e))
        return True
    finally:
        X.XCloseDisplay(d)


class Keep:
    def __init__(self):
        self.timer = 0
        self.board = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.board.connect('owner-change', self.changed)

    def changed(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(WAIT, self.now)

    def now(self):
        self.timer = 0
        try:
            remind()
        except Exception as e:
            print('clipkeep: %r' % e, file=sys.stderr)
        return False
