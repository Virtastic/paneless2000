"""Services snap-in (services.msc) backed by systemd."""
import time

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

import diskops  # noqa: E402
import mmc  # noqa: E402
import procnames  # noqa: E402
import svcnames  # noqa: E402
import systemd  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

HELP = ('Services\n\nStarts, stops and configures the services on this computer. '
        'Startup type Automatic: the service starts with Windows. Manual: a user or another '
        'service can start it. Disabled: it cannot be started. Changes ask for the password of '
        'an administrator.')

COLUMNS = [('Name', 232), ('Description', 180), ('Status', 52), ('Startup Type', 75),
           ('Log On As', 80)]


# Stopping one of these ends the session or the computer's own control of it: Stop is grey, as for RPC in Windows
CRITICAL = ('dbus.service', 'dbus-broker.service', 'systemd-logind.service', 'lightdm.service', 'display-manager.service',
            'systemd-journald.service', 'systemd-udevd.service', 'polkit.service')


def critical(unit):
    return unit in CRITICAL or unit.startswith(('user@', 'user-runtime-dir@'))


def stops_too(unit):
    """What else has to stop: active units that need this one, and the sockets and timers that would start it again."""
    out, todo = [], [unit]
    while todo:
        p = systemd.unit_props(todo.pop())
        for k in ('RequiredBy', 'RequisiteOf', 'BoundBy', 'ConsistsOf', 'TriggeredBy'):
            for u in p.get(k) or []:
                if u != unit and u not in out and systemd.unit_props(u).get('ActiveState') in ('active', 'activating', 'reloading'):
                    out.append(u)
                    todo.append(u)
    return out


class ServicesView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, COLUMNS)
        self.store.set_sort_column_id(1, Gtk.SortType.ASCENDING)
        self.tv.get_column(0).set_sort_indicator(True)
        self.svc_state = {}
        self.refresh()

    def refresh(self):
        w2kui.bg(systemd.list_services, self._loaded)

    def _loaded(self, svcs):
        if isinstance(svcs, Exception):
            w2kui.msgbox(self.win, 'The service list could not be read:\n%s'
                         % svcs, 'Services', 'error')
            return
        sel = self.selected()
        unit = sel.unit if sel else None
        self.set_rows([('services', [s.display, s.description, s.status, s.startup, s.logon], s)
                       for s in svcs])
        if unit:
            for row in self.store:
                if row[-2].unit == unit:
                    self.tv.get_selection().select_iter(row.iter)
                    GLib.idle_add(lambda p=row.path: self.tv.scroll_to_cell(p, None, False, 0, 0) and False)
                    break
        self.win.update_ui()

    def _state(self, s):
        """(active, can_freeze, frozen) of the selected unit (cached per selection)."""
        if s is None:
            return ('', False, False)
        try:
            p = systemd.unit_props(s.unit)
            return (p.get('ActiveState', ''), bool(p.get('CanFreeze', False)),
                    p.get('FreezerState') == 'frozen')
        except GLib.Error:
            return (s.active, False, False)

    def selection_changed(self):
        self.cur = self._state(self.selected())
        super().selection_changed()

    # verbs -------------------------------------------------------------------------
    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None

    def properties(self):
        s = self.selected()
        if s:
            ServiceProperties(self.win, self, s)

    def _sens(self):
        s = self.selected()
        st = getattr(self, 'cur', ('', False, False))
        active = st[0] in ('active', 'reloading', 'activating')
        return {
            'start': bool(s) and not active and s.startup != 'Disabled',
            'stop': bool(s) and active and not critical(s.unit),
            'pause': bool(s) and active and st[1] and not st[2] and not critical(s.unit),
            'resume': bool(s) and st[2],
            'restart': bool(s) and active and not critical(s.unit),
        }

    def actions(self):
        s = self._sens()
        items = [('_Start', lambda: self.control('start'), s['start']),
                 ('St_op', lambda: self.control('stop'), s['stop']),
                 ('_Pause', lambda: self.control('pause'), s['pause']),
                 ('Resu_me', lambda: self.control('resume'), s['resume']),
                 ('R_estart', lambda: self.control('restart'), s['restart'])]
        return items + [mmc.SEP, ('All Tas_ks', list(items), self.selected() is not None)]

    def toolbar(self):
        return [('tb-start', 'Start Service', lambda: self.control('start'),
                 lambda: self._sens()['start']),
                ('tb-stop', 'Stop Service', lambda: self.control('stop'),
                 lambda: self._sens()['stop']),
                ('tb-pause', 'Pause Service', lambda: self.control('pause'),
                 lambda: self._sens()['pause']),
                ('tb-restart', 'Restart Service', lambda: self.control('restart'),
                 lambda: self._sens()['restart'])]

    def control(self, what, svc=None, done=None):
        s = svc or self.selected()
        if s is None:
            return
        if what == 'stop' and not self.stop_others(s):
            return
        ServiceControl(self.win, s, what, lambda ok: (self.refresh(), done and done(ok)))


    def stop_others(self, s):
        """The "Stop Other Services" question of Windows 2000; False = do not stop."""
        try:
            others = stops_too(s.unit)
        except GLib.Error:
            return True
        name = {row[-2].unit: row[-2].display for row in self.store}
        if any(critical(u) or not u.endswith(('.service', '.socket', '.timer', '.path')) for u in others):
            w2kui.msgbox(self.win, 'The %s service cannot be stopped: Windows needs it to run.' % s.display, 'Services', 'error')
            return False
        if not others:
            return True
        store = Gtk.ListStore(str)
        for u in others:
            store.append([name.get(u, u)])
        tv = Gtk.TreeView(model=store, headers_visible=False)
        tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        d, run = diskops.box(self.win, 'Stop Other Services', [], (
            w2kui.label('When %s stops, these other services will also stop:' % s.display, wrap=True), w2kui.white_scroller(tv, 330, 90),
            w2kui.label('Do you want to stop these services?')), '_Yes', '_No')
        ok = run()
        d.destroy()
        if ok:
            try:
                for u in others:                 # first what would start it again
                    systemd.call('StopUnit', '(ss)', (u, 'replace'), interactive=True, timeout=600000)
            except GLib.Error as e:
                w2kui.msgbox(self.win, 'Could not stop the %s service on Local Computer.\n\n%s' % (s.display, e.message), 'Services', 'error')
                return False
        return ok


VERB = {'start': ('StartUnit', 'start'), 'stop': ('StopUnit', 'stop'),
        'restart': ('RestartUnit', 'restart'), 'pause': ('FreezeUnit', 'pause'),
        'resume': ('ThawUnit', 'resume')}


class ServiceControl(Gtk.Dialog):
    """Win2K "Service Control" progress box shown while systemd runs the job."""

    def __init__(self, parent, svc, what, done):
        super().__init__(title='Service Control', transient_for=parent, modal=True)
        self.set_resizable(False)
        self.svc, self.what, self.done = svc, what, done
        box = self.get_content_area()
        box.set_spacing(10)
        for m in ('set_margin_start', 'set_margin_end', 'set_margin_top', 'set_margin_bottom'):
            getattr(box, m)(12)
        verb = {'start': 'start', 'stop': 'stop', 'restart': 'stop',
                'pause': 'pause', 'resume': 'resume'}[what]
        self.lab = w2kui.label('Windows is attempting to %s the following service on Local '
                               'Computer...' % verb)
        box.pack_start(self.lab, False, False, 0)
        box.pack_start(w2kui.label(svc.display), False, False, 0)
        self.pb = Gtk.ProgressBar()
        self.pb.set_size_request(300, 16)
        box.pack_start(self.pb, False, False, 0)
        b = w2kui.button('_Close', self._close)
        b.set_halign(Gtk.Align.CENTER)
        box.pack_start(b, False, False, 0)
        self.get_action_area().hide()
        self.show_all()
        self.t0 = time.time()
        self.timer = GLib.timeout_add(150, self._tick)
        method = VERB[what][0]
        if what in ('pause', 'resume'):
            systemd.call_async(method, '(s)', (svc.unit,), self._started)
        else:
            systemd.call_async(method, '(ss)', (svc.unit, 'replace'), self._started)

    def _tick(self):
        self.pb.set_fraction(min(1.0, (time.time() - self.t0) / 10.0))
        return True

    def _started(self, res):
        if isinstance(res, GLib.Error):
            self._finish(False, res.message)
            return
        if self.what == 'start':                 # with the sockets and timers that Stop stopped
            for u in systemd.unit_props(self.svc.unit).get('TriggeredBy') or []:
                p = systemd.unit_props(u)
                if p.get('UnitFileState') == 'enabled' and p.get('ActiveState') == 'inactive':
                    systemd.call_async('StartUnit', '(ss)', (u, 'replace'), lambda _r: None)
        GLib.timeout_add(300, self._poll)

    def _poll(self):
        try:
            p = systemd.unit_props(self.svc.unit)
        except GLib.Error as e:
            self._finish(False, e.message)
            return False
        st = p.get('ActiveState', '')
        if st in ('activating', 'deactivating', 'reloading') and time.time() - self.t0 < 30:
            return True
        want_active = self.what in ('start', 'restart', 'resume', 'pause')
        if want_active and st not in ('active', 'reloading') and self.what != 'pause':
            self._finish(False, 'The service did not start (state: %s, %s).'
                         % (st, p.get('SubState', '')))
        elif self.what == 'stop' and st in ('active', 'activating', 'reloading'):
            self._finish(False, 'The service is still running, or something started it again at once.')
        else:
            self._finish(True, '')
        return False

    def _finish(self, ok, err):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.destroy()
        if not ok and err:
            verb = {'start': 'start', 'stop': 'stop', 'restart': 'restart', 'pause': 'pause',
                    'resume': 'resume'}[self.what]
            w2kui.msgbox(self.get_transient_for(), 'Could not %s the %s service on Local '
                         'Computer.\n\n%s' % (verb, self.svc.display, err), 'Services',
                         'error')
        self.done(ok)

    def _close(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.destroy()


class ServiceProperties(w2kui.PropertySheet):
    def __init__(self, win, view, svc):
        super().__init__(win, '%s Properties (Local Computer)' % svc.display, width=410,
                         height=448)
        self.win, self.view, self.svc = win, view, svc
        try:
            self.p = systemd.unit_props(svc.unit)
        except GLib.Error as e:
            self.p = {}
            w2kui.msgbox(win, e.message, 'Services', 'error')
        p = self.p
        # General ---------------------------------------------------------------------
        g = self.page('General', border=10)
        disp = Gtk.Entry()
        disp.set_text(svc.display)
        disp.set_editable(False)
        desc = Gtk.Entry()
        desc.set_text(svc.description or p.get('Description', ''))
        desc.set_editable(False)
        g.pack_start(w2kui.grid_rows([('Service name:', svc.name), ('Display _name:', disp),
                                      ('_Description:', desc)], col0=86, spacing=10),
                     False, False, 4)
        g.pack_start(w2kui.label('Path to executable:'), False, False, 4)
        g.pack_start(w2kui.ro_entry(procnames.program(systemd.exec_line(p) or svc.exec)), False, False, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lab = Gtk.Label.new_with_mnemonic('Startup t_ype:')
        lab.set_size_request(86, -1)
        lab.set_xalign(0)
        row.pack_start(lab, False, False, 0)
        self.startup = w2kui.combo()
        for t in ('Automatic', 'Manual', 'Disabled'):
            self.startup.append_text(t)
        self.startup.set_active(('Automatic', 'Manual', 'Disabled').index(svc.startup))
        self.startup.connect('changed', self.changed)
        row.pack_start(self.startup, True, True, 0)
        g.pack_start(row, False, False, 10)
        g.pack_start(w2kui.hsep(), False, False, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lab = Gtk.Label(label='Service status:', xalign=0)
        lab.set_size_request(86, -1)
        row.pack_start(lab, False, False, 0)
        self.status = Gtk.Label(label=systemd.status_of(p), xalign=0)
        row.pack_start(self.status, True, True, 0)
        g.pack_start(row, False, False, 4)
        bb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        homog = Gtk.Box(homogeneous=True, spacing=8)
        self.btn = {}
        for key, t in (('start', '_Start'), ('stop', 'S_top'), ('pause', '_Pause'),
                       ('resume', '_Resume')):
            b = w2kui.button(t, lambda k=key: self._control(k), width=83)
            self.btn[key] = b
            homog.pack_start(b, True, True, 0)
        bb.pack_start(homog, True, True, 0)
        g.pack_start(bb, False, False, 4)
        g.pack_start(w2kui.label('You can specify the start parameters that apply when you '
                                 'start the service from here.', wrap=True), False, False, 4)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lab = Gtk.Label.new_with_mnemonic('Start para_meters:')
        lab.set_size_request(100, -1)
        lab.set_xalign(0)
        row.pack_start(lab, False, False, 0)
        e = Gtk.Entry()
        e.set_sensitive(False)                   # a Linux service has no start parameters
        row.pack_start(e, True, True, 0)
        g.pack_start(row, False, False, 0)
        self._update_buttons()

        # Log On ----------------------------------------------------------------------
        lo = self.page('Log On')
        user = p.get('User', '') or ''
        dyn = p.get('DynamicUser', False)
        lo.pack_start(w2kui.label('Log on as:'), False, False, 0)
        r1 = Gtk.RadioButton.new_with_mnemonic(None, '_Local System account')
        r2 = Gtk.RadioButton.new_with_mnemonic_from_widget(r1, '_This account:')
        inter = Gtk.CheckButton.new_with_mnemonic('Allo_w service to interact with desktop')
        acct = Gtk.Entry()
        if user and user != 'root' or dyn:
            r2.set_active(True)
            acct.set_text(('NT AUTHORITY\\' if dyn else '.\\') + (user or svc.name))
        for w in (r1, r2, inter, acct):
            w.set_sensitive(False)
        inter.set_margin_start(20)
        lo.pack_start(r1, False, False, 0)
        lo.pack_start(inter, False, False, 0)
        row = Gtk.Box(spacing=8)
        row.pack_start(r2, False, False, 0)
        row.pack_start(acct, True, True, 0)
        lo.pack_start(row, False, False, 0)
        for t in ('_Password:', '_Confirm password:'):
            row = Gtk.Box(spacing=8)
            l = Gtk.Label.new_with_mnemonic(t)
            l.set_size_request(120, -1)
            l.set_xalign(0)
            l.set_margin_start(20)
            row.pack_start(l, False, False, 0)
            pw = Gtk.Entry()
            pw.set_visibility(False)
            pw.set_sensitive(False)
            row.pack_start(pw, True, True, 0)
            lo.pack_start(row, False, False, 0)
        lo.pack_start(w2kui.label('You can enable or disable this service for the hardware '
                                  'profiles listed below:', wrap=True), False, False, 8)
        st = Gtk.ListStore(str, str)
        st.append(['Profile 1', 'Enabled' if svc.startup != 'Disabled' else 'Disabled'])
        tv = Gtk.TreeView(model=st)
        for i, (t, wd) in enumerate((('Hardware Profile', 250), ('Service', 90))):
            c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
            c.set_fixed_width(wd)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            tv.append_column(c)
        lo.pack_start(w2kui.white_scroller(tv, -1, 80), False, False, 0)
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.END)
        for t in ('_Enable', '_Disable'):
            b = w2kui.button(t)
            b.set_sensitive(False)
            row.pack_start(b, False, False, 0)
        lo.pack_start(row, False, False, 0)

        # Recovery --------------------------------------------------------------------
        rc = self.page('Recovery')
        rc.pack_start(w2kui.label('Select the computer\'s response if this service fails.'),
                      False, False, 0)
        restart = p.get('Restart', 'no')
        act = 'Take No Action' if restart in ('no', '') else 'Restart the Service'
        rows = []
        for t in ('_First failure:', '_Second failure:', 'S_ubsequent failures:'):
            c = w2kui.combo()
            for o in ('Take No Action', 'Restart the Service', 'Run a File',
                      'Reboot the Computer'):
                c.append_text(o)
            c.set_active(['Take No Action', 'Restart the Service'].index(act))
            c.set_sensitive(False)
            rows.append((t, c))
        rc.pack_start(w2kui.grid_rows(rows, col0=130), False, False, 6)
        usec = p.get('RestartUSec', 0) or 0
        mins = max(1, int(round(usec / 60e6))) if usec else 1
        lim = p.get('StartLimitIntervalUSec', 0) or 0
        days = int(lim / 86400e6) if lim else 0
        for label_, val, unit in (('Reset fail cou_nt after:', days, 'days'),
                                  ('Restart ser_vice after:', mins, 'minutes')):
            row = Gtk.Box(spacing=8)
            l = Gtk.Label.new_with_mnemonic(label_)
            l.set_size_request(130, -1)
            l.set_xalign(0)
            row.pack_start(l, False, False, 0)
            e = Gtk.Entry()
            e.set_text(str(val))
            e.set_width_chars(6)
            e.set_sensitive(False)
            row.pack_start(e, False, False, 0)
            row.pack_start(Gtk.Label(label=unit), False, False, 0)
            rc.pack_start(row, False, False, 2)
        fr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        e = Gtk.Entry()
        e.set_sensitive(False)
        fr.pack_start(w2kui.grid_rows([('File:', e)], col0=60), False, False, 0)
        rc.pack_start(w2kui.groupbox('Run file', fr), False, False, 6)
        b = w2kui.button('Restart Computer _Options...', width=150)
        b.set_halign(Gtk.Align.END)
        b.set_sensitive(False)
        rc.pack_start(b, False, False, 0)

        # Dependencies ----------------------------------------------------------------
        dp = self.page('Dependencies')
        dp.pack_start(w2kui.label('Some services depend on other services, system drivers '
                                  'and load order groups. If a system component is stopped, '
                                  'or is not running properly, dependent services can be '
                                  'affected.', wrap=True), False, False, 0)
        name = Gtk.Label(label=svc.display, xalign=0)
        dp.pack_start(name, False, False, 4)
        for title, keys in (('This service depends on the following system components:',
                             ('Requires', 'Requisite', 'BindsTo', 'Wants')),
                            ('The following system components depend on this service:',
                             ('RequiredBy', 'RequisiteOf', 'BoundBy', 'WantedBy'))):
            dp.pack_start(w2kui.label(title), False, False, 0)
            store = Gtk.TreeStore(object, str)
            names = []
            for k in keys:
                for u in p.get(k, []) or []:
                    if u not in names:
                        names.append(u)
            for u in sorted(names, key=lambda u: svcnames.component(u).lower()):
                icon = 'services' if u.endswith(('.service', '.socket')) else 'folder'
                store.append(None, [w2kicons.surface(icon), svcnames.component(u)])
            tv = Gtk.TreeView(model=store)
            tv.set_headers_visible(False)
            c = Gtk.TreeViewColumn()
            pr = Gtk.CellRendererPixbuf()
            tr = Gtk.CellRendererText()
            c.pack_start(pr, False)
            c.pack_start(tr, True)
            w2kui.surface_attr(c, pr, 0)
            c.add_attribute(tr, 'text', 1)
            tv.append_column(c)
            dp.pack_start(w2kui.white_scroller(tv, -1, 110), True, True, 0)
        self.on_apply = self._apply
        self.show_all()

    def _update_buttons(self):
        st = self.p.get('ActiveState', '') if self.p else ''
        active = st in ('active', 'reloading', 'activating')
        frozen = self.p.get('FreezerState') == 'frozen' if self.p else False
        self.btn['start'].set_sensitive(not active and self.svc.startup != 'Disabled')
        fixed = critical(self.svc.unit)
        self.startup.set_sensitive(not fixed)
        self.btn['stop'].set_sensitive(active and not fixed)
        self.btn['pause'].set_sensitive(active and not fixed and bool(self.p.get('CanFreeze')) and not frozen)
        self.btn['resume'].set_sensitive(frozen)
        self.status.set_text(systemd.status_of(self.p) if self.p else '')

    def _control(self, what):
        def done(ok):
            try:
                self.p = systemd.unit_props(self.svc.unit)
            except GLib.Error:
                pass
            if self.get_realized():
                self._update_buttons()
        self.view.control(what, self.svc, done)

    def _apply(self):
        new = self.startup.get_active_text()
        old = self.svc.startup
        if new == old:
            return True
        unit = self.svc.unit
        steps = []
        if old == 'Disabled':
            steps.append(('UnmaskUnitFiles', '(asb)', ([unit], False)))
        if new == 'Automatic':
            steps.append(('EnableUnitFiles', '(asbb)', ([unit], False, False)))
        elif new == 'Manual':
            if old == 'Automatic':
                steps.append(('DisableUnitFiles', '(asb)', ([unit], False)))
        elif new == 'Disabled':
            if old == 'Automatic':
                steps.append(('DisableUnitFiles', '(asb)', ([unit], False)))
            steps.append(('MaskUnitFiles', '(asbb)', ([unit], False, False)))
        steps.append(('Reload', None, None))
        try:
            for m, sig, args in steps:
                res = systemd.call(m, sig, args, interactive=True, timeout=600000)
                if m == 'EnableUnitFiles' and res and not res[0] and not res[1]:
                    raise GLib.Error('The unit files have no installation config '
                                     '(WantedBy=, RequiredBy=, Also=, Alias=), so this '
                                     'service cannot start automatically.')
        except GLib.Error as e:
            w2kui.msgbox(self, 'The startup type of the %s service could not be changed.\n\n%s'
                         % (self.svc.display, e.message), 'Services', 'error')
            return False
        self.svc.startup = new
        self.view.refresh()
        return True


def make_node(standalone=False):
    return mmc.Node('Services (Local)' if standalone else 'Services', 'services', children=[],
                    view=ServicesView, help_text=HELP)


def main():
    node = make_node(True)
    win = mmc.MMCWindow('Services', 'services', [node], show_tree=False, size=(640, 480),
                        help_text=HELP)
    mmc.run_console(win)
