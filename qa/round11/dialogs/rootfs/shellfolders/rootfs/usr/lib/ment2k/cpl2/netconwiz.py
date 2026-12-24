"""Network Connection Wizard (Make New Connection) and the Connect dialog, over NetworkManager (netconns.py).
Layout: refs/reskit-network-connection-wizard.gif, snapgear-ncw-*.png. A type NetworkManager cannot do here is grey."""
import os
import re

from cplbase import Gtk, Gdk, GLib, message, dry_spawn, log
import netconns as nc
from hdwwiz import text, DARK, NAVY, WHITE, _area
from w2kdlg import Etched, GroupBox
from wizard97 import Wizard, PDialog, art_plug, art_globe, radio, sized
from printadmin import valid_host

ICON = 'ment2k-conn-new'


def shortcut(name, uuid):
    """an icon on the desktop that starts the connection; trusted by its checksum like the shell's own shortcuts"""
    import hashlib
    from gi.repository import Gio
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    base = 'Shortcut to ' + name.replace('/', '-')
    path, n = os.path.join(desk, base + '.desktop'), 1
    while os.path.exists(path):
        n += 1
        path = os.path.join(desk, '%s (%d).desktop' % (base, n))
    data = '[Desktop Entry]\nType=Application\nName=%s\nExec=ment2k-cpl2 netconnect %s\nIcon=ment2k-conn-dial\nTerminal=false\n' % (
        base.replace('\\', '\\\\').replace('\n', ' '), uuid)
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
                ('dialup', 'Dial-up to private network', 'Connect using my phone line (modem or ISDN).', False),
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
        if n == 'isp':
            return self.user.get_text().strip()
        if n == 'finish':
            return self.name.get_text().strip()
        return True

    def entered(self, n):
        if n == 'finish':
            base = {'vpn': 'Virtual Private Connection', 'pppoe': 'Internet Connection', 'direct': 'Direct Connection'}[self.kind]
            if not self.name.get_text() or self.name.get_text() == getattr(self, 'suggested', None):
                self.taken = {x.casefold() for x in self.nm.names()}
                k, name = 1, base
                while name.casefold() in self.taken:
                    k += 1
                    name = '%s %d' % (base, k)
                self.suggested = name
                self.name.set_text(name)
        return {'type': self.kinds.get(self.kind), 'dest': self.host if self.host.get_sensitive() else self.vtype, 'isp': self.user,
                'role': self.rhost if self.rhost.get_active() else self.rguest, 'device': self.dev2,
                'avail': self.everyone if self.everyone.get_active() else self.mine, 'finish': self.name}.get(n)

    def next_page(self, n):
        k = self.kind
        if n == 'welcome':
            return 'type'
        if n == 'type':
            return {'vpn': 'dest', 'pppoe': 'isp', 'direct': 'role'}[k]
        if n == 'dest':
            if self.host.get_sensitive() and not valid_host(self.host.get_text().strip()):
                message(self, 'The host name or IP address is not valid.', Gtk.MessageType.WARNING)
                return None
            return 'avail'
        if n == 'role':
            return 'device'
        if n in ('isp', 'device'):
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
        if k == 'pppoe':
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
                shortcut(name, uuid)
            if k != 'direct':                               # Win2K opens the new connection's Connect dialog
                dry_spawn(['ment2k-cpl2', 'netconnect', uuid])
            self.destroy()
        self.nm.add(s, done)


# ------------------------------------------------------------------------------------------ Connect
SAVED = '*' * 12
REASONS = {5: 'The connection did not get a valid network address.', 6: 'The remote computer did not respond.',
           7: 'The remote computer did not respond.', 8: 'The connection program could not be started.',
           9: 'No password was given.', 10: 'Access was denied because the user name and/or password was invalid on the domain.',
           11: 'The connection was deleted.', 12: 'The network connection it needs is not available.',
           3: 'The network adapter was disconnected.', 14: 'The network adapter was removed.', 2: ''}


def banner(w, cr):
    """two computers and the globe on the wizard's blue"""
    W, H = w.get_allocated_width(), w.get_allocated_height()
    cr.set_source_rgb(*DARK); cr.paint()
    cr.save(); cr.translate(W - 118, -34); cr.scale(2.7, 2.7); art_globe(cr, NAVY); cr.restore()
    cr.save(); cr.translate(12, 5); art_plug(cr, WHITE); cr.restore()
    return True


class ConnectDialog(PDialog):
    def __init__(self, nm, c):
        super().__init__(None, 'Connect ' + c.name, 330, 196)
        self.nm, self.c, self.agent, self.stop, self.active, self.busy = nm, c, None, None, '', False
        self.set_icon_name('ment2k-conn-dial')
        self.set_position(Gtk.WindowPosition.CENTER)
        self.at(_area(330, 58, banner), 0, 0)
        login = c.needs_login
        l = Gtk.Label.new_with_mnemonic('_User name:'); self.at(l, 12, 76); l.set_sensitive(login)
        self.user = self.at(Gtk.Entry(text=c.user, activates_default=True), 90, 72, 228, 21); l.set_mnemonic_widget(self.user)
        l = Gtk.Label.new_with_mnemonic('_Password:'); self.at(l, 12, 103); l.set_sensitive(login)
        self.pw = self.at(Gtk.Entry(visibility=False, activates_default=True, input_purpose=Gtk.InputPurpose.PASSWORD), 90, 99, 228, 21)
        l.set_mnemonic_widget(self.pw); self.pw.set_invisible_char('*')
        self.save = self.at(Gtk.CheckButton.new_with_mnemonic('_Save password'), 88, 124)
        self.had = login and c.flags == nc.SYSTEM
        self.save.set_active(self.had)
        if self.had:
            self.pw.set_text(SAVED)
        for w in (self.user, self.pw, self.save):
            w.set_sensitive(login)
        self.ok = self.at(sized('_Connect', self.connect_), 12, 161, 72, 23)
        self.at(sized('Cancel', self.on_cancel), 90, 161, 72, 23)
        self.at(sized('P_roperties', lambda: dry_spawn(['ment2k-cpl2', 'netprops', c.uuid])), 168, 161, 72, 23)
        self.at(sized('_Help', None), 246, 161, 72, 23)
        self.at(Etched('horz'), 0, 58, 330, 2)
        self.ok.set_can_default(True); self.set_default(self.ok)
        self.connect('delete-event', lambda *_: self.on_cancel() or True)
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (self.on_cancel() or True))
        self.show_all()
        (self.ok if not login or (c.user and self.had) else self.pw if c.user else self.user).grab_focus()
        if not self.user.has_focus():
            self.user.select_region(0, 0)

    # ---- connecting
    def on_cancel(self):
        if self.busy and self.active:
            self.nm.deactivate(self.active, lambda err: None)
        self.finish()
        self.quit()

    def quit(self):
        self.destroy()
        Gtk.main_quit()

    def connect_(self):
        self.c = self.nm.find(self.c.uuid) or self.c   # Properties may have changed it meanwhile
        c, user, pw, save = self.c, self.user.get_text().strip(), self.pw.get_text(), self.save.get_active()
        if c.needs_login and not user:
            message(self, 'You must type a user name before you can connect.', Gtk.MessageType.WARNING, title=self.get_title())
            self.user.grab_focus()
            return
        kept = self.had and save and pw == SAVED
        if self.had and not save and pw == SAVED:
            pw = ''
        self.set_busy(True)
        if not c.needs_login or (kept and user == c.user):
            self.start()
            return
        if kept:                                      # another user name with the saved password: NetworkManager keeps the secret
            s = nc.with_login(c, user, '', True)
            s.get('vpn', {}).pop('secrets', None); s.get('pppoe', {}).pop('password', None)
        else:
            s = nc.with_login(c, user, pw, save)
        same = not save and user == c.user and c.flags == nc.NOT_SAVED

        def ready(err=''):
            if err:
                self.fail(err)
            elif save:
                self.start()
            else:
                self.agent = nc.PasswordAgent(self.nm, c.uuid, pw, lambda: self.fail(REASONS[10]))
                self.agent.register(lambda e: self.fail(e) if e else self.start())
        if same:
            ready()
        else:
            self.nm.update(c, s, ready)

    def start(self):
        def done(active, err):
            if err:
                self.fail(err)
                return
            self.active = active
            self.stop = self.nm.on_state(active, self.state)
            try:
                self.state(self.nm.prop(active, nc.NMI + '.Connection.Active', 'State'), 0)
            except GLib.Error:                        # it failed before we could look
                self.fail('The remote computer did not respond.')
        self.nm.activate(self.c, done)

    def state(self, st, reason):
        if not self.busy:
            return
        if st == 2:
            self.finish()
            self.hide()
            message(None, '%s is now connected.\n\nTo check the status of this connection or to disconnect, open it in the Network and '
                          'Dial-up Connections folder.' % self.c.name, title='Connection Complete')
            self.quit()
        elif st == 4:
            self.fail(REASONS.get(reason, 'The connection was closed.'))

    def set_busy(self, on):
        self.busy = on
        for w in (self.user, self.pw, self.save):
            w.set_sensitive(not on and self.c.needs_login)
        self.ok.set_sensitive(not on)
        self.set_title('Connecting %s...' % self.c.name if on else 'Connect ' + self.c.name)
        g = self.get_window()
        g and g.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'wait') if on else None)

    def finish(self):
        self.busy = False
        if self.stop:
            self.stop()
        if self.agent:
            self.agent.close()
        self.stop = self.agent = None

    def fail(self, why):
        if not self.busy:
            return
        self.finish()
        self.set_busy(False)
        self.active = ''
        c = self.nm.find(self.c.uuid)                 # with what was saved
        if c is None:
            self.quit()
            return
        self.c, self.had = c, c.needs_login and c.flags == nc.SYSTEM
        if why:
            message(self, 'Cannot connect to %s.\n\n%s' % (c.name, why), Gtk.MessageType.ERROR, title='Error Connecting to ' + c.name)
        self.pw.grab_focus()


class StatusDialog(PDialog):
    def __init__(self, nm, c):
        super().__init__(None, c.name + ' Status', 330, 152)
        self.set_icon_name('ment2k-conn-dial')
        self.set_position(Gtk.WindowPosition.CENTER)
        self.at(GroupBox('Connection'), 11, 11, 308, 91)
        for k, (a, b) in enumerate((('Status:', c.status_text), ('Type:', c.type_text), ('Server:' if c.kind == 'vpn' else 'Device:', c.host if c.kind == 'vpn' else c.device_text))):
            self.at(text(a), 26, 33 + 20 * k); self.at(text(b), 130, 33 + 20 * k)
        self.at(sized('_Properties', lambda: dry_spawn(['ment2k-cpl2', 'netprops', c.uuid])), 82, 117)

        def off():
            nm.deactivate(c.active, lambda err: message(self, err, Gtk.MessageType.ERROR) if err else quit_())
        self.at(sized('_Disconnect', off), 163, 117)

        def quit_():
            self.destroy(); Gtk.main_quit()
        close = self.at(sized('_Close', quit_), 244, 117)
        self.connect('delete-event', lambda *_: quit_() or True)
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (quit_() or True))
        close.set_can_default(True); self.set_default(close)
        self.show_all(); close.grab_focus()


def connect(uuid, *_):
    nm = nc.Connections()
    c = nm.find(uuid)
    if c is None:
        message(None, 'The connection cannot be found.\n\nIt may have been deleted, or the Network Connections service is not running.',
                Gtk.MessageType.ERROR, title='Network and Dial-up Connections')
        return None
    return StatusDialog(nm, c) if c.active and c.state == 'connected' else ConnectDialog(nm, c)
