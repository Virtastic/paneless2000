"""Network Connection Wizard (Make New Connection) and the Connect dialog, over NetworkManager (netconns.py).
Layout: refs/reskit-network-connection-wizard.gif, snapgear-ncw-*.png. A type NetworkManager cannot do here is grey."""
import os
import re

from cplbase import Gtk, GLib, message, dry_spawn, log
import netconns as nc
import dialup
from hdwwiz import text
from wizard97 import Wizard, art_plug, art_globe, radio, sized
from printadmin import valid_host

ICON = 'ment2k-conn-new'


def shortcut(name, uuid, icon='ment2k-conn-dial'):
    """an icon on the desktop that starts the connection; trusted by its checksum like the shell's own shortcuts"""
    import hashlib
    from gi.repository import Gio
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    base = 'Shortcut to ' + name.replace('/', '-')
    path, n = os.path.join(desk, base + '.desktop'), 1
    while os.path.exists(path):
        n += 1
        path = os.path.join(desk, '%s (%d).desktop' % (base, n))
    data = '[Desktop Entry]\nType=Application\nName=%s\nExec=ment2k-cpl2 netconnect %s\nIcon=%s\nTerminal=false\n' % (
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
        self.ovpn = None
        super().__init__()

    def pages(self):
        p = self.exterior('welcome', 'Welcome to the Network Connection Wizard')
        p.at(text('Using this wizard you can create a connection to other computers and networks, enabling applications such as e-\u2060mail, '
                  'Web browsing, file sharing, and printing.'), 173, 65, 284)
        p.at(text('To continue, click Next.'), 173, 289)

        p = self.interior('type', 'Network Connection Type', 'You can choose the type of network connection you want to create, based on your '
                          'network configuration and your networking needs.')
        ppp = nc.has_ppp() and bool(self.eth)
        vpn = nc.PPTP in self.plug or nc.OPENVPN in self.plug
        self.kinds, first = {}, None
        for k, (key, title, sub, can) in enumerate((
                ('dialup', 'Dial-up to private network', 'Connect using my phone line (modem or ISDN).', dialup.ready()),
                ('pppoe', 'Dial-up to the Internet', 'Connect to the Internet using my broadband line (PPPoE).', ppp),
                ('vpn', 'Connect to a private network through the Internet', "Create a Virtual Private Network (VPN) connection or 'tunnel' "
                 'through the Internet.', vpn),
                ('incoming', 'Accept incoming connections', 'Let other computers connect to mine by phone line, the Internet, or direct cable.', False),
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
        for s, t in ((nc.PPTP, 'Point to Point Tunneling Protocol (PPTP)'), (nc.OPENVPN, 'OpenVPN')):
            if s in self.plug:
                self.vtype.append(s, t)
        self.vtype.set_active(0); p.at(self.vtype, 43, 171, 260, 21)
        self.lfile = Gtk.Label.new_with_mnemonic('_Configuration file from the administrator of the VPN server (*.ovpn):'); p.at(self.lfile, 43, 210)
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

    def devices(self):
        c = Gtk.ComboBoxText()
        for i, t in self.eth:
            c.append(i, t)
        c.set_active(0)
        return c

    @property
    def kind(self):
        return next((k for k, r in self.kinds.items() if r.get_active() and r.get_sensitive()), '')

    def browse(self):
        d = Gtk.FileChooserDialog(title='Open', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        for n, pats in (('OpenVPN configuration files (*.ovpn, *.conf)', ('*.ovpn', '*.conf')), ('All Files (*.*)', ('*',))):
            f = Gtk.FileFilter(); f.set_name(n)
            for x in pats:
                f.add_pattern(x)
            d.add_filter(f)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if path:
            self.load(path)

    def load(self, path):
        s, err = nc.import_openvpn(path)
        if err:
            message(self, 'The file is not a valid OpenVPN configuration file.\n\n%s' % err, Gtk.MessageType.WARNING)
            return
        self.ovpn = s
        self.file.set_text(path)
        self.host.set_text(s['vpn']['data'].unpack().get('remote', '').split(',')[0])
        self.update()

    def ready(self, n):
        if n == 'type':
            return self.kind
        if n == 'dest':
            ov = self.vtype.get_active_id() == nc.OPENVPN
            for w in (self.file, self.bfile, self.lfile):
                w.set_sensitive(ov)
            self.host.set_sensitive(not ov)
            return self.ovpn is not None if ov else self.host.get_text().strip()
        if n == 'phone':
            return dialup.wizard_ready(self)
        if n == 'isp':
            return self.user.get_text().strip()
        if n == 'finish':
            return self.name.get_text().strip()
        return True

    def entered(self, n):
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
            return {'dialup': 'phone', 'vpn': 'dest', 'pppoe': 'isp', 'direct': 'role'}[k]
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
        name, uuid, all_ = self.name.get_text().strip(), nc.new_uuid(), self.everyone.get_active()
        if re.search(r'[\\/:*?<>|"\t]', name):
            message(self, 'A connection name cannot contain tabs or any of the following characters:\n        \\ / : * ? < > | "',
                    Gtk.MessageType.WARNING)
            return
        if name.casefold() in {x.casefold() for x in self.nm.names()}:
            message(self, 'A connection with the name you specified already exists. Specify a different name.', Gtk.MessageType.WARNING)
            return
        k = self.kind
        if k == 'dialup':
            s = dialup.wizard_profile(self, name, uuid, all_)
        elif k == 'pppoe':
            s = nc.pppoe_profile(name, uuid, self.dev1.get_active_id(), self.user.get_text().strip(), self.serv.get_text().strip(), all_)
        elif k == 'direct':
            s = nc.direct_profile(name, uuid, self.dev2.get_active_id(), self.rhost.get_active(), all_)
        elif self.vtype.get_active_id() == nc.OPENVPN:
            s = nc.openvpn_profile(name, uuid, self.ovpn, all_)
        else:
            s = nc.pptp_profile(name, uuid, self.host.get_text().strip(), all_)
        self.working += 1; self.update(); self.cancel.set_sensitive(False)

        def done(path, err):
            self.working -= 1; self.cancel.set_sensitive(True); self.update()
            if err:
                message(self, 'The connection could not be created.\n\n%s' % err, Gtk.MessageType.ERROR)
                return
            if self.desk.get_active():
                shortcut(name, uuid, 'ment2k-conn-modem' if k == 'dialup' else 'ment2k-conn-dial')
            if k != 'direct':                               # Win2K opens the new connection's Connect dialog
                dry_spawn(['ment2k-cpl2', 'netconnect', uuid])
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
        dry_spawn(['ment2k-netstatus', 'conn:' + c.uuid])
        return None
    from dialer import Dialer
    d = (dialup.DialupDialer if c.kind == 'dialup' else Dialer)(nm, c)
    d.begin()
    return d
