"""The taskbar and the desktop come back by themselves, as Windows 2000 starts Explorer again (AutoRestartShell). Hosted in paneless-tray.

xfce4-session only looks after the programs it started itself. Both restart themselves at the first logon ("xfce4-panel -r",
desktop-icon-order) and are nobody's child from then on: one crash and the screen stayed without a taskbar, or black.
The session bus says when a name goes away; nothing is polled."""
import os
import subprocess
import sys
import time

from gi.repository import Gio, GLib

SHELL = {'org.xfce.Panel': 'xfce4-panel', 'org.xfce.xfdesktop': 'xfdesktop'}
WAIT = 4            # seconds: a program that restarts itself is back by then
MOST, SPAN = 5, 120  # no endless loop with a program that dies at once


class Keeper:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.owned, self.timer, self.starts = {}, {}, {n: [] for n in SHELL}
        for n in SHELL:
            Gio.bus_watch_name_on_connection(self.bus, n, Gio.BusNameWatcherFlags.NONE, self.came, self.gone)

    def came(self, _bus, name, owner):
        self.owned[name] = owner
        if name in self.timer:
            GLib.source_remove(self.timer.pop(name))

    def gone(self, _bus, name):
        first = name not in self.owned                  # at logon we may be here before them
        self.owned[name] = None
        if name not in self.timer:
            self.timer[name] = GLib.timeout_add_seconds(45 if first else WAIT, self.check, name)

    def ending(self):
        """True while the user logs off, or if the session cannot be asked: then nothing may be started again."""
        try:
            state = self.bus.call_sync('org.xfce.SessionManager', '/org/xfce/SessionManager', 'org.xfce.Session.Manager', 'GetState', None,
                                       GLib.VariantType('(u)'), Gio.DBusCallFlags.NO_AUTO_START, 2000, None).unpack()[0]
        except GLib.Error:
            return True
        return state > 2                                # 0 starting, 1 idle, 2 checkpoint, 3 and 4 shutting down

    def check(self, name):
        del self.timer[name]
        prog, now = SHELL[name], time.monotonic()
        self.starts[name] = [t for t in self.starts[name] if now - t < SPAN]
        if self.owned[name] or self.ending() or len(self.starts[name]) >= MOST:
            return False
        if subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', 'theme-fixes/desktop-icon-order'], stdout=subprocess.DEVNULL).returncode == 0:
            self.timer[name] = GLib.timeout_add_seconds(WAIT, self.check, name)     # it has stopped the desktop itself and starts it again
            return False
        self.starts[name].append(now)
        print('shellkeep: starting', prog, file=sys.stderr)
        subprocess.Popen(['setsid', '-f', prog], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait()
        self.timer[name] = GLib.timeout_add_seconds(20, self.check, name)           # until it says it is there
        return False
