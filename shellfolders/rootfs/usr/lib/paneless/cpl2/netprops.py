"""'<Connection> Properties' of a VPN, broadband or direct cable connection (rasdlg.dll dialogs 1425, 1436, 1426, 162, 165, 105, 502).

  paneless-cpl2 netprops UUID | incoming            incoming: Incoming Connections, incoming.py

Reads and writes the connection's NetworkManager profile. Saving reads the profile again and changes only what was changed here,
so everything this window does not show stays. Passwords are not part of it: NetworkManager does not hand them out with the
profile and keeps the ones it has when a profile comes back without any. What NetworkManager has no setting for is grey.

NetworkManager's own editor opens instead (exception -> FALLBACK in paneless-cpl2) for other kinds of connections and for profiles
with settings that would be invisible here (a cable with 802.1X, for example); for OpenVPN it is behind Security > Settings, where its certificates are.
"""
import os
import re
import sys

from gi.repository import Gio
from cplbase import Gtk, Gdk, GLib, dry_spawn, message, pick_tab
import ipsecset
import ipsecuse
import netconns as nc
import sharing
from dialer import TIMES, option, put_option
from connprops import CLIENT, SERVER, TCPIP, ConnectionProperties
from printerprops import QSheet, wait
from w2kdlg import DlgPage, S, add_page, mx, my

sys.path.append('/usr/local/lib/paneless/tray')
import trayconf  # noqa: E402

T = lambda n, d: S('rasdlg', n, d)
V = GLib.Variant
PROTOCOLS = ((1491, 'pap'), (1494, 'chap'), (1493, 'mschap'), (1492, 'mschapv2'))
OPTIONAL, REQUIRE, MAXIMUM = 'optional', 'require', 'maximum'
# keys this window shows, and keys that are safe to leave alone without showing them
PPTP_KEYS = {'gateway', 'user', 'domain', 'password-flags', 'require-mppe', 'require-mppe-40', 'require-mppe-128', 'mppe-stateful', 'refuse-eap',
             'refuse-pap', 'refuse-chap', 'refuse-mschap', 'refuse-mschapv2', 'nobsdcomp', 'nodeflate', 'lcp-echo-failure', 'lcp-echo-interval'}
L2TP_KEYS = {k for k in PPTP_KEYS if not k.startswith(('require', 'mppe'))} | {
    'ipsec-enabled', 'ipsec-psk-flags', 'machine-auth-type', 'machine-ca', 'machine-cert', 'machine-key', 'machine-certpass-flags', 'no-vj-comp', 'nopcomp',
    'noaccomp', 'ephemeral-port'}
LEVEL = {'o': OPTIONAL, 'r': REQUIRE, 'm': MAXIMUM}              # netconns.AUTO: encryption of the PPTP attempt
PPP_KEYS = {k for k in PPTP_KEYS if k.startswith(('require', 'refuse', 'mppe', 'no', 'lcp'))}


class Values:
    """the PPP options, which NetworkManager keeps in vpn.data for PPTP ('yes') and in the ppp setting for broadband (true)"""

    def __init__(self, settings, kind):
        self.s, self.vpn = settings, kind in ('vpn', 'dialup')
        self.d = settings.get('vpn', {}).get('data', V('a{ss}', {})).unpack() if self.vpn else settings.get('ppp', {})
        self.how, self.level = 'pptp', 'o'                       # 'auto', 'l2tp', 'pptp'
        if self.vpn and settings.get('vpn', {}).get('service-type', V('s', '')).unpack() == nc.L2TP:
            mark = settings['connection'].get('stable-id', V('s', '')).unpack()
            auto = mark.startswith(nc.AUTO) and mark[-1:] in LEVEL
            self.how, self.level = ('auto', mark[-1]) if auto else ('l2tp', 'r')

    def get(self, k):
        return self.d.get(k) == 'yes' if self.vpn else k in self.d and self.d[k].unpack() is True

    def put(self, k, on):
        if on == self.get(k):
            return
        if not on:
            self.d.pop(k, None)
        else:
            self.d[k] = 'yes' if self.vpn else V('b', True)
        self.store()

    def text(self, k, v):
        self.d[k] = v
        self.store()

    def store(self):
        if self.vpn:
            self.s['vpn']['data'] = V('a{ss}', self.d)
        else:
            self.s['ppp'] = self.d

    def security(self):
        """(encryption, allowed protocols). pppd 2.5: require-mppe alone offers 40 bits only (its manual says both); together with
        require-mppe-128 it offers both and the server takes the better one; require-mppe-128 alone is 128 bits or nothing."""
        if self.how != 'pptp':                                # IPSec has encrypted the line before anybody says a name; "Automatic" keeps
            enc = LEVEL[self.level] if self.how == 'auto' else REQUIRE       # what it asks of PPTP in its mark
            return enc, frozenset(p for _i, p in PROTOCOLS if not self.get('refuse-' + p))
        some = self.get('require-mppe') or self.get('require-mppe-40')
        enc = REQUIRE if some else MAXIMUM if self.get('require-mppe-128') else OPTIONAL
        return enc, frozenset(p for _i, p in PROTOCOLS if not self.get('refuse-' + p))

    def put_security(self, new):
        enc, allowed = self.security()
        if self.how == 'auto':
            self.level = next(k for k, v in LEVEL.items() if v == new[0])
            c = self.s['connection']
            c['stable-id'] = V('s', nc.AUTO + c['uuid'].get_string() + self.level)
        elif new[0] != enc and self.how == 'pptp':
            self.put('require-mppe', new[0] == REQUIRE)
            self.put('require-mppe-128', new[0] != OPTIONAL)
            self.put('require-mppe-40', False)
        for _i, p in PROTOCOLS:
            self.put('refuse-' + p, p not in new[1])
        if 'pap' not in new[1]:                              # EAP is not ticked in the dialog, so it must not be used either
            self.put('refuse-eap', True)

    def compression(self):
        return not (self.get('nobsdcomp') and self.get('nodeflate'))


def typical(kind, how='pptp'):
    """{(what 'Validate my identity' says, encryption required): security}"""
    if how != 'pptp':                                        # netcfg_w.chm, "Data encryption": CHAP, MS-CHAP and MS-CHAP v2 inside IPSec
        safe = frozenset(('chap', 'mschap', 'mschapv2'))
        return {('secured', True): (REQUIRE, safe), ('secured', False): (OPTIONAL, safe)}
    v2 = frozenset(('mschapv2',))
    if kind == 'vpn':
        return {('secured', True): (REQUIRE, v2), ('secured', False): (OPTIONAL, v2)}
    every = frozenset(p for _i, p in PROTOCOLS)
    return {('unsecured', False): (OPTIONAL, every), ('secured', False): (OPTIONAL, every - {'pap'}), ('secured', True): (REQUIRE, v2)}


def shows_all(c):
    """can this window stand for the whole profile?"""
    if c.kind == 'dialup' or c.kind == 'vpn' and c.service in (nc.OPENVPN, nc.WIREGUARD):
        return True
    if c.kind == 'vpn' and c.service == nc.L2TP:
        return set(c.data) <= L2TP_KEYS and bool(Values(c.settings, c.kind).security()[1])
    if c.kind == 'direct':                                   # only a cable: no logon, no dialling, no encryption
        return '802-1x' not in c.settings
    if c.kind == 'vpn' and c.service == nc.PPTP:
        keys = set(c.data) <= PPTP_KEYS
    elif c.kind == 'pppoe':
        keys = {k for k, v in c.settings.get('ppp', {}).items() if v.unpack()} <= PPP_KEYS
    else:
        return False
    return keys and bool(Values(c.settings, c.kind).security()[1])        # EAP alone


class Template(Gtk.Dialog):
    """a small modal dialog from a template; OK runs check()"""

    def __init__(self, parent, dlg, title):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        p = self.p = DlgPage('rasdlg', dlg)
        a = self.get_content_area(); a.set_border_width(0); a.set_spacing(0); a.pack_start(p, False, False, 0)
        self.get_action_area().hide(); self.get_action_area().set_no_show_all(True)
        p.click(1, lambda: self.check() and self.response(Gtk.ResponseType.OK))
        p.click(2, lambda: self.response(Gtk.ResponseType.CANCEL))
        p.w[1].set_can_default(True)
        self.set_default(p.w[1])

    def check(self):
        return True

    def ask(self):
        self.show_all()
        return self.run() == Gtk.ResponseType.OK


class AdvancedSecurity(Template):
    def __init__(self, parent, sec):
        super().__init__(parent, '105', 'Advanced Security Settings')
        p = self.p
        # "No encryption allowed" is not offered: NetworkManager cannot refuse a server that wants it
        p.combo(1495, [(OPTIONAL, T(1564, 'Optional encryption (connect even if no encryption)')),
                       (REQUIRE, T(1565, 'Require encryption (disconnect if server declines)')),
                       (MAXIMUM, T(1566, 'Maximum strength encryption (disconnect if server declines)'))], sec[0])
        p.check(1545, True)
        for i, n in PROTOCOLS:
            p.check(i, n in sec[1])
        for i in (1544, 1034, 1035, 1496, 200, 1549):        # EAP packages, SPAP and the Windows logon do not exist here
            p.sensitive(i, False)

    @property
    def security(self):
        return self.p.w[1495].get_active_id(), frozenset(n for i, n in PROTOCOLS if self.p.check(i))

    def check(self):
        enc, a = self.security
        if not a:
            message(self, T(1562, 'You must select at least one password authentication protocol.'), Gtk.MessageType.WARNING)
            return False
        if enc != OPTIONAL and not a & {'mschap', 'mschapv2'}:
            message(self, T(1571, 'The current encryption selection requires EAP or some version of MS-CHAP logon security methods.'), Gtk.MessageType.WARNING)
            return False
        if enc != OPTIONAL and a & {'pap', 'chap'}:
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.YES_NO,
                                  text=T(1574, 'Do you want to keep these settings?'))
            d.set_title(self.get_title())
            r = d.run()
            d.destroy()
            return r == Gtk.ResponseType.YES
        return True


class ConnProperties(QSheet):
    def __init__(self, nm, c):
        super().__init__('%s Properties' % c.name, 'paneless-conn-modem' if c.kind == 'dialup' else 'paneless-conn-dial')
        self.nm, self.c, self.uuid = nm, c, c.uuid
        self.ovpn, self.cable = c.service in (nc.OPENVPN, nc.WIREGUARD), c.kind == 'direct'      # ovpn: everything about it comes from a file
        self.wire = c.service == nc.WIREGUARD
        self.how = self.how0 = 'auto' if c.auto else 'l2tp' if c.service == nc.L2TP else 'pptp'
        self.trust = ipsecuse.choice(c)
        self.vals = Values(c.settings, c.kind)
        self.sec = self.sec0 = self.vals.security()
        self.comp = self.comp0 = self.vals.compression()
        self.server = sharing.load()['on']
        self.comps = [CLIENT] + [SERVER] * sharing.installed() + [TCPIP]
        self.general()
        self.options()
        self.security()
        self.networking()
        self.open()

    def editor(self):
        dry_spawn(['nm-connection-editor', '--edit=' + self.uuid])

    # ---- General
    def general(self):
        if self.c.kind == 'vpn':
            p = self.g = DlgPage('rasdlg', '1425')
            p.text(1427, self.c.host)
            p.w[1427].connect('activate', lambda *_: self.on_ok())
            for i in (1428, 1429):
                p.sensitive(i, False)
            p.watch(self.changed, ids=(1427,))
        else:
            p = self.g = DlgPage('rasdlg', '1436')
            s = self.c.settings
            self.dev_at = ('pppoe', 'parent') if 'parent' in s.get('pppoe', {}) else ('connection', 'interface-name')
            v = s.get(self.dev_at[0], {}).get(self.dev_at[1])
            self.dev = v.unpack() if v is not None else ''
            devs = self.nm.ethernet()
            if self.dev and self.dev not in dict(devs):
                devs.append((self.dev, 'Unavailable device (%s)' % self.dev))
            p.combo(1437, devs)
            if self.dev:
                p.w[1437].set_active_id(self.dev)
            p.click(1130, lambda: dry_spawn(['devmgmt', '--adapter', p.w[1437].get_active_id()] if p.w[1437].get_active_id() else ['paneless-cpl', 'devmgr']))
            p.w[1437].connect('changed', self.changed)
        self.icon = not self.cable and trayconf.get('net.conn:' + self.uuid)
        p.check(1120, self.icon)
        p.sensitive(1120, not self.cable)                    # a direct cable has the icon of its network card
        p.watch(self.changed, ids=(1120,))
        add_page(self, p, 'General')

    # ---- Options
    def options(self):
        p = self.o = DlgPage('rasdlg', '1426')
        self.opts = {n: option(self.uuid, n, d) for n, d in (('progress', True), ('prompt', True), ('redials', 3), ('wait', 60))}      # dialer.py
        p.check(1284, self.opts['progress'])
        p.check(1554, self.opts['prompt'])
        for i in (1555, 1291):
            p.sensitive(i, False)
        p.text(1287, str(self.opts['redials']))
        p.combo(1292, [(str(n), S('rasdlg', sid)) for n, sid in TIMES], None)
        p.w[1292].set_active_id(str(self.opts['wait']))
        p.combo(1291, [('0', S('rasdlg', 489, 'never'))], None)
        p.w[1291].set_active_id('0')
        v = self.c.settings.get('vpn', {}).get('persistent')
        self.redial = bool(v is not None and v.unpack())
        p.check(1286, self.redial)
        p.sensitive(1286, self.c.kind == 'vpn' and not self.wire)
        p.watch(self.changed, ids=(1284, 1554, 1287, 1292, 1286))
        add_page(self, p, 'Options')

    def save_options(self):
        p, n = self.o, self.o.text(1287).strip()
        now = {'progress': p.check(1284), 'prompt': p.check(1554), 'redials': min(int(n), 999) if n.isdigit() else 0, 'wait': int(p.w[1292].get_active_id() or 60)}
        for k, v in now.items():
            if v != self.opts[k]:
                put_option(self.uuid, k, v)
        self.opts = now

    # ---- Security
    def security(self):
        p = self.s = DlgPage('rasdlg', '162')
        for i in (1174, 1173, 1172, 1179, 1182, 1181):
            p.sensitive(i, False)
        if self.cable:
            p.check(1540, True)
            p.combo(1178, [('unsecured', T(1559, 'Allow unsecured password'))])
            p.w[1178].set_active(0)
            for i in (1540, 1541, 1537, 1178, 1169, 1180):
                p.sensitive(i, False)
            add_page(self, p, 'Security')
            return
        self.table = typical(self.c.kind, self.how)
        if self.c.kind == 'vpn' and not self.ovpn:
            self.ipsec_button()
        items = [('unsecured', T(1559, 'Allow unsecured password'))] * (self.c.kind in ('pppoe', 'dialup')) + [('secured', T(1560, 'Require secured password'))]
        p.click(1180, self.advanced)
        if self.ovpn:                                        # certificates and ciphers come from the .ovpn file: Network Connection Wizard reads a new one
            p.check(1541, True)
            for i in (1540, 1537, 1178, 1169, 1180):
                p.sensitive(i, False)
        else:
            p.combo(1178, items)
            self.show_security()
            p.w[1540].connect('toggled', self.mode)
            p.w[1178].connect('changed', self.typical_changed)
            p.w[1169].connect('toggled', self.typical_changed)
        add_page(self, p, 'Security')

    def ipsec_button(self):
        """"IPSec Settings...", where later versions of Windows have it: in the place of "Interactive logon and scripting", which a VPN connection never
        uses.  A connection that is PPTP keeps the page as it was."""
        p = self.s
        b = self.bkey = Gtk.Button.new_with_mnemonic('I_PSec Settings...')
        b.get_style_context().add_class('paneless-button')
        x, y, w, h = mx(144), my(152), mx(76), my(14)
        b._w2k_rect = (x, y, w, h)
        b.set_size_request(w, h)
        p.put(b, x, y)
        b.set_no_show_all(True)
        b.connect('clicked', lambda *_: self.ipsec())
        self.scripting = [p.outer[i] for i in (1177, 1173, 1172, 1179, 1182, 1181)]
        for o in self.scripting:
            o.show_all()
            o.set_no_show_all(True)
        self.show_ipsec()

    def show_ipsec(self):
        self.bkey.set_visible(self.how != 'pptp')
        for o in self.scripting:
            o.set_visible(self.how == 'pptp')

    def ipsec(self):
        t = ipsecset.ask(self, self.trust, dials=True)
        if t is not None and t is not self.trust:
            self.trust = t
            self.changed()

    def type_changed(self, cb):
        how = cb.get_active_id()
        if how == self.how or how is None:
            return
        self.how, self.table = how, typical('vpn', how)
        self.sec = self.table[('secured', self.sec[0] != OPTIONAL or how == 'l2tp')]
        self.show_security()
        self.show_ipsec()
        self.changed()

    def show_security(self):
        p, hit = self.s, next((k for k, v in self.table.items() if v == self.sec), None)
        self.busy = True
        p.check(1540 if hit else 1541, True)
        if hit:
            p.w[1178].set_active_id(hit[0])
            p.check(1169, hit[1])
        else:
            p.w[1178].set_active(-1)
            p.check(1169, self.sec[0] != OPTIONAL)
        for i in (1537, 1178):
            p.sensitive(i, bool(hit))
        p.sensitive(1169, bool(hit) and hit[0] == 'secured' and self.how != 'l2tp')         # L2TP: IPSec encrypts always
        p.sensitive(1180, not hit)
        self.busy = False

    def mode(self, *_):
        if self.busy:
            return
        if self.s.check(1540):
            self.sec = self.table[('secured', self.sec[0] != OPTIONAL or self.how == 'l2tp')]
            self.show_security()
        else:                                                # same settings, now open for changes
            for i in (1537, 1178, 1169):
                self.s.sensitive(i, False)
            self.s.sensitive(1180, True)
        self.changed()

    def typical_changed(self, *_):
        if self.busy or not self.s.check(1540):
            return
        k = self.s.w[1178].get_active_id()
        self.sec = self.table[(k, k == 'secured' and self.s.check(1169))]
        self.show_security()
        self.changed()

    def advanced(self):
        d = AdvancedSecurity(self, self.sec)
        if d.ask():
            self.sec = d.security
            self.s.check(1169, self.sec[0] != OPTIONAL)
            self.changed()
        d.destroy()

    # ---- Networking
    def networking(self):
        p = self.n = DlgPage('rasdlg', '165', custom={1251: lambda c: ConnectionProperties.build_list(self, c)})
        types = [('auto', T(523, 'Automatic')), ('pptp', T(524, 'Point to Point Tunneling Protocol (PPTP)')), ('l2tp', T(525, 'Layer-2 Tunneling Protocol (L2TP)'))]
        plug = nc.plugins() if self.c.kind == 'vpn' and not self.ovpn else {}
        if nc.L2TP in plug or self.how != 'pptp':
            p.combo(1418, types, self.how)
            p.on(1418, 'changed', self.type_changed)
        else:
            self.one_type(p)
        if self.c.kind == 'vpn':
            p.w[1583].set_text_with_mnemonic(T(1581, 'Typ&e of VPN server I am calling:').strip().replace('&', '_'))
        p.sensitive(1418, not self.cable)
        if not self.ovpn and not self.cable:
            p.click(1419, self.ppp)
        p.click(1253, self.protocol)
        sel = self.view.get_selection()
        sel.connect('changed', self.component)
        self.view.connect('row-activated', lambda *_: self.protocol())
        sel.select_path(0)
        self.component()
        add_page(self, p, 'Networking')

    def one_type(self, p):
        p.combo(1418, ['WireGuard' if self.wire else 'OpenVPN' if self.ovpn else self.c.device_text if self.cable else T(524, 'Point to Point Tunneling Protocol (PPTP)') if self.c.kind == 'vpn'
                       else T(417, 'PPP: Windows 95/98/NT4/2000, Internet')], None)
        p.w[1418].set_active(0)

    current, tick, save_server = ConnectionProperties.current, ConnectionProperties.tick, ConnectionProperties.save_server

    def component(self, *_):
        c = self.current()
        self.n.text(1250, c[2] if c else '')
        self.n.sensitive(1253, c is TCPIP)

    def protocol(self):
        if self.current() is not TCPIP:
            return
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tcpip.py')):
            dry_spawn(['paneless-cpl2', 'tcpip', self.uuid])
        else:
            self.editor()

    def ppp(self):
        d = Template(self, '502', 'PPP Settings')
        d.p.check(1424, self.comp)
        for i in (1423, 1557):
            d.p.sensitive(i, False)
        if d.ask() and d.p.check(1424) != self.comp:
            self.comp = d.p.check(1424)
            self.changed()
        d.destroy()

    # ---- saving
    def apply_to(self, c):
        """the changes made here, put into a fresh copy of the profile"""
        s = {k: dict(v) for k, v in c.settings.items()}
        if self.how != self.how0:
            self.convert(s)
        v = Values(s, c.kind)
        if self.trust.new:
            v.d = ipsecuse.with_key(v.d, self.trust.key)
            v.store()
        if self.wire:
            host = self.g.text(1427).strip()
            if host != self.c.host:
                sig = s['wireguard']['peers']
                peers = [{sig.get_child_value(i).get_child_value(k).get_child_value(0).get_string(): sig.get_child_value(i).get_child_value(k).get_child_value(1).get_variant()
                          for k in range(sig.get_child_value(i).n_children())} for i in range(sig.n_children())]
                port = peers[0]['endpoint'].get_string().rpartition(':')[2]
                peers[0]['endpoint'] = V('s', '%s:%s' % ('[%s]' % host if ':' in host else host, port))
                s['wireguard']['peers'] = V('aa{sv}', peers)
        elif c.kind == 'vpn':
            host = self.g.text(1427).strip()
            if host != self.c.host:
                v.text('remote' if self.ovpn else 'gateway', host)
            on = self.o.check(1286)
            if on != self.redial:
                s['vpn']['persistent'] = V('b', on)
        else:
            dev = self.g.w[1437].get_active_id() or ''
            if dev and dev != self.dev:
                s.setdefault(self.dev_at[0], {})[self.dev_at[1]] = V('s', dev)
        if self.sec != self.sec0 or self.how != self.how0:
            v.put_security(self.sec)
        if self.comp != self.comp0:
            v.put('nobsdcomp', not self.comp)
            v.put('nodeflate', not self.comp)
        return s

    def convert(self, s):
        """another type of server: what both types know stays, the rest starts as the wizard makes it"""
        old, uuid = s['vpn']['data'].unpack(), s['connection']['uuid'].get_string()
        new = nc.pptp_profile('', uuid, '', True) if self.how == 'pptp' else nc.l2tp_profile('', uuid, '', True, self.how == 'auto')
        data = new['vpn']['data'].unpack()
        keep = {'gateway', 'user', 'domain', 'password-flags', 'nobsdcomp', 'nodeflate', 'lcp-echo-failure', 'lcp-echo-interval'}
        if self.how != 'pptp':
            keep |= {'ipsec-psk-flags', 'machine-auth-type', 'machine-ca', 'machine-cert', 'machine-key'}
        data.update({k: v for k, v in old.items() if k in keep})
        s['vpn']['service-type'], s['vpn']['data'] = new['vpn']['service-type'], V('a{ss}', data)
        s['connection'].pop('stable-id', None)
        if self.how == 'auto':
            s['connection']['stable-id'] = new['connection']['stable-id']

    def secrets(self, c, s):
        """What NetworkManager needs to hear about its secrets: nothing, unless there is a new key or the old one goes.  It drops all it has as soon as
        it hears of one."""
        gone = self.how == 'pptp' and self.how0 != 'pptp'
        if not gone and not self.trust.new:
            return
        have = {k: v for k, v in self.nm.secrets_now(c).items() if k == 'password' and c.flags == nc.SYSTEM}
        if not gone:
            have['ipsec-psk'] = self.trust.key
        s['vpn']['secrets'] = V('a{ss}', have or {'password': ''})

    def save(self):
        if self.c.kind == 'vpn':
            host = self.g.text(1427).strip()
            if not host or re.search(r'[\x00-\x1f\x7f]', host) or not self.ovpn and re.search(r'\s', host):
                pick_tab(self, 0)
                self.g.w[1427].grab_focus()
                return 'Type the host name or IP address of the computer you want to connect to.'
        got = {}

        def run():
            c = self.nm.find(self.uuid)
            if c is None:
                return 'The connection no longer exists.'
            new = self.apply_to(c)
            bad = nc.bad_l2tp(new)
            if bad:
                return bad
            try:
                if c.kind == 'vpn' and not self.ovpn:
                    self.secrets(c, new)
                args = GLib.Variant.new_tuple(nc.to_variant(new))
                self.nm.bus.call_sync(nc.NMI, c.path, nc.NMI + '.Settings.Connection', 'Update', args, None,
                                      Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 300000, None)
            except GLib.Error as e:
                return nc.error_text(e)
            got['c'] = self.nm.find(self.uuid)
            return ''
        err = wait(self, run)
        if err or got['c'] is None:
            return err or 'The connection no longer exists.'
        self.trust.new, self.how0 = False, self.how
        c = self.c = got['c']
        self.vals = Values(c.settings, c.kind)
        self.sec0, self.comp0 = self.vals.security(), self.vals.compression()
        self.redial = self.o.check(1286)
        if not self.cable and self.g.check(1120) != self.icon:
            self.icon = self.g.check(1120)
            trayconf.put('net.conn:' + self.uuid, self.icon)
        if 1437 in self.g.w:
            self.dev = self.g.w[1437].get_active_id() or self.dev
        return ''

    def on_apply(self):
        err = self.save()
        if err is None:                                      # the password question was closed: everything stays as it was typed
            return False
        if err:
            message(self, 'The connection could not be saved.\n\n%s' % err, Gtk.MessageType.ERROR)
            return False
        self.save_options()
        if not self.save_server():
            return False
        self.apply.set_sensitive(False)
        return True


def show(uuid=''):
    if uuid == 'incoming':
        import incoming
        return incoming.show()
    nm = nc.Connections()
    c = nm.find(uuid)
    if c is None:
        try:                                                 # another kind (mobile broadband ...): the connection editor
            nm.get(nc.PATH + '/Settings', nc.NMI + '.Settings', 'GetConnectionByUuid', V('(s)', (uuid,)))
        except GLib.Error:
            pass
        else:
            raise ValueError('not a VPN, broadband or direct connection')
        message(None, 'The connection no longer exists.', Gtk.MessageType.ERROR, title='Network and Dial-up Connections')
        return None
    if not shows_all(c):
        raise ValueError('settings only the connection editor can show')
    if c.kind == 'dialup':
        import dialup
        return dialup.properties(nm, c)
    return ConnProperties(nm, c)
