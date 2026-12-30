#!/usr/bin/python3
"""Regenerate shell2/patches/*.diff from the sibling folders (never edits them)."""
import os, subprocess, shutil, tempfile, sys
ROOT = sys.argv[1]
OUT = os.path.join(ROOT, 'shell2', 'patches')
os.makedirs(OUT, exist_ok=True)


def patch(name, edits):
    """edits: {relpath: [(old, new), ...]}"""
    tmp = tempfile.mkdtemp()
    diffs = []
    for rel, reps in edits.items():
        src = os.path.join(ROOT, rel)
        s = open(src).read()
        for a, b in reps:
            if a not in s:
                raise SystemExit('%s: anchor not found in %s:\n%s' % (name, rel, a[:200]))
            s = s.replace(a, b, 1)
        dst = os.path.join(tmp, 'b', rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'w').write(s)
        q = (lambda x: '"%s"' % x) if ' ' in rel else (lambda x: x)
        r = subprocess.run(['diff', '-u', '--label', q('a/' + rel), '--label', q('b/' + rel), src, dst],
                           capture_output=True, text=True)
        diffs.append(r.stdout)
    open(os.path.join(OUT, name), 'w').write(''.join(diffs))
    shutil.rmtree(tmp)
    # self-check: applies cleanly
    r = subprocess.run(['patch', '-p1', '--dry-run', '-s', '-d', ROOT, '-i', os.path.join(OUT, name)],
                       capture_output=True, text=True)
    print(name, 'OK' if r.returncode == 0 else 'FAIL ' + r.stdout + r.stderr)


SM = 'startmenu/rootfs/usr/local/bin/paneless-startmenu'
patch('startmenu.diff', {
    SM: [
        ('''        "authentic_icons": "true",
    },
}''', '''        "authentic_icons": "true",
        # shell2/ Taskbar and Start Menu Properties (paneless-taskbar-props)
        "small_icons": "false",
        "personalized_menus": "false",
        "show_favorites": "false",
        "expand_control_panel": "false",
        "expand_my_documents": "false",
        "expand_network": "false",
        "expand_printers": "false",
        "scroll_programs": "false",
    },
}'''),
        ('''PREFER = {
    "update": [["paneless-windowsupdate"]],''', '''PREFER = {
    "update": [["paneless-windowsupdate"]],
    # shell2/: Search Assistant + Taskbar and Start Menu Properties
    "search": [["paneless-search"]],
    "taskbar": [["paneless-taskbar-props"]],'''),
        ('''def documents_children():
    docs = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or HOME
    kids = [Item("_My Documents", ["folder-documents", "user-home"],
                 Target(func=lambda: open_path(docs)), mnemonic=True)]''', '''def folder_children(path, limit=200):
    """Win2K 'Expand ...': a folder shown as a cascading menu (folders first, A-Z)."""
    kids = []
    try:
        names = sorted(os.listdir(path), key=lambda n: GLib.utf8_casefold(n, -1))
    except OSError:
        return kids
    for n in names[:limit]:
        if n.startswith("."):
            continue
        p = os.path.join(path, n)
        if os.path.isdir(p):
            kids.append(Folder(n.replace("_", "__"), ["folder"],
                               builder=lambda p=p: folder_children(p, limit)))
        elif n.endswith(".desktop"):
            a = Gio.DesktopAppInfo.new_from_filename(p)
            if a is not None and not a.get_nodisplay():
                kids.append(Item(a.get_display_name().replace("_", "__"),
                                 [a.get_icon().to_string() if a.get_icon() else "application-x-executable"],
                                 Target(app=a)))
        else:
            ct = Gio.content_type_guess(n, None)[0]
            icon = Gio.content_type_get_icon(ct).get_names()[0] if ct else "text-x-generic"
            kids.append(Item(n.replace("_", "__"), [icon], Target(func=lambda p=p: open_path(p))))
    kids.sort(key=sort_key)
    return kids


def favorites_children():
    """Start > Favorites: the user's bookmarks (GTK bookmarks file, as in Explorer)."""
    kids = []
    try:
        with open(os.path.join(GLib.get_user_config_dir(), "gtk-3.0", "bookmarks")) as f:
            for line in f:
                uri, _, name = line.strip().partition(" ")
                if uri:
                    gf = Gio.File.new_for_uri(uri)
                    kids.append(Item((name or gf.get_basename() or uri).replace("_", "__"),
                                     ["folder"], Target(uri=uri)))
    except OSError:
        pass
    return kids or [Item("(Empty)", [None], sensitive=False)]


def documents_children():
    docs = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or HOME
    if CONF.getboolean("expand_my_documents", False):
        kids = [Folder("_My Documents", ["folder-documents", "user-home"], mnemonic=True,
                       builder=lambda: folder_children(docs))]
    else:
        kids = [Item("_My Documents", ["folder-documents", "user-home"],
                     Target(func=lambda: open_path(docs)), mnemonic=True)]'''),
        ('''        it = w2k_item(key, label, icons, mnemonic=True)
        if it:
            kids.append(it)
    return kids


def search_children():''', '''        it = w2k_item(key, label, icons, mnemonic=True)
        expand = {"control": ("expand_control_panel", "/usr/share/paneless/Control Panel"),
                  "printers": ("expand_printers", None), "network": ("expand_network", None)}.get(key)
        if it and expand and CONF.getboolean(expand[0], False):
            if expand[1]:
                it = Folder(label, icons, mnemonic=True, builder=lambda d=expand[1]: folder_children(d))
            else:
                # Printers / Network and Dial-up Connections: the folder opens in a submenu
                # holding its single 'open' item (no per-printer/connection enumeration yet)
                it = Folder(label, icons, [it], mnemonic=True)
        if it:
            kids.append(it)
    return kids


def search_children():'''),
        ('''    top.append(programs)
    top.append(Folder("_Documents",''', '''    top.append(programs)
    if CONF.getboolean("show_favorites", False):
        top.append(Folder("F_avorites", ["folder-favorites", "user-bookmarks", "folder"], mnemonic=True,
                          builder=favorites_children))
    top.append(Folder("_Documents",'''),
        ('''        if main:
            ctx.add_class("paneless-main")''', '''        if main:
            ctx.add_class("paneless-main")
            if CONF.getboolean("small_icons", False):
                ctx.add_class("paneless-small")     # Win2K "Show small icons in Start menu"'''),
        ('''                str(e.icons[0]).startswith("bundled:") and \\''',
         '''                large and str(e.icons[0]).startswith("bundled:") and \\'''),
        ('''        self.fill(self.menu, build_start(self.programs), large=True)''',
         '''        self.fill(self.menu, build_start(self.programs),
                  large=not CONF.getboolean("small_icons", False))'''),
        ('''                         ("rebuild", lambda *_: setattr(self.sm, "dirty", True)),''',
         '''                         ("rebuild", lambda *_: self._reload()),'''),
        ('''class App(Gtk.Application):
    def __init__(self):''', '''class App(Gtk.Application):
    def _reload(self):
        """'rebuild' action: re-read startmenu.conf (Taskbar and Start Menu Properties wrote it)."""
        global CONF
        CONF = load_config()
        if self.sm is not None:
            self.sm.dirty = True

    def __init__(self):'''),
    ],
    'startmenu/rootfs/usr/share/paneless/startmenu/startmenu.css': [
        ('''menu.paneless-main > menuitem {
  min-height: 32px; }            /* large-icon Start menu: 32px rows */''', '''menu.paneless-main > menuitem {
  min-height: 32px; }            /* large-icon Start menu: 32px rows */
/* "Show small icons in Start menu": no banner, 20px rows like the cascading menus */
menu.paneless-main.paneless-small {
  padding-left: 3px;
  background-image: none; }
menu.paneless-main.paneless-small > menuitem {
  min-height: 20px; }'''),
    ],
    'startmenu/rootfs/etc/paneless/startmenu.conf': [
        ('''show_admin_tools = false''', '''show_admin_tools = false
# --- Taskbar and Start Menu Properties (paneless-taskbar-props writes these per user) ---
# General tab
small_icons = false
personalized_menus = false
# Advanced tab > Start Menu Settings
show_favorites = false
expand_control_panel = false
expand_my_documents = false
expand_network = false
expand_printers = false
scroll_programs = false'''),
    ],
})

patch('everyday.diff', {
    'everyday/rootfs/usr/local/bin/paneless-everyday-setup': [
        ('ks "<Super>f"  "catfish"                       # Search for Files or Folders',
         'ks "<Super>f"  "paneless-search"                 # Search for Files or Folders (shell2/)'),
    ],
})

CP = 'apps/rootfs/usr/share/paneless/Control Panel/'
patch('apps.diff', {
    CP + 'folders.desktop': [('Exec=thunar-settings', 'Exec=paneless-folderoptions')],
    CP + '.paneless-folder.json': [('''      "icon": "paneless-folder-options",
      "exec": "thunar-settings"''', '''      "icon": "paneless-folder-options",
      "exec": "paneless-folderoptions"''')],
    'apps/tools/gen_control_panel.py': [("'paneless-folder-options', 'thunar-settings'),",
                                         "'paneless-folder-options', 'paneless-folderoptions'),")],
})

EX = 'explorer/rootfs/usr/lib/paneless-explorer/explorer.py'
patch('explorer.diff', {
    EX: [
        ('''    def _folder_options(self):
        dlg = Gtk.Dialog(title='Folder Options', transient_for=self, modal=True)''', '''    def _folder_options(self):
        # shell2/: the full Win2K Folder Options (General/View/File Types/Offline Files)
        import shutil, subprocess
        if shutil.which('paneless-folderoptions'):
            subprocess.Popen(['paneless-folderoptions'], start_new_session=True)
            return
        dlg = Gtk.Dialog(title='Folder Options', transient_for=self, modal=True)'''),
        ('''    def open_with_file(self, gf, ct, parent):
        """Win2K 'Open With' dialog (Choose the program you want to use to open this file)."""''', '''    def open_with_file(self, gf, ct, parent):
        """Win2K 'Open With' dialog (Choose the program you want to use to open this file)."""
        import shutil, subprocess
        if gf.get_path() and shutil.which('paneless-openwith'):    # shell2/
            subprocess.Popen(['paneless-openwith', gf.get_path()], start_new_session=True)
            return'''),
    ],
})
