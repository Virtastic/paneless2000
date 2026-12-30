#!/usr/bin/env python3
"""clicktest.py MODULE [setup-expression]: run an accessory in-process, activate every menu item and every button of its
main window once and report which ones changed nothing: no window opened, no pixel changed, no menu state changed,
no child process, clipboard unchanged. Runs inside the harness (run.sh cmd). Dialogs that open are closed again with
their Cancel/close response. Items that quit the program are listed, not activated."""
import importlib
import os
import subprocess
import sys

sys.path.insert(0, "/usr/lib/paneless-accessories")
import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio  # noqa: E402
import hashlib  # noqa: E402

events = []
_run = Gtk.Dialog.run


def fake_run(d):
    events.append("dialog '%s'" % (d.get_title() or type(d).__name__))
    d.show_all()
    pump(60)
    if os.environ.get("SHOTS"):
        n = "".join(c if c.isalnum() else "-" for c in (d.get_title() or type(d).__name__))
        shot(d, "/tmp/t/%s-%s.png" % (MOD, n))
    return Gtk.ResponseType.CANCEL


def shot(w, path):
    g = w.get_window()
    if g:
        pb = Gdk.pixbuf_get_from_window(g, 0, 0, g.get_width(), g.get_height())
        if pb:
            pb.savev(path, "png", [], [])


def pump(ms=40):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


Gtk.Dialog.run = fake_run
_popen = subprocess.Popen


class Popen(_popen):
    def __init__(self, a, *r, **k):
        if not isinstance(a, str) and a[0] == "fc-list":            # only reads
            super().__init__(a, *r, **k)
            return
        events.append("process %s" % (a if isinstance(a, str) else " ".join(map(str, a)))[:90])
        super().__init__(["true"], *[], **{})


subprocess.Popen = Popen
Gtk.show_uri_on_window = lambda w, u, t: events.append("uri %s" % u)
Gio.AppInfo.launch_default_for_uri = staticmethod(lambda *a: events.append("uri %s" % a[0]) or True)
Gtk.PrintOperation.run = lambda op, action, parent=None: events.append("print %s" % action.value_nick)
Gtk.print_run_page_setup_dialog = lambda w, page, st: events.append("page setup dialog")
_quit = Gtk.main_quit
Gtk.main_quit = lambda *a: events.append("quit")

MOD = sys.argv[1]
mod = importlib.import_module("w2k." + MOD)
apps = []
_main = Gtk.main
Gtk.main = lambda: None
import gc  # noqa: E402
before = set(map(id, gc.get_objects()))
mod.main([MOD] + sys.argv[3:])
Gtk.main = _main
pump(500)
win = next(w for w in Gtk.Window.list_toplevels() if w.get_visible() and w.get_title())
app = next((o for o in gc.get_objects() if type(o).__module__ == mod.__name__ and getattr(o, "win", None) is win), None)
ns = {"app": app, "win": win, "mod": mod, "pump": pump, "Gtk": Gtk, "shot": shot}
if len(sys.argv) > 2 and sys.argv[2]:
    exec(sys.argv[2], ns)
    pump(200)


def walk(w, f):
    f(w)
    if isinstance(w, Gtk.Container):
        w.forall(lambda c: walk(c, f))


def state():
    g = win.get_window()
    pb = Gdk.pixbuf_get_from_window(g, 0, 0, g.get_width(), g.get_height()) if win.get_visible() else None
    t = (win.get_title() or "").encode()
    tops = sorted("%s/%s" % (type(w).__name__, w.get_title()) for w in Gtk.Window.list_toplevels()
                  if w.get_visible() and w is not win)
    more = repr(ns["extra"]()) if "extra" in ns else ""       # what a setup counts as an effect besides the display
    if more:
        more += repr(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text())
    return hashlib.md5((pb.get_pixels() if pb else b"") + t + repr(tops).encode() + more.encode()).hexdigest(), tops


def menu_items(m, path=""):
    for it in m.get_children():
        if isinstance(it, Gtk.SeparatorMenuItem) or not it.get_visible():
            continue
        lab = label_of(it).replace("_", "")
        sub = it.get_submenu()
        if sub:
            it.emit("select")                       # menus that are filled when they open
            it.emit("deselect")
            for name, item, on in menu_items(sub, path + lab + " > "):
                yield name, item, on and it.get_sensitive()
        else:
            yield path + lab, it, it.get_sensitive()


def label_of(it):
    if it.get_label():
        return it.get_label()
    found = []
    walk(it, lambda w: found.append(w.get_label()) if isinstance(w, Gtk.Label) else None)
    return found[0] if found else ""


def items():
    """The menu items as they are now: some programs replace their menu bar."""
    bars = []
    walk(win, lambda w: bars.append(w) if isinstance(w, Gtk.MenuBar) else None)
    return {name: (it, on) for bar in bars for name, it, on in menu_items(bar)}


dead = 0


def check(name, act):
    global dead
    reset()
    events.clear()
    s0, t0 = state()
    try:
        act()
    except Exception as e:
        events.append("EXCEPTION %r" % e)
    pump(120)
    s1, t1 = state()
    what = list(events)
    if t1 != t0:
        what.append("windows %s" % [t for t in t1 if t not in t0])
    if s1 != s0 and not what:
        what.append("display changed")
    for w in Gtk.Window.list_toplevels():
        if w.get_visible() and w is not win and w.get_title() and w.get_window_type() == Gtk.WindowType.TOPLEVEL \
                and "%s/%s" % (type(w).__name__, w.get_title()) not in t0:
            w.destroy()
    if not what:
        dead += 1
    print("%-9s %-46s %s" % ("ok" if what else "NOTHING", name, "; ".join(what)))


def reset():
    if "reset" in ns:
        ns["reset"]()
        pump(60)


reset()
for name in list(items()):
    reset()
    if name not in items():
        continue
    it, on = items()[name]
    leaf = name.split(" > ")[-1]
    if leaf in ("Exit", "Close") or not name:
        print("%-9s %s" % ("quit", name))
        continue
    if not (on and it.get_sensitive()):
        print("%-9s %s" % ("grey", name))
        continue
    toggle = isinstance(it, Gtk.CheckMenuItem) and it.get_active()
    check(name + (" (was on)" if toggle else ""), it.activate)
    if isinstance(it, Gtk.CheckMenuItem) and not isinstance(it, Gtk.RadioMenuItem):
        it.set_active(toggle)
        pump(60)
    elif leaf == "Full Screen":
        it.activate()                           # and back
        pump(200)
if app is not None and hasattr(app, "click_targets"):
    for name, act in app.click_targets():
        check(name, act)
print("dead: %d" % dead)
sys.stdout.flush()
os._exit(0)
