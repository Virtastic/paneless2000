#!/usr/bin/env python3
"""Runs the real Windows Update window and obeys words written to /tmp/t/go (one page or method name per line), so every
view can be photographed. Started by mock-run inside the harness; never installed."""
import os, sys
L = os.environ['WT_LIB']; sys.path.insert(0, L)
import app
from gi.repository import GLib
GO = '/tmp/t/go'
def poll(a):
    if os.path.exists(GO):
        s = open(GO).read().split('\n'); os.unlink(GO)
        for w in filter(None, s):
            try:
                exec(w, {'a': a, 'app': app, 'GLib': GLib})
            except Exception as e:
                import traceback; traceback.print_exc()
    return True
class D(app.App):
    def do_command_line(self, cl):
        r = app.App.do_command_line(self, cl); GLib.timeout_add(80, poll, self); return r
GLib.set_prgname('paneless-windowsupdate')
sys.exit(D().run(sys.argv))
