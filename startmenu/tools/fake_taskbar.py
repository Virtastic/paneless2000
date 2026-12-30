#!/usr/bin/python3
"""Test prop: a Win2K-looking 28px taskbar with an (unpressed) Start button, drawn at
the bottom of the X screen so screenshots of the menu can be compared with Win2K.
Not shipped - the real image uses xfce4-panel."""
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Pango, PangoCairo  # noqa: E402

ICON = sys.argv[1] if len(sys.argv) > 1 else "/var/tmp/paneless-build/upper/etc/windowsstart2.png"


def draw(w, cr):
    a = w.get_allocation()
    W, H = a.width, a.height

    def r(x, y, ww, hh, c):
        cr.set_source_rgb(*[v / 255 for v in c])
        cr.rectangle(x, y, ww, hh)
        cr.fill()

    r(0, 0, W, H, (212, 208, 200))
    r(0, 0, W, 1, (212, 208, 200))
    r(0, 1, W, 1, (255, 255, 255))
    # raised Start button 54x22 at (2, 4)
    bx, by, bw, bh = 2, 4, 54, 22
    r(bx, by, bw, 1, (255, 255, 255))
    r(bx, by, 1, bh, (255, 255, 255))
    r(bx, by + bh - 1, bw, 1, (64, 64, 64))
    r(bx + bw - 1, by, 1, bh, (64, 64, 64))
    r(bx + 1, by + bh - 2, bw - 2, 1, (128, 128, 128))
    r(bx + bw - 2, by + 1, 1, bh - 2, (128, 128, 128))
    if os.path.exists(ICON):
        pb = GdkPixbuf.Pixbuf.new_from_file(ICON)
        Gdk.cairo_set_source_pixbuf(cr, pb, bx + 4, by + (bh - pb.get_height()) // 2)
        cr.paint()
    lay = w.create_pango_layout("Start")
    lay.set_font_description(Pango.FontDescription.from_string("Tahoma Bold 11px"))
    _, lg = lay.get_pixel_extents()
    cr.set_source_rgb(0, 0, 0)
    cr.move_to(bx + 22, by + (bh - lg.height) // 2)
    PangoCairo.show_layout(cr, lay)
    return True


def main():
    s = Gtk.Settings.get_default()
    s.set_property("gtk-xft-antialias", 0)
    scr = Gdk.Screen.get_default()
    mon = scr.get_display().get_monitor(0).get_geometry()
    desk = Gtk.Window(type=Gtk.WindowType.POPUP)       # Win2K desktop colour
    desk.set_app_paintable(True)
    desk.connect("draw", lambda w, cr: (cr.set_source_rgb(58 / 255, 110 / 255, 165 / 255),
                                        cr.paint(), True)[2])
    desk.set_size_request(mon.width, mon.height)
    desk.move(0, 0)
    desk.show_all()
    win = Gtk.Window(type=Gtk.WindowType.POPUP)
    win.set_app_paintable(True)
    win.connect("draw", draw)
    win.set_size_request(mon.width, 28)
    win.move(0, mon.height - 28)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
