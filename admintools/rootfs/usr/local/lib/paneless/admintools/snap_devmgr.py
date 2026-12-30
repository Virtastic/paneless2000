"""Device Manager snap-in (devmgmt.msc)."""
import os
import subprocess

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

import adapter  # noqa: E402
import adapterpage  # noqa: E402
import devices  # noqa: E402
import devpages  # noqa: E402
import mmc  # noqa: E402
import privileged  # noqa: E402
import w2kicons  # noqa: E402
import w2klist  # noqa: E402
import w2kui  # noqa: E402

HELP = ('Device Manager\n\nShows the hardware installed on this computer. A yellow "!" '
        'marks a device that has a problem; a red "X" marks a device that is disabled.')


class DevMgrView(mmc.ResultView):
    can_refresh = False
    wanted = None                       # the device whose Properties the program was started for

    def __init__(self, win, node):
        super().__init__(win, node)
        self.mode = 'type'
        self.show_hidden = False
        self.devs = []
        self.store = Gtk.TreeStore(object, str, object)
        self.tv = Gtk.TreeView(model=self.store)
        self.tv.set_search_column(1)
        w2klist.tree(self.tv)
        self.tv.connect('row-activated', self._activated)
        self.tv.connect('button-press-event', self._button)
        mmc.tree_keys(self.tv)
        self.tv.get_selection().connect('changed', lambda *_: self.selection_changed())
        self.widget = w2kui.white_scroller(self.tv)
        self.rescan()

    # data ---------------------------------------------------------------------------
    def rescan(self):
        self.win.get_window() and self.win.get_window().set_cursor(
            Gdk.Cursor.new_from_name(self.win.get_display(), 'wait'))
        w2kui.bg(devices.scan, self._scanned)

    def _scanned(self, devs):
        w = self.win.get_window()
        if w:
            w.set_cursor(None)
        if isinstance(devs, Exception):
            w2kui.msgbox(self.win, 'Device Manager could not read the hardware list:\n%s'
                         % devs, 'Device Manager', 'error')
            devs = []
        self.devs = devs
        self.populate(True)
        want, DevMgrView.wanted = DevMgrView.wanted, None
        for d in devs:
            if want and d.syspath == want:
                DeviceProperties(self.win, d).present()
                break

    def _key(self, it):
        v = self.store[it][2]
        return ('device', v.syspath or v.name, v.cls) if isinstance(v, devices.Device) else ('text', self.store[it][1])

    def populate(self, keep=False):
        """keep: what was open and selected stays so (a device was changed, or looked for)"""
        opened, chosen = set(), None
        if keep and self.store.get_iter_first():
            self.tv.map_expanded_rows(lambda tv, path: opened.add(self._key(self.store.get_iter(path))))
            it = self.tv.get_selection().get_selected()[1]
            chosen = self._key(it) if it is not None else None
        self.store.clear()
        host = w2kui.computer_name()
        root = self.store.append(None, [w2kicons.surface('devmgr'), host, None])
        devs = [d for d in self.devs if self.show_hidden or not d.hidden]
        expand = []
        if self.mode == 'type':
            classes = {}
            for d in devs:
                classes.setdefault(d.display_class, []).append(d)
            for cls in sorted(classes, key=str.lower):
                it = self.store.append(root, [w2kicons.surface(devices.CLASS_ICONS.get(
                    cls, 'dev-unknown')), cls, ('class', cls)])
                for d in sorted(classes[cls], key=lambda d: d.name.lower()):
                    self.store.append(it, [w2kicons.surface(d.icon, 16, d.overlay), d.name, d])
                if any(d.overlay for d in classes[cls]):
                    expand.append(it)
        elif self.mode == 'connection':
            by_path = {d.syspath: d for d in devs if d.syspath}
            iters = {}

            def parent_of(d):
                p = d.syspath
                while p and p != '/':
                    p = os.path.dirname(p)
                    if p in by_path:
                        return by_path[p]
                return None
            comp = [d for d in devs if d.cls == 'Computer']
            croot = root
            if comp:
                croot = self.store.append(root, [w2kicons.surface(comp[0].icon), comp[0].name,
                                                 comp[0]])
            order = sorted((d for d in devs if d.cls != 'Computer'),
                           key=lambda d: (d.syspath or '~', d.name))

            def add(d):
                if id(d) in iters:
                    return iters[id(d)]
                par = parent_of(d) if d.syspath else None
                pit = add(par) if par is not None else croot
                it = self.store.append(pit, [w2kicons.surface(d.icon, 16, d.overlay), d.name, d])
                iters[id(d)] = it
                return it
            for d in order:
                add(d)
        else:   # resources by type
            groups = {'Direct memory access (DMA)': [], 'Input/output (IO)': [],
                      'Interrupt request (IRQ)': [], 'Memory': []}
            for d in devs:
                for t, s in d.resources:
                    key = {'IRQ': 'Interrupt request (IRQ)', 'I/O Range': 'Input/output (IO)',
                           'Memory Range': 'Memory', 'DMA': 'Direct memory access (DMA)'}[t]
                    bus = '(%s)' % (d.bus or 'ISA')
                    if t == 'IRQ':
                        label = '%s %s  %s' % (bus, s.rjust(2, '0'), d.name)
                        sk = int(s)
                    else:
                        label = '[%s]  %s' % (s, d.name)
                        sk = int(s.split('-')[0], 16)
                    groups[key].append((sk, label, d))
            icons = {'Direct memory access (DMA)': 'dev-system', 'Input/output (IO)': 'dev-system',
                     'Interrupt request (IRQ)': 'dev-system', 'Memory': 'dev-system'}
            for g, items in groups.items():
                it = self.store.append(root, [w2kicons.surface(icons[g]), g, ('class', g)])
                for sk, label, d in sorted(items, key=lambda x: (x[0], x[1])):
                    self.store.append(it, [w2kicons.surface(d.icon, 16, d.overlay), label, d])
        self.tv.expand_row(self.store.get_path(root), False)
        for it in expand:
            self.tv.expand_row(self.store.get_path(it), False)
        self.tv.get_selection().select_iter(root)

        def back(store, path, it):
            key = self._key(it)
            if key in opened:
                self.tv.expand_row(path, False)
            if key == chosen:
                self.tv.expand_to_path(path)
                self.tv.set_cursor(path)
        if keep:
            self.store.foreach(back)
        self.win.update_ui()

    def selected(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it][2] if it is not None else None

    # verbs --------------------------------------------------------------------------
    def has_properties(self):
        # Win2K shows the Properties button only while a device is selected
        return isinstance(self.selected(), devices.Device)

    def can_properties(self):
        return isinstance(self.selected(), devices.Device)

    def properties(self):
        d = self.selected()
        if isinstance(d, devices.Device):
            DeviceProperties(self.win, d)

    def _activated(self, tv, path, col):
        d = self.store[self.store.get_iter(path)][2]
        if isinstance(d, devices.Device):
            DeviceProperties(self.win, d)
        elif tv.row_expanded(path):
            tv.collapse_row(path)
        else:
            tv.expand_row(path, False)

    def _button(self, tv, ev):
        if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi:
                tv.set_cursor(pi[0])
            tv.grab_focus()
            self.win.popup_action_menu(ev)
            return True
        return False

    def actions(self):
        d = self.selected()
        items = []
        if isinstance(d, devices.Device):
            if d.status == 'disabled':
                items.append(('_Enable', lambda: self.set_enabled(d, True), True))
            else:
                items.append(('_Disable', lambda: self.set_enabled(d, False), d.can_disable))
            items.append(('_Uninstall', None, False))
            items.append(mmc.SEP)
        items.append(('Sc_an for hardware changes', self.rescan, True))
        return items

    def toolbar(self):
        return [('tb-scan', 'Scan for hardware changes', self.rescan, True)]

    def view_menu(self):
        def mode(m):
            return lambda: self._set_mode(m)
        return [('D_evices by type', mode('type'), True, 'radio-on' if self.mode == 'type' else 'radio'),
                ('De_vices by connection', mode('connection'), True,
                 'radio-on' if self.mode == 'connection' else 'radio'),
                ('Resources by t_ype', mode('resources'), True,
                 'radio-on' if self.mode == 'resources' else 'radio'),
                ('Resources by co_nnection', None, False, 'radio'),
                mmc.SEP,
                ('Sho_w hidden devices', self._toggle_hidden, True,
                 'check-on' if self.show_hidden else 'check'),
                mmc.SEP,
                ('_Print', self.print_, True)]

    def _set_mode(self, m):
        if m != self.mode:
            self.mode = m
            self.populate()

    def print_(self):
        devpages.print_report(self.win, self.devs, self.selected())

    def _toggle_hidden(self, on):
        self.show_hidden = on
        self.populate()

    def set_enabled(self, d, enable):
        if not enable:
            why = subprocess.run([privileged.HELPER, 'device-check', d.syspath], capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr.strip()
            if why:
                w2kui.msgbox(self.win, why, d.name, 'error')
                return
            if w2kui.msgbox(self.win, 'Disabling this device will cause it to stop '
                            'functioning.\n\nDo you really want to disable it?', d.name,
                            'warning', ('_Yes', '_No'), 1) != 0:
                return
            ok, err = privileged.run('device-disable', d.syspath)
        else:
            ok, err = privileged.run('device-enable', d.syspath)
        if not ok:
            if err:
                w2kui.msgbox(self.win, err, d.name, 'error')
            else:
                return                            # the password question was closed: nothing changed
        self.rescan()

    def status(self):
        return ''


class DeviceProperties(w2kui.PropertySheet):
    def __init__(self, win, d):
        super().__init__(win, '%s Properties' % d.name, width=403, height=440)
        self.d = d
        self.win = win
        icon = d.icon
        # General ------------------------------------------------------------------------
        p = self.page('General')
        p.pack_start(w2kui.header_row(w2kicons.image(icon, 32, d.overlay), 32, d.name),
                     False, False, 0)
        p.pack_start(w2kui.hsep(), False, False, 0)
        p.pack_start(w2kui.grid_rows([('Device type:', d.display_class),
                                      ('Manufacturer:', d.manufacturer or 'Unknown'),
                                      ('Location:', d.location or 'Unknown')], col0=90),
                     False, False, 0)
        st = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_wrap_mode(Gtk.WrapMode.WORD)
        tv.set_left_margin(2)
        show = self.show_status = lambda: tv.get_buffer().set_text((d.status_text + '\n\n' + d.advice).strip())
        show()
        st.pack_start(w2kui.white_scroller(tv, -1, 72), False, False, 0)
        bl = {'nodriver': 'Re_install Driver...', 'disabled': 'E_nable Device'}.get(d.status, '_Troubleshooter...')
        b = w2kui.button(bl, width=110)
        b.set_halign(Gtk.Align.END)
        if d.status == 'disabled':
            b.connect('clicked', lambda *_: self._enable())
        else:
            b.set_sensitive(False)
        st.pack_start(b, False, False, 0)
        p.pack_start(w2kui.groupbox('Device status', st), False, False, 4)
        p.pack_start(w2kui.label('Device usage:'), False, False, 0)
        combo = w2kui.combo()
        combo.append_text('Use this device (enable)')
        combo.append_text('Do not use this device (disable)')
        combo.set_active(1 if d.status == 'disabled' else 0)
        combo.set_sensitive(d.can_disable)
        combo.connect('changed', self.changed)
        self.combo = combo
        p.pack_start(combo, False, False, 0)
        self.on_apply = self._apply_usage
        self.apply_adapter = adapterpage.add(self, d)                    # Advanced, for a network adapter

        # Driver -------------------------------------------------------------------------
        self.apply_driver = self._driver_page(d) if d.cls == 'Non-Plug and Play Drivers' else None
        if d.cls not in ('Storage volumes', 'Non-Plug and Play Drivers'):
            mi = devices.modinfo(d.module or d.driver)
            p = self.page('Driver')
            p.pack_start(w2kui.header_row(w2kicons.image(icon, 32), 32, d.name), False, False, 0)
            p.pack_start(w2kui.hsep(), False, False, 0)
            p.pack_start(w2kui.grid_rows([
                ('Driver Provider:', mi['provider'] if (d.module or d.driver) else 'Microsoft'),
                ('Driver Date:', mi['date']),
                ('Driver Version:', mi['version']),
                ('Digital Signer:', mi['signer'])], col0=100), False, False, 0)
            p.pack_start(w2kui.hsep(), False, False, 0)
            for txt, lab, cb in (
                    ('To view details about the driver files loaded for this device, click '
                     'Driver Details.', '_Driver Details...', lambda: self._details(mi)),
                    ('To uninstall the driver files for this device, click Uninstall.',
                     '_Uninstall', None),
                    ('To update the driver files for this device, click Update Driver.',
                     'U_pdate Driver...', self._update_driver)):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                l = w2kui.label(txt, wrap=True)
                l.set_max_width_chars(36)
                row.pack_start(l, True, True, 0)
                b = w2kui.button(lab, cb, width=100)
                b.set_valign(Gtk.Align.START)
                b.set_sensitive(cb is not None)
                row.pack_start(b, False, False, 0)
                p.pack_start(row, False, False, 4)

        # Resources ----------------------------------------------------------------------
        if d.resources:
            p = self.page('Resources')
            p.pack_start(w2kui.header_row(w2kicons.image(icon, 32), 32, d.name), False, False, 0)
            p.pack_start(w2kui.label('Resource settings:'), False, False, 2)
            store = Gtk.ListStore(str, str)
            for t, s in d.resources:
                store.append([t, s])
            rv = Gtk.TreeView(model=store)
            for i, (t, wd) in enumerate((('Resource type', 130), ('Setting', 210))):
                c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
                c.set_fixed_width(wd)
                c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
                c.set_resizable(True)
                rv.append_column(c)
            p.pack_start(w2kui.white_scroller(rv, -1, 100), False, False, 0)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            row.pack_start(w2kui.label('Setting based on:'), False, False, 0)
            cb = w2kui.combo()
            cb.append_text('Current configuration')
            cb.set_active(0)
            cb.set_sensitive(False)
            row.pack_start(cb, True, True, 0)
            p.pack_start(row, False, False, 0)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            chk = Gtk.CheckButton.new_with_mnemonic('_Use automatic settings')
            chk.set_active(True)
            chk.set_sensitive(False)
            row.pack_start(chk, True, True, 0)
            b = w2kui.button('_Change Setting...', width=100)
            b.set_sensitive(False)
            row.pack_start(b, False, False, 0)
            p.pack_start(row, False, False, 0)
            p.pack_start(w2kui.label('Conflicting device list:'), False, False, 0)
            cv = Gtk.TextView()
            cv.set_editable(False)
            cv.get_buffer().set_text('No conflicts.')
            p.pack_start(w2kui.white_scroller(cv, -1, 50), False, False, 0)
        devpages.add_usb_pages(self, d)
        self.apply_power = devpages.add_power_page(self, d)
        self.show_all()

    def _apply_usage(self):
        want_enabled = self.combo.get_active() == 0
        is_enabled = self.d.status != 'disabled'
        if want_enabled != is_enabled:
            view = self.win.view
            if isinstance(view, DevMgrView):
                view.set_enabled(self.d, want_enabled)
        if self.apply_driver and not self.apply_driver():
            return False
        if self.apply_adapter and not self.apply_adapter():
            return False
        return self.apply_power() if self.apply_power else True

    def _driver_page(self, d):
        """The Driver page of a driver without a device (syssetup.dll 1086): status, Start, Stop, startup type"""
        import tpl
        rules, mod, mi = devices.driver_rules(), d.module, devices.modinfo(d.module)
        p = tpl.page(self, 'syssetup', 1086)
        tpl.icon(p, 1100, w2kicons.surface(d.icon, 32))
        p.text(1101, d.name)
        p.text(1087, mod)
        p.text(1089, mi.get('description') or mod)
        for c in (1087, 1089):
            if isinstance(p.w[c], Gtk.Entry):
                p.w[c].set_editable(False)
        ours = bool(rules) and bool(rules.DRIVER_KINDS.match(rules.driver_place(mod)))
        own = 'System' if rules and mod in rules.system_drivers() else 'Demand'
        state = {}

        def look():
            on = not rules or mod in rules.loaded_drivers()
            state['off'] = bool(rules) and mod in rules.disabled_drivers()
            p.text(1094, 'Started' if on else 'Stopped')
            p.sensitive(1095, not on and ours and not state['off'])
            p.sensitive(1096, on and ours and not rules.driver_busy(mod))
            p.combo(1099, [own, 'Disabled'] if ours and own == 'Demand' else [own], 'Disabled' if state['off'] else own)
            if ours:
                d.status = 'ok' if on else 'unwanted' if state['off'] else 'stopped'
                self.show_status()

        def again():
            if isinstance(self.win.view, DevMgrView):
                self.win.view.rescan()

        def control(word):
            def done(res):
                ok, err = res if isinstance(res, tuple) else (False, str(res))
                self.set_sensitive(True)
                if not ok and err:
                    w2kui.msgbox(self, err, d.name, 'error')
                look()
                if ok:
                    again()
            self.set_sensitive(False)
            w2kui.bg(lambda: privileged.run(word, mod), done)
        p.click(1095, lambda: control('driver-start'))
        p.click(1096, lambda: control('driver-stop'))
        p.click(1109, lambda: self._details(mi))
        look()                                           # after click(), which makes a button usable
        p.sensitive(1099, ours and (state['off'] or own == 'Demand' and not rules.needed(mod)))
        p.w[1099].connect('changed', lambda *_: p.w[1099].get_active_text() and (p.w[1099].get_active_text() == 'Disabled') != state['off'] and self.changed())

        def apply():
            want = p.w[1099].get_active_text() == 'Disabled'
            if not ours or want == state['off']:
                return True
            ok, err = privileged.run('driver-startup', mod, 'disabled' if want else 'demand')
            if not ok and err:
                w2kui.msgbox(self, err, d.name, 'error')
            if ok:
                look()
                again()
            return ok
        return apply

    def _enable(self):
        view = self.win.view
        if isinstance(view, DevMgrView):
            view.set_enabled(self.d, True)
        self.destroy()

    def _update_driver(self):
        """Drivers are part of the kernel and firmware packages: Windows Update brings the new ones."""
        if w2kui.msgbox(self, 'The drivers for this device are part of Windows and are updated by Windows Update.\n\nDo you want to '
                        'start Windows Update now?', 'Update Driver', 'question', ('_Yes', '_No'), 0) == 0:
            ctx = self.get_display().get_app_launch_context()
            ctx.set_timestamp(Gtk.get_current_event_time())
            try:
                Gio.AppInfo.create_from_commandline('paneless-windowsupdate', None, 0).launch([], ctx)
            except GLib.Error as e:
                w2kui.msgbox(self, e.message, 'Update Driver', 'error')

    def _details(self, mi):
        d = w2kui.PropertySheet(self, 'Driver File Details', width=380, apply_button=False,
                                buttons=[('OK', lambda: d.destroy())])
        d.nb.set_show_tabs(False)
        d.nb.set_show_border(False)
        p = d.page('x', border=6)
        p.pack_start(w2kui.header_row(w2kicons.image(self.d.icon, 32), 32, self.d.name),
                     False, False, 0)
        p.pack_start(w2kui.label('Driver files:'), False, False, 0)
        store = Gtk.ListStore(object, str)
        for f in mi['files'] + mi.get('firmware', []):
            store.append([w2kicons.surface('appwindow'), devpages.shown(f)])
        tv = Gtk.TreeView(model=store)
        tv.set_search_column(1)
        tv.set_headers_visible(False)
        c = Gtk.TreeViewColumn()
        pr = Gtk.CellRendererPixbuf()
        tr = Gtk.CellRendererText()
        c.pack_start(pr, False)
        c.pack_start(tr, True)
        w2kui.surface_attr(c, pr, 0)
        c.add_attribute(tr, 'text', 1)
        tv.append_column(c)
        p.pack_start(w2kui.white_scroller(tv, -1, 110), False, False, 0)
        p.pack_start(w2kui.grid_rows([('Provider:', mi['provider']),
                                      ('File version:', mi['version']),
                                      ('Copyright:', mi.get('license') or 'Not available'),
                                      ('Description:', mi.get('description') or '')],
                                     col0=80), False, False, 4)
        d.show_all()


def make_node(standalone=False):
    title = 'Device Manager' if not standalone else 'Device Manager on local computer'
    return mmc.Node(title, 'devmgr', children=[], view=DevMgrView, help_text=HELP)


class OneDevice(DevMgrView):
    """stands in for the console when only the Properties of one device are shown"""

    def __init__(self, win):
        self.win = win

    def rescan(self):
        pass


def one_device(syspath):
    """the Properties of this device alone (Configure of a network connection); False: there is no such device"""
    d = next((d for d in devices.scan() if d.syspath == syspath), None)
    if d is None:
        return False
    host = Gtk.Window()                                      # never shown
    host.view = OneDevice(host)
    sheet = DeviceProperties(host, d)
    sheet.set_transient_for(None)
    sheet.set_icon_name('network-wired')
    sheet.set_position(Gtk.WindowPosition.CENTER)
    host.view.win = sheet
    sheet.connect('destroy', lambda *_: Gtk.main_quit())
    sheet.present()
    Gtk.main()
    return True


def main(*args):
    """devmgmt [--device SYSPATH]: with a device, its Properties open too. devmgmt --adapter CARD: the Properties of a network adapter alone"""
    if len(args) == 2 and args[0] == '--adapter' and adapter.device(args[1]) and one_device(adapter.device(args[1])):
        return
    if len(args) == 2 and args[0] == '--device':
        DevMgrView.wanted = args[1]
    node = make_node(True)
    win = mmc.MMCWindow('Device Manager', 'devmgr', [node], show_tree=False, size=(600, 480),
                        help_text=HELP)
    mmc.run_console(win)
