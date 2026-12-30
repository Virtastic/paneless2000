#!/usr/bin/python3
"""Runs in the harness: what WordPad does with a real Word 97 .doc and a .docx written by LibreOffice."""
import os, subprocess, sys, hashlib
sys.path[:0] = ["/usr/lib/paneless-accessories", "/usr/lib/paneless-wordpad"]
from w2kwordpad import wordpad
wordpad.message = lambda p, t, text, kind="info", buttons=("OK",), default=None: (print("   says:", text), buttons[0])[1]
D = "/tmp/t/office"; env = dict(os.environ, GTK3_MODULES="", HOME="/tmp/lo")
for e, f in (("doc", "doc:MS Word 97"), ("docx", "docx")):
    subprocess.run(["soffice", "--headless", "--convert-to", f, "--outdir", D + "/w97", D + "/a.rtf"], capture_output=True, env=env, timeout=80)
    p = D + "/w97/a." + e; h = hashlib.md5(open(p, "rb").read()).hexdigest(); w = wordpad.WordPad(p)
    t = w.buf.get_slice(w.buf.get_start_iter(), w.buf.get_end_iter(), True); print(e, open(p, "rb").read(4), repr(t[:90]), "kind", getattr(w, "kind", None), "title", w.win.get_title())
    w.buf.insert_at_cursor("Z"); 
