"""PANELESS: the taskbar clock follows the time zone at once, as in Windows 2000.
The panel's clock reads the system's zone only once, when the panel starts. So this names the zone to it (its own "timezone"
setting) when the system's zone changes, and at the start when an older name is still there."""
import os
import subprocess

from gi.repository import Gio, GLib

ZONES = "/usr/share/zoneinfo/"


def zone():
    path = os.path.realpath("/etc/localtime")
    return path[len(ZONES):] if path.startswith(ZONES) else ""


def xfconf(*args):
    try:
        return subprocess.run(["xfconf-query", "-c", "xfce4-panel", *args], capture_output=True, text=True, timeout=10,
                              env=dict(os.environ, LC_ALL="C")).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def name_zone(always):
    new = zone()
    if not new:
        return
    rows = dict(line.split(None, 1) for line in xfconf("-lv").splitlines() if len(line.split(None, 1)) == 2)
    for prop, value in rows.items():
        if value.strip() == "clock" and prop.startswith("/plugins/plugin-") and prop.count("/") == 2:
            old = rows.get(prop + "/timezone", "").strip()
            if old != new and (old or always):
                xfconf("-p", prop + "/timezone", "--create", "-t", "string", "-s", new)


class ClockZone:
    def __init__(self):
        self.last, self.timer = zone(), 0
        name_zone(False)
        self.mon = Gio.File.new_for_path("/etc/localtime").monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.mon.connect("changed", self.changed)

    def changed(self, *_a):
        if not self.timer:                                          # the link is replaced in several steps
            self.timer = GLib.timeout_add(300, self.apply)

    def apply(self):
        self.timer = 0
        if zone() != self.last:
            self.last = zone()
            name_zone(True)
        return False
