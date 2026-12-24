"""'Available Wireless Networks' chooser in the Win2K dialog idiom.

Handles open / OWE / WEP / WPA(2)-Personal / WPA3-Personal (SAE) networks directly,
hidden networks through "Add...", and 802.1X networks with a user name and password
(Protected EAP); only certificates of the user's own still need nm-connection-editor.  Keys go straight to NetworkManager
(which stores them in its own keyfile store) and are never written to logs.
"""
import re

from gi.repository import Gtk, GLib, Pango

from . import common
from .common import label, button, icon

PERSONAL = ('wpa-psk', 'sae', 'wep')


class ConnectingDialog(Gtk.Window):
    def __init__(self, parent, ssid):
        super().__init__(title='Connecting')
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_resizable(False)
        self.set_deletable(False)
        self.set_type_hint(2)   # DIALOG
        common.dialog_frame(self)
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        box = Gtk.Box(spacing=12)
        box.set_border_width(12)
        box.pack_start(icon('ment2k-conn-lan-connecting', 32), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.pack_start(label('Connecting to %s...' % ssid), False, False, 0)
        self.bar = Gtk.ProgressBar()
        self.bar.set_size_request(230, -1)
        v.pack_start(self.bar, False, False, 0)
        box.pack_start(v, True, True, 0)
        self.add(box)
        self.t = GLib.timeout_add(250, common.fill_again, self.bar)
        self.connect('destroy', lambda *_: GLib.source_remove(self.t))
        self.show_all()


class AddNetworkDialog(Gtk.Dialog):
    """'Wireless Network Properties' for a network that does not broadcast its name."""
    SECS = [('open', 'Open'), ('wpa-psk', 'WPA2-Personal'), ('sae', 'WPA3-Personal'),
            ('wep', 'Shared (WEP)'), ('enterprise', 'WPA2-Enterprise')]

    def __init__(self, parent):
        super().__init__(title='Wireless Network Properties', transient_for=parent, modal=True)
        self.set_resizable(False)
        nb = Gtk.Notebook()
        nb.get_style_context().add_class('ment2k-sheet')
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.set_border_width(8)
        nb.append_page(page, Gtk.Label(label='Association'))
        g = Gtk.Grid(column_spacing=8, row_spacing=6)
        self.ssid = Gtk.Entry(width_chars=24)
        g.attach(label('Network name (SSID):'), 0, 0, 1, 1)
        g.attach(self.ssid, 1, 0, 1, 1)
        page.pack_start(g, False, False, 0)
        g2 = Gtk.Grid(column_spacing=8, row_spacing=6)
        self.sec = Gtk.ComboBoxText()
        for k, t in self.SECS:
            self.sec.append(k, t)
        self.sec.set_active_id('wpa-psk')
        self.key = Gtk.Entry(visibility=False, width_chars=24)
        self.key2 = Gtk.Entry(visibility=False, width_chars=24)
        g2.attach(label('Network Authentication:'), 0, 0, 1, 1)
        g2.attach(self.sec, 1, 0, 1, 1)
        g2.attach(label('Network key:'), 0, 1, 1, 1)
        g2.attach(self.key, 1, 1, 1, 1)
        g2.attach(label('Confirm network key:'), 0, 2, 1, 1)
        g2.attach(self.key2, 1, 2, 1, 1)
        page.pack_start(common.group('Wireless network key', g2), False, False, 0)
        self.sec.connect('changed', self._sens)
        self._sens()
        area = self.get_content_area()
        area.set_border_width(6)
        area.pack_start(nb, True, True, 0)
        self.add_button('OK', Gtk.ResponseType.OK)
        self.add_button('Cancel', Gtk.ResponseType.CANCEL)
        for b in self.get_action_area().get_children():
            b.get_style_context().add_class('ment2k-button')
        self.set_default_response(Gtk.ResponseType.OK)
        self.show_all()

    def _sens(self, *_):
        on = self.sec.get_active_id() in PERSONAL
        self.key.set_sensitive(on)
        self.key2.set_sensitive(on)


class CredentialsDialog(Gtk.Dialog):
    """User name, password and domain for a network with 802.1X (Protected EAP, secured password)"""

    def __init__(self, parent, ssid):
        super().__init__(title='Enter Credentials', transient_for=parent, modal=True)
        self.set_resizable(False)
        self.get_style_context().add_class('ment2k-no-letter-keys')
        self.user, self.pw, self.domain, self.server = (Gtk.Entry(width_chars=26, activates_default=True) for _ in range(4))
        self.pw.set_visibility(False)
        self.pw.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.check = Gtk.CheckButton.new_with_mnemonic('_Validate server certificate')
        self.check.set_active(True)
        box = self.get_content_area()
        box.set_border_width(10)
        box.set_spacing(8)
        top = Gtk.Box(spacing=10)
        top.pack_start(icon('ment2k-wireless-network', 32), False, False, 0)
        top.pack_start(label('Type the user name and password that you use for the network "%s".' % ssid, wrap=True, width=40), True, True, 0)
        box.pack_start(top, False, False, 0)
        g = Gtk.Grid(column_spacing=8, row_spacing=6)
        for n, (t, e) in enumerate((('_User name:', self.user), ('_Password:', self.pw), ('_Logon domain:', self.domain))):
            lab = label(t, mnemonic=True)
            lab.set_mnemonic_widget(e)
            g.attach(lab, 0, n, 1, 1)
            g.attach(e, 1, n, 1, 1)
        box.pack_start(g, False, False, 0)
        g2 = Gtk.Grid(column_spacing=8, row_spacing=6)
        g2.attach(self.check, 0, 0, 2, 1)
        lab = label('_Connect to this server:', mnemonic=True)
        lab.set_mnemonic_widget(self.server)
        g2.attach(lab, 0, 1, 1, 1)
        g2.attach(self.server, 1, 1, 1, 1)
        box.pack_start(common.group('When connecting', g2), False, False, 0)
        self.check.connect('toggled', lambda b: self.server.set_sensitive(b.get_active()))
        self.add_button('OK', Gtk.ResponseType.OK)
        self.add_button('Cancel', Gtk.ResponseType.CANCEL)
        for b in self.get_action_area().get_children():
            b.get_style_context().add_class('ment2k-button')
        self.set_default_response(Gtk.ResponseType.OK)
        self.show_all()
        self.user.grab_focus()

    def ask(self):
        """{identity, password, server ('' = the certificate is not checked)} or None"""
        while self.run() == Gtk.ResponseType.OK:
            user, dom, server = (e.get_text().strip() for e in (self.user, self.domain, self.server))
            if not user or not self.pw.get_text():
                common.message(self, 'Type your user name and password.', Gtk.MessageType.ERROR)
                continue
            if self.check.get_active() and not re.fullmatch(r'[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+', server):
                common.message(self, 'Type the name of the authentication server, for example radius.example.com. The people who run '
                                     'the network can tell you. Without it, Windows cannot know that it is talking to the right server.',
                               Gtk.MessageType.ERROR)
                continue
            if not self.check.get_active() and common.message(
                    self, 'Without a check of the server certificate, somebody else can pretend to be this network and read your '
                          'password.\n\nDo you want to continue?', Gtk.MessageType.WARNING, buttons=('_Yes', '_No')) != 'Yes':
                continue
            return dict(identity=dom + '\\' + user if dom else user, password=self.pw.get_text(),
                        server=server if self.check.get_active() else '')
        return None


class WirelessWindow(common.Sheet):
    def __init__(self, be, key=None, app=None):
        self.be = be
        self.adapter = None
        for a in be.adapters():
            if a.kind == 'wifi' and (key is None or a.key == key):
                self.adapter = a
                break
        super().__init__('Available Wireless Networks', 'ment2k-wireless-network', width=410,
                         buttons=(), app=app)
        self.notebook.set_show_tabs(True)
        p = self.page('Available Networks')
        top = Gtk.Box(spacing=10)
        top.pack_start(icon('ment2k-wireless-network', 32), False, False, 0)
        top.pack_start(label('The following network(s) are available. To access a network, '
                             'select it from the list, and then click Connect.', wrap=True, width=48),
                       True, True, 0)
        p.pack_start(top, False, False, 0)
        self.avail_lbl = label('_Available networks:', mnemonic=True)
        p.pack_start(self.avail_lbl, False, False, 0)

        # SSID (icon+text) | Signal (bars) | Security | Status
        self.store = Gtk.ListStore(str, str, int, str, str, object, int)
        tv = self.tv = Gtk.TreeView(model=self.store)
        c0 = Gtk.TreeViewColumn('Network Name (SSID)')
        pr = Gtk.CellRendererPixbuf()
        c0.pack_start(pr, False)
        c0.add_attribute(pr, 'icon-name', 0)
        tr = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        c0.pack_start(tr, True)
        c0.add_attribute(tr, 'text', 1)
        c0.add_attribute(tr, 'weight', 6)
        c1 = Gtk.TreeViewColumn('Signal')
        br = common.BarsRenderer()
        c1.pack_start(br, False)
        c1.add_attribute(br, 'level', 2)
        c2 = Gtk.TreeViewColumn('Security')
        t2 = Gtk.CellRendererText()
        c2.pack_start(t2, True)
        c2.add_attribute(t2, 'text', 3)
        c3 = Gtk.TreeViewColumn('Status')
        t3 = Gtk.CellRendererText()
        c3.pack_start(t3, True)
        c3.add_attribute(t3, 'text', 4)
        for c, w in ((c0, 132), (c1, 46), (c2, 112), (c3, 72)):
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            tv.append_column(c)
        self.avail_lbl.set_mnemonic_widget(tv)
        tv.set_enable_search(False)
        tv.get_selection().connect('changed', self.on_select)
        tv.connect('row-activated', lambda *_: self.on_connect())
        sw = common.sunken(tv)
        sw.set_size_request(-1, 130)
        p.pack_start(sw, True, True, 0)
        r = Gtk.Box(spacing=6)
        r.pack_start(button('A_dd...', self.on_add), False, False, 0)
        self.refresh_btn = button('_Refresh', self.on_refresh)
        r.pack_start(self.refresh_btn, False, False, 0)
        p.pack_start(r, False, False, 0)

        self.hint = label('', wrap=True, width=52)
        p.pack_start(self.hint, False, False, 2)
        g = Gtk.Grid(column_spacing=8, row_spacing=6)
        self.key = Gtk.Entry(visibility=False, width_chars=26)
        self.key2 = Gtk.Entry(visibility=False, width_chars=26)
        self.key.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.key2.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.key_lbl = label('Network _key:')
        self.key_lbl.set_use_underline(True)
        self.key_lbl.set_mnemonic_widget(self.key)
        self.key2_lbl = label('C_onfirm network key:')
        self.key2_lbl.set_use_underline(True)
        self.key2_lbl.set_mnemonic_widget(self.key2)
        g.attach(self.key_lbl, 0, 0, 1, 1)
        g.attach(self.key, 1, 0, 1, 1)
        g.attach(self.key2_lbl, 0, 1, 1, 1)
        g.attach(self.key2, 1, 1, 1, 1)
        p.pack_start(g, False, False, 0)
        self.key.connect('activate', lambda *_: self.key2.grab_focus())
        self.key2.connect('activate', lambda *_: self.on_connect())

        # bottom: Advanced... left, Connect/Cancel right (Win2K order)
        bottom = Gtk.Box(spacing=6)
        bottom.set_border_width(0)
        bottom.pack_start(button('Ad_vanced...', self.on_advanced), False, False, 0)
        self.cancel_btn = button('Cancel', self.destroy)
        self.connect_btn = button('_Connect', self.on_connect)
        bottom.pack_end(self.cancel_btn, False, False, 0)
        bottom.pack_end(self.connect_btn, False, False, 0)
        self.get_child().pack_start(bottom, False, False, 0)
        self.connect_btn.set_can_default(True)

        be.subscribe(self._maybe_refresh)
        self.nets = []
        self.populate()
        self.show_all()
        self.on_select()
        self.connect_btn.grab_default()
        if self.adapter and not common.READONLY:
            be.scan(self.adapter, lambda: self.populate())

    # ----------------------------------------------------------------- list
    def _maybe_refresh(self):
        GLib.idle_add(lambda: (self.get_visible() and self.populate(), False)[1])

    def populate(self):
        if not self.adapter:
            self.store.clear()
            self.hint.set_text('No wireless network adapter was found.')
            return
        sel = self.selected()
        keep = sel.ssid if sel else None
        self.nets = self.be.networks(self.adapter)
        self.filling = True             # an empty list would grey the key boxes: the one being typed in would lose the keyboard
        self.store.clear()
        if not self.be.wireless_enabled():
            self.hint.set_text('The wireless network connection is disabled. To view available '
                               'networks, enable it from the Network and Dial-up Connections folder.')
        for n in self.nets:
            it = self.store.append(['ment2k-wireless-network', n.ssid,
                                    common.strength_to_bars(n.strength), n.sec_text,
                                    'Connected' if n.connected else ('Saved' if n.saved else ''),
                                    n, 700 if n.connected else 400])
            if n.ssid == keep:
                self.tv.get_selection().select_iter(it)
        if not keep and len(self.store):
            self.tv.get_selection().select_iter(self.store.get_iter_first())
        self.filling = False
        self.on_select()

    def selected(self):
        m, it = self.tv.get_selection().get_selected() if hasattr(self, 'tv') else (None, None)
        return m[it][5] if it else None

    filling = False

    def on_select(self, *_):
        if self.filling:
            return
        n = self.selected()
        need = bool(n and n.sec in PERSONAL and not n.saved)
        opt = bool(n and n.sec in PERSONAL and n.saved)
        for w in (self.key, self.key2, self.key_lbl, self.key2_lbl):
            w.set_sensitive(need or opt)
        if not n:
            self.hint.set_text('')
        elif n.sec == 'enterprise':
            self.hint.set_text('This network uses 802.1X authentication. Click Connect to '
                               'enter your user name and password.' if not n.saved else
                               'Your user name for this network is already stored on this computer.')
        elif need:
            self.hint.set_text('This network requires a network key. To access this network, '
                               'type the key, and then click Connect.')
        elif opt:
            self.hint.set_text('The network key for this network is already stored on this '
                               'computer. To use a different key, type it below.')
        elif n.sec in ('open', 'owe'):
            self.hint.set_text('This network does not require a network key. Some public '
                               'networks ask you to sign in with your Web browser after connecting.')
        self.connect_btn.set_sensitive(n is not None and not n.connected)

    # ----------------------------------------------------------------- actions
    def on_refresh(self):
        if not self.adapter:
            return
        if common.READONLY:
            self.populate()
            return
        self.refresh_btn.set_sensitive(False)
        self.be.scan(self.adapter, lambda: (self.populate(), self.refresh_btn.set_sensitive(True)))

    def on_connect(self):
        n = self.selected()
        if not n or n.connected:
            return
        if n.sec == 'enterprise':
            return self.enterprise(n) if not n.saved else common.readonly_refused(self) or self.do_connect(n, None)
        key = self.key.get_text()
        if n.sec in PERSONAL and (key or not n.saved):
            if key != self.key2.get_text():
                common.message(self, 'The network keys do not match. Type the network key '
                                     'again in both boxes.', Gtk.MessageType.ERROR)
                return
            from .nm_backend import valid_key
            if not key or not valid_key(n.sec, key):
                common.message(self, 'The network key is not valid. A WPA key must be between '
                                     '8 and 63 characters long, or 64 hexadecimal digits.'
                               if n.sec != 'wep' else 'The network key is not valid.',
                               Gtk.MessageType.ERROR)
                return
        if common.readonly_refused(self):
            return
        self.do_connect(n, key)

    def do_connect(self, n, key, hidden=False):
        dlg = ConnectingDialog(self, n.ssid)
        self.key.set_text('')
        self.key2.set_text('')

        def done(ok, msg):
            dlg.destroy()
            if ok:
                if self.be.connectivity_portal():
                    uri = self.be.connectivity_uri()
                    if uri:
                        common.spawn(['xdg-open', uri])
                self.destroy()
            elif msg == 'no-secrets':
                common.message(self, 'Windows was unable to connect to "%s". The %s '
                                     'may be incorrect.' % (n.ssid, 'user name or password' if n.sec == 'enterprise' else 'network key'), Gtk.MessageType.ERROR)
            else:
                common.message(self, 'Windows was unable to connect to "%s".%s' %
                               (n.ssid, '' if msg in ('failed', 'timeout', '') else '\n\n' + msg),
                               Gtk.MessageType.ERROR)
        self.be.connect_wifi(self.adapter, n, key, done, hidden=hidden)

    def enterprise(self, n, hidden=False):
        if common.readonly_refused(self):
            return

        d = CredentialsDialog(self, n.ssid)
        who = d.ask()
        d.destroy()
        if who:
            self.do_connect(n, who, hidden)

    def on_add(self):
        d = AddNetworkDialog(self)
        while True:
            r = d.run()
            if r != Gtk.ResponseType.OK:
                break
            ssid = d.ssid.get_text().strip()
            sec = d.sec.get_active_id()
            key = d.key.get_text()
            if not ssid:
                common.message(d, 'Type a network name (SSID).', Gtk.MessageType.ERROR)
                continue
            if sec in PERSONAL:
                from .nm_backend import valid_key
                if key != d.key2.get_text():
                    common.message(d, 'The network keys do not match.', Gtk.MessageType.ERROR)
                    continue
                if not valid_key(sec, key):
                    common.message(d, 'The network key is not valid.', Gtk.MessageType.ERROR)
                    continue
            from .nm_backend import Network
            n = Network(ssid=ssid, sec=sec, raw=ssid.encode('utf-8'))
            d.destroy()
            if sec == 'enterprise':
                return self.enterprise(n, hidden=True)
            if common.readonly_refused(self):
                return
            return self.do_connect(n, key, hidden=True)
        d.destroy()

    def on_advanced(self):
        n = self.selected()
        if common.MOCK:
            common.message(self, 'nm-connection-editor would open here (mock mode).')
            return
        if n and n.saved and hasattr(self.be, 'saved_connection'):
            c = self.be.saved_connection(getattr(n, 'raw', n.ssid.encode()))
            if c and c.get_setting_802_1x() is not None:       # certificates and logon methods: only that editor has them
                common.spawn(['nm-connection-editor', '--edit=%s' % c.get_uuid()])
                return
            if c:
                a = self.adapter
                common.spawn(['ment2k-cpl2', 'connection', a.key, a.name, a.product, a.kind, c.get_uuid()])
                return
        common.spawn(['ment2k-ncpa'])
