#!/usr/bin/python3
"""Runs in the harness: a WordPad document with fonts, bullets, tabs and a picture, saved as .rtf and .doc, opened by LibreOffice and
back; and a document that LibreOffice wrote, opened in WordPad."""
import os, shutil, subprocess, sys, time
sys.path[:0] = ["/usr/lib/paneless-accessories", "/usr/lib/paneless-wordpad"]
from w2kwordpad import wordpad
from w2k import filetools
from w2k.common import Gtk
from gi.repository import GdkPixbuf
D = "/tmp/t/office"; shutil.rmtree(D, True); os.makedirs(D)
wordpad.message = lambda p, t, text, kind="info", buttons=("OK",), default=None: (print("   asked:", text), "Yes" if len(buttons) > 1 else "OK")[1]
ans = []; filetools.file_dialog = lambda *a, **k: filetools.Answer(*ans.pop(0), {})
w = wordpad.WordPad(); b = w.buf
b.insert_at_cursor("Heading é €\nfirst\nsecond\ncol1\tcol2\n"); w.set_para_fmt(1, 2, bullet=True, li=720, fi=-720)
b.select_range(b.get_iter_at_line(0), b.get_iter_at_line(1)); getattr(w, "toggle_bold", lambda: None)(); b.place_cursor(b.get_end_iter())
pb = GdkPixbuf.Pixbuf.new_from_file("/tmp/t/pic.png"); w.insert_picture(pb)
for i, e in ((0, "doc"), (0, "rtf")):
    ans.append((D + "/a." + e, i if e == "doc" else 1)); w.save_as()
print(subprocess.run("file %s/*" % D, shell=True, capture_output=True, text=True).stdout)
env = dict(os.environ, GTK3_MODULES="", HOME="/tmp/lo"); os.makedirs("/tmp/lo", exist_ok=True)
for e in ("doc", "rtf"):
    r = subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", D + "/pdf-" + e, D + "/a." + e], capture_output=True, text=True, env=env, timeout=80); print(e, (r.stdout + r.stderr).strip()[-160:])
subprocess.run(["soffice", "--headless", "--convert-to", "rtf", "--outdir", D + "/back", D + "/a.doc"], capture_output=True, env=env, timeout=80)
w2 = wordpad.WordPad(D + "/back/a.rtf"); t = w2.buf.get_slice(w2.buf.get_start_iter(), w2.buf.get_end_iter(), True); print("LibreOffice RTF in WordPad:", repr(t), "pictures", t.count("\ufffc"))
