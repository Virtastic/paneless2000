#!/usr/bin/env python3
"""GTK4 / libadwaita widget sampler for visually testing the PANELESS gtk-4.0 theme.

usage: gtk4_test.py [main|menu|popover|alert|message|prefs|dropdown|plain]
  main     AdwApplicationWindow + AdwToolbarView + AdwHeaderBar with most widgets
  menu     same, with the primary (hamburger) PopoverMenu opened
  popover  same, with a GtkPopover opened from a button
  dropdown same, with the GtkDropDown list opened
  alert    AdwAlertDialog presented over the main window
  message  AdwMessageDialog (deprecated API still used by apps) over the main window
  prefs    AdwPreferencesWindow/Dialog with groups, rows, switches
  plain    a plain GtkWindow (no libadwaita) with the same widgets + GtkHeaderBar
"""
import sys
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gio

MODE = sys.argv[1] if len(sys.argv) > 1 else "main"
DUMP = "--dump" in sys.argv


def dump(w, depth=0, out=None):
    """Print the CSS node tree (css name, classes, allocated size) of a widget subtree."""
    aw, ah = w.get_width(), w.get_height()
    mh = w.measure(Gtk.Orientation.VERTICAL, -1)[0] if w.get_visible() else 0
    mw = w.measure(Gtk.Orientation.HORIZONTAL, -1)[0] if w.get_visible() else 0
    print("  " * depth + w.get_css_name() + "".join("." + c for c in w.get_css_classes())
          + f"  [{type(w).__name__} {aw}x{ah} min {mw}x{mh} valign={w.get_valign().value_nick}]", flush=True)
    c = w.get_first_child()
    while c is not None:
        dump(c, depth + 1)
        c = c.get_next_sibling()


def widgets_box(with_adw=True):
    outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
        outer.set_property(m, 10)

    # ---- column 1: buttons, entries, checks, radios
    c1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    outer.append(c1)
    row = Gtk.Box(spacing=6)
    row.append(Gtk.Button(label="OK"))
    ok = row.get_first_child(); ok.set_tooltip_text("Closes the dialog and saves changes"); b = Gtk.Button(label="Disabled"); b.set_sensitive(False); row.append(b)
    t = Gtk.ToggleButton(label="Toggled"); t.set_active(True); row.append(t)
    c1.append(row)
    row = Gtk.Box(spacing=6)
    s = Gtk.Button(label="Suggested"); s.add_css_class("suggested-action"); row.append(s)
    d = Gtk.Button(label="Destructive"); d.add_css_class("destructive-action"); row.append(d)
    f = Gtk.Button(label="Flat"); f.add_css_class("flat"); row.append(f)
    c1.append(row)
    row = Gtk.Box(spacing=6)
    p = Gtk.Button(label="Pill"); p.add_css_class("pill"); row.append(p)
    ib = Gtk.Button.new_from_icon_name("document-open-symbolic"); row.append(ib)
    if with_adw:
        bc = Gtk.Button(); bc.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label="Add")); row.append(bc)
    mb = Gtk.MenuButton(label="Menu"); row.append(mb)
    c1.append(row)
    lk = Gtk.Box(spacing=0); lk.add_css_class("linked")
    for n in ("Left", "Mid", "Right"):
        lk.append(Gtk.Button(label=n))
    c1.append(lk)
    e = Gtk.Entry(); e.set_text("Text entry"); c1.append(e)
    e2 = Gtk.Entry(); e2.set_placeholder_text("Placeholder"); e2.set_sensitive(False); c1.append(e2)
    sp = Gtk.SpinButton.new_with_range(0, 100, 1); sp.set_value(42); c1.append(sp)
    se = Gtk.SearchEntry(); c1.append(se)
    pe = Gtk.PasswordEntry(); pe.set_show_peek_icon(True); c1.append(pe)
    c1.append(Gtk.CheckButton(label="Check unchecked"))
    cb = Gtk.CheckButton(label="Check checked"); cb.set_active(True); c1.append(cb)
    cbi = Gtk.CheckButton(label="Check inconsistent"); cbi.set_inconsistent(True); c1.append(cbi)
    cbd = Gtk.CheckButton(label="Check disabled"); cbd.set_active(True); cbd.set_sensitive(False); c1.append(cbd)
    r1 = Gtk.CheckButton(label="Radio one"); r1.set_active(True); c1.append(r1)
    r2 = Gtk.CheckButton(label="Radio two"); r2.set_group(r1); c1.append(r2)
    sw = Gtk.Box(spacing=6); sw.append(Gtk.Label(label="Switch")); s1 = Gtk.Switch(); s1.set_active(True); sw.append(s1); sw.append(Gtk.Switch())
    c1.append(sw)

    # ---- column 2: combo, dropdown, scale, progress, frame, notebook
    c2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    outer.append(c2)
    dd = Gtk.DropDown.new_from_strings(["Dropdown item", "Second", "Third"])
    c2.append(dd)
    combo = Gtk.ComboBoxText(); [combo.append_text(x) for x in ("ComboBoxText", "Two")]; combo.set_active(0)
    c2.append(combo)
    ce = Gtk.ComboBoxText.new_with_entry(); ce.append_text("Combo entry"); ce.set_active(0); c2.append(ce)
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); sc.set_value(40); sc.set_draw_value(False); c2.append(sc)
    pb = Gtk.ProgressBar(); pb.set_fraction(0.6); c2.append(pb)
    pbt = Gtk.ProgressBar(); pbt.set_fraction(0.3); pbt.set_show_text(True); c2.append(pbt)
    lb = Gtk.LevelBar(); lb.set_value(0.5); c2.append(lb)
    fr = Gtk.Frame(label="Group box"); fb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
        fb.set_property(m, 6)
    fb.append(Gtk.Label(label="Label inside a frame", xalign=0))
    fb.append(Gtk.CheckButton(label="Option"))
    fr.set_child(fb); c2.append(fr)
    nb = Gtk.Notebook()
    for n in ("General", "Advanced", "About"):
        pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
            pg.set_property(m, 8)
        pg.append(Gtk.Label(label=f"{n} tab page", xalign=0))
        pg.append(Gtk.Button(label="Apply"))
        nb.append_page(pg, Gtk.Label(label=n))
    c2.append(nb)
    if with_adw:
        sw2 = Adw.ViewStack(); sw2.add_titled(Gtk.Label(label="a"), "a", "View A"); sw2.add_titled(Gtk.Label(label="b"), "b", "View B")
        vsw = Adw.ViewSwitcher(stack=sw2, policy=Adw.ViewSwitcherPolicy.WIDE); c2.append(vsw)
    ss = Gtk.Stack(); ss.add_titled(Gtk.Label(label="x"), "x", "Stack A"); ss.add_titled(Gtk.Label(label="y"), "y", "Stack B")
    c2.append(Gtk.StackSwitcher(stack=ss))

    # ---- column 3: list, text view, scrollbars
    c3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    outer.append(c3)
    sw3 = Gtk.ScrolledWindow(); sw3.set_has_frame(True); sw3.set_size_request(220, 120)
    sw3.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.ALWAYS)
    lst = Gtk.ListBox()
    for i in range(12):
        lst.append(Gtk.Label(label=f"List row {i} with some long text here", xalign=0))
    lst.select_row(lst.get_row_at_index(1))
    sw3.set_child(lst); c3.append(sw3)
    # column view
    store = Gio.ListStore.new(Gtk.StringObject)
    for i in range(10):
        store.append(Gtk.StringObject.new(f"Item {i}"))
    sel = Gtk.SingleSelection.new(store)
    cv = Gtk.ColumnView.new(sel)
    for title in ("Name", "Size"):
        fac = Gtk.SignalListItemFactory()
        fac.connect("setup", lambda f, li: li.set_child(Gtk.Label(xalign=0)))
        fac.connect("bind", lambda f, li, t=title: li.get_child().set_label(li.get_item().get_string() if t == "Name" else "12 KB"))
        col = Gtk.ColumnViewColumn.new(title, fac); col.set_expand(True); cv.append_column(col)
    sw4 = Gtk.ScrolledWindow(); sw4.set_has_frame(True); sw4.set_size_request(220, 110); sw4.set_child(cv)
    c3.append(sw4)
    tv = Gtk.TextView(); tv.get_buffer().set_text("A multi-line\ntext view.\n" * 4)
    sw5 = Gtk.ScrolledWindow(); sw5.set_has_frame(True); sw5.set_size_request(220, 70); sw5.set_child(tv); c3.append(sw5)
    if with_adw:
        bl = Gtk.ListBox(); bl.add_css_class("boxed-list"); bl.set_selection_mode(Gtk.SelectionMode.NONE)
        ar = Adw.ActionRow(title="Boxed list row", subtitle="AdwActionRow"); ar.add_suffix(Gtk.Switch(valign=Gtk.Align.CENTER)); bl.append(ar)
        er = Adw.EntryRow(title="Entry row"); bl.append(er)
        cr = Adw.ComboRow(title="Combo row", model=Gtk.StringList.new(["One", "Two"])); bl.append(cr)
        c3.append(bl)
    return outer, mb, dd


def build_menu():
    m = Gio.Menu()
    s1 = Gio.Menu(); s1.append("New Window", "app.new"); s1.append("Open…", "app.open"); m.append_section(None, s1)
    s2 = Gio.Menu(); s2.append("Preferences", "app.prefs"); s2.append("Keyboard Shortcuts", "app.keys")
    sub = Gio.Menu(); sub.append("Sub item", "app.sub"); s2.append_submenu("More", sub)
    s2.append("Disabled item", "app.disabled_nonexistent")
    m.append_section(None, s2)
    s3 = Gio.Menu(); s3.append("About", "app.about"); s3.append("Quit", "app.quit"); m.append_section(None, s3)
    return m


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id="org.paneless.Gtk4Test", flags=Gio.ApplicationFlags.NON_UNIQUE)
        for a in ("new", "open", "prefs", "keys", "about", "quit", "sub"):
            act = Gio.SimpleAction.new(a, None); self.add_action(act)

    def do_activate(self):
        if "--dark" in sys.argv:
            Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        if MODE == "plain":
            return self.plain()
        if MODE == "prefs":
            return self.prefs()
        if MODE == "extras":
            return self.extras()
        if MODE == "filechooser":
            dlg = Gtk.FileChooserDialog(title="Open File", action=Gtk.FileChooserAction.OPEN)
            dlg.add_buttons("_Cancel", Gtk.ResponseType.CANCEL, "_Open", Gtk.ResponseType.ACCEPT)
            dlg.set_default_response(Gtk.ResponseType.ACCEPT)
            dlg.set_application(self)
            dlg.set_default_size(700, 420)
            dlg.present()
            if DUMP:
                GLib.timeout_add(2500, lambda: dump(dlg) or False)
            return
        win = Adw.ApplicationWindow(application=self, title="PANELESS GTK4 Test")
        win.set_default_size(900, 640)
        tbv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        hb.set_title_widget(Adw.WindowTitle(title="PANELESS GTK4 Test", subtitle="libadwaita"))
        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=build_menu())
        hb.pack_end(menu_btn)
        hb.pack_start(Gtk.Button(icon_name="list-add-symbolic"))
        if "--up" in sys.argv:
            tbv.add_bottom_bar(hb2 := Gtk.ActionBar()); upb = Gtk.MenuButton(label="Up", menu_model=build_menu(), direction=Gtk.ArrowType.UP); hb2.pack_start(upb); menu_btn = upb
        tbv.add_top_bar(hb)
        content, mb, dd = widgets_box(True)
        pop = Gtk.Popover(); pb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
            pb.set_property(m, 6)
        pb.append(Gtk.Label(label="A GtkPopover")); pb.append(Gtk.Entry()); pb.append(Gtk.Button(label="Go"))
        pop.set_child(pb); mb.set_popover(pop)
        tbv.set_content(content)
        win.set_content(tbv)
        win.present()
        if DUMP:
            def _d():
                for t in Gtk.Window.list_toplevels():
                    if t.get_mapped():
                        dump(t)
                return False
            GLib.timeout_add(1800, _d)
        if MODE == "menu":
            GLib.timeout_add(600, lambda: menu_btn.popup() or False)
        elif MODE == "popover":
            GLib.timeout_add(600, lambda: mb.popup() or False)
        elif MODE == "dropdown":
            GLib.timeout_add(600, lambda: dd.activate() or False)
        elif MODE == "alert":
            def show():
                dlg = Adw.AlertDialog(heading="Save changes?", body="Changes which are not saved will be permanently lost.")
                dlg.add_response("cancel", "Cancel"); dlg.add_response("discard", "Discard"); dlg.add_response("save", "Save")
                dlg.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
                dlg.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
                dlg.set_default_response("save")
                dlg.present(win)
                return False
            GLib.timeout_add(600, show)
        elif MODE == "message":
            def show2():
                dlg = Adw.MessageDialog(transient_for=win, title="DeleteDlg", heading="Delete file?", body="The file “report.txt” will be deleted.")
                dlg.add_response("cancel", "Cancel"); dlg.add_response("delete", "Delete")
                dlg.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
                dlg.present()
                return False
            GLib.timeout_add(600, show2)

    def prefs(self):
        win = Adw.PreferencesWindow(application=self, title="Preferences")
        win.set_default_size(640, 560)
        page = Adw.PreferencesPage(title="General", icon_name="preferences-system-symbolic")
        g = Adw.PreferencesGroup(title="Appearance", description="Group description text")
        r = Adw.SwitchRow(title="Dark mode", subtitle="Windows 2000 had none"); g.add(r)
        r2 = Adw.ActionRow(title="Action row", subtitle="With a button"); r2.add_suffix(Gtk.Button(label="Change", valign=Gtk.Align.CENTER)); g.add(r2)
        r3 = Adw.ComboRow(title="Combo row", model=Gtk.StringList.new(["Tahoma", "Verdana"])); g.add(r3)
        r4 = Adw.SpinRow.new_with_range(0, 10, 1); r4.set_title("Spin row"); g.add(r4)
        page.add(g)
        g2 = Adw.PreferencesGroup(title="Behaviour")
        er = Adw.EntryRow(title="Name"); g2.add(er)
        ex = Adw.ExpanderRow(title="Expander row", subtitle="Expanded"); ex.add_row(Adw.ActionRow(title="Nested row")); ex.set_expanded(True); g2.add(ex)
        cr = Adw.ActionRow(title="Check row"); ck = Gtk.CheckButton(); ck.set_active(True); cr.add_prefix(ck); cr.set_activatable_widget(ck); g2.add(cr)
        page.add(g2)
        win.add(page)
        page2 = Adw.PreferencesPage(title="Advanced", icon_name="applications-engineering-symbolic"); win.add(page2)
        win.present()

    def extras(self):
        win = Adw.ApplicationWindow(application=self, title="Extras")
        win.set_default_size(760, 520)
        tbv = Adw.ToolbarView()
        hb = Adw.HeaderBar(); tbv.add_top_bar(hb)
        tabview = Adw.TabView()
        for n in ("Document 1", "Document 2"):
            pg = tabview.append(Gtk.Label(label=n)); pg.set_title(n)
        tabbar = Adw.TabBar(view=tabview); tbv.add_top_bar(tabbar)
        banner = Adw.Banner(title="Banner: an update is available", button_label="Restart", revealed=True)
        tbv.add_top_bar(banner)
        split = Adw.NavigationSplitView()
        side = Gtk.ListBox(); side.add_css_class("navigation-sidebar")
        for n in ("Disk Usage", "Folders", "Devices"):
            side.append(Gtk.Label(label=n, xalign=0))
        side.select_row(side.get_row_at_index(0))
        split.set_sidebar(Adw.NavigationPage(title="Sidebar", child=side))
        overlay = Adw.ToastOverlay()
        sp = Adw.StatusPage(title="No Results", description="Try a different search", icon_name="system-search-symbolic")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); box.append(sp)
        av = Adw.Avatar(size=32, text="Ment User", show_initials=True); box.append(av)
        sp2 = Adw.Spinner(); box.append(sp2)
        overlay.set_child(box)
        overlay.add_toast(Adw.Toast(title="File moved to trash", button_label="Undo", timeout=0))
        split.set_content(Adw.NavigationPage(title="Content", child=overlay))
        tbv.set_content(split)
        bottom = Gtk.ActionBar(); bottom.pack_start(Gtk.Label(label="Action bar")); bottom.pack_end(Gtk.Button(label="Apply")); tbv.add_bottom_bar(bottom)
        win.set_content(tbv)
        win.present()

    def plain(self):
        win = Gtk.ApplicationWindow(application=self, title="Plain GTK4 window")
        win.set_default_size(900, 600)
        hb = Gtk.HeaderBar(); win.set_titlebar(hb)
        content, mb, dd = widgets_box(False)
        mbar_model = Gio.Menu()
        mbar_model.append_submenu("File", build_menu())
        mbar_model.append_submenu("Edit", build_menu())
        mbar_model.append_submenu("Help", build_menu())
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        vb.append(Gtk.PopoverMenuBar.new_from_model(mbar_model))
        vb.append(content)
        sb = Gtk.Label(label="Statusbar text", xalign=0); sb.add_css_class("statusbar"); vb.append(sb)
        win.set_child(vb)
        win.present()


if __name__ == "__main__":
    App().run([sys.argv[0]])
