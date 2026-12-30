"""System Shutdown (winlogon.exe 1300): another computer has ordered this one to shut down (libexec/paneless-remote-shutdown).

The time runs down in every session; when it is over, the session at the screen shuts down the normal way, so every program is asked to save first."""
import json
import os
import sys
import time

from gi.repository import Gio, GLib, Gtk

FILE = '/run/paneless-shutdown/order.json'


class Watch:
    def __init__(self, spawn):
        self.spawn, self.box, self.order, self.tick = spawn, None, None, 0
        self.mon = Gio.File.new_for_path(FILE).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.mon.connect('changed', lambda *_: self.look())
        self.look()

    def look(self):
        try:
            with open(FILE, encoding='utf-8') as f:
                order = json.load(f) if os.fstat(f.fileno()).st_uid == 0 else None
        except (OSError, ValueError):
            order = None
        if order == self.order:
            return
        self.order = order
        if self.box:
            self.box.destroy()
            self.box = None
        if self.tick:
            GLib.source_remove(self.tick)
            self.tick = 0
        if order and order['at'] > time.time() - 5:
            self.show()
            self.tick = GLib.timeout_add(500, self.count)

    def show(self):
        if '/usr/lib/paneless/cpl2' not in sys.path:
            sys.path.append('/usr/lib/paneless/cpl2')
        import w2kdlg
        d = self.box = w2kdlg.dialog(None, 'winlogon', 1300)
        p, o = d.page, self.order
        p.text(1306, 'This system is shutting down. Please save all work in progress and log off. Any unsaved changes will be lost. '
                     'This shutdown was initiated by %s.' % (o['user'] if '\\' in o['user'] else '%s\\%s' % (os.uname().nodename.split('.')[0].upper(), o['user'])))
        p.text(1305, 'The computer will be restarted.' if o['restart'] else '')
        for w in p.get_children():
            if isinstance(w, Gtk.Image):
                w.set_from_icon_name('dialog-warning', Gtk.IconSize.DND)
        d.set_modal(False)
        d.set_keep_above(True)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.connect('delete-event', lambda *_: True)                              # it stays, as Winlogon's own does
        d.connect('response', lambda w, _r: w.stop_emission_by_name('response'))
        self.count()
        d.show_all()

    def count(self):
        left = max(0, int(self.order['at'] - time.time() + .5))
        if self.box:
            self.box.page.text(1303, '%02d:%02d:%02d' % (left // 3600, left // 60 % 60, left % 60))
        if left:
            return True
        self.tick = 0
        order, box, self.box = self.order, self.box, None
        if box:
            box.destroy()
        if not order['force']:
            import upswatch
            if upswatch.Watch.active():
                self.spawn(['paneless-shutdown', '--reboot' if order['restart'] else '--halt'])
        return False


def start(spawn):
    return Watch(spawn)
