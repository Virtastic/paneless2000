#!/usr/bin/python3
# Win2K-ish test taskbar: a DOCK window with a bottom strut (so marco sets _NET_WORKAREA),
# a sunken notification area with one 16px icon and a clock, like Win2K at 800x600.
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk
H = 28
w = Gtk.Window(type=Gtk.WindowType.TOPLEVEL); w.set_type_hint(Gdk.WindowTypeHint.DOCK); w.set_decorated(False)
scr = w.get_screen(); s = w.get_scale_factor()
W = scr.get_width() // s if False else Gdk.Display.get_default().get_monitor(0).get_geometry().width
SH = Gdk.Display.get_default().get_monitor(0).get_geometry().height
w.set_default_size(W, H); w.move(0, SH - H)
def draw(_, cr):
    cr.set_source_rgb(0xd4/255, 0xd0/255, 0xc8/255); cr.paint()
    cr.set_source_rgb(1, 1, 1); cr.rectangle(0, 1, W, 1); cr.fill()
    tx = W - 2 - 62 - 22   # tray: one icon + clock
    cr.set_source_rgb(.5, .5, .5); cr.rectangle(tx, 4, W - 2 - tx, 1); cr.rectangle(tx, 4, 1, H - 7); cr.fill()
    cr.set_source_rgb(1, 1, 1); cr.rectangle(tx, H - 3, W - 2 - tx, 1); cr.rectangle(W - 3, 4, 1, H - 7); cr.fill()
    it = Gtk.IconTheme.get_default()
    try:
        pb = it.load_icon_for_scale('audio-volume-high', 16, s, Gtk.IconLookupFlags.FORCE_SIZE)
        cr.save(); cr.translate(tx + 4, 6); cr.scale(1/s, 1/s); Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint(); cr.restore()
    except Exception:
        cr.set_source_rgb(0, 0, .5); cr.rectangle(tx + 4, 6, 16, 16); cr.fill()
    lay = w.create_pango_layout('10:39 PM'); cr.set_source_rgb(0, 0, 0)
    lw, lh = lay.get_pixel_size(); cr.move_to(W - 2 - 6 - lw, (H - lh) // 2)
    from gi.repository import PangoCairo; PangoCairo.show_layout(cr, lay)
    return True
w.set_app_paintable(True); w.connect('draw', draw); w.realize()
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11
import subprocess
xid = w.get_window().get_xid()
sp = ','.join(str(v) for v in [0, 0, 0, H * s, 0, 0, 0, 0, 0, 0, 0, W * s - 1])
subprocess.call(['xprop', '-id', str(xid), '-f', '_NET_WM_STRUT_PARTIAL', '32c', '-set', '_NET_WM_STRUT_PARTIAL', sp])
subprocess.call(['xprop', '-id', str(xid), '-f', '_NET_WM_STRUT', '32c', '-set', '_NET_WM_STRUT', '0,0,0,%d' % (H * s)])
d = Gtk.Window(); d.set_type_hint(Gdk.WindowTypeHint.DESKTOP); d.set_decorated(False)
d.set_default_size(W, SH); d.move(0, 0); d.set_app_paintable(True)
d.connect('draw', lambda _w, cr: (cr.set_source_rgb(0x3a/255, 0x6e/255, 0xa5/255), cr.paint(), True)[-1])
d.show_all()
w.show_all(); Gtk.main()
