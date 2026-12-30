"""The boxes of the Messenger service, in every session (hosted in paneless-tray).

The service (libexec/paneless-messenger) says who a message is for; this file is told only the messages of its own user.  While the service does not run,
nothing is open and nothing happens."""
import json
import socket
import sys
import time

from gi.repository import Gio, GLib

sys.path.append('/usr/lib/paneless')
import w2kmsg  # noqa: E402

WAITING = 20                                                                    # boxes at most; more are not kept


class Watch:
    def __init__(self):
        self.s = self.box = None
        self.rest, self.queue = b'', []
        self.mon = Gio.File.new_for_path(w2kmsg.SOCKET).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.mon.connect('changed', lambda *_: GLib.timeout_add(500, self.join))
        self.join()

    def join(self):
        if self.s is None:
            s = socket.socket(socket.AF_UNIX)
            try:
                s.connect(w2kmsg.SOCKET)
                s.sendall(b'{"do": "watch"}\n')
            except OSError:
                return False
            s.setblocking(False)
            self.s, self.rest = s, b''
            GLib.io_add_watch(s.fileno(), GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.came)
        return False

    def came(self, *_):
        try:
            d = self.s.recv(65536)
        except BlockingIOError:
            return True
        except OSError:
            d = b''
        if not d:                                                               # the service has stopped
            self.s.close()
            self.s = None
            return False
        *lines, self.rest = (self.rest + d).split(b'\n')
        for l in lines:
            try:
                m = json.loads(l)
                if len(self.queue) < WAITING:
                    self.queue.append(m)
            except ValueError:
                continue
        self.show()
        return True

    def show(self):
        """one box after the other, in the order they came"""
        if self.box or not self.queue:
            return
        import popdlg
        m = self.queue.pop(0)
        t = time.localtime(m['time'])
        stamp = '%d/%d/%d %d:%02d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12, t.tm_min, t.tm_sec, 'AM' if t.tm_hour < 12 else 'PM')
        who = m['from'] if m['address'].startswith('127.') else '%s (%s)' % (m['from'], m['address'])       # the name is what the sender says, the address is not

        def closed(_what):
            self.box = None
            GLib.idle_add(self.show)
        self.box = popdlg.message('Messenger Service ', 'Message from %s to %s on %s' % (who, m['to'], stamp), 'other', above=True, on_answer=closed,
                                  said=m['text'])


def start():
    return Watch()
