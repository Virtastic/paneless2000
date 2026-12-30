#!/usr/bin/env python3
"""Source edits behind helpbtn/patches (run on a copy of the project tree by mkpatches.sh)."""
import os, sys
os.chdir(sys.argv[1])


def sub(p, old, new):
    s = open(p).read()
    assert s.count(old) == 1, (p, old)
    open(p, 'w').write(s.replace(old, new))


IMP = ("try:\n    import paneless_helpbtn   # Win2K \"?\" caption button + What's This? (helpbtn/)\n"
       "except ImportError:\n    paneless_helpbtn = None\n")
FN = 'lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))\n'
ON = "if paneless_helpbtn:\n{i}    paneless_helpbtn.enable({w})   # Win2K: \"? X\"\n"


def after_fn(p, ind, conn, w):
    line = ind + conn + FN
    sub(p, line, line + ind + ON.format(i=ind, w=w))


# apps/paneless-cpl Sheet: every property sheet (apps + cpl2 applets, shell2 Taskbar / Folder Options)
p = 'apps/rootfs/usr/local/bin/paneless-cpl'
sub(p, "from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Pango  # noqa: E402\n",
    "from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Pango  # noqa: E402\n" + IMP)
after_fn(p, "        ", "self.connect('realize', ", "self")

# cpl2 template sub-dialogs: "?" exactly when the Win2K DIALOG resource has DS_CONTEXTHELP (0x2000)
p = 'cpl2/rootfs/usr/lib/paneless/cpl2/w2kdlg.py'
sub(p, "from gi.repository import GObject  # noqa: E402\n",
    "from gi.repository import GObject  # noqa: E402\n" + IMP + '''

def has_context_help(module, dlg_id):
    """DS_CONTEXTHELP in the Win2K dialog template's style: the caption gets "?"."""
    try:
        with open(os.path.join(SHARE, 'dlg', module, 'DIALOG_%s.txt' % dlg_id), encoding='utf-8', errors='replace') as f:
            for line in f:
                m = _HEAD.match(line)
                if m:
                    return bool(int(m.group(5), 16) & 0x2000)
    except OSError:
        pass
    return False
''')
sub(p, "    d.connect('realize', " + FN + "    d.page = page\n",
    "    d.connect('realize', " + FN + "    if paneless_helpbtn and has_context_help(module, dlg_id):\n"
    "        paneless_helpbtn.enable(d)   # Win2K: \"? X\"\n    d.page = page\n")

# Run dialog
p = 'startmenu/rootfs/usr/local/bin/paneless-startmenu'
sub(p, "from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402\n",
    "from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402\n" + IMP)
after_fn(p, "        ", 'self.connect("realize", ', "self")

# Drive Properties
p = 'branding/rootfs/usr/local/bin/paneless-drive-properties'
sub(p, "from gi.repository import Gdk, Gtk  # noqa: E402\n", "from gi.repository import Gdk, Gtk  # noqa: E402\n" + IMP)
after_fn(p, "    ", 'win.connect("realize", ', "win")

# Explorer file/folder Properties
p = 'explorer/rootfs/usr/lib/paneless-explorer/props.py'
sub(p, "from gi.repository import Gtk, Gdk, Gio, GLib\n", "from gi.repository import Gtk, Gdk, Gio, GLib\n" + IMP)
after_fn(p, "        ", "self.connect('realize', ", "self")

# marco button layout: "appmenu" = the "?" slot (hidden unless a window asks for it)
p = 'rootfs/usr/share/glib-2.0/schemas/90_paneless.gschema.override'
sub(p, "[org.mate.Marco.general]\n", "[org.mate.Marco.general]\nbutton-layout='menu:appmenu,minimize,maximize,close'\n")
