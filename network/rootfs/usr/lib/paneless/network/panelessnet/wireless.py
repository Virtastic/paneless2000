"""'Connect to Wireless Network', dialog 2001 of Service Pack 4's wzcdlg.dll, and "Wireless Network Properties" for a hidden network.

What the original does with its template was read from the file itself: a list without headings, whole rows light up, the antenna has a blue
ring when that network is in use (bitmap 103); the key's text and field are greyed for a network without a key; a key that is stored shows
as eight characters, which go away when the field gets the keyboard; "Confirm" comes alive with the first letter; while it works there is the
hourglass and everything is greyed.  Ours in addition, in the list's right-click menu because the original had neither: Refresh (F5) and
Add..., for a network that does not send its name.

Networks: open / OWE / WEP / WPA(2)-Personal / WPA3-Personal (SAE); 802.1X with a user name and password (Protected EAP), certificates and
other logon methods: Advanced, the Authentication page (cpl2 eap.py).  Keys go straight to NetworkManager (which stores them) and are never
written to logs.
"""
from gi.repository import Gdk, Gtk, GLib

from . import common
from .common import label

PERSONAL = ('wpa-psk', 'sae', 'wep')
TOP, CAPTION, LIST, NEED, KEY_TEXT, KEY, ADVANCED, CONNECT, KEY2_TEXT, KEY2, CANCEL = 2002, 2003, 2004, 2005, 2006, 2007, 2009, 2010, 2011, 2012, 2
KEPT = '*' * 8
# wzcdlg.dll strings 5002 to 5004; the first one for WPA, too
TITLE = 'Wireless configuration'
WEP = ('The network password needs to be 40bits, 104bits or 128bits depending on your network configuration.\n'
       'This can be entered as 5, 13 or 16 ascii characters or 10, 26 or 32 hexadecimal characters.')
WPA = ('The network password needs to be 256bits.\n'
       'This can be entered as 8 to 63 ascii characters or 64 hexadecimal characters.')
DIFFER = 'The network keys you typed do not match.\nPlease reenter the network key in the confirmation text box.'
NO_ADAPTER = 'No wireless network adapter was found on this computer.'
DISABLED = 'The wireless network connection is disabled. To see the available networks, enable it in the Network and Dial-up Connections folder.'


def key_fault(sec, key, again):
    from .nm_backend import valid_key
    if not key or not valid_key(sec, key):
        return WEP if sec == 'wep' else WPA
    return DIFFER if key != again else None


class AddNetworkDialog(Gtk.Dialog):
    """'Wireless Network Properties' for a network that does not broadcast its name."""
    SECS = [('open', 'Open'), ('wpa-psk', 'WPA2-Personal'), ('sae', 'WPA3-Personal'),
            ('wep', 'Shared (WEP)'), ('enterprise', 'WPA2-Enterprise')]

    def __init__(self, parent):
        super().__init__(title='Wireless Network Properties', transient_for=parent, modal=True)
        self.set_resizable(False)
        nb = Gtk.Notebook()
        nb.get_style_context().add_class('paneless-sheet')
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
            b.get_style_context().add_class('paneless-button')
        self.set_default_response(Gtk.ResponseType.OK)
        self.show_all()
        self.ssid.grab_focus()                              # not the page's tab

    def _sens(self, *_):
        on = self.sec.get_active_id() in PERSONAL
        self.key.set_sensitive(on)
        self.key2.set_sensitive(on)


def WirelessWindow(be, key=None, app=None):
    if not _window:
        from . import status
        status.kit()                                         # the dialog kit with its styles
        _window.append(make_class())
    return _window[0](be, key, app)


_window = []


def make_class():
    from checklist import Picture, Words, plain_list
    from w2kdlg import DlgPage, has_context_help
    try:
        import paneless_helpbtn
    except ImportError:
        paneless_helpbtn = None

    class Window(Gtk.Window, Chooser):
        def __init__(self, be, key, app):
            p = self.p = DlgPage('wzcdlg', '2001')
            super().__init__(title=p.title)
            if app:
                self.set_application(app)
            self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
            self.set_position(Gtk.WindowPosition.CENTER)
            self.set_resizable(False)
            self.set_icon_name('paneless-wireless-network')
            common.dialog_frame(self)
            if paneless_helpbtn and has_context_help('wzcdlg', '2001'):
                paneless_helpbtn.enable(self)
            self.add(p)
            self.cells = Picture(True), Words(True, True, whole=True)
            plain_list(p.w[LIST])
            self.setup(be, key)
    return Window


class Chooser:
    wanted = shown = None
    filling = busy = gone = False
    kept = False                                             # the eight characters of a stored key are in the fields

    def setup(self, be, key):
        self.be, p = be, self.p
        self.adapter = next((a for a in be.adapters() if a.kind == 'wifi' and (key is None or a.key == key)), None)
        self.store = Gtk.ListStore(bool, str, object)
        tv = self.tv = p.w[LIST]
        tv.remove_column(tv.get_column(0))
        c = Gtk.TreeViewColumn()
        pr, tr = self.cells
        c.pack_start(pr, False)
        c.pack_start(tr, True)
        c.set_cell_data_func(pr, lambda _c, cell, m, it, _d: setattr(cell, 'name', 'wzcdlg-103-%d' % (3 if m[it][0] else 2)))
        c.add_attribute(tr, 'text', 1)
        tv.append_column(c)
        tv.set_model(self.store)
        tv.get_selection().connect('changed', self.on_select)
        tv.connect('row-activated', lambda *_: self.on_connect())
        tv.connect('button-press-event', self.on_press)
        tv.connect('popup-menu', lambda *_: self.menu(None) or True)
        self.key, self.key2 = p.w[KEY], p.w[KEY2]
        for e in (self.key, self.key2):
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            e.set_activates_default(True)
        self.key.connect('focus-in-event', self.on_key_focus)
        self.key.connect('changed', self.on_key_changed)
        p.click(ADVANCED, self.on_advanced)
        p.click(CONNECT, self.on_connect)
        p.click(CANCEL, self.destroy)
        p.w[CONNECT].set_can_default(True)
        self.set_default(p.w[CONNECT])
        self.connect('key-press-event', self.on_window_key)
        self.connect('destroy', self.on_destroy)
        be.subscribe(self._maybe_refresh)
        self.nets = []
        self.show_all()
        self.populate()
        tv.grab_focus()
        if self.adapter and not common.READONLY:
            if not self.nets:
                self.wait(True)
            be.scan(self.adapter, self.scanned)

    def on_destroy(self, *_):
        self.gone = True

    def scanned(self):
        if self.busy is True and not self.be.networks(self.adapter):
            GLib.timeout_add(3500, lambda: (self.looked(), False)[1])        # as long as the original waits for its driver
        else:
            self.looked()

    def looked(self):
        if not self.gone:
            if self.busy != 'connect':
                self.wait(False)
            self.populate()

    def wait(self, on):
        """The hourglass; everything but Cancel is greyed"""
        self.busy = on
        for i in (TOP, CAPTION, LIST, ADVANCED):
            self.p.sensitive(i, not on)
        if on:
            for i in (NEED, KEY_TEXT, KEY, KEY2_TEXT, KEY2, CONNECT):
                self.p.sensitive(i, False)
        else:
            self.shown = None
            self.on_select()
            self.tv.grab_focus()
        w = self.get_window()
        if w:
            w.set_cursor(Gdk.Cursor.new_from_name(w.get_display(), 'wait') if on else None)

    # ----------------------------------------------------------------- list
    def _maybe_refresh(self):
        GLib.idle_add(lambda: (not self.gone and self.get_visible() and self.populate(), False)[1])

    def populate(self):
        self.nets = self.be.networks(self.adapter) if self.adapter else []
        sel = self.selected()
        keep, self.wanted = self.wanted or (sel.ssid if sel else None), None
        self.filling = True             # an empty list would grey the key boxes: the one being typed in would lose the keyboard
        self.store.clear()
        for n in self.nets:
            it = self.store.append([bool(n.connected), n.ssid, n])
            if n.ssid == keep:
                self.tv.get_selection().select_iter(it)
        if not self.selected() and len(self.store):
            self.tv.get_selection().select_iter(self.store.get_iter_first())
        self.filling = False
        if not self.busy:
            self.on_select()

    def show_network(self, ssid):
        """ssid (hex) or '': a click on the balloon about that network"""
        if ssid:
            self.wanted = bytes.fromhex(ssid).decode('utf-8', 'replace')
            self.populate()

    def selected(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it][2] if it else None

    def on_select(self, *_):
        if self.filling or self.busy:
            return
        n, p = self.selected(), self.p
        p.sensitive(CONNECT, n is not None)
        what = (n.ssid, n.sec, n.saved) if n else None
        if what == self.shown and what is not None:          # the list was read again: what is being typed stays
            return
        self.shown = what
        need = n is not None and n.sec in PERSONAL
        if self.adapter is None or not self.be.wireless_enabled():
            text = NO_ADAPTER if self.adapter is None else DISABLED
        else:
            text = p.ctrl[NEED].text if not n or n.sec == 'wep' or not need else p.ctrl[NEED].text.replace('(WEP)', '(WPA)')
        p.text(NEED, text)
        for i in (KEY_TEXT, KEY):
            p.sensitive(i, need)
        p.sensitive(NEED, need or text in (NO_ADAPTER, DISABLED))
        self.confirm(False)
        self.kept = need and n.saved
        self.filling = True
        self.key.set_text(KEPT if self.kept else '')
        self.key2.set_text(KEPT if self.kept else '')
        self.filling = False

    # ----------------------------------------------------------------- the key
    def confirm(self, on):
        self.p.sensitive(KEY2_TEXT, on)
        self.p.sensitive(KEY2, on)

    def on_key_focus(self, *_):
        if self.kept:
            self.kept = False
            self.key.set_text('')
            self.key2.set_text('')
        return False

    def on_key_changed(self, *_):
        if self.filling:
            return
        on = bool(self.key.get_text())
        if on != self.key2.get_sensitive():
            if not on:
                self.key2.set_text('')
            self.confirm(on)

    # ----------------------------------------------------------------- keys and the right-click menu
    def on_window_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        if ev.keyval == Gdk.KEY_F5:
            self.on_refresh()
            return True
        return False

    def on_press(self, tv, ev):
        if ev.button != 3 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        at = tv.get_path_at_pos(int(ev.x), int(ev.y))
        tv.grab_focus()
        if at:
            tv.get_selection().select_path(at[0])
        self.menu(ev)
        return True

    def menu(self, ev):
        m = self._menu = Gtk.Menu()
        for text, cb in (('_Refresh', self.on_refresh), ('A_dd...', self.on_add)):
            i = Gtk.MenuItem.new_with_mnemonic(text)
            i.connect('activate', lambda _i, cb=cb: cb())
            i.set_sensitive(self.adapter is not None and not self.busy)
            m.append(i)
        m.attach_to_widget(self.tv, None)
        m.show_all()
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            from paneless_menu import popup_at
            popup_at(m, self.tv)

    # ----------------------------------------------------------------- actions
    def on_refresh(self):
        if self.adapter and not self.busy:
            if common.READONLY:
                return self.populate()
            self.wait(True)
            self.be.scan(self.adapter, self.scanned)

    def on_connect(self):
        n = self.selected()
        if not n or self.busy:
            return
        key = '' if self.kept else self.key.get_text()
        if n.connected and not key:
            return self.destroy()
        if n.sec == 'enterprise':
            return self.enterprise(n) if not n.saved else common.readonly_refused(self) or self.do_connect(n, None)
        if n.sec in PERSONAL and (key or not n.saved):
            bad = key_fault(n.sec, key, self.key2.get_text())
            if bad:
                return common.message(self, bad, Gtk.MessageType.ERROR, TITLE)
        if common.readonly_refused(self):
            return
        self.do_connect(n, key)

    def do_connect(self, n, key, hidden=False):
        from .wlanagent import Agent
        agent = None if common.MOCK else Agent('paneless.wireless')
        self.wait('connect')

        def done(ok, msg):
            if agent:
                agent.close()
                if agent.asked and not ok:                  # a new key was wanted: the reason NetworkManager gives is only 'disconnected'
                    msg = 'no-secrets'
            if ok and self.be.connectivity_portal():
                uri = self.be.connectivity_uri()
                if uri:
                    common.spawn(['xdg-open', uri])
            if self.gone:                                    # Cancel meanwhile
                return
            if ok:
                return self.destroy()
            self.wait(False)
            self.populate()
            if msg == 'no-secrets':
                common.message(self, 'Windows was unable to connect to "%s". The %s '
                                     'may be incorrect.' % (n.ssid, 'user name, the password or the server name' if n.sec == 'enterprise' else 'network key'),
                               Gtk.MessageType.ERROR, TITLE)
                if n.sec == 'enterprise' and hasattr(self.be, 'saved_connection'):
                    c = self.be.saved_connection(getattr(n, 'raw', None) or n.ssid.encode())
                    if c:
                        self.properties(c)
            else:
                common.message(self, 'Windows was unable to connect to "%s".%s' %
                               (n.ssid, '' if msg in ('failed', 'timeout', '') else '\n\n' + msg),
                               Gtk.MessageType.ERROR, TITLE)
        self.be.connect_wifi(self.adapter, n, key, done, hidden=hidden)

    def enterprise(self, n, hidden=False):
        if common.readonly_refused(self):
            return
        from . import status
        status.kit()
        import eap
        who = eap.first_logon(self, n.ssid)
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
                common.message(d, 'Type a network name (SSID).', Gtk.MessageType.ERROR, TITLE)
                continue
            bad = key_fault(sec, key, d.key2.get_text()) if sec in PERSONAL else None
            if bad:
                common.message(d, bad, Gtk.MessageType.ERROR, TITLE)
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

    def properties(self, c):
        a = self.adapter
        common.spawn(['paneless-cpl2', 'connection', a.key, a.name, a.product, a.kind,
                      ('auth:' if c.get_setting_802_1x() is not None else '') + c.get_uuid()])

    def on_advanced(self):
        n = self.selected()
        if common.MOCK:
            common.message(self, 'The connection\'s Properties would open here (mock mode).')
            return
        if n and n.saved and hasattr(self.be, 'saved_connection'):
            c = self.be.saved_connection(getattr(n, 'raw', n.ssid.encode()))
            if c:
                self.properties(c)
                return
        if n and n.sec == 'enterprise' and not n.saved:        # certificates and logon methods, before the first connection
            a = self.adapter
            common.spawn(['paneless-cpl2', 'connection', a.key, a.name, a.product, a.kind, 'ssid:' + (getattr(n, 'raw', None) or n.ssid.encode()).hex()])
            return
        common.spawn(['paneless-ncpa'])
