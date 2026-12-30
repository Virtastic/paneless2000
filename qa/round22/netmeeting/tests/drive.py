#!/usr/bin/env python3
"""drive.py NAME [conf arguments]: the real program (w2k.nm.main), which also carries out Python sent to /tmp/nmt-NAME.sock (test machine only).
drive.py NAME -c CODE: sends it and prints the answer. In CODE: a = the App, G = Gtk, done(value)."""
import os, socket, sys, threading, traceback
name = sys.argv[1]
S = "/tmp/nmt-%s.sock" % name
if len(sys.argv) > 3 and sys.argv[2] == "-c":
    s = socket.socket(socket.AF_UNIX); s.connect(S); s.sendall(sys.argv[3].encode()); s.shutdown(1)
    print(b"".join(iter(lambda: s.recv(65536), b"")).decode()); sys.exit()
sys.path.insert(0, "/usr/lib/paneless-accessories")
from w2k.nm import main as M
from gi.repository import GLib
box = {}
old = M.App.begin
def begin(self):
    box["a"] = self
    return old(self)
M.App.begin = begin
if os.environ.get("NMT") == "rds":                                      # Remote Desktop Sharing instead; a = its Service
    from w2k.nm import rds as M
    M.App, M.Gtk = None, __import__("gi.repository.Gtk", fromlist=["x"])
    first = M.Service.__init__
    def init(self, g): box["a"] = self; first(self, g)
    M.Service.__init__ = init
def serve():
    if os.path.exists(S): os.remove(S)
    l = socket.socket(socket.AF_UNIX); l.bind(S); os.chmod(S, 0o777); l.listen(5)
    while True:
        c = l.accept()[0]
        code = b"".join(iter(lambda: c.recv(65536), b"")).decode()
        def run(c=c, code=code):
            g = {"a": box.get("a"), "G": M.Gtk, "M": M, "GLib": GLib}
            try:
                try: r = repr(eval(code, g))
                except SyntaxError: exec(code, g); r = "ok"
            except Exception: r = traceback.format_exc()
            try: c.sendall(r.encode())
            except OSError: pass
            c.close()
            return False
        GLib.idle_add(run)
threading.Thread(target=serve, daemon=True).start()
sys.exit(M.main(["conf"] + sys.argv[2:]))
