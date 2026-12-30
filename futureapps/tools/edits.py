#!/usr/bin/python3
"""Edits to files of other folders, applied to a private copy (argv[1]); mkpatches.sh makes the diffs."""
import sys, os
ROOT = sys.argv[1]
def edit(path, *subs):
    p = os.path.join(ROOT, path); s = open(p).read()
    for a, b in subs:
        assert s.count(a) == 1, (path, s.count(a), a[:70])
        s = s.replace(a, b)
    open(p, "w").write(s)

edit("startmenu/rootfs/usr/local/bin/paneless-startmenu",
 ('''def explicit_ids():
''', '''# futureapps/: the .desktop ids of the image itself (written at build time; "name_*" = a seeded snap).
# Everything else was installed by the owner: it is always listed, under its own name and icon.
STOCK_LIST = "/usr/share/paneless/futureapps/stock-apps.list"
# helpers that PANELESS's own installers (games, Wine) pull in later: never in the menu
HELPER_IDS = {"yad-icon-browser.desktop", "display-im7.q16.desktop", "display-im6.q16.desktop",
              "winetricks.desktop"}
_STOCK = [None]


def added_later(aid):
    """True if this program is not part of the image. False when the list is missing."""
    if _STOCK[0] is None:
        try:
            with open(STOCK_LIST) as f:
                _STOCK[0] = {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
        except OSError:
            _STOCK[0] = set()
    s = _STOCK[0]
    return bool(s) and not (aid in s or aid in HELPER_IDS or aid.startswith("paneless-") or
                            "_" in aid and aid.split("_")[0] + "_*" in s)


def explicit_ids():
'''),
 ('''        a = default_handler(DEFAULT_FOR[key])
        if a:
''', '''        a = default_handler(DEFAULT_FOR[key])
        # Chrome as the default browser is still Chrome: "Internet Explorer" stays Internet Explorer
        if a and not added_later(a.get_id()):
'''),
 ('''    ids, fb = W2K_APPS[key]
    return app_target(ids, fb)
''', '''    ids, fb = W2K_APPS[key]
    return app_target([i for i in ids if not added_later(i)], fb)
'''),
 ('''    if aid in game_engine_ids():
        return ("Games", "Game Engines")
''', '''    if aid in game_engine_ids():
        return ("Games", "Game Engines")
    if added_later(aid):
        # as its installer would have done: the Programs root, games in Games. Never a category name.
        if aid.startswith("chrome-"):
            return ("Chrome Apps",)       # Chrome's own folder for installed web apps, as on Windows
        if aid.startswith("libreoffice-"):
            return ("LibreOffice",)
        if "Game" in cs and not cs & {"Network", "PackageManager", "Development", "Emulator", "Settings"}:
            return ("Games",)             # not Steam, Lutris, Godot or an emulator: those are programs
        return ()
'''),
 ('''        if aid in taken or aid in seen or aid in HIDDEN_IDS:
            continue
''', '''        new = added_later(aid)
        if aid in seen or not new and (aid in taken or aid in HIDDEN_IDS):
            continue
'''),
 ('''        if exe in HIDDEN_EXES or a.get_name() in ("Internet Explorer", "Outlook Express"):
''', '''        if not new and (exe in HIDDEN_EXES or a.get_name() in ("Internet Explorer", "Outlook Express")):
'''),
 ('''        name = win2k_name(a.get_name())
''', '''        name = a.get_name() if new else win2k_name(a.get_name())
'''),
 ('''        if img is None and e.icons and e.icons != [None]:
''', '''        if img is None and appicon is not None and isinstance(e.icons, Gio.Icon):
            surf = appicon.surface(e.icons, size, scale_factor())
            if surf is not None:
                img = Gtk.Image.new_from_surface(surf)
            elif isinstance(e.icons, Gio.FileIcon):    # its picture is gone: a plain program icon, not a broken one
                img = Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.MENU)
        if img is None and e.icons and e.icons != [None]:
'''),
 ('''APP_ID = "org.paneless.StartMenu"
''', '''try:
    import paneless_appicon as appicon      # futureapps/: a program's own icon, crisp at 16 and 32 px
except ImportError:
    appicon = None

APP_ID = "org.paneless.StartMenu"
'''))

# Qt 6 reads Xft.antialias itself and 1 overrides the per-size fontconfig rules: smooth Tahoma at 1x
edit("fonts/rootfs/usr/local/bin/paneless-hidpi", ("\nXft.antialias: 1\n", "\nXft.antialias: -1\n"))

# programs that still use GTK stock buttons (Chromium: "gtk-open")
edit("filedlg/rootfs/usr/local/lib/paneless/filedlg/paneless-filedlg",
 ("""        r.accept_label = a.accept_label
""", """        # Chrome and Electron still hand over GTK's old stock names ("gtk-open") as the button text
        stock = {'gtk-open': '_Open', 'gtk-save': '_Save', 'gtk-save-as': '_Save', 'gtk-ok': 'OK', 'gtk-apply': '_Apply',
                 'gtk-add': '_Add', 'gtk-yes': '_Yes'}
        r.accept_label = stock.get(a.accept_label, a.accept_label)
        if r.accept_label and r.accept_label.startswith('gtk-'):
            r.accept_label = None
"""))

# header bars that keep GTK4's own caption (Flatpak): black text on every caption button, however deep the label sits
edit("gtk4/theme/gtk-4.0/gtk-paneless.css",
 ("""headerbar button:disabled > label,
headerbar button:disabled > image {
  color: @disabled_font; }
""", """headerbar menubutton > button label,
headerbar menubutton.flat > button label,
headerbar splitbutton > button label,
headerbar splitbutton.flat > button label,
headerbar button:not(.titlebutton) box label {
  color: @button_text_color; }
headerbar button:disabled label,
headerbar menubutton > button:disabled label,
headerbar menubutton.flat > button:disabled label,
headerbar splitbutton > button:disabled label,
headerbar splitbutton.flat > button:disabled label,
headerbar button:not(.titlebutton):disabled box label,
headerbar button:disabled > label,
headerbar button:disabled > image {
  color: @disabled_font; }
"""))

edit("build.sh", ('''mkdir -p "$STAGE/pkginstall" && cp -a "$HERE/pkginstall/rootfs" "$STAGE/pkginstall/"
''', '''mkdir -p "$STAGE/pkginstall" && cp -a "$HERE/pkginstall/rootfs" "$STAGE/pkginstall/"
mkdir -p "$STAGE/futureapps" && cp -a "$HERE/futureapps/rootfs" "$STAGE/futureapps/"
'''))
edit("chroot-setup.sh", ('''log "cleanup"
apt-get "${APT[@]}" autoremove -y -qq >/dev/null
''', '''log "futureapps: programs installed later (Qt, GTK3/4, Electron, Flatpak) follow the Win2K look by themselves"
# after every theme, icon, font and Wine step above. ~10 MB download, ~31 MB installed
apt-get "${APT[@]}" install -y -qq --no-install-recommends qt5ct qt6ct qt5-xdgdesktopportal-platformtheme \\
  qt6-xdgdesktopportal-platformtheme >/dev/null || echo "  !! futureapps: Qt platform theme packages missing"
cp -a "$S/futureapps/rootfs/." /
FA=/usr/local/lib/paneless/futureapps
chmod 755 $FA/flatpak-share $FA/prune-icons $FA/stock-list
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o $FA/libpaneless-apps3.so $FA/paneless-apps3.c -ldl || true   # prebuilt .so shipped
  gcc -shared -fPIC -O2 -Wall -o $FA/gio/libpanelessapps4.so $FA/paneless-apps4.c -ldl || true
fi
glib-compile-schemas /usr/share/glib-2.0/schemas
$FA/prune-icons || echo "  !! futureapps: prune-icons failed"   # Chrome, VLC, Spotify... keep their own icons
for t in Win2K Idk2k; do gtk-update-icon-cache -f -t -q /usr/share/icons/$t || true; done
$FA/flatpak-share || echo "  !! futureapps: flatpak-share failed"   # theme + font rules that Flatpak programs may read

log "cleanup"
apt-get "${APT[@]}" autoremove -y -qq >/dev/null
# the Start menu treats every launcher that is not in this list as installed by the owner
/usr/local/lib/paneless/futureapps/stock-list > /tmp/stock-apps.list && [ "$(grep -c desktop /tmp/stock-apps.list)" -gt 20 ] \\
  && install -m644 /tmp/stock-apps.list /usr/share/paneless/futureapps/stock-apps.list
rm -f /tmp/stock-apps.list
'''))
