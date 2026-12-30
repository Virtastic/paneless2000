"""'<Connection> Properties' of Network and Dial-up Connections (netshell.dll dialog 16004).

  paneless-cpl2 connection KEY NAME DEVICE KIND [UUID | auth:UUID | ssid:HEX]      auth: opens at the Authentication page; ssid: a network not used yet

"Show icon in taskbar when connected" is the switch of the connection's notification-area icon
(net.KEY in ~/.config/paneless/tray.conf, read by paneless-nettray). Internet Protocol (TCP/IP) > Properties
opens tcpip.py, which writes the connection's NetworkManager profile.

The tick of "File and Printer Sharing" keeps the Samba service off this network card (sharing.py), the one of TCP/IP switches the protocol
off in the connection's profile (ipswitch.py). The one of the Client refuses the ports of shared folders on this card, for every program (ipfilter.py).
The Authentication page (802.1X) is eap.py.  The Sharing page is Internet Connection Sharing (ics.py); as in Windows it is there only when the computer has a second adapter.
"""
import os
import sys

from gi.repository import Gio

from checklist import CheckList
from cplbase import Gtk, DRY, GLib, cpl, dry_spawn, log, message, sunken, surface
from w2kdlg import DlgPage, S, add_page, fit_sheet
import ipfilter
import sharing

sys.path.append('/usr/local/lib/paneless/tray')
import trayconf  # noqa: E402

CLIENT = ('Client for Microsoft Networks', 'netcomp-client-16',
          'Allows your computer to access resources on a Microsoft network.')
SERVER = ('File and Printer Sharing for Microsoft Networks', 'netcomp-service-16',
          'Allows other computers to access resources on your computer using a Microsoft network.')
TCPIP = ('Internet Protocol (TCP/IP)', 'netcomp-protocol-16',
         'Transmission Control Protocol/Internet Protocol. The default wide area network protocol that provides '
         'communication across diverse interconnected networks.')


class ConnectionProperties(cpl.Sheet):
    card = ''                                       # VPN and dial-up have none: their tick of sharing is that of the whole computer
    ip = ip0 = None                                 # Internet Protocol (TCP/IP): None = cannot be switched here
    client = client0 = None                         # Client for Microsoft Networks: the same

    def __init__(self, key='', name='Local Area Connection', device='', kind='ethernet', uuid=''):
        super().__init__('%s Properties' % name, 'paneless-conn-lan', apply_cb=self.save)
        self.card = key if os.path.exists('/sys/class/net/' + key) and key else ''
        self.server = self.sharing_on()
        if self.card and os.path.exists(ipfilter.HELPER):
            self.client = self.client0 = ipfilter.client_on(self.card)
        ssid = bytes.fromhex(uuid[5:]) if uuid.startswith('ssid:') else None
        front = ssid is not None or uuid.startswith('auth:')
        uuid = '' if ssid is not None else uuid.removeprefix('auth:')
        self.key, self.kind, self.uuid = key, kind, uuid
        try:
            import ipswitch
            import tcpip
            self.uuid = uuid or ('' if ssid is not None else tcpip.find_profile(kind == 'wifi'))
            self.ip = self.ip0 = ipswitch.is_on(self.uuid)
        except Exception as e:                      # no NetworkManager library
            log('TCP/IP switch: %s: %s' % (type(e).__name__, e))
        self.comps = [CLIENT] + [SERVER] * sharing.installed() + [TCPIP]
        p = self.gen = DlgPage('netshell', '16004', custom={15007: self.build_list})
        add_page(self, p)
        p.w[15021].set_can_focus(False)
        p.w[15021].get_style_context().add_class('paneless-cpl2-readonly')
        p.text(15003, device or 'Network adapter')
        p.w[15003].set_ellipsize(3)
        p.w[16006].set_from_surface(surface('netcomp-adapter-16', 'ico'))
        p.w[16006].set_halign(Gtk.Align.START); p.w[16006].set_valign(Gtk.Align.START)
        p.move_ctrl(16006, 13, 28)                  # where the original has it (measured)
        p.click(15031, lambda: dry_spawn(['devmgmt', '--adapter', self.card] if self.card else ['paneless-cpl', 'devmgr']))
        p.click(15011, self.protocol)
        p.check(15001, trayconf.get('net.' + key))
        p.watch(self.changed, ids=(15001,))
        self.view.get_selection().connect('changed', self.selected)
        self.view.connect('row-activated', lambda *_: self.protocol())
        self.view.get_selection().select_path(0)
        self.auth = None
        try:
            import eap
            import tcpip
            self.auth = eap.page(kind, ssid.decode('utf-8', 'replace') if ssid else name, self.changed,
                                 '' if ssid else uuid or tcpip.find_profile(kind == 'wifi'), ssid)
        except Exception as e:                      # no NetworkManager library, or it is not running
            log('Authentication: %s: %s' % (type(e).__name__, e))
        if self.auth is not None:
            add_page(self, self.auth)
        self.ics = None
        try:
            import ics
            self.ics = ics.page(key, name, self.changed)          # the card, not its product name
        except Exception as e:                      # no NetworkManager library: the other pages work without it
            log('Internet Connection Sharing: %s: %s' % (type(e).__name__, e))
        if self.ics is not None:
            add_page(self, self.ics)
        fit_sheet(self)
        self.apply.set_no_show_all(True)            # as in the original: OK and Cancel only
        p.w[15031]._w2k_focus = True                # the first control, and the button with the ring, also while the list has the keyboard
        p.w[15031].set_can_default(True)
        p.w[15031].grab_default()
        self.show_all()
        if front and self.auth is not None:
            self.notebook.set_current_page(1)

    def build_list(self, _c):
        self.list = CheckList([(self.server if c is SERVER else getattr(self, 'ip' if c is TCPIP else 'client', None) is not False, c[0], c[1]) for c in self.comps], tick=self.tick, always=True)
        self.view = self.list.view
        sw = sunken(self.view)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        return sw

    def tick(self, row, on):
        if self.comps[row] is SERVER:
            self.list.store[row][0] = self.server = on
            self.changed()
        elif self.comps[row] is TCPIP and getattr(self, 'ip', None) is not None:
            self.list.store[row][0] = self.ip = on
            self.selected()
            self.changed()
        elif self.comps[row] is CLIENT and getattr(self, 'client', None) is not None:
            self.list.store[row][0] = self.client = on
            self.changed()

    def current(self):
        m, it = self.view.get_selection().get_selected()
        return self.comps[m.get_path(it)[0]] if it else None

    def selected(self, *_):
        c = self.current()
        self.gen.text(15020, c[2] if c else '')
        self.gen.sensitive(15011, c is TCPIP and self.ip is not False)

    def protocol(self):
        if self.current() is not TCPIP or self.ip is False or not self.save_ip():
            return
        uuid = self.uuid
        try:
            import tcpip
            uuid = uuid or tcpip.find_profile(self.kind == 'wifi')
            if uuid:
                w = tcpip.TcpIp(uuid, self.card, parent=self)
                w.connect('destroy', lambda _w: setattr(self, 'uuid', w.uuid))        # it may have made a new profile
                return
        except Exception as e:                      # a profile that window cannot show (shared, IPv4 off), or no module
            log('TCP/IP Properties: %s: %s' % (type(e).__name__, e))
        dry_spawn(['nm-connection-editor', '--edit=' + uuid] if uuid else
                  ['nm-connection-editor', '--create', '--type=' +
                   ('802-11-wireless' if self.kind == 'wifi' else '802-3-ethernet')])

    def on_apply(self):
        if self.save():
            self.apply.set_sensitive(False)
            return True

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()

    def save(self):
        """False: the window stays open"""
        if self.ip is False and self.ip0 and self.no_protocol():
            return False
        if DRY:
            log('would set net.%s = %s' % (self.key, self.gen.check(15001)))
        else:
            trayconf.put('net.' + self.key, self.gen.check(15001))
        return self.save_client() and self.save_server() and (self.auth is None or self.auth.apply()) and (self.ics is None or self.ics.apply()) and self.save_ip()

    def no_protocol(self):
        """netshell.dll asks this when no protocol is ticked. True: back to the list"""
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.YES_NO,
                              text=S('netshell', 16038))
        d.set_title(S('netshell', 16037))
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.YES

    def save_client(self):
        """False: it could not be set"""
        if self.client != self.client0:
            if not ipfilter.set_client(self, self.card, self.client):
                return False
            self.client0 = self.client
        return True

    def save_server(self):
        """False: it could not be set"""
        if SERVER in self.comps and self.server != ConnectionProperties.sharing_on(self):
            rc, text = sharing.helper([dict({'do': 'server', 'on': self.server}, **({'card': self.card} if getattr(self, 'card', '') else {}))], self)
            if rc:
                sharing.failed(self, rc, text, SERVER[0])
                return False
        return True

    def sharing_on(self):
        card = getattr(self, 'card', '')
        return sharing.on_card(card) if card else sharing.load()['on']

    def save_ip(self):
        """False: it could not be set"""
        if self.ip == self.ip0:
            return True
        if DRY:
            log('would switch TCP/IP', self.ip)
            return True
        import ipswitch
        self.set_sensitive(False)
        try:
            self.uuid = ipswitch.switch(self.uuid, self.ip)
        except GLib.Error as e:
            log('TCP/IP switch:', e.message)
            denied = 'PermissionDenied' in (Gio.dbus_error_get_remote_error(e) or '')
            message(self, 'You do not have sufficient privileges to change the settings of this connection.' if denied else e.message,
                    Gtk.MessageType.ERROR, 'Network and Dial-up Connections')
            return False
        finally:
            self.set_sensitive(True)
        self.ip0 = self.ip
        return True
