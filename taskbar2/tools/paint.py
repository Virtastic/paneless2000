# Paint's File menu (real one: qa/refs/toasty_w2kfademenus.png) as a plain GtkMenu, to compare the measures
import gi; gi.require_version("Gtk","3.0"); gi.require_version("Gdk","3.0"); from gi.repository import Gtk,Gdk,GLib
ag=Gtk.AccelGroup(); m=Gtk.Menu(); m.set_accel_group(ag)
C=Gdk.ModifierType.CONTROL_MASK; A=Gdk.ModifierType.MOD1_MASK
for t in ("New|n","Open...|o","Save|s","Save As...","-","Print Preview","Page Setup...","Print...|p","-","Send...","-","!Set As Wallpaper (Tiled)","!Set As Wallpaper (Centered)","-","!Recent File","-","Exit|F4"):
    if t=="-": m.append(Gtk.SeparatorMenuItem()); continue
    n,_,k=t.lstrip("!").partition("|"); i=Gtk.MenuItem(label=n); i.set_sensitive(t[0]!="!")
    if k: i.add_accelerator("activate",ag,Gdk.keyval_from_name(k),A if k=="F4" else C,Gtk.AccelFlags.VISIBLE)
    m.append(i)
m.show_all()
def up():
    r=Gdk.get_default_root_window(); q=Gdk.Rectangle(); q.x,q.y,q.width,q.height=89,40,1,16
    m.popup_at_rect(r,q,Gdk.Gravity.SOUTH_WEST,Gdk.Gravity.NORTH_WEST,None); m.deselect() if False else None
    return False
GLib.idle_add(up); GLib.timeout_add(3500,Gtk.main_quit); Gtk.main()
