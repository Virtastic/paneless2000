"""Computers Near Me stays right when one of several network cards goes away. Hosted in ment2k-tray.

GVfs keeps the computers that announce themselves (avahi) by name only: a computer seen through two cards, the cable and Wi-Fi, is struck
off as soon as ONE of them goes, and never comes back (gvfsd-dnssd, seen with GVfs 1.60). Its two list keepers are ended then; GVfs starts
them again when somebody looks at the network, and they ask avahi anew. The kernel says when a card goes; nothing is polled."""
import os
import signal
import sys

from gi.repository import Gio, GLib

KEEPERS = ('gvfsd-dnssd', 'gvfsd-network')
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


def end_keepers():
    """End this user's list keepers -> how many"""
    n = 0
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            if os.stat('/proc/' + pid).st_uid == os.getuid() and os.path.basename(os.readlink('/proc/%s/exe' % pid)) in KEEPERS:
                os.kill(int(pid), signal.SIGTERM)
                n += 1
        except OSError:
            pass
    return n


class NearMe:
    def __init__(self):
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
