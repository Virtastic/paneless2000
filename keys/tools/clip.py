#!/usr/bin/python3
# print what the clipboard holds: targets, image size or text (runs inside the sandbox)
import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk, Gdk
c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); ok, t = c.wait_for_targets()
p = c.wait_for_image() if ok else None; s = c.wait_for_text() if ok else None
print('clipboard:', 'empty' if not ok else ('image %dx%d' % (p.get_width(), p.get_height()) if p else 'text %r' % s if s is not None else [a.name() for a in t]))
