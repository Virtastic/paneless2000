# four menus side by side: plain, check, radio, picture items, plain with a submenu; widest label the same
import gi; gi.require_version("Gtk","3.0"); gi.require_version("Gdk","3.0"); from gi.repository import Gtk,Gdk,GLib
def menu(kind):
    m=Gtk.Menu(); g=None
    for n in ("New","Set As Wallpaper","Exit","Arrange By"):
        if kind=="check": i=Gtk.CheckMenuItem(label=n); i.set_active(n!="New")
        elif kind=="radio": i=Gtk.RadioMenuItem(label=n,group=g); g=g or i; i.set_active(n=="Exit")
        elif kind=="image": i=Gtk.ImageMenuItem(label=n); i.set_image(Gtk.Image.new_from_icon_name("folder",Gtk.IconSize.MENU)); i.set_always_show_image(True)
        elif kind=="box":
            i=Gtk.MenuItem(); b=Gtk.Box(spacing=6); b.add(Gtk.Image.new_from_icon_name("folder",Gtk.IconSize.MENU)); b.add(Gtk.Label(label=n)); i.add(b)
        else: i=Gtk.MenuItem(label=n)
        if kind=="sub" and n in ("Set As Wallpaper","Arrange By"): s=Gtk.Menu(); s.append(Gtk.MenuItem(label="Sub")); s.show_all(); i.set_submenu(s); i.set_sensitive(n!="Arrange By")
        m.append(i)
    m.show_all(); return m
ws=[]
for k,kind in enumerate(("plain","check","radio","image","sub","box")):
    m=menu(kind); w=Gtk.Window(type=Gtk.WindowType.POPUP); w.move(20+130*k,40)
    top=m.get_parent()
    # the menu's own popup window, shown without a grab
    top.move(20+130*k,40); m.show(); top.show(); ws.append((m,top))
def rep():
    for m,t in ws:
        print(m.get_preferred_width(), m.get_allocated_width(), [i.get_toggle_size() if hasattr(i,"get_toggle_size") else "" for i in m.get_children()][:1])
    return False
GLib.timeout_add(300,rep); GLib.timeout_add(3500,Gtk.main_quit); Gtk.main()
