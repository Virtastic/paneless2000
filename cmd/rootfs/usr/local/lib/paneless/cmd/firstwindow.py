#!/usr/bin/python3 -I
"""START /MIN and /MAX for a program with a window: firstwindow.py min|max PID CLASS minimizes or maximizes the first window that the
process, or one it started, opens.  Says "ready" when it watches; ends with that window, or after 20 seconds."""
import sys

import gi
gi.require_version('Wnck', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Wnck  # noqa: E402

mode, pid, cls = sys.argv[1], int(sys.argv[2]), sys.argv[3].lower()
screen = Wnck.Screen.get_default()
screen.force_update()


def opened(_s, w):
    if w.get_window_type() not in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
        return
    p, mine = w.get_pid(), (w.get_class_group_name() or '').lower() == cls          # handed to a copy that runs already
    for _ in range(12):
        mine = mine or p == pid
        try:
            with open('/proc/%d/stat' % p) as f:
                p = int(f.read().rsplit(')', 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    if mine:
        (w.minimize if mode == 'min' else w.maximize)()
        GLib.timeout_add(300, Gtk.main_quit)


screen.connect('window-opened', opened)
GLib.timeout_add_seconds(20, Gtk.main_quit)
print('ready', flush=True)
Gtk.main()
