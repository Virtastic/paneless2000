"""Computers Near Me stays right when one of several network cards goes away. Hosted in paneless-tray.

GVfs keeps the computers that announce themselves (avahi) by name only: a computer seen through two cards, the cable and Wi-Fi, is struck
off as soon as ONE of them goes, and never comes back (gvfsd-dnssd, seen with GVfs 1.60). Its list keepers are ended then; GVfs starts
them again when somebody looks at the network, and they ask avahi anew. The kernel says when a card goes; nothing is polled.

Newer Windows computers do not announce themselves that way but answer WS-Discovery (wsdd, Ubuntu's own). GVfs knows it, but would hold up
My Network Places until wsdd is ready, 1 to 9 seconds, and give it up for good after 10. So its setting is "disabled" at first; when somebody
looks at the network the search is started beside it, and "merged" lets the computers appear in the open window. In private networks only."""
import ipaddress
import json
import os
import signal
import subprocess
import sys

from gi.repository import Gio, GLib

KEEPERS = ('gvfsd-dnssd', 'gvfsd-wsdd', 'gvfsd-network')
WAIT = 4                    # seconds: avahi has taken the card off its list by then


def cards():
    """The network cards that are in use, without the computer's own loop"""
    out = set()
    for n in os.listdir('/sys/class/net'):
        try:
            with open('/sys/class/net/%s/operstate' % n) as f:
                if n != 'lo' and f.read().strip() in ('up', 'unknown'):
                    out.add(n)
        except OSError:
            pass
    return out


def end_keepers(names=KEEPERS):
    """End this user's list keepers -> how many"""
    n = 0
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            if os.stat('/proc/' + pid).st_uid == os.getuid() and os.path.basename(os.readlink('/proc/%s/exe' % pid)) in names:
                os.kill(int(pid), signal.SIGTERM)
                n += 1
        except OSError:
            pass
    return n


def private():
    """Is every network this computer is in a private one? Nothing is asked for in a public one."""
    try:
        r = subprocess.run(['ip', '-j', '-4', 'address', 'show', 'up', 'scope', 'global'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
        own = [ipaddress.ip_address(a['local']) for x in json.loads(r.stdout or '[]') for a in x.get('addr_info', []) if a.get('local')]
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return bool(own) and all(a.is_private for a in own)


class Newer:
    """the computers found with WS-Discovery, added to GVfs' list once the search runs"""
    LOOKED, FOUND = 'org.gtk.vfs.mountpoint_dnssd', 'org.gtk.vfs.mountpoint_wsdd'       # GVfs' list keepers on the session bus

    def __init__(self):
        self.tries, self.busy, self.set = 0, False, None
        src = Gio.SettingsSchemaSource.get_default()
        if not os.path.exists('/usr/bin/wsdd') or not src or not src.lookup('org.gnome.system.wsdd', True):
            return
        self.set = Gio.Settings.new('org.gnome.system.wsdd')
        self.mode('disabled')
        Gio.bus_watch_name(Gio.BusType.SESSION, self.LOOKED, 0, lambda *a: self.looked(), None)
        Gio.bus_watch_name(Gio.BusType.SESSION, self.FOUND, 0, None, lambda *a: self.mode('disabled'))

    def mode(self, m):
        if self.set.get_string('display-mode') != m:
            self.set.set_string('display-mode', m)

    def looked(self):
        self.tries = 0
        GLib.timeout_add(500, self.start)

    def start(self):
        if not self.busy and private():
            self.busy = True
            self.tries += 1
            f = Gio.File.new_for_uri('wsdd:///')
            f.mount_enclosing_volume(Gio.MountMountFlags.NONE, None, None, self.done)
        return False

    def done(self, f, r):
        self.busy = False
        try:
            f.mount_enclosing_volume_finish(r)
        except GLib.Error as e:
            if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.ALREADY_MOUNTED):
                end_keepers(('gvfsd-wsdd',))                      # its wsdd was not ready within 10 seconds: once more from the start
                if self.tries < 3:
                    GLib.timeout_add_seconds(2, self.start)
                return
        self.mode('merged')


class NearMe:
    def __init__(self):
        self.newer = Newer()
        self.have, self.timer = cards(), 0
        self.monitor = Gio.NetworkMonitor.get_default()
        self.monitor.connect('network-changed', self.changed)

    def changed(self, *_a):
        now = cards()
        gone, self.have = self.have - now, now
        if gone and now and not self.timer:
            self.timer = GLib.timeout_add_seconds(WAIT, self.renew)

    def renew(self):
        self.timer = 0
        n = end_keepers()
        if n:
            print('nearme: a network card went away, %d list keepers ended' % n, file=sys.stderr)
        return False
