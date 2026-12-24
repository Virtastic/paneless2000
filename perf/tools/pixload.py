#!/usr/bin/python3
"""Cost of one gdk-pixbuf image load (gdk-pixbuf 2.44 decodes through glycin's sandboxed helper process)."""
import os, sys, time, glob
import gi; gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
files = sorted(glob.glob("/usr/share/icons/Win2K/16x16/places/*.png") + glob.glob("/usr/share/icons/Win2K/*/*/*.png"))[:N]
def cpu(): return time.process_time() * 1000
def t(name, fn):
    r = []
    for f in files:
        c = cpu(); w = time.monotonic(); fn(f); r.append((cpu() - c, (time.monotonic() - w) * 1000))
    first = r[0]; r = sorted(r[1:])
    print("%-28s first cpu %6.1f wall %6.1f | rest n=%d cpu med %6.2f max %6.1f | wall med %6.2f | total cpu %7.1f" % (
        name, first[0], first[1], len(r), r[len(r)//2][0], r[-1][0], sorted(x[1] for x in r)[len(r)//2], sum(x[0] for x in r) + first[0]))
t("new_from_file", GdkPixbuf.Pixbuf.new_from_file)
t("new_from_stream", lambda f: GdkPixbuf.Pixbuf.new_from_stream(Gio.File.new_for_path(f).read(None), None))
t("new_from_stream_at_scale", lambda f: GdkPixbuf.Pixbuf.new_from_stream_at_scale(Gio.File.new_for_path(f).read(None), 16, 16, True, None))
