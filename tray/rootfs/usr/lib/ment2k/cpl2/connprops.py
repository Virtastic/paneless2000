"""'<Connection> Properties' of Network and Dial-up Connections (netshell.dll dialog 16004).

  ment2k-cpl2 connection KEY NAME DEVICE KIND [UUID | auth:UUID | ssid:HEX]      auth: opens at the Authentication page; ssid: a network not used yet

"Show icon in taskbar when connected" is the switch of the connection's notification-area icon
(net.KEY in ~/.config/ment2k/tray.conf, read by ment2k-nettray). Internet Protocol (TCP/IP) > Properties
opens tcpip.py, which writes the connection's NetworkManager profile.

"File and Printer Sharing" is the switch of the Samba service (sharing.py): it stands for every connection, not for this one alone.
The Authentication page (802.1X) is eap.py.  The Sharing page is Internet Connection Sharing (ics.py); as in Windows it is there only when the computer has a second adapter.
"""
import os
import sys

from checklist import CheckList
from cplbase import Gtk, DRY, cpl, dry_spawn, log, sunken, surface
from w2kdlg import DlgPage, add_page, fit_sheet
import sharing

sys.path.append('/usr/local/lib/ment2k/tray')
import trayconf  # noqa: E402

CLIENT = ('Client for Microsoft Networks', 'netcomp-client-16',
          'Allows your computer to access resources on a Microsoft network.')
SERVER = ('File and Printer Sharing for Microsoft Networks', 'netcomp-service-16',
          'Allows other computers to access resources on your computer using a Microsoft network.')
TCPIP = ('Internet Protocol (TCP/IP)', 'netcomp-protocol-16',
         'Transmission Control Protocol/Internet Protocol. The default wide area network protocol that provides '
         'communication across diverse interconnected networks.')


class ConnectionProperties(cpl.Sheet):
    def __init__(self, key='', name='Local Area Connection', device='', kind='ethernet', uuid=''):
        super().__init__('%s Properties' % name, 'ment2k-conn-lan', apply_cb=self.save)
        self.server = sharing.load()['on']
        ssid = bytes.fromhex(uuid[5:]) if uuid.startswith('ssid:') else None
        front = ssid is not None or uuid.startswith('auth:')
        uuid = '' if ssid is not None else uuid.removeprefix('auth:')
        self.key, self.kind, self.uuid = key, kind, uuid
        self.comps = [CLIENT] + [SERVER] * sharing.installed() + [TCPIP]
        p = self.gen = DlgPage('netshell', '16004', custom={15007: self.build_list})
        add_page(self, p)
        p.w[15021].set_can_focus(False)
        p.w[15021].get_style_context().add_class('ment2k-cpl2-readonly')
        p.text(15003, device or 'Network adapter')
        p.w[15003].set_ellipsize(3)
        p.w[16006].set_from_surface(surface('netcomp-adapter-16', 'ico'))
        p.w[16006].set_halign(Gtk.Align.START); p.w[16006].set_valign(Gtk.Align.START)
        p.move_ctrl(16006, 13, 28)                  # where the original has it (measured)
        p.click(15031, lambda: dry_spawn(['ment2k-cpl', 'devmgr']))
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
            self.ics = ics.page(device, name, self.changed)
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
        self.list = CheckList([(self.server if c is SERVER else True, c[0], c[1]) for c in self.comps], tick=self.tick, always=True)
        self.view = self.list.view
        sw = sunken(self.view)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        return sw

    def tick(self, row, on):
        """Only sharing can be switched off: without the other two this computer would have no network at all"""
        if self.comps[row] is SERVER:
            self.list.store[row][0] = self.server = on
            self.changed()

    def current(self):
        m, it = self.view.get_selection().get_selected()
        return self.comps[m.get_path(it)[0]] if it else None

    def selected(self, *_):
        c = self.current()
        self.gen.text(15020, c[2] if c else '')
        self.gen.sensitive(15011, c is TCPIP)

    def protocol(self):
        if self.current() is not TCPIP:
            return
        uuid = self.uuid
        try:
            import tcpip
            uuid = uuid or tcpip.find_profile(self.kind == 'wifi')
            if uuid:
                w = tcpip.TcpIp(uuid, parent=self)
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
        if DRY:
            log('would set net.%s = %s' % (self.key, self.gen.check(15001)))
        else:
            trayconf.put('net.' + self.key, self.gen.check(15001))
        return self.save_server() and (self.auth is None or self.auth.apply()) and (self.ics is None or self.ics.apply())

    def save_server(self):
        """file and printer sharing is one switch for the whole computer; False: it could not be set"""
        if SERVER in self.comps and self.server != sharing.load()['on']:
            rc, text = sharing.helper([{'do': 'server', 'on': self.server}], self)
            if rc:
                sharing.failed(self, rc, text, SERVER[0])
                return False
        return True
