"""A monitor that is plugged in for the first time gets the background of the others: xfdesktop keeps one for each connector and shows
its own picture on one it does not know (a dock's connector, for example). Runs inside paneless-tray, only when a monitor comes or goes."""
import re
import subprocess

from gi.repository import Gdk, GLib

BASE = '/backdrop/screen0/'
TYPES = {'last-image': 'string', 'image-style': 'int', 'color-style': 'int', 'rgba1': 'double'}


def query():
    out = subprocess.run(['xfconf-query', '-c', 'xfce4-desktop', '-lv'], capture_output=True, text=True, timeout=10).stdout
    have = {}
    for line in out.splitlines():
        m = re.match(re.escape(BASE) + r'monitor(\S+?)/workspace0/(\S+)\s+(.*)', line)
        if m and m.group(2) in TYPES:
            have.setdefault(m.group(1), {})[m.group(2)] = m.group(3).strip()
    return have


class Monitors:
    def __init__(self):
        self.timer = 0
        Gdk.Screen.get_default().connect('monitors-changed', self.changed)
        self.changed()

    def changed(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(700, self.look)            # several signals come for one change

    def look(self):
        self.timer = 0
        d = Gdk.Display.get_default()
        names = [d.get_monitor(i).get_model() for i in range(d.get_n_monitors())]
        try:
            have = query()
            new = [n for n in names if n and 'last-image' not in have.get(n, {})]
            old = next((have[n] for n in names if n and n not in new), None) or next((v for v in have.values() if 'last-image' in v), None)
            for n in new if old else ():
                for prop, value in old.items():
                    args = ['xfconf-query', '-c', 'xfce4-desktop', '-p', '%smonitor%s/workspace0/%s' % (BASE, n, prop), '--create']
                    if prop == 'rgba1':
                        args.append('--force-array')
                    for v in value.strip('[]').split(',') if prop == 'rgba1' else [value]:
                        args += ['-t', TYPES[prop], '-s', v]
                    subprocess.run(args, timeout=10)
        except (OSError, subprocess.SubprocessError) as e:
            print('monitorpaper: %r' % e)
        return False
