#!/usr/bin/env python3
"""keys.py ctrl+a | Escape | clip: a key through XTest (as if the program itself had got it), or the text of the clipboard"""
import ctypes, sys
if sys.argv[1] == "clip":
    import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gdk
    print(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or ""); sys.exit()
X, T = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXtst.so.6")
X.XOpenDisplay.restype = ctypes.c_void_p; d = ctypes.c_void_p(X.XOpenDisplay(None)); X.XStringToKeysym.restype = ctypes.c_ulong
k = [X.XKeysymToKeycode(d, ctypes.c_ulong(X.XStringToKeysym({"ctrl": "Control_L"}.get(x, x).encode()))) for x in sys.argv[1].split("+")]
for c in k: T.XTestFakeKeyEvent(d, c, 1, 0)
for c in reversed(k): T.XTestFakeKeyEvent(d, c, 0, 0)
X.XSync(d, 0)
