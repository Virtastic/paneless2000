#!/usr/bin/env python3
"""Stand-in for the installer's window, built like apps/ubuntu_bootstrap/linux/my_application.cc (same commit
as snap rev 589): HdyApplicationWindow, prgname ubuntu_bootstrap, type hint DIALOG, 960x680 not resizable,
title from whitelabel app-name. The content is the matching screenshot of the real installer from qa/install3.
Logs focus and typed keys to /tmp/t/standin.log. Signals: USR1 next page, USR2 opens a separate password dialog.
Page 5 (slides) calls gtk_window_set_deletable(FALSE), as YaruWindow.setClosable does while installing."""
import glob, os, signal, sys, time
import gi
gi.require_version("Gdk", "3.0"); gi.require_version("Gtk", "3.0"); gi.require_version("Handy", "1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Handy
time.sleep(float(os.environ.get("STANDIN_DELAY", "2")))
GLib.set_prgname("ubuntu_bootstrap"); Gdk.set_program_class("Ubuntu_bootstrap")
log = open("/tmp/t/standin.log", "a", buffering=1)
say = lambda *a: print(f"{time.monotonic():.2f}", *a, file=log)
pages = [GdkPixbuf.Pixbuf.new_from_file(p) for p in sorted(glob.glob("/tmp/fd/work/pages%s/*.png" % ("" if os.environ.get("STANDIN_OLD") else "-new")))]
state = {"page": int(os.environ.get("STANDIN_PAGE", "0"))}
title = "Windows 2000 Setup"
try:
    for l in open("/usr/share/desktop-provision/whitelabel.yaml"):
        if l.startswith("app-name:"): title = l.split(":", 1)[1].strip()
except OSError: pass
Handy.init()
w = Handy.ApplicationWindow(title=title)
w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
w.set_default_size(960, 680); w.realize()
if not os.environ.get("STANDIN_FULLSCREEN"): w.set_resizable(False)
else: w.fullscreen()
w.show()
da = Gtk.DrawingArea(); da.set_size_request(960, 680); da.set_can_focus(True)
def draw(_d, cr):
    Gdk.cairo_set_source_pixbuf(cr, pages[state["page"]], 0, 0); cr.paint(); return True
da.connect("draw", draw); da.show(); w.add(da); da.grab_focus()
w.connect("focus-in-event", lambda *a: say("focus-in")); w.connect("focus-out-event", lambda *a: say("focus-out"))
w.connect("key-press-event", lambda _w, e: say("key", Gdk.keyval_name(e.keyval)))
w.connect("map-event", lambda *a: say("map")); w.connect("unmap-event", lambda *a: say("unmap"))
w.connect("destroy", lambda *a: Gtk.main_quit())
def nextp():
    state["page"] = (state["page"] + 1) % len(pages); w.set_deletable(state["page"] != 5); da.queue_draw()
    say("page", state["page"]); return True
def dialog():
    d = Gtk.Window(title="Authenticate"); d.set_type_hint(Gdk.WindowTypeHint.DIALOG); d.set_border_width(12)
    b = Gtk.Box(orientation=1, spacing=8); e = Gtk.Entry(); e.set_visibility(False)
    b.add(Gtk.Label(label="Password for xubuntu:")); b.add(e); b.add(Gtk.Button(label="OK")); d.add(b)
    d.connect("focus-in-event", lambda *a: say("dialog focus-in")); d.connect("key-press-event", lambda _w, k: say("dialog key", Gdk.keyval_name(k.keyval)) and False)
    d.show_all(); d.present(); return True
GLib.unix_signal_add(0, signal.SIGUSR1, nextp); GLib.unix_signal_add(0, signal.SIGUSR2, dialog)
say("start"); Gtk.main(); say("exit")
