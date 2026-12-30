"""Bluetooth in the Win2K idiom: 'Bluetooth Devices' property sheet (Devices / Options /
Hardware), device Properties, pairing prompts (org.bluez.Agent1 UI) and the
'Add Bluetooth Device Wizard' (Wizard97: watermark welcome/finish pages, header pages,
< Back / Next > / Cancel)."""
import random

from gi.repository import Gtk, Gdk, GLib, Pango

from . import common
from . import bt_backend
from .common import label, button, group, icon


# ============================================================================ agent UI
class AgentUI:
    """Answers BlueZ pairing requests with Win2K message boxes."""

    def __init__(self, parent_getter=lambda: None):
        self.parent = parent_getter
        self.open = []

    def _box(self, text, kind, buttons, cb, extra=None):
        d = common.MessageBox(self.parent(), text, kind, 'Bluetooth Devices', buttons, cb, extra)
        d.set_keep_above(True)
        self.open.append(d)
        d.connect('destroy', lambda *_: d in self.open and self.open.remove(d))
        return d

    def confirm(self, dev, code, reply):
        self._box('Bluetooth Pairing Request\n\nDoes the passkey below match the one shown on '
                  '"%s"?\n\n        %s\n\nClick Yes only if both devices show the same passkey.'
                  % (dev, code), Gtk.MessageType.QUESTION, ('_Yes', '_No'),
                  lambda r: reply(r == 'Yes'))

    def authorize(self, dev, service, reply):
        txt = ('"%s" wants to use the %s service on this computer.\n\nDo you want to allow this?'
               % (dev, service)) if service else ('"%s" wants to connect to this computer.\n\n'
                                                  'Do you want to allow this?' % dev)
        self._box(txt, Gtk.MessageType.QUESTION, ('_Yes', '_No'), lambda r: reply(r == 'Yes'))

    def display_code(self, dev, code):
        self._box('To pair with "%s", type this passkey on the device and then press ENTER:'
                  '\n\n        %s' % (dev, code), Gtk.MessageType.INFO, ('OK',), None)

    def _entry(self, dev, text, reply, numeric):
        e = Gtk.Entry(visibility=True, width_chars=16, activates_default=True)
        if numeric:
            e.set_input_purpose(Gtk.InputPurpose.DIGITS)

        def resp(r):
            v = e.get_text().strip()
            if r != 'OK' or not v:
                return reply(None)
            if numeric:
                return reply(int(v) if v.isdigit() and int(v) <= 999999 else None)
            reply(v)
        d = self._box(text % dev, Gtk.MessageType.QUESTION, ('OK', 'Cancel'), resp, e)
        e.connect('activate', lambda *_: d.respond('OK'))
        e.grab_focus()

    def request_pin(self, dev, reply, preset=None):
        if preset:
            return reply(preset)
        self._entry(dev, 'Type the Bluetooth passkey (PIN) for "%s".\n\nIf the device has a fixed '
                         'passkey, it is in the device documentation (often 0000).', reply, False)

    def request_passkey(self, dev, reply):
        self._entry(dev, 'Type the 6-digit passkey shown on "%s".', reply, True)

    def cancel(self):
        for d in list(self.open):
            d.destroy()


class WizardAgentUI(AgentUI):
    """Agent UI used while the wizard pairs: applies the passkey option chosen on its page."""

    def __init__(self, wizard):
        super().__init__(lambda: wizard)
        self.wizard = wizard

    def request_pin(self, dev, reply, preset=None):
        mode, value = self.wizard.passkey_choice()
        if mode == 'doc' and value:
            return reply(value)
        if mode == 'auto':                       # legacy keyboards: we choose, user types it
            pin = '%04d' % random.randint(0, 9999) if mode == 'auto' else value
            self.display_code(dev, pin)
            return reply(pin)
        return AgentUI.request_pin(self, dev, reply)

    def request_passkey(self, dev, reply):
        mode, value = self.wizard.passkey_choice()
        if mode == 'doc' and value and value.isdigit():
            return reply(int(value))
        AgentUI.request_passkey(self, dev, reply)


# ============================================================================ devices sheet
def bt_error(parent, what, msg):
    common.message(parent, '%s\n\n%s' % (what, msg.strip()), Gtk.MessageType.ERROR, 'Bluetooth Devices')


class DevicePropsSheet(common.Sheet):
    def __init__(self, be, dev, parent):
        self.be, self.dev = be, dev
        super().__init__('%s Properties' % dev.name, dev.win_icon, width=360, parent=parent,
                         buttons=(('OK', self.on_ok), ('Cancel', None), ('_Apply', self.apply)))
        p = self.page('General')
        top = Gtk.Box(spacing=12)
        top.pack_start(icon(dev.win_icon, 32), False, False, 0)
        self.name = Gtk.Entry(text=dev.name)
        top.pack_start(self.name, True, True, 0)
        p.pack_start(top, False, False, 0)
        p.pack_start(Gtk.Separator(), False, False, 2)
        g, self.w = common.grid_rows([('Device type:', dev.type_text),
                                      ('Address:', dev.address),
                                      ('Paired:', 'Yes' if dev.paired else 'No'),
                                      ('Connection status:', dev.status_text)])
        p.pack_start(g, False, False, 0)
        self.trusted = Gtk.CheckButton.new_with_mnemonic(
            '_Allow this device to connect to this computer automatically')
        self.trusted.set_active(dev.trusted)
        p.pack_start(self.trusted, False, False, 4)
        row = Gtk.Box(spacing=6)
        self.conn_btn = button('Dis_connect' if dev.connected else '_Connect', self.toggle_conn,
                               dev.paired or dev.connected)
        row.pack_start(self.conn_btn, False, False, 0)
        p.pack_start(row, False, False, 0)
        s = self.page('Services')
        s.pack_start(label('This Bluetooth device offers the following services:', wrap=True),
                     False, False, 0)
        tv, store = common.list_view([('Service', 300)])
        for n in bt_backend.service_names(dev.uuids) or ['(none reported)']:
            store.append([n, None])
        sw = common.sunken(tv)
        sw.set_size_request(-1, 160)
        s.pack_start(sw, True, True, 0)
        self.show_all()

    def toggle_conn(self):
        if common.readonly_refused(self):
            return
        self.conn_btn.set_sensitive(False)

        def fin(ok, msg):
            self.conn_btn.set_sensitive(True)
            if not ok:
                bt_error(self, 'Could not %s "%s".' % ('disconnect' if self.dev.connected
                                                       else 'connect to', self.dev.name), msg)
            d = self.be.device(self.dev.path)
            if d:
                self.dev = d
                self.w['Connection status:'].set_text(d.status_text)
                self.conn_btn.set_label('Dis_connect' if d.connected else '_Connect')
        if self.dev.connected:
            self.be.disconnect_device(self.dev.path, fin)
        else:
            self.be.connect_device(self.dev.path, fin)

    def apply(self):
        name = self.name.get_text().strip()
        changed = (name and name != self.dev.name) or self.trusted.get_active() != self.dev.trusted
        if changed and common.readonly_refused(self):
            return False
        if name and name != self.dev.name:
            self.be.set_alias(self.dev.path, name)
        if self.trusted.get_active() != self.dev.trusted:
            self.be.set_trusted(self.dev.path, self.trusted.get_active())
        return True

    def on_ok(self):
        if self.apply() is not False:
            self.destroy()


class DevicesSheet(common.Sheet):
    def __init__(self, be, app=None, opener=None):
        self.be = be
        self.opener = opener
        super().__init__('Bluetooth Devices', 'paneless-bluetooth', width=400, app=app,
                         buttons=(('OK', self.on_ok), ('Cancel', None), ('_Apply', self.on_apply)))
        self.buttons['Apply'].set_sensitive(False)

        # ---- Devices tab
        p = self.page('Devices')
        self.store = Gtk.ListStore(str, str, str, str, object)
        tv = self.tv = Gtk.TreeView(model=self.store)
        for i, (t, w) in enumerate((('Name', 150), ('Type', 100), ('Status', 90))):
            c = Gtk.TreeViewColumn(t)
            if i == 0:
                pr = Gtk.CellRendererPixbuf()
                c.pack_start(pr, False)
                c.add_attribute(pr, 'icon-name', 0)
            tr = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
            c.pack_start(tr, True)
            c.add_attribute(tr, 'text', i + 1)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            tv.append_column(c)
        tv.get_selection().connect('changed', lambda *_: self._sens())
        tv.connect('row-activated', lambda *_: self.on_props())
        tv.connect('button-press-event', self._on_button)
        sw = common.sunken(tv)
        sw.set_size_request(-1, 220)
        p.pack_start(sw, True, True, 0)
        row = Gtk.Box(spacing=6)
        self.add_btn = button('A_dd...', self.on_add)
        self.rm_btn = button('_Remove', self.on_remove)
        self.pr_btn = button('P_roperties', self.on_props)
        row.pack_start(self.add_btn, False, False, 0)
        row.pack_start(self.rm_btn, False, False, 0)
        row.pack_end(self.pr_btn, False, False, 0)
        p.pack_start(row, False, False, 0)

        # ---- Options tab
        o = self.page('Options')
        d = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.disc = Gtk.CheckButton.new_with_mnemonic(
            '_Turn discovery on (allow Bluetooth devices to find this computer)')
        d.pack_start(self.disc, False, False, 0)
        d.pack_start(label('To protect your privacy, turn discovery on only when you want a '
                           'Bluetooth device to find this computer.', wrap=True, width=52),
                     False, False, 0)
        o.pack_start(group('Discovery', d), False, False, 0)
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pairable = Gtk.CheckButton.new_with_mnemonic(
            '_Allow Bluetooth devices to connect to this computer')
        self.powered = Gtk.CheckButton.new_with_mnemonic('Turn the Bluetooth _radio on')
        c.pack_start(self.pairable, False, False, 0)
        c.pack_start(self.powered, False, False, 0)
        o.pack_start(group('Connections', c), False, False, 0)
        n = Gtk.Box(spacing=8)
        self.alias = Gtk.Entry(width_chars=24)
        nl = label('Computer _name:', mnemonic=True)
        nl.set_mnemonic_widget(self.alias)
        n.pack_start(nl, False, False, 0)
        n.pack_start(self.alias, True, True, 0)
        o.pack_start(group('Identification', n), False, False, 0)
        for w in (self.disc, self.pairable, self.powered):
            w.connect('toggled', self._dirty)
        self.alias.connect('changed', self._dirty)

        # ---- Hardware tab
        h = self.page('Hardware')
        h.pack_start(label('Devices:'), False, False, 0)
        htv, self.hstore = common.list_view([('Name', 200), ('Type', 130)], icon_col=True)
        hsw = common.sunken(htv)
        hsw.set_size_request(-1, 80)
        h.pack_start(hsw, False, False, 0)
        hg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.hw_lbls = {}
        for k in ('Manufacturer:', 'Location:', 'Device status:', 'Address:'):
            r = Gtk.Box(spacing=8)
            l = label(k)
            l.set_size_request(100, -1)
            r.pack_start(l, False, False, 0)
            self.hw_lbls[k] = label('')
            r.pack_start(self.hw_lbls[k], True, True, 0)
            hg.pack_start(r, False, False, 0)
        h.pack_start(group('Device Properties', hg), False, False, 0)

        self._loading = False
        be.subscribe(lambda: GLib.idle_add(self.refresh))
        self.refresh(options=True)
        self.show_all()
        self._sens()

    def _dirty(self, *_):
        if not self._loading:
            self.buttons['Apply'].set_sensitive(True)

    def refresh(self, options=False):
        ad = self.be.adapter()
        sel = self.selected()
        keep = sel.path if sel else None
        self.store.clear()
        for d in self.be.devices(ad['path'] if ad else None):
            if not d.paired and not d.connected:
                continue
            it = self.store.append([d.win_icon, d.name, d.type_text, d.status_text, d])
            if d.path == keep:
                self.tv.get_selection().select_iter(it)
        if options or not self.buttons['Apply'].get_sensitive():
            self._loading = True
            if ad:
                self.disc.set_active(ad['discoverable'])
                self.pairable.set_active(ad['pairable'])
                self.powered.set_active(ad['powered'])
                self.alias.set_text(ad['name'])
            self._loading = False
        self.hstore.clear()
        if ad:
            self.hstore.append(['paneless-bluetooth', 'Bluetooth Radio (%s)' %
                                ad['path'].rsplit('/', 1)[-1], 'Bluetooth Radios', None])
            mod = ad.get('modalias') or ''
            self.hw_lbls['Manufacturer:'].set_text('Intel Corporation' if 'v8087' in mod else
                                                   (mod or 'Unknown'))
            self.hw_lbls['Location:'].set_text('Located on USB Root Hub' if mod.startswith('usb')
                                               else 'On board')
            self.hw_lbls['Device status:'].set_text('This device is working properly.' if
                                                    ad['powered'] else 'This device is turned off.')
            self.hw_lbls['Address:'].set_text(ad['address'])
        self._sens()
        return False

    def selected(self):
        if not hasattr(self, 'tv'):
            return None
        m, it = self.tv.get_selection().get_selected()
        return m[it][4] if it else None

    def _sens(self):
        s = self.selected() is not None
        self.rm_btn.set_sensitive(s)
        self.pr_btn.set_sensitive(s)

    def _on_button(self, w, ev):
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == 3:
            p = w.get_path_at_pos(int(ev.x), int(ev.y))
            if p:
                w.get_selection().select_path(p[0])
                d = self.selected()
                m = common.popup_menu([
                    ('Dis_connect' if d.connected else '_Connect', lambda: self.toggle_conn(d)),
                    ('_Send a File...', lambda: self.on_send(d)),
                    None, ('_Remove', self.on_remove), None,
                    ('P_roperties', self.on_props, True, True)])
                m.attach_to_widget(self)
                m.popup_at_pointer(ev)
                return True
        return False

    def toggle_conn(self, d):
        if common.readonly_refused(self):
            return

        def fin(ok, msg):
            if not ok:
                bt_error(self, 'Could not connect to "%s".' % d.name, msg)
        (self.be.disconnect_device if d.connected else self.be.connect_device)(d.path, fin)

    def on_add(self):
        if self.opener:
            self.opener['wizard']()

    def on_remove(self):
        d = self.selected()
        if not d:
            return
        if not common.ask(self, 'Are you sure you want to remove "%s"?\n\nTo use this device again, '
                                'you must add it again.' % d.name, 'Remove Bluetooth Device'):
            return
        if common.readonly_refused(self):
            return
        self.be.remove(d.path, lambda ok, msg: ok or bt_error(self, 'Could not remove the device.',
                                                             msg))

    def on_props(self):
        d = self.selected()
        if d:
            DevicePropsSheet(self.be, d, self)

    def on_apply(self):
        ad = self.be.adapter()
        if not ad:
            return True
        if common.readonly_refused(self):
            return False
        errs = []
        note = lambda ok, msg: ok or errs.append(msg) or bt_error(self, 'The setting could not be changed.', msg)  # noqa
        if self.powered.get_active() != ad['powered']:
            self.be.set_powered(self.powered.get_active(), note)
        if self.disc.get_active() != ad['discoverable']:
            self.be.set_adapter('Discoverable', GLib.Variant('b', self.disc.get_active()), note)
        if self.pairable.get_active() != ad['pairable']:
            self.be.set_adapter('Pairable', GLib.Variant('b', self.pairable.get_active()), note)
        name = self.alias.get_text().strip()
        if name and name != ad['name']:
            self.be.set_adapter('Alias', GLib.Variant('s', name), note)
        self.buttons['Apply'].set_sensitive(False)
        return True

    def on_ok(self):
        if not self.buttons['Apply'].get_sensitive() or self.on_apply():
            self.destroy()

    def on_send(self, d):
        send_file(self, d)


def send_file(parent, d):
    """Pick files with the common Open box and hand them to blueman's sender (it needs blueman-applet running)."""
    c = Gtk.FileChooserDialog(title='Send a File to %s' % d.name, transient_for=parent, modal=True,
                              action=Gtk.FileChooserAction.OPEN, select_multiple=True)
    c.add_buttons('_Open', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
    c.set_default_response(Gtk.ResponseType.OK)
    files = c.get_filenames() if c.run() == Gtk.ResponseType.OK else []
    c.destroy()
    if not files:
        return
    if common.MOCK:
        return common.message(parent, 'Send %s to %s' % (files, d.address))
    common.spawn(['sh', '-c', 'pgrep -u "$(id -u)" -f blueman-applet >/dev/null || '
                              '(blueman-applet >/dev/null 2>&1 &); exec blueman-sendto "$@"',
                  'sh', '--device=' + d.address] + files)


# ============================================================================ wizard
class AddDeviceWizard(Gtk.Window):
    W, H = 497, 314           # Wizard97 page area at 96 dpi (watermark 164 x 314)

    def __init__(self, be, app=None):
        super().__init__(title='Add Bluetooth Device Wizard')
        common.setup_css()
        if app:
            self.set_application(app)
        self.be = be
        self.set_icon_name('paneless-bluetooth')
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        common.dialog_frame(self)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(False)
        self.agent_ui = WizardAgentUI(self)
        be.register_agent(self.agent_ui, default=False)
        self.target = None
        self.result = (False, '')
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(outer)
        self.stack = Gtk.Stack()
        self.stack.set_size_request(self.W, self.H)
        outer.pack_start(self.stack, True, True, 0)
        outer.pack_start(common.etched(), False, False, 0)
        row = Gtk.Box(spacing=0)
        row.set_border_width(10)
        self.back = button('< _Back', self.go_back)
        self.next = button('_Next >', self.go_next)
        self.cancel = button('Cancel', self.on_cancel)
        row.pack_end(self.cancel, False, False, 0)
        row.pack_end(Gtk.Box(), False, False, 4)
        row.pack_end(self.next, False, False, 0)
        row.pack_end(self.back, False, False, 0)
        outer.pack_start(row, False, False, 0)

        self.pages = ['welcome', 'search', 'passkey', 'progress', 'finish']
        self.stack.add_named(self._welcome(), 'welcome')
        self.stack.add_named(self._search(), 'search')
        self.stack.add_named(self._passkey(), 'passkey')
        self.stack.add_named(self._progress(), 'progress')
        self.stack.add_named(self._finish(), 'finish')
        be.subscribe(lambda: GLib.idle_add(self._refresh_found))
        self.connect('destroy', lambda *_: self._cleanup())
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and
                     (self.on_cancel() or True))
        self.show_all()
        self.show_page('welcome')

    # ------------------------------------------------------------- page builders
    def _exterior(self, title, body_widgets):
        h = Gtk.Box()
        h.pack_start(common.art_image('wizard-watermark'), False, False, 0)
        ev = Gtk.EventBox()
        ev.get_style_context().add_class('paneless-wizard-header')
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        v.set_margin_start(14)
        v.set_margin_end(14)
        v.set_margin_top(12)
        t = common.big_title(title, 12, 30)
        v.pack_start(t, False, False, 0)
        for w in body_widgets:
            v.pack_start(w, False, False, 0)
        ev.add(v)
        h.pack_start(ev, True, True, 0)
        return h

    def _interior(self, title, subtitle, content):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        ev = Gtk.EventBox()
        ev.get_style_context().add_class('paneless-wizard-header')
        hb = Gtk.Box()
        hb.set_size_request(-1, 58)
        tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        tv.set_margin_start(21)
        tv.set_margin_top(10)
        tl = label(title)
        tl.get_style_context().add_class('paneless-wizard-title')
        tv.pack_start(tl, False, False, 0)
        sl = label(subtitle, wrap=True, width=60)
        sl.set_margin_start(16)
        tv.pack_start(sl, False, False, 0)
        hb.pack_start(tv, True, True, 0)
        ic = common.art_image('wizard-header')
        ic.set_margin_end(8)
        ic.set_valign(Gtk.Align.CENTER)
        hb.pack_end(ic, False, False, 0)
        ev.add(hb)
        v.pack_start(ev, False, False, 0)
        v.pack_start(common.etched(), False, False, 0)
        content.set_margin_start(40)
        content.set_margin_end(24)
        content.set_margin_top(12)
        content.set_margin_bottom(6)
        v.pack_start(content, True, True, 0)
        return v

    def _welcome(self):
        self.ready = Gtk.CheckButton.new_with_mnemonic('_My device is set up and ready to be found.')
        self.ready.connect('toggled', lambda *_: self._buttons())
        return self._exterior('Welcome to the Add Bluetooth Device Wizard', [
            label('This wizard helps you add a Bluetooth device, such as a mouse, keyboard, '
                  'headset, phone or computer, to this computer.', wrap=True, width=44),
            label('Before you continue, turn the device on and make it discoverable. Refer to '
                  'the documentation that came with the device to learn how.', wrap=True, width=44),
            self.ready, label('To continue, click Next.')])

    def _search(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.fstore = Gtk.ListStore(str, str, str, object)
        tv = self.ftv = Gtk.TreeView(model=self.fstore)
        tv.set_headers_visible(False)
        c = Gtk.TreeViewColumn('Device')
        pr = Gtk.CellRendererPixbuf()
        pr.set_property('stock-size', Gtk.IconSize.DND)
        c.pack_start(pr, False)
        c.add_attribute(pr, 'icon-name', 0)
        tr = Gtk.CellRendererText()
        c.pack_start(tr, True)
        c.add_attribute(tr, 'markup', 1)
        tv.append_column(c)
        tv.get_selection().connect('changed', lambda *_: self._buttons())
        tv.connect('row-activated', lambda *_: self.go_next())
        sw = common.sunken(tv)
        sw.set_size_request(-1, 150)
        v.pack_start(sw, True, True, 0)
        r = Gtk.Box(spacing=8)
        self.search_lbl = label('')
        r.pack_start(self.search_lbl, True, True, 0)
        r.pack_end(button('_Search Again', self.start_search), False, False, 0)
        v.pack_start(r, False, False, 0)
        v.pack_start(label('If you don\'t see the device that you want to add, make sure that it '
                           'is turned on and discoverable, and then click Search Again.',
                           wrap=True, width=58), False, False, 0)
        return self._interior('Select the Bluetooth device that you want to add.',
                              'Turn the device on and make it discoverable.', v)

    def _passkey(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.pack_start(label('To help secure the connection, a passkey can be used. For the best '
                           'security, use the passkey options that your device supports.',
                           wrap=True, width=58), False, False, 0)
        self.pk_auto = Gtk.RadioButton.new_with_mnemonic(
            None, '_Let the computer and the device agree on a passkey (recommended)')
        self.pk_doc = Gtk.RadioButton.new_with_mnemonic_from_widget(
            self.pk_auto, '_Use the passkey found in the documentation:')
        self.pk_none = Gtk.RadioButton.new_with_mnemonic_from_widget(
            self.pk_auto, '_Don\'t use a passkey')
        self.pk_entry = Gtk.Entry(width_chars=16, max_length=16)
        self.pk_entry.set_sensitive(False)
        self.pk_doc.connect('toggled', lambda b: self.pk_entry.set_sensitive(b.get_active()))
        v.pack_start(self.pk_auto, False, False, 0)
        r = Gtk.Box(spacing=8)
        r.pack_start(self.pk_doc, False, False, 0)
        r.pack_start(self.pk_entry, False, False, 0)
        v.pack_start(r, False, False, 0)
        v.pack_start(self.pk_none, False, False, 0)
        v.pack_start(label('Newer devices show a passkey on both the computer and the device; '
                           'you will be asked to confirm that they match.', wrap=True, width=58),
                     False, False, 6)
        return self._interior('Do you need a passkey to add your device?',
                              'To answer this question, refer to the documentation for your device.', v)

    def _progress(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.prog_lbl = label('Connecting to the device...', wrap=True, width=58)
        v.pack_start(self.prog_lbl, False, False, 0)
        self.prog = Gtk.ProgressBar()
        v.pack_start(self.prog, False, False, 0)
        self.prog_detail = label('', wrap=True, width=58)
        v.pack_start(self.prog_detail, False, False, 0)
        return self._interior('Adding the Bluetooth device',
                              'Please wait while the wizard installs the device.', v)

    def _finish(self):
        self.fin_text = label('', wrap=True, width=44)
        page = self._exterior('Completing the Add Bluetooth Device Wizard',
                              [self.fin_text, label('To close this wizard, click Finish.')])
        return page

    # ------------------------------------------------------------- navigation
    def show_page(self, name):
        self.cur = name
        self.stack.set_visible_child_name(name)
        if name == 'search':
            self.start_search()
        self._buttons()

    def _buttons(self):
        n = getattr(self, 'cur', 'welcome')
        self.back.set_sensitive(n in ('search', 'passkey'))
        self.next.set_label('_Finish' if n == 'finish' else '_Next >')
        if n == 'welcome':
            self.next.set_sensitive(self.ready.get_active())
        elif n == 'search':
            self.next.set_sensitive(self._sel() is not None)
        elif n == 'progress':
            self.next.set_sensitive(False)
            self.cancel.set_sensitive(True)
        else:
            self.next.set_sensitive(True)
        self.cancel.set_sensitive(n != 'finish')
        self.next.grab_default() if self.next.get_can_default() else None

    def go_back(self):
        i = self.pages.index(self.cur)
        if i > 0:
            self.show_page(self.pages[i - 1])

    def go_next(self):
        if self.cur == 'finish':
            return self.destroy()
        if self.cur == 'welcome':
            return self.show_page('search')
        if self.cur == 'search':
            if not self._sel():
                return
            self.target = self._sel()
            self.be.stop_discovery()
            if self.target.paired:
                self.show_page('progress')
                return self.after_pair(True, '')
            return self.show_page('passkey')
        if self.cur == 'passkey':
            if self.pk_doc.get_active() and not self.pk_entry.get_text().strip():
                common.message(self, 'Type the passkey found in the device documentation.',
                               Gtk.MessageType.ERROR)
                return
            if common.readonly_refused(self):
                return
            self.show_page('progress')
            self.start_pair()

    def on_cancel(self):
        if self.cur == 'progress' and self.target:
            self.be.cancel_pairing(self.target.path)
        self.destroy()

    def passkey_choice(self):
        if self.pk_doc.get_active():
            return 'doc', self.pk_entry.get_text().strip()
        if self.pk_none.get_active():
            return 'none', ''
        return 'auto', ''

    # ------------------------------------------------------------- discovery
    def start_search(self):
        ad = self.be.adapter()
        if not ad:
            self.search_lbl.set_text('No Bluetooth radio was found.')
            return
        if not ad['powered']:
            self.search_lbl.set_text('The Bluetooth radio is turned off.')
            return
        if common.READONLY:
            self.search_lbl.set_text('Read-only test mode: showing known devices only.')
        else:
            self.search_lbl.set_text('Searching for Bluetooth devices...')
            self.be.start_discovery(lambda ok, msg: ok or self.search_lbl.set_text(
                'The search could not be started.'))
        self._refresh_found()

    def _sel(self):
        if not hasattr(self, 'ftv'):
            return None
        m, it = self.ftv.get_selection().get_selected()
        return m[it][3] if it else None

    def _refresh_found(self):
        if getattr(self, 'cur', '') != 'search':
            return False
        sel = self._sel()
        keep = sel.path if sel else None
        self.fstore.clear()
        for d in self.be.devices():
            if d.paired and d.connected:
                continue
            if not d.paired and not getattr(d, 'has_name', True) and d.rssi is None:
                continue
            esc = GLib.markup_escape_text
            sub = '%s%s' % (d.type_text, ' - Paired, not connected' if d.paired else
                            ' - New device')
            it = self.fstore.append([d.win_icon, '%s\n<small>%s</small>' % (esc(d.name), esc(sub)),
                                     d.path, d])
            if d.path == keep:
                self.ftv.get_selection().select_iter(it)
        self._buttons()
        return False

    # ------------------------------------------------------------- pairing
    def start_pair(self):
        d = self.target
        self.prog_lbl.set_text('Connecting to "%s"...' % d.name)
        self.prog_detail.set_text('If the device shows a passkey, compare it with the one shown '
                                  'on this computer.')
        self.pulse = GLib.timeout_add(250, common.fill_again, self.prog)
        mode, _ = self.passkey_choice()
        self.be.pair(d.path, self.after_pair)

    def after_pair(self, ok, msg):
        d = self.target
        if not ok and 'AlreadyExists' not in msg:
            return self.done(False, msg)
        self.prog_lbl.set_text('Installing "%s"...' % d.name)
        self.prog_detail.set_text('Allowing the device to reconnect automatically.')
        if not hasattr(self, 'pulse'):
            self.pulse = GLib.timeout_add(250, common.fill_again, self.prog)
        self.be.set_trusted(d.path, True, lambda *_: self.be.connect_device(
            d.path, lambda ok2, msg2: self.done(True, '' if ok2 else msg2)))

    def done(self, ok, msg):
        if hasattr(self, 'pulse'):
            GLib.source_remove(self.pulse)
            del self.pulse
        d = self.target
        if ok:
            txt = 'The Bluetooth device "%s" was successfully added to this computer.' % d.name
            if d.icon and d.icon.startswith('audio'):
                txt += '\n\nThe device now appears in Sounds and Multimedia (Volume Control) ' \
                       'as an audio device.'
            if msg:
                txt += '\n\nThe device was paired but could not be connected right now. It will ' \
                       'connect the next time it is turned on near this computer.'
        else:
            txt = ('The Bluetooth device "%s" could not be added.\n\nMake sure the device is turned '
                   'on and discoverable, then run this wizard again.' % (d.name if d else ''))
            if msg:
                txt += '\n\n(%s)' % msg.strip().split(' ')[0]
        self.fin_text.set_text(txt)
        self.show_page('finish')

    def _cleanup(self):
        try:
            self.be.stop_discovery()
        except Exception:
            pass
