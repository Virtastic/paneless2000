"""Explorer: finds menu items that are clickable but do nothing, then uses Format and Copy To Folder."""
import faulthandler, os, subprocess, sys
faulthandler.enable()
faulthandler.dump_traceback_later(45, exit=True)
sys.path.insert(0, "/usr/lib/paneless-explorer")
os.chdir("/tmp")
import explorer as ex
from gi.repository import Gio, GLib, Gtk
ns = ex.ns
npass = nfail = 0


def check(name, ok, info=""):
    global npass, nfail
    npass, nfail = npass + bool(ok), nfail + (not ok)
    print("ok  " if ok else "FAIL", name, info, flush=True)


def spin(sec=0.5, until=None):
    c = GLib.MainContext.default()
    end = GLib.get_monotonic_time() + sec * 1e6
    while GLib.get_monotonic_time() < end and not (until and until()):
        if not c.iteration(False):
            GLib.usleep(4000)


dead, seen, real_mi = [], [], ex.ExplorerWindow._mi


def mi(self, menu, label, cb=None, *a, **kw):
    w = real_mi(self, menu, label, cb, *a, **kw)
    seen.append((label, w.get_sensitive()))
    if cb is None and w.get_sensitive() and kw.get("radio_group") is None:
        dead.append(label)
    return w


ex.ExplorerWindow._mi = mi
base = os.path.expanduser("~/My Documents/exp test")
os.makedirs(base + "/target", exist_ok=True)
open(base + "/one.txt", "w").write("one\r\n")

app = ex.ExplorerApp()
app.register(None)
ran = []
app.run_cmd = lambda argv, *a, **k: ran.append(argv)
app.open_window(GLib.filename_to_uri(base, None))
spin(2)
win = [w for w in app.get_windows() if isinstance(w, ex.ExplorerWindow)][0]
for place in (None, ns.MYCOMPUTER, "trash:///", ns.CONTROLPANEL):
    if place:
        win.navigate(place)
        spin(1)
    for item in [None] + win.view.items[:12]:
        if item is not None:
            win.view.select_uri(item.uri)
        m = Gtk.Menu()
        try:
            for f in (win._fill_file, win._fill_edit, win._fill_view, win._fill_tools, win._fill_help, win._fill_favorites):
                f(m)
            win._item_menu(None, item)
        except Exception as e:                                       # noqa: BLE001
            check("menus of %s / %s" % (place, item and item.name), False, repr(e))
        spin(0.05)
dead = sorted(set(d for d in dead if d != "Cancel"))
check("no clickable menu item without an action (%d items looked at)" % len(seen), not dead, dead)
check("History can be used after going somewhere", ("_History", True) in seen)

# Format
win.navigate(ns.MYCOMPUTER)
spin(1)
menu, fmt = Gtk.Menu(), []
ex.ExplorerWindow._mi = lambda self, m, label, cb=None, *a, **kw: (fmt.append(cb) if label.startswith("F_ormat") else None,
                                                                   real_mi(self, m, label, cb, *a, **kw))[1]
win._item_menu(None, [i for i in win.view.items if i.kind == "drive"][0])
ex.ExplorerWindow._mi = real_mi
fmt[0]()
check("Format opens Disk Management", ran[-1] == ["diskmgmt"], ran[-1])

# Copy To Folder
win.navigate(GLib.filename_to_uri(base, None))
spin(1)
win.view.select_uri(GLib.filename_to_uri(base + "/one.txt", None))
spin(0.3)
sys.path.append("/usr/local/lib/paneless/filedlg")
from paneless_filedlg import browse


def pick():
    d = [w for w in Gtk.Window.list_toplevels() if isinstance(w, browse.BrowseDialog)]
    if not d:
        return True
    subprocess.run(["import", "-window", "root", "/tmp/t/ex-browse.png"], check=False) if os.path.exists("/usr/bin/import") else None
    check("Copy To shows the Windows 2000 Browse for Folder box", d[0].get_title() == "Browse for Folder")
    d[0]._sel(GLib.filename_to_uri(base + "/target", None))
    d[0].on_ok()
    return False


GLib.timeout_add(700, pick)
win.copy_to()
spin(2, lambda: os.path.exists(base + "/target/one.txt"))
check("Copy To copied the file", os.path.exists(base + "/target/one.txt") and os.path.exists(base + "/one.txt"))

print("%d passed %d failed" % (npass, nfail))
sys.stdout.flush()
os._exit(0)
