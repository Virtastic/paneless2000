"""Copy, as in Windows: what is on the clipboard stays there when its program is closed.

GTK hands a copy over at the end of a program only if set_can_store() was called after set_text() or set_image(); store() alone does nothing.  (The other
side is Xfce's settings daemon; popups/clipkeep.py looks after it.)
"""
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk  # noqa: E402


def copy(text=None, image=None):
    """text (str) or image (GdkPixbuf) onto the clipboard"""
    c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    if image is not None:
        c.set_image(image)
    else:
        c.set_text(text, -1)
    c.set_can_store(None)
