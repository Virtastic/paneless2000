"""Network Connection Wizard (Make New Connection) and the Connect dialog, over NetworkManager (netconns.py).
Layout: refs/reskit-network-connection-wizard.gif, snapgear-ncw-*.png. A type NetworkManager cannot do here is grey."""
import os
import re

from cplbase import Gtk, GLib, message, dry_spawn, log
import netconns as nc
import dialup
from hdwwiz import text
from w2kdlg import S
from wizard97 import Wizard, art_plug, art_globe, radio, sized
from printadmin import valid_host

ICON = 'paneless-conn-new'
AUTO = 'auto'


def shortcut(name, uuid, icon='paneless-conn-dial'):
    """an icon on the desktop that starts the connection; trusted by its checksum like the shell's own shortcuts"""
    import hashlib
    from gi.repository import Gio
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    base = 'Shortcut to ' + name.replace('/', '-')
    path, n = os.path.join(desk, base + '.desktop'), 1
    while os.path.exists(path):
        n += 1
        path = os.path.join(desk, '%s (%d).desktop' % (base, n))
    data = '[Desktop Entry]\nType=Application\nName=%s\nExec=paneless-cpl2 netconnect %s\nIcon=%s\nTerminal=false\n' % (
        base.replace('\\', '\\\\').replace('\n', ' '), uuid, icon)
    try:
        os.makedirs(desk, exist_ok=True)
        with open(path, 'x', encoding='utf-8') as f:
            f.write(data)
        os.chmod(path, 0o755)
        Gio.File.new_for_path(path).set_attribute_string('metadata::xfce-exe-checksum', hashlib.sha256(data.encode()).hexdigest(), 0, None)
    except (OSError, GLib.Error) as e:
        log('shortcut:', e)


class NetworkConnectionWizard(Wizard):
    title = 'Network Connection Wizard'
    art, big = staticmethod(art_plug), staticmethod(art_globe)
    icon_name = ICON

    def __init__(self, *_):
        self.nm = nc.Connections()                     # no system bus: the caller starts the other program
        self.nm.prop(nc.PATH, nc.NMI, 'Version')
        self.eth = self.nm.ethernet()
        self.plug = nc.plugins()
        self.ovpn = self.wire = self.trust = None
        super().__init__()

    def pages(self):
        p = self.exterior('welcome', 'Welcome to the Network Connection Wizard')
        p.at(text('Using this wizard you can create a connection to other computers and networks, enabling applications such as e-\u2060mail, '
                  'Web browsing, file sharing, and printing.'), 173, 65, 284)
        p.at(text('To continue, click Next.'), 173, 289)

        p = self.interior('type', 'Network Connection Type', 'You can choose the type of network connection you want to create, based on your '
                          'network configuration and your networking needs.')
        ppp = nc.has_ppp() and bool(self.eth)
        vpn = nc.PPTP in self.plug or nc.OPENVPN in self.plug or nc.L2TP in self.plug or nc.wireguard_here()
        import rasconf
        self.kinds, first = {}, None
        for k, (key, title, sub, can) in enumerate((
                ('dialup', 'Dial-up to private network', 'Connect using my phone line (modem or ISDN).', dialup.ready()),
                ('pppoe', 'Dial-up to the Internet', 'Connect to the Internet using my broadband line (PPPoE).', ppp),
                ('vpn', 'Connect to a private network through the Internet', "Create a Virtual Private Network (VPN) connection or 'tunnel' "
                 'through the Internet.', vpn),
                ('incoming', 'Accept incoming connections', 'Let other computers connect to mine by phone line, the Internet, or direct cable.', rasconf.installed()),
                ('direct', 'Connect directly to another computer', 'Connect using my network cable.', bool(self.eth)))):
            r = p.at(radio(title, first, True), 46, 85 + int(40.5 * k))
            t = p.at(text(sub), 64, 102 + int(40.5 * k))
            first = first or r
            r.set_sensitive(can); t.set_sensitive(can)
            self.kinds[key] = r
        use = next((r for r in self.kinds.values() if r.get_sensitive()), None)
        if use:
            use.set_active(True)

        dialup.wizard_page(self, text)

        p = self.interior('dest', 'Destination Address', 'What is the name or address of the destination?')
        p.at(text('Type the host name or IP address of the computer or network to which you are connecting.'), 43, 71, 400)
        l = Gtk.Label.new_with_mnemonic('_Host name or IP address (such as microsoft.com or 123.45.6.78):'); p.at(l, 43, 102)
        self.host = p.at(Gtk.Entry(activates_default=True), 43, 117, 416, 21); l.set_mnemonic_widget(self.host)
        l = Gtk.Label.new_with_mnemonic('_Type of VPN server I am calling:'); p.at(l, 43, 156)
        self.vtype = Gtk.ComboBoxText(); l.set_mnemonic_widget(self.vtype)
        for s, t, can in ((AUTO, S('rasdlg', 523, 'Automatic'), nc.PPTP in self.plug and nc.L2TP in self.plug),
                          (nc.PPTP, S('rasdlg', 524, 'Point to Point Tunneling Protocol (PPTP)'), nc.PPTP in self.plug),
                          (nc.L2TP, S('rasdlg', 525, 'Layer-2 Tunneling Protocol (L2TP)'), nc.L2TP in self.plug),
                          (nc.OPENVPN, 'OpenVPN', nc.OPENVPN in self.plug), (nc.WIREGUARD, 'WireGuard', nc.wireguard_here())):
            if can:
                self.vtype.append(s, t)
        self.vtype.set_active(0); p.at(self.vtype, 43, 171, 260, 21)
        self.bkey = p.at(sized('_IPSec Settings...', self.security, 114), 345, 170)
        self.lfile = Gtk.Label.new_with_mnemonic('_Configuration file from the administrator of the VPN server:'); p.at(self.lfile, 43, 210)
        self.file = p.at(Gtk.Entry(editable=False), 43, 225, 334, 21); self.lfile.set_mnemonic_widget(self.file)
        self.bfile = p.at(sized('B_rowse...', self.browse), 384, 224)
        for w in (self.host, self.vtype):
            w.connect('changed', self.update)

        p = self.interior('isp', 'Internet Account Information', 'What is the user name of your Internet account?')
        p.at(text('Type the user name that your Internet service provider (ISP) gave you. You type the password when you connect.'), 43, 71, 410)
        l = Gtk.Label.new_with_mnemonic('_User name:'); p.at(l, 43, 116)
        self.user = p.at(Gtk.Entry(activates_default=True), 145, 112, 290, 21); l.set_mnemonic_widget(self.user)
        l = Gtk.Label.new_with_mnemonic('_Service name:'); p.at(l, 43, 145)
        self.serv = p.at(Gtk.Entry(activates_default=True), 145, 141, 290, 21); l.set_mnemonic_widget(self.serv)
        p.at(text('Leave the service name empty unless your ISP told you to use one.'), 145, 166, 300)
        l = Gtk.Label.new_with_mnemonic('_Device:'); p.at(l, 43, 206)
        self.dev1 = p.at(self.devices(), 145, 202, 290, 21); l.set_mnemonic_widget(self.dev1)
        self.user.connect('changed', self.update)

        p = self.interior('role', 'Host or Guest?', 'To connect two computers, your computer should be identified as either a host or a guest.')
        p.at(text('Choose the role you want for this computer:'), 43, 71, 410)
        self.rhost = p.choice(radio('_Host'), 60, 100)
        p.at(text('This computer has the information you want to access. It gives the other computer an address and lets it use the network '
                  'connection of this computer.'), 78, 118, 360)
        self.rguest = p.choice(radio('_Guest', self.rhost), 60, 160)
        p.at(text('This computer will be used to access information on the host computer.'), 78, 178, 360)

        p = self.interior('device', 'Select a Device', 'This is the device that will be used to make the connection.')
        l = Gtk.Label.new_with_mnemonic('_Select a device:'); p.at(l, 43, 76)
        self.dev2 = p.at(self.devices(), 43, 92, 416, 21); l.set_mnemonic_widget(self.dev2)

        p = self.interior('avail', 'Connection Availability', 'You may make the new connection available to all users, or just yourself.')
        p.at(text('You may make this connection available to all users, or keep it only for your own use. A connection stored in your profile '
                  'will not be available unless you are logged on.'), 43, 71, 410)
        p.at(text('Create this connection:'), 43, 112)
        self.everyone = p.choice(radio('_For all users'), 60, 131); self.mine = p.choice(radio('_Only for myself', self.everyone), 60, 151)

        p = self.exterior('finish', 'Completing the Network Connection Wizard')
        l = Gtk.Label.new_with_mnemonic('_Type the name you want to use for this connection:'); p.at(l, 173, 65)
        self.name = p.at(Gtk.Entry(activates_default=True, max_length=100), 173, 85, 245, 23); l.set_mnemonic_widget(self.name)
        p.at(text('To create this connection and save it in the Network and Dial-up Connections folder, click Finish.'), 173, 117, 246)
        p.at(text('To edit this connection in the Network and Dial-up Connections folder, select it, click File, and then click Properties.'),
             173, 172, 284)
        self.desk = p.choice(Gtk.CheckButton.new_with_mnemonic('Add a _shortcut to my desktop'), 173, 288)
        self.name.connect('changed', self.update)
        self.incoming = None

    def devices(self):
        c = Gtk.ComboBoxText()
        for i, t in self.eth:
            c.append(i, t)
        c.set_active(0)
        return c

    @property
    def kind(self):
        return next((k for k, r in self.kinds.items() if r.get_active() and r.get_sensitive()), '')

    def security(self):
        import ipsecset
        t = ipsecset.ask(self, self.trust or ipsecset.Choice(), dials=True)
        self.trust = t or self.trust

    def browse(self):
        wire = self.vtype.get_active_id() == nc.WIREGUARD
        d = Gtk.FileChooserDialog(title='Open', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        for n, pats in (('WireGuard configuration files (*.conf)', ('*.conf',)) if wire else ('OpenVPN configuration files (*.ovpn, *.conf)', ('*.ovpn', '*.conf')), ('All Files (*.*)', ('*',))):
            f = Gtk.FileFilter(); f.set_name(n)
            for x in pats:
                f.add_pattern(x)
            d.add_filter(f)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if path:
            self.load(path)

    def load(self, path):
        if self.vtype.get_active_id() == nc.WIREGUARD:
            s, err, left = nc.import_wireguard(path)
            if err:
                message(self, err, Gtk.MessageType.WARNING)
                return
            if left:
                message(self, 'The file contains commands or settings that Windows does not carry out:\n\n%s\n\nThe connection is made without them.'
                        % ', '.join(left), Gtk.MessageType.INFO)
            self.wire, self.wfile = s, path
            self.whost = s['wireguard']['peers'].unpack()[0]['endpoint'].rpartition(':')[0].strip('[]')
            self.update()
            return
        s, err = nc.import_openvpn(path)
        if err:
            message(self, 'The file is not a valid OpenVPN configuration file.\n\n%s' % err, Gtk.MessageType.WARNING)
            return
        self.ovpn, self.ofile = s, path
        self.ohost = s['vpn']['data'].unpack().get('remote', '').split(',')[0]
        self.update()

    def ready(self, n):
        if n == 'type':
            return self.kind
        if n == 'dest':
            how = self.vtype.get_active_id()
            ov, got = how in (nc.OPENVPN, nc.WIREGUARD), self.wire if how == nc.WIREGUARD else self.ovpn
            for w in (self.file, self.bfile, self.lfile):
                w.set_sensitive(ov)
            self.bkey.set_sensitive(how in (AUTO, nc.L2TP))
            if ov:                                          # the address is in the file
                if self.host.get_sensitive():
                    self.typed = self.host.get_text()
                self.host.set_sensitive(False)
                self.put_text(self.file, '' if got is None else self.wfile if got is self.wire else self.ofile)
                self.put_text(self.host, '' if got is None else self.whost if got is self.wire else self.ohost)
                return got is not None
            if not self.host.get_sensitive():
                self.host.set_sensitive(True)
                self.put_text(self.host, self.typed)
            return self.host.get_text().strip()
        if n == 'phone':
            return dialup.wizard_ready(self)
        if n == 'isp':
            return self.user.get_text().strip()
        if n == 'finish':
            return self.name.get_text().strip()
        return True

    @staticmethod
    def put_text(entry, text):
        if entry.get_text() != text:
            entry.set_text(text)

    def entered(self, n):
        if n.startswith('in-'):
            return self.incoming.focus(n)
        fixed = n == 'finish' and self.kind == 'incoming'       # one icon with one name; it can be renamed afterwards
        if n == 'finish':
            self.name.set_sensitive(not fixed)
            self.desk.set_sensitive(not fixed)
        if fixed:
            self.name.set_text(self.incoming.m.name)
            self.suggested = self.incoming.m.name
            return self.next
        if n == 'finish':
            base = {'dialup': 'Dial-up Connection', 'vpn': 'Virtual Private Connection', 'pppoe': 'Internet Connection', 'direct': 'Direct Connection'}[self.kind]
            if not self.name.get_text() or self.name.get_text() == getattr(self, 'suggested', None):
                self.taken = {x.casefold() for x in self.nm.names()}
                k, name = 1, base
                while name.casefold() in self.taken:
                    k += 1
                    name = '%s %d' % (base, k)
                self.suggested = name
                self.name.set_text(name)
        return {'type': self.kinds.get(self.kind), 'phone': self.dial.num, 'dest': self.host if self.host.get_sensitive() else self.vtype, 'isp': self.user,
                'role': self.rhost if self.rhost.get_active() else self.rguest, 'device': self.dev2,
                'avail': self.everyone if self.everyone.get_active() else self.mine, 'finish': self.name}.get(n)

    def next_page(self, n):
        k = self.kind
        if n == 'welcome':
            return 'type'
        if n == 'type':
            if k == 'incoming' and self.incoming is None:
                import incoming
                self.incoming = incoming.Pages(self)
                self.stack.show_all()
            return {'dialup': 'phone', 'vpn': 'dest', 'pppoe': 'isp', 'direct': 'role', 'incoming': 'in-devices'}[k]
        if n.startswith('in-'):
            return self.incoming.next_page(n)
        if n == 'dest':
            if self.host.get_sensitive() and not valid_host(self.host.get_text().strip()):
                message(self, 'The host name or IP address is not valid.', Gtk.MessageType.WARNING)
                return None
            return 'avail'
        if n == 'role':
            return 'device'
        if n in ('phone', 'isp', 'device'):
            return 'avail'
        if n == 'avail':
            return 'finish'
        self.create()
        return None

    def create(self):
        if self.kind == 'incoming':
            self.working += 1; self.update()
            ok = self.incoming.create()
            self.working -= 1; self.update()
            if ok:
                self.destroy()
            return
        name, uuid, all_ = self.name.get_text().strip(), nc.new_uuid(), self.everyone.get_active()
        if re.search(r'[\\/:*?<>|"\t]', name):
            message(self, 'A connection name cannot contain tabs or any of the following characters:\n        \\ / : * ? < > | "',
                    Gtk.MessageType.WARNING)
            return
        if name.casefold() in {x.casefold() for x in self.nm.names()}:
            message(self, 'A connection with the name you specified already exists. Specify a different name.', Gtk.MessageType.WARNING)
            return
        k, how = self.kind, self.vtype.get_active_id()
        if k == 'dialup':
            s = dialup.wizard_profile(self, name, uuid, all_)
        elif k == 'pppoe':
            s = nc.pppoe_profile(name, uuid, self.dev1.get_active_id(), self.user.get_text().strip(), self.serv.get_text().strip(), all_)
        elif k == 'direct':
            s = nc.direct_profile(name, uuid, self.dev2.get_active_id(), self.rhost.get_active(), all_)
        elif how == nc.OPENVPN:
            s = nc.openvpn_profile(name, uuid, self.ovpn, all_)
        elif how == nc.WIREGUARD:
            s = nc.wireguard_profile(name, uuid, self.wire, all_)
        elif how in (AUTO, nc.L2TP):
            s = nc.l2tp_profile(name, uuid, self.host.get_text().strip(), all_, how == AUTO, self.trust.key if self.trust else None)
        else:
            s = nc.pptp_profile(name, uuid, self.host.get_text().strip(), all_)
        self.working += 1; self.update(); self.cancel.set_sensitive(False)

        def done(path, err):
            self.working -= 1; self.cancel.set_sensitive(True); self.update()
            if err:
                message(self, 'The connection could not be created.\n\n%s' % err, Gtk.MessageType.ERROR)
                return
            if self.desk.get_active():
                shortcut(name, uuid, 'paneless-conn-modem' if k == 'dialup' else 'paneless-conn-dial')
            if k != 'direct':                               # Win2K opens the new connection's Connect dialog
                dry_spawn(['paneless-cpl2', 'netconnect', uuid])
            self.destroy()
        self.nm.add(s, done)


# ------------------------------------------------------------------------------------------ Connect: dialer.py
def connect(uuid, *_):
    nm = nc.Connections()
    c = nm.find(uuid)
    if c is None:
        message(None, 'The connection cannot be found.\n\nIt may have been deleted, or the Network Connections service is not running.',
                Gtk.MessageType.ERROR, title='Network and Dial-up Connections')
        return None
    if c.active and c.state == 'connected':                  # its Status window: network/ status.py
        dry_spawn(['paneless-netstatus', 'conn:' + c.uuid])
        return None
    from dialer import Dialer
    d = (dialup.DialupDialer if c.kind == 'dialup' else Dialer)(nm, c)
    d.begin()
    return d
