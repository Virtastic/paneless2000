"""Fax Service Management (faxadmin.dll): the fax devices, what they do and in which order they are used, and how much the event log gets.

What stands in the lists comes from the settings that everybody may read and from the running service; a change goes through the
administrator's helper, which asks for the password every time.  The property pages are windows of paneless-cpl2 (faxadmin.py there)."""
import json
import subprocess
import sys
import threading

from gi.repository import Gio, GLib

import mmc
import w2kui

sys.path.append('/usr/lib/paneless/cpl2')
import faxcore  # noqa: E402
import tapi  # noqa: E402

TITLE = 'Fax Service Management'
HELPER = '/usr/local/libexec/paneless-telephony-helper'
HELP = TITLE + '\n\nSets how this computer sends and receives faxes: the fax devices and the detail of the event log.'
DEVICES, LOGGING = 'Set a fax device to send or receive faxes or change its TSID and CSID.', 'Change the logging levels for fax events.'
LEVELS = ('None', 'Minimum', 'Medium', 'Maximum')
CATEGORIES = (('in', 'Inbound'), ('init', 'Initialization/Termination'), ('out', 'Outbound'), ('unknown', 'Unknown'))
STATE = {'sending': 'Sending', 'receiving': 'Receiving', 'ringing': 'Ringing', 'idle': 'Available', 'listening': 'Available', 'offline': 'Offline', 'lent': 'Unavailable'}


def change(win, jobs, done):
    """the helper in a thread; a closed password question says nothing"""
    def run():
        try:
            p = subprocess.run(['pkexec', HELPER], input=json.dumps({'do': 'many', 'jobs': jobs}), capture_output=True, text=True)
            rc, err = p.returncode, p.stderr.strip()
        except OSError as e:
            rc, err = 1, str(e)

        def end():
            if rc and rc not in (126, 127):
                w2kui.msgbox(win, err or 'Access is denied.', TITLE, 'error')
            done()
            return False
        GLib.idle_add(end)
    threading.Thread(target=run, daemon=True).start()


def pages(args, done):
    def wait():
        subprocess.run(['paneless-cpl2', 'faxadmin'] + args)
        GLib.idle_add(lambda: done() and False)
    threading.Thread(target=wait, daemon=True).start()


class RootView(mmc.ListView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 130), ('Description', 420)])
        self.set_rows([(c.icon, [c.title, c.desc], c) for c in node.children()])

    def activate(self, payload):
        if payload:
            self.win.select_node(payload)

    def has_properties(self):
        return True

    def scope_properties(self):
        pages(['service'], lambda: None)

    def properties(self):
        self.scope_properties()

    def can_properties(self):
        return True


class DevicesView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Device Name', 190), ('TSID', 100), ('CSID', 100), ('Send', 45), ('Receive', 55), ('Device Status', 100), ('Send Priority', 80)], sortable=False)
        self.states, self.alive = {}, True
        self.sub = faxcore.on_change(lambda _w: self.ask_states())
        self.mon = Gio.File.new_for_path('/etc/paneless').monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.mon.connect('changed', lambda *_: self.refresh())
        self.refresh()
        self.ask_states()

    def destroy(self):
        self.alive = False
        self.mon.cancel()
        faxcore.bus().signal_unsubscribe(self.sub)
        super().destroy()

    def ask_states(self):
        """a service that does not run is not started for this: its devices are idle"""
        if not faxcore.running():
            self.states = {}
            return self.show_rows()

        def got(con, res):
            try:
                self.states = {d['id']: d['state'] for d in json.loads(con.call_finish(res).unpack()[0])['devices']}
            except GLib.Error:
                return
            if self.alive:
                self.show_rows()
        faxcore.bus().call(faxcore.NAME, faxcore.PATH, faxcore.NAME, 'Look', None, None, Gio.DBusCallFlags.NO_AUTO_START, 8000, None, got)

    def refresh(self):
        if self.alive:
            conf = faxcore.settings()['devices']
            ms = [m for m in tapi.modems() if m['dev'] and (m['classes'] is None or m['classes'])]
            self.devs = sorted(((m, dict(faxcore.DEVICE, **conf.get(m['id'], {}))) for m in ms), key=lambda x: x[1]['priority'] or 99)
            self.show_rows()

    def show_rows(self):
        had = self.selected()
        yes = lambda v: 'Yes' if v else 'No'                                      # noqa: E731
        self.set_rows([('faxdev', [m['name'], d['tsid'], d['csid'], yes(d['send']), yes(d['receive']), STATE.get(self.states.get(m['id'], 'idle'), 'Unknown'), str(n + 1)], (m, d))
                       for n, (m, d) in enumerate(self.devs)])
        for r in self.store:
            if had and r[len(self.columns) + 1][0]['id'] == had[0]['id']:
                self.select(r)
        if self.win.view is self:
            self.win.update_ui()

    def busy(self):
        return self.states.get(self.selected()[0]['id']) in ('sending', 'receiving', 'ringing')

    def put(self, jobs):
        if self.busy():
            w2kui.msgbox(self.win, 'Could not change settings for this device because it is in use.  Please try again when the device is idle.', TITLE, 'error')
        else:
            change(self.win, jobs, self.refresh)

    def turn(self, what):
        m, d = self.selected()
        self.put([{'do': 'device', 'id': m['id'], 'set': {what: not d[what]}}])

    def move(self, step):
        n = [m['id'] for m, _d in self.devs].index(self.selected()[0]['id'])
        ids = [m['id'] for m, _d in self.devs]
        ids[n], ids[n + step] = ids[n + step], ids[n]
        self.put([{'do': 'device', 'id': i, 'set': {'priority': k + 1}} for k, i in enumerate(ids)])

    def place(self):
        s = self.selected()
        return (-1, 0) if s is None else ([m['id'] for m, _d in self.devs].index(s[0]['id']), len(self.devs))

    def actions(self):
        s = self.selected()
        if s is None:
            return []
        n, count = self.place()
        tick = lambda on: 'check-on' if on else 'check'                               # noqa: E731
        return [('S_end', lambda *_: self.turn('send'), True, tick(s[1]['send'])), ('Recei_ve', lambda *_: self.turn('receive'), True, tick(s[1]['receive'])), mmc.SEP,
                ('Raise Priority', lambda: self.move(-1), n > 0), ('Lower Priority', lambda: self.move(1), n < count - 1)]

    def toolbar(self):
        return [('faxup', 'Raise the send priority of this device.', lambda: self.move(-1), lambda: self.place()[0] > 0),
                ('faxdown', 'Lower the send priority of this device.', lambda: self.move(1), lambda: 0 <= self.place()[0] < self.place()[1] - 1)]

    def has_properties(self):
        return self.selected() is not None

    def can_properties(self):
        return self.selected() is not None

    def properties(self):
        pages(['device', self.selected()[0]['id']], self.refresh)

    def activate(self, *_):
        self.properties()


class LoggingView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Category', 200), ('Level of detail', 140)])
        self.refresh()

    def refresh(self):
        had = self.selected()
        self.log = faxcore.settings()['log']
        self.set_rows([('faxlog', [t, LEVELS[self.log[k]]], k) for k, t in CATEGORIES])
        for r in self.store:
            if had and r[len(self.columns) + 1] == had:
                self.select(r)
        if self.win.view is self:
            self.win.update_ui()

    def level(self, n):
        k = self.selected()
        if n != self.log[k]:
            change(self.win, [{'do': 'fax', 'set': {'log': dict(self.log, **{k: n})}}], self.refresh)

    def actions(self):
        k = self.selected()
        if k is None:
            return []
        return [('Level of _detail', [(t, lambda n=n: self.level(n), True, 'radio-on' if self.log[k] == n else 'radio') for n, t in enumerate(LEVELS)], True)]


def make_node():
    return mmc.Node('Fax Service on Local Computer', 'faxserv', view=RootView, help_text=HELP, children=[
        mmc.Node('Devices', 'faxdev', view=DevicesView, children=[], desc=DEVICES, help_text=HELP),
        mmc.Node('Logging', 'faxlog', view=LoggingView, children=[], desc=LOGGING, help_text=HELP)])
