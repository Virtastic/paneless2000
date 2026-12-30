"""Services snap-in (services.msc) backed by systemd."""
import json
import os
import re
import shlex
import sys

import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

import mmc  # noqa: E402
import privileged  # noqa: E402
import procnames  # noqa: E402
import svcnames  # noqa: E402
import systemd  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

HELP = ('Services\n\nStarts, stops and configures the services on this computer. '
        'Startup type Automatic: the service starts with Windows. Manual: a user or another '
        'service can start it. Disabled: it cannot be started. Changes ask for the password of '
        'an administrator.')

COLUMNS = [('Name', 232), ('Description', 180), ('Status', 49), ('Startup Type', 75),
           ('Log On As', 71)]


# Stopping one of these ends the session or the computer's own control of it: Stop is grey, as for RPC in Windows
CRITICAL = ('dbus.service', 'dbus-broker.service', 'systemd-logind.service', 'lightdm.service', 'display-manager.service',
            'systemd-journald.service', 'systemd-udevd.service', 'polkit.service')


def critical(unit):
    return unit in CRITICAL or unit.startswith(('user@', 'user-runtime-dir@'))


def can_pause(unit, p):
    return bool(p.get('CanFreeze')) and not svcnames.in_session(unit)


def recovery_plan(unit):
    """What the Recovery page set for the failure after the last restart (admintools helper, RECOVERY)"""
    try:
        with open('/etc/paneless/service-recovery.json', encoding='utf-8') as f:
            plan = json.load(f).get(unit)
        return plan if isinstance(plan, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _shellns():
    if '/usr/lib/paneless-explorer' not in sys.path:
        sys.path.append('/usr/lib/paneless-explorer')
    import shellns
    return shellns


def win_path(path):
    try:
        return _shellns().to_win(path) or path
    except Exception:
        return path


def real_path(text):
    text = text.strip().strip('"')
    if text.startswith('/'):
        return text
    try:
        return _shellns().from_win(text) or ''
    except Exception:
        return ''


def paused():
    """The names of the services on hold"""
    out = set()
    for root, _dirs, files in os.walk('/sys/fs/cgroup/system.slice'):
        if root.endswith('.service') and 'cgroup.freeze' in files:
            try:
                with open(root + '/cgroup.freeze') as f:
                    if f.read().strip() == '1':
                        out.add(os.path.basename(root))
            except OSError:
                pass
    return out


def say(e):
    """The text of an error for the message box, without the names of the bus"""
    t = re.sub(r'^GDBus\.Error:[\w.]+: ', '', getattr(e, 'message', None) or str(e))
    if re.search(r'AccessDenied|InteractiveAuthorizationRequired|authentication required|not authorized', getattr(e, 'message', '') or '', re.I):
        return 'Error 5: Access is denied.'
    return t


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
        self.all, self.show_hidden = [], False
        self.refresh()

    @staticmethod
    def _list():
        svcs, hold = systemd.list_services(), paused()
        for s in svcs:
            if s.unit in hold:
                s.status = 'Paused'
        return svcs

    def refresh(self):
        w2kui.bg(self._list, self._loaded)

    def _loaded(self, svcs):
        if isinstance(svcs, Exception):
            w2kui.msgbox(self.win, 'The service list could not be read:\n%s'
                         % svcs, 'Services', 'error')
            return
        self.all = svcs
        self.fill()

    def fill(self):
        sel = self.selected()
        unit = sel.unit if sel else None
        self.set_rows([('services', [s.display, s.description, s.status, s.startup, s.logon], s)
                       for s in self.all if self.show_hidden or systemd.shown(s)])
        if unit:
            for row in self.store:
                if row[-2].unit == unit:
                    GLib.idle_add(lambda r=row: self.select(r) and False)
                    break
        self.win.update_ui()

    def _state(self, s):
        """(active, can_freeze, frozen) of the selected unit (cached per selection)."""
        if s is None:
            return ('', False, False)
        try:
            p = systemd.unit_props(s.unit)
            return (p.get('ActiveState', ''), can_pause(s.unit, p),
                    p.get('FreezerState') == 'frozen')
        except GLib.Error:
            return (s.active, False, False)

    def selection_changed(self):
        self.cur = self._state(self.selected())
        super().selection_changed()

    def view_menu(self):
        # as Device Manager's "Show hidden devices": the steps of the start-up and the parts of other services
        return [('Sho_w hidden services', self._toggle_hidden, True, 'check-on' if self.show_hidden else 'check')]

    def _toggle_hidden(self, on):
        self.show_hidden = on
        self.fill()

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
        if self.selected() is None:                          # the item Services itself
            import sendmsg
            return items + [mmc.SEP, ('All Tas_ks', [sendmsg.item(self.win, sendmsg.connected)], True)]
        return items + [mmc.SEP, ('All Tas_ks', list(items), True)]

    def toolbar(self):
        return [('tb-start', 'Start Service', lambda: self.control('start'),
                 lambda: self._sens()['start']),
                ('tb-stop', 'Stop Service', lambda: self.control('stop'),
                 lambda: self._sens()['stop']),
                ('tb-pause', 'Pause Service', lambda: self.control('pause'),
                 lambda: self._sens()['pause']),
                ('tb-restart', 'Restart Service', lambda: self.control('restart'),
                 lambda: self._sens()['restart'])]

    def control(self, what, svc=None, done=None, parent=None):
        s = svc or self.selected()
        if s is None:
            return
        if what == 'stop' and not self.stop_others(s):
            return
        if what == 'restart' and not self.restart_others(s):
            return
        ServiceControl(parent or self.win, s, what, lambda ok: (self.refresh(), done and done(ok)))


    def ask_others(self, s, what, names):
        """filemgmt.dll 215 with its texts 133 (stop) and 134 (restart)"""
        import tpl
        d = tpl.dlg(self.win, 'filemgmt', 215, title={'stop': 'Stop', 'restart': 'Restart'}[what] + ' Other Services')
        d.page.text(301, 'When %s %ss, these other services will also %s.' % (s.display, what, what))
        if what == 'restart':
            d.page.text(300, 'Do you want to restart these services?')
        tpl.listbox(d.page, 261, sorted(names, key=str.lower))
        d.show_all()
        ok = d.run() == tpl.OK
        d.destroy()
        return ok

    def restart_others(self, s):
        """What the system restarts together with this service; False = leave it alone."""
        try:
            others = [u for u in stops_too(s.unit) if u.endswith('.service')]
        except GLib.Error:
            return True
        name = {x.unit: x.display for x in self.all}
        return not others or self.ask_others(s, 'restart', [name.get(u) or svcnames.component(u) for u in others])

    def stop_others(self, s):
        """The "Stop Other Services" question of Windows 2000; False = do not stop."""
        try:
            others = stops_too(s.unit)
        except GLib.Error:
            return True
        name = {x.unit: x.display for x in self.all}
        if any(critical(u) or not u.endswith(('.service', '.socket', '.timer', '.path')) for u in others):
            w2kui.msgbox(self.win, 'The %s service cannot be stopped: Windows needs it to run.' % s.display, 'Services', 'error')
            return False
        if not others:
            return True
        seen = [name.get(u) or svcnames.component(u) for u in others if u.endswith('.service')]      # sockets and the like are parts of a service: no names for people
        if seen and not self.ask_others(s, 'stop', seen):
            return False
        ok = True
        if ok:
            try:
                for u in others:                 # first what would start it again
                    systemd.call('StopUnit', '(ss)', (u, 'replace'), interactive=True, timeout=600000, unit=u)
            except GLib.Error as e:
                w2kui.msgbox(self.win, 'Could not stop the %s service on Local Computer.\n\n%s' % (s.display, say(e)), 'Services', 'error')
                return False
        return ok


VERB = {'start': ('StartUnit', 'start'), 'stop': ('StopUnit', 'stop'),
        'restart': ('RestartUnit', 'restart'), 'pause': ('', 'pause'), 'resume': ('', 'resume')}


class ServiceControl:
    """The "Service Control" box (filemgmt.dll 219) while the system does it. Times and bar as there: looked at every 400 ms, not
    before 900 ms; the bar takes 5 s for the first half and then goes on slowly; after 125 s it is given up."""
    TICK, FIRST, HALF, LAST = 400, 900, 5000, 125000

    def __init__(self, parent, svc, what, done):
        import tpl
        self.parent, self.svc, self.what, self.done = parent, svc, what, done
        self.ms, self.asked, self.timer = 0, False, None
        d = self.d = tpl.dlg(parent, 'filemgmt', 219)
        self.say('stop' if what == 'restart' else what)
        d.page.text(270, svc.display)
        d.page.click(2, self._close)
        d.connect('delete-event', lambda *_: self._close() or True)      # Esc and the Close button, too
        d.show_all()
        self.timer = GLib.timeout_add(self.TICK, self._tick)
        method = VERB[what][0]
        if what in ('pause', 'resume'):
            # the system takes these two from an administrator only: through the helper, which asks for the password
            w2kui.bg(privileged.run, self._helped, 'service-' + what, svc.unit)
        else:
            systemd.call_async(method, '(ss)', (svc.unit, 'replace'), self._started, unit=svc.unit)

    def say(self, verb):
        self.verb = verb
        self.d.page.text(260, 'Windows is attempting to %s the following service on Local Computer...' % verb)

    def bar(self, ms):
        ms = ms if ms <= self.HALF else self.HALF + (ms - self.HALF) // 25
        self.d.page.w[269].set_fraction(min(1.0, ms / 10000))

    def _tick(self):
        if not self.asked:                       # the password question is still open
            return True
        self.ms += self.TICK
        if self.d:
            self.bar(self.ms)
        if self.ms >= self.FIRST and not self._poll():
            self.timer = None
            return False
        return True

    def _helped(self, res):
        ok, err = res if isinstance(res, tuple) else (False, str(res))
        if ok:
            self._begin()
        else:
            self._finish(False, err)

    def _started(self, res):
        if isinstance(res, GLib.Error):
            self._finish(False, say(res))
            return
        if self.what == 'start':                 # with the sockets and timers that Stop stopped
            for u in systemd.unit_props(self.svc.unit).get('TriggeredBy') or []:
                p = systemd.unit_props(u)
                if p.get('UnitFileState') == 'enabled' and p.get('ActiveState') == 'inactive':
                    systemd.call_async('StartUnit', '(ss)', (u, 'replace'), lambda _r: None, unit=u)
        self._begin()

    def _begin(self):
        """The password question is over: the time counts from here"""
        self.asked = True

    def _poll(self):
        """False: it is over"""
        try:
            p = systemd.unit_props(self.svc.unit)
        except GLib.Error as e:
            self._finish(False, say(e))
            return False
        st = p.get('ActiveState', '')
        if self.what == 'restart' and self.verb == 'stop' and st in ('activating', 'active'):      # stopped: the second half has a bar of its own
            self.verb, self.ms = 'start', 0
            if self.d:
                self.d.page.w[269].set_fraction(1.0)
                GLib.timeout_add(100, self._second)
            return True
        if st in ('activating', 'deactivating', 'reloading') and self.ms < self.LAST:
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

    def _second(self):
        if self.d:
            self.say('start')
            self.bar(0)
        return False

    def _finish(self, ok, err):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        if ok and self.d:                        # the full bar is seen for a moment
            self.d.page.w[269].set_fraction(1.0)
            GLib.timeout_add(150, self._end, ok, err)
        else:
            self._end(ok, err)

    def _end(self, ok, err):
        self._gone()
        if not ok and err:
            w2kui.msgbox(self.parent, 'Could not %s the %s service on Local Computer.\n\n%s' % (VERB[self.what][1], self.svc.display, err), 'Services', 'error')
        self.done(ok)
        return False

    def _gone(self):
        if self.d:
            self.d.destroy()
            self.d = None

    def _close(self):
        """The box goes, the service does not stop to do what it was told; what comes of it is still reported"""
        self._gone()


class ServiceProperties(w2kui.PropertySheet):
    def __init__(self, win, view, svc):
        super().__init__(win, '%s Properties (Local Computer)' % svc.display, width=398,
                         height=423)
        self.win, self.view, self.svc = win, view, svc
        try:
            self.p = systemd.unit_props(svc.unit)
        except GLib.Error as e:
            self.p = {}
            w2kui.msgbox(win, say(e), 'Services', 'error')
        p = self.p
        # General ---------------------------------------------------------------------
        # laid out as filemgmt.dll does it (places measured on the Resource Kit's picture of this page)
        g = self.page('General', border=0)
        f = Gtk.Fixed()
        f.set_margin_start(11)
        f.set_margin_top(8)
        g.pack_start(f, True, True, 0)

        def at(w, x, y, cx=-1, cy=-1):
            w.set_size_request(cx, cy)
            f.put(w, x, y)
            return w

        def text(t, x, y, target=None):
            lab = Gtk.Label.new_with_mnemonic(t)
            lab.set_xalign(0)
            if target is not None:
                lab.set_mnemonic_widget(target)
            return at(lab, x, y)

        disp = Gtk.Entry()
        disp.set_text(svc.display)
        disp.set_editable(False)
        desc = Gtk.Entry()
        desc.set_text(svc.description or p.get('Description', ''))
        desc.set_editable(False)
        e = Gtk.Entry()
        e.set_sensitive(False)                   # a Linux service has no start parameters
        path = w2kui.ro_entry(procnames.program(systemd.exec_line(p) or svc.exec))
        self.startup = w2kui.combo()
        for t in ('Automatic', 'Manual', 'Disabled'):
            self.startup.append_text(t)
        self.startup.set_active(('Automatic', 'Manual', 'Disabled').index(svc.startup))
        self.startup.connect('changed', self.changed)
        path.get_style_context().add_class('w2k-static')
        for w in (disp, desc, e):
            w.get_style_context().add_class('w2k-tall')
        text('Service name:', 4, 9)
        name = text('', 94, 9)
        name.set_text(svc.name)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        name.set_size_request(258, -1)
        text('Display _name:', 4, 40, disp)
        at(disp, 94, 35, 267, 23)
        text('_Description:', 4, 69, desc)
        at(desc, 94, 64, 267, 23)
        text('Pat_h to executable:', 4, 98, path)
        at(path, 4, 114, 357, 20)
        text('Startup typ_e:', 4, 152, self.startup)
        at(self.startup, 94, 148, 267, 21)
        at(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), 4, 192, 354, 2)
        text('Service status:', 4, 204)
        self.status = text('', 94, 204)
        self.status.set_text(systemd.status_of(p))
        self.btn = {}
        for x, key, t in ((4, 'start', '_Start'), (94, 'stop', 'S_top'), (184, 'pause', '_Pause'), (277, 'resume', '_Resume')):
            self.btn[key] = b = w2kui.button(t, lambda k=key: self._control(k), width=86 if key == 'pause' else 84)
            f.put(b, x, 228)
        at(w2kui.label('You can specify the start parameters that apply when you start the service\nfrom here.'), 4, 262)
        text('Start para_meters:', 4, 304, e)
        at(e, 112, 300, 249, 23)
        self._update_buttons()

        # Log On ----------------------------------------------------------------------
        import tpl
        st = Gtk.ListStore(str, str)
        st.append(['Profile 1', 'Enabled' if svc.startup != 'Disabled' else 'Disabled'])
        tv = Gtk.TreeView(model=st)
        for i, (t, wd) in enumerate((('Hardware Profile', 250), ('Service', 90))):
            c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
            c.set_fixed_width(wd)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            tv.append_column(c)
        lo = tpl.page(self, 'filemgmt', 212, custom={254: lambda _c: w2kui.white_scroller(tv)})
        user, dyn = p.get('User', '') or '', p.get('DynamicUser', False)
        own = bool(user and user != 'root' or dyn)
        lo.check(227 if own else 226, True)
        if own:
            lo.text(234, ('NT AUTHORITY\\' if dyn else '.\\') + (user or svc.name))
        for cid in (226, 227, 228, 234, 245, 303, 230, 304, 231, 232, 233):      # the account is part of the service here: shown, not changed
            lo.sensitive(cid, False)

        # Recovery --------------------------------------------------------------------
        self.recovery_page(p)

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
            dp.pack_start(w2kui.white_scroller(tv, -1, 102), True, True, 0)
        self.on_apply = self.commit
        self.show_all()

    def _update_buttons(self):
        st = self.p.get('ActiveState', '') if self.p else ''
        active = st in ('active', 'reloading', 'activating')
        frozen = self.p.get('FreezerState') == 'frozen' if self.p else False
        self.btn['start'].set_sensitive(not active and self.svc.startup != 'Disabled')
        fixed = critical(self.svc.unit)
        self.startup.set_sensitive(not fixed and not svcnames.in_session(self.svc.unit))      # the session itself decides about its services
        self.btn['stop'].set_sensitive(active and not fixed)
        self.btn['pause'].set_sensitive(active and not fixed and can_pause(self.svc.unit, self.p) and not frozen)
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
        self.view.control(what, self.svc, done, self)

    def recovery_page(self, p):
        """Dialog 213 of filemgmt.dll on systemd's Restart= and OnFailure= (paneless-recovery@.service).  A service that was not restarted does
        not run, so nothing of it can fail again until somebody starts it: the choices after "Run a File", "Reboot the Computer" and "Take No
        Action" follow that one.  The file runs with the rights of the user who sets it, not with the system's."""
        import tpl
        g = self.rec = tpl.page(self, 'filemgmt', 213)
        actions = [('0', 'Take No Action'), ('1', 'Restart the Service'), ('2', 'Run a File'), ('3', 'Reboot the Computer')]
        window, burst = p.get('StartLimitIntervalUSec', 0) or 0, p.get('StartLimitBurst', 0) or 0
        n = 0 if p.get('Restart', 'no') in ('no', '') else min(3, max(0, burst - 1)) if window >= 86400e6 else 3
        plan = recovery_plan(self.svc.unit)
        last = {'run': '2', 'reboot': '3'}.get(plan.get('do'), '0')
        for k, cid in enumerate((247, 236, 237)):
            g.combo(cid, actions, '1' if n > k else last)
        g.text(238, str(int(window / 86400e6)) if window < 1 << 62 else '0')
        g.text(309, str(int(round((p.get('RestartUSec', 0) or 0) / 60e6)) if n else 0))
        self.rec_minutes = plan.get('minutes', 1)
        if last == '2':
            g.text(235, win_path(plan.get('file', '')))
            g.text(240, shlex.join(plan.get('args', [])))
            g.check(310, bool(plan.get('count')))
        self.rec_was = self.rec_now()
        self.rec_ok = self.svc.unit.endswith('.service') and not critical(self.svc.unit) and not svcnames.in_session(self.svc.unit) and not self.svc.unit.startswith('systemd-') and p.get('LoadState') == 'loaded'

        def state(*_):
            for a, b in ((247, 236), (236, 237)):
                if g.w[a].get_active() != 1 and g.w[b].get_active() != g.w[a].get_active():
                    g.w[b].set_active(g.w[a].get_active())
            first, second, end = (g.w[c].get_active() for c in (247, 236, 237))
            for cid in (247, 289, 290):
                g.sensitive(cid, self.rec_ok)
            for cid in (236, 291):
                g.sensitive(cid, self.rec_ok and first == 1)
            for cid in (237, 292):
                g.sensitive(cid, self.rec_ok and first == second == 1)
            for cid in (238, 293):
                g.sensitive(cid, self.rec_ok and first == 1 and end != 1)
            for cid in (309, 249, 250):
                g.sensitive(cid, self.rec_ok and first == 1)
            for cid in (251, 252, 235, 239, 253, 240, 310):
                g.sensitive(cid, self.rec_ok and end == 2)
            g.sensitive(246, self.rec_ok and end == 3)
            if self.rec_now() != self.rec_was:
                self.changed()
        for cid in (247, 236, 237, 238, 309, 235, 240):
            g.w[cid].connect('changed', state)
        g.w[310].connect('toggled', state)
        g.click(239, self.rec_browse)
        g.click(246, self.rec_reboot)
        self.rec_state = state
        state()

    def rec_browse(self, *_):
        d = Gtk.FileChooserDialog(title='Open', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_button('Cancel', Gtk.ResponseType.CANCEL)
        d.add_button('_Open', Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            self.rec.text(235, win_path(d.get_filename()))
        d.destroy()

    def rec_reboot(self, *_):
        """Dialog 214; the message to the computers of the network is not sent, so its box is grey"""
        import tpl
        d = tpl.dlg(self, 'filemgmt', 214)
        d.page.text(311, str(self.rec_minutes))
        for cid in (321, 308):
            d.page.sensitive(cid, False)
        for w in (d.page.w[308], d.page.w[308].get_child() if isinstance(d.page.w[308], Gtk.Bin) else None):
            if isinstance(w, Gtk.TextView):
                w.override_background_color(Gtk.StateFlags.INSENSITIVE, Gdk.RGBA(212 / 255, 208 / 255, 200 / 255, 1))
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            m = d.page.text(311).strip()
            if m.isdigit() and int(m) <= 1440:
                self.rec_minutes = int(m)
                self.rec_state()
                break
            w2kui.msgbox(d, 'Type a number from 0 to 1440.', 'Services', 'warning')
        d.destroy()

    def rec_now(self):
        g = self.rec
        n = 0
        for cid in (247, 236, 237):
            if g.w[cid].get_active() != 1:
                break
            n += 1
        last = g.w[237].get_active()
        more = ('reboot', str(self.rec_minutes)) if last == 3 else ('run', 'yes' if g.check(310) else 'no', g.text(235).strip(), g.text(240).strip()) if last == 2 else ()
        return (n, g.text(238).strip() or '0', g.text(309).strip() or '0') + more

    def apply_recovery(self):
        now = self.rec_now()
        if now == self.rec_was or not self.rec_ok:
            return True
        if not (now[1].isdigit() and int(now[1]) <= 365 and now[2].isdigit() and int(now[2]) <= 1440):
            w2kui.msgbox(self, 'The fail count can be reset after 0 to 365 days and the service restarted after 0 to 1440 minutes.', 'Services', 'warning')
            return False
        words = now
        if now[3:4] == ('run',):
            fn = real_path(now[5])
            try:
                args = shlex.split(now[6])
            except ValueError:
                w2kui.msgbox(self, 'A quotation mark is missing in the command line parameters.', 'Services', 'warning')
                return False
            if not (os.path.isfile(fn) and os.access(fn, os.X_OK)):
                w2kui.msgbox(self, "Cannot find the file '%s', or it is not a program." % now[5], 'Services', 'warning')
                return False
            words = now[:5] + (fn,) + tuple(args)
        ok, err = privileged.run('service-recovery', self.svc.unit, *(str(w) for w in words))
        if not ok:
            if err:
                w2kui.msgbox(self, 'The recovery settings of the %s service could not be changed.\n\n%s' % (self.svc.display, err), 'Services', 'error')
            return False
        self.rec_was = now
        return True

    def commit(self):
        if not self.apply_recovery():
            return False
        new = self.startup.get_active_text()
        old = self.svc.startup
        if new == old:
            return True
        if new == 'Manual' and self.svc.file_state == 'static':
            if old == 'Automatic':
                w2kui.msgbox(self, 'The startup type of the %s service could not be changed.\n\nWindows starts this service itself.' % self.svc.display, 'Services', 'error')
                return False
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
                         % (self.svc.display, say(e)), 'Services', 'error')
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
