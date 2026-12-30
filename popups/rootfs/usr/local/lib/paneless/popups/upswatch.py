"""What the service "Uninterruptible Power Supply" has to say, in every session (hosted in paneless-tray).

The service (libexec/paneless-ups) cannot open windows. It writes /run/paneless-ups/state.json; this file shows its messages as Windows 2000's
Messenger Service does, and shuts down the normal way when the service says so: every program is asked to save first."""
import getpass
import os
import time

from gi.repository import Gio, GLib

import paneless_ups as ups


class Watch:
    def __init__(self, spawn):
        self.spawn, self.box, self.seen, self.going = spawn, None, None, False
        self.mon = Gio.File.new_for_path(ups.STATE).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.mon.connect('changed', self.look)
        self.look()

    def look(self, *_):
        st = ups.state()
        m = st.get('message') or {}
        key = (st.get('pid'), m.get('n'))
        if m.get('n') and key != self.seen and time.time() - m.get('time', 0) < 60:
            self.show(m['text'], m['time'])
        self.seen = key
        if st.get('doing') == 'shutdown' and not self.going:
            self.going = True
            if self.active():
                self.spawn(['paneless-shutdown', '--halt'])
        elif not st.get('doing'):
            self.going = False

    @staticmethod
    def active():
        """Is this the session at the screen? Only that one can ask its programs."""
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            seat = bus.call_sync('org.freedesktop.login1', '/org/freedesktop/login1/seat/seat0', 'org.freedesktop.DBus.Properties', 'Get',
                                 GLib.Variant('(ss)', ('org.freedesktop.login1.Seat', 'ActiveSession')), None,
                                 Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]
            return seat[0] == os.environ.get('XDG_SESSION_ID', seat[0])
        except GLib.Error:
            return True

    def show(self, text, when):
        """One box at a time: a later message takes the place of an unanswered one"""
        import popdlg
        if self.box:
            self.box.destroy()
        t = time.localtime(when)
        stamp = '%d/%d/%d %d:%02d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12, t.tm_min, t.tm_sec, 'AM' if t.tm_hour < 12 else 'PM')
        head = 'Message from %s to %s on %s' % (os.uname().nodename.split('.')[0].upper(), getpass.getuser().upper(), stamp)
        self.box = popdlg.message('Messenger Service ', head + '\n\n' + text, 'other', above=True, on_answer=lambda _w: setattr(self, 'box', None))


def start(spawn):
    return Watch(spawn)
