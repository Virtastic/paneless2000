#!/usr/bin/env python3
"""GTK3 reference sampler: same widgets as gtk4_test.py, rendered with the GTK3 PANELESS theme.
usage: gtk3_test.py [main|menu|dialog]"""
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

MODE = sys.argv[1] if len(sys.argv) > 1 else "main"

win = Gtk.Window(title="PANELESS GTK3 Reference")
win.set_default_size(900, 600)
vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
win.add(vb)
mbar = Gtk.MenuBar()
filem = Gtk.MenuItem(label="File"); menu = Gtk.Menu(); filem.set_submenu(menu)
for n in ("New Window", "Open…", None, "Preferences", "Keyboard Shortcuts", None, "About", "Quit"):
    menu.append(Gtk.SeparatorMenuItem() if n is None else Gtk.MenuItem(label=n))
mbar.append(filem); mbar.append(Gtk.MenuItem(label="Edit")); mbar.append(Gtk.MenuItem(label="Help"))
vb.pack_start(mbar, False, False, 0)

outer = Gtk.Box(spacing=12, margin=10)
vb.pack_start(outer, True, True, 0)
c1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); outer.pack_start(c1, False, False, 0)
row = Gtk.Box(spacing=6)
row.add(Gtk.Button(label="OK")); b = Gtk.Button(label="Disabled"); b.set_sensitive(False); row.add(b)
t = Gtk.ToggleButton(label="Toggled"); t.set_active(True); row.add(t); c1.add(row)
row = Gtk.Box(spacing=6)
s = Gtk.Button(label="Suggested"); s.get_style_context().add_class("suggested-action"); row.add(s)
d = Gtk.Button(label="Destructive"); d.get_style_context().add_class("destructive-action"); row.add(d)
f = Gtk.Button(label="Flat"); f.get_style_context().add_class("flat"); row.add(f); c1.add(row)
lk = Gtk.Box(); lk.get_style_context().add_class("linked")
for n in ("Left", "Mid", "Right"):
    lk.add(Gtk.Button(label=n))
c1.add(lk)
e = Gtk.Entry(); e.set_text("Text entry"); c1.add(e)
e2 = Gtk.Entry(); e2.set_placeholder_text("Placeholder"); e2.set_sensitive(False); c1.add(e2)
sp = Gtk.SpinButton.new_with_range(0, 100, 1); sp.set_value(42); c1.add(sp)
c1.add(Gtk.SearchEntry())
c1.add(Gtk.CheckButton(label="Check unchecked"))
cb = Gtk.CheckButton(label="Check checked"); cb.set_active(True); c1.add(cb)
cbi = Gtk.CheckButton(label="Check inconsistent"); cbi.set_inconsistent(True); c1.add(cbi)
cbd = Gtk.CheckButton(label="Check disabled"); cbd.set_active(True); cbd.set_sensitive(False); c1.add(cbd)
r1 = Gtk.RadioButton(label="Radio one"); c1.add(r1)
r2 = Gtk.RadioButton(label="Radio two", group=r1); c1.add(r2)
sw = Gtk.Box(spacing=6); sw.add(Gtk.Label(label="Switch")); s1 = Gtk.Switch(); s1.set_active(True); sw.add(s1); sw.add(Gtk.Switch()); c1.add(sw)

c2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); outer.pack_start(c2, False, False, 0)
combo = Gtk.ComboBoxText(); [combo.append_text(x) for x in ("ComboBoxText", "Two")]; combo.set_active(0); c2.add(combo)
ce = Gtk.ComboBoxText.new_with_entry(); ce.append_text("Combo entry"); ce.set_active(0); c2.add(ce)
sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); sc.set_value(40); sc.set_draw_value(False); c2.add(sc)
pb = Gtk.ProgressBar(); pb.set_fraction(0.6); c2.add(pb)
pbt = Gtk.ProgressBar(); pbt.set_fraction(0.3); pbt.set_show_text(True); c2.add(pbt)
lb = Gtk.LevelBar(); lb.set_value(0.5); c2.add(lb)
fr = Gtk.Frame(label="Group box"); fb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=6)
fb.add(Gtk.Label(label="Label inside a frame", xalign=0)); fb.add(Gtk.CheckButton(label="Option")); fr.add(fb); c2.add(fr)
nb = Gtk.Notebook()
for n in ("General", "Advanced", "About"):
    pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=8)
    pg.add(Gtk.Label(label=f"{n} tab page", xalign=0)); pg.add(Gtk.Button(label="Apply"))
    nb.append_page(pg, Gtk.Label(label=n))
c2.add(nb)
ss = Gtk.Stack(); ss.add_titled(Gtk.Label(label="x"), "x", "Stack A"); ss.add_titled(Gtk.Label(label="y"), "y", "Stack B")
c2.add(Gtk.StackSwitcher(stack=ss))

c3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); outer.pack_start(c3, True, True, 0)
sw3 = Gtk.ScrolledWindow(); sw3.set_shadow_type(Gtk.ShadowType.IN); sw3.set_size_request(220, 120)
sw3.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.ALWAYS)
lst = Gtk.ListBox()
for i in range(12):
    lst.add(Gtk.Label(label=f"List row {i} with some long text here", xalign=0))
lst.select_row(lst.get_row_at_index(1)); sw3.add(lst); c3.add(sw3)
ls = Gtk.ListStore(str, str)
for i in range(10):
    ls.append([f"Item {i}", "12 KB"])
tv = Gtk.TreeView(model=ls)
for i, ttl in enumerate(("Name", "Size")):
    col = Gtk.TreeViewColumn(ttl, Gtk.CellRendererText(), text=i); col.set_expand(True); tv.append_column(col)
tv.get_selection().select_path(0)
sw4 = Gtk.ScrolledWindow(); sw4.set_shadow_type(Gtk.ShadowType.IN); sw4.set_size_request(220, 110); sw4.add(tv); c3.add(sw4)
tx = Gtk.TextView(); tx.get_buffer().set_text("A multi-line\ntext view.\n" * 4)
sw5 = Gtk.ScrolledWindow(); sw5.set_shadow_type(Gtk.ShadowType.IN); sw5.set_size_request(220, 70); sw5.add(tx); c3.add(sw5)

win.connect("destroy", Gtk.main_quit)
win.show_all()
if MODE == "menu":
    GLib.timeout_add(600, lambda: menu.popup_at_widget(filem, 8, 1, None) or False)  # Gravity SOUTH_WEST/NORTH_WEST
elif MODE == "dialog":
    def show():
        dlg = Gtk.MessageDialog(transient_for=win, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.NONE, text="Save changes?")
        dlg.format_secondary_text("Changes which are not saved will be permanently lost.")
        dlg.add_buttons("Cancel", 1, "Discard", 2, "Save", 3)
        dlg.show_all(); return False
    GLib.timeout_add(600, show)
Gtk.main()
