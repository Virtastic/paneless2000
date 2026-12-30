"""'Internet Protocol (TCP/IP) Properties' and 'Advanced TCP/IP Settings' (netcfgx.dll dialogs 2323, 2308, 2322, 2324,
2327 and their small boxes), working on the NetworkManager profile of one connection.

  paneless-cpl2 tcpip UUID [DEVICE]

What stands behind the controls: ipv4.method, addresses, gateway, dns, dns-search, route-metric, dhcp-send-hostname
("Register this connection's addresses in DNS") and default routes for a second gateway. TCP/IP filtering is ipfilter.py (nftables). Greyed
because nothing here does it: WINS, LMHOSTS, NetBIOS, IP security, parent suffixes. IPv6 and every other route are left alone.
VPN and PPPoE profiles get their address from the far end: only the DNS half can be set for them, and in place of IP Settings the page of a
dialled connection (2330): "Use default gateway on remote network" is never-default (also for IPv6), header compression the PPP option.
"""
import copy
import ipaddress
import os
import re
import socket

import gi

from cplbase import Gtk, Gdk, GLib, DRY, cpl, edge, fill, log, message, sunken, WINDOW, FACE, SHADOW, TEXT
import ipfilter
from w2kdlg import DlgPage, S, add_page, dialog, fit_sheet

gi.require_version('NM', '1.0')
from gi.repository import Gio, NM  # noqa: E402
import paneless_a11y as a11y  # noqa: E402

INET = socket.AF_INET
CSS = b"""
.paneless-ipaddr entry, .paneless-ipaddr entry:focus { border: none; border-image: none; box-shadow: none; background: none;
  background-color: transparent; padding: 0; margin: 0; min-height: 0; min-width: 0; }
"""


def T(n, *a):
    s = S('netcfgx', n)
    for i, v in enumerate(a, 1):
        s = s.replace('%%%d' % i, str(v))
    return s


def bad(parent, n, *a):
    """A message box; False, so that a check can end with it"""
    message(parent, T(n, *a) if isinstance(n, int) else n, Gtk.MessageType.ERROR, 'Microsoft TCP/IP')
    return False


class IPAddress(Gtk.EventBox):
    """SysIPAddress32: four fields of 0-255 with dots between them in one sunken white box."""
    _w2k_letter = True

    def __init__(self, lo=0, hi=255):
        super().__init__()
        self.first = (lo, hi)                       # allowed range of the first field
        self.busy = False
        self.get_style_context().add_class('paneless-ipaddr')
        box = Gtk.Fixed()                           # the numbers' places: measured (network/refs/beatty-2000scr11-tcpip-props.gif)
        self.f = []
        for i in range(4):
            e = Gtk.Entry()
            e.set_has_frame(False)
            e.set_max_length(3)
            e.set_width_chars(1)
            e.set_alignment(0.5)
            e.connect('insert-text', self.insert)
            e.connect('changed', self.changed, i)
            e.connect('focus-out-event', self.leave, i)
            e.connect('key-press-event', self.key, i)
            e.set_size_request(28 if i == 3 else 26, 17)
            box.put(e, 5 + 30 * i, 2)
            self.f.append(e)
            e.get_accessible().set_name('Number %d of 4' % (i + 1))
        self.add(box)
        self.connect('draw', self.draw)
        self.connect('mnemonic-activate', lambda *_: self.f[0].grab_focus() or True)
        self.connect('button-press-event', self.press)

    def do_focus(self, direction):
        """Tab goes on to the next control, not to the next number"""
        if direction not in (Gtk.DirectionType.TAB_FORWARD, Gtk.DirectionType.TAB_BACKWARD):
            return Gtk.EventBox.do_focus(self, direction)
        if self.get_focus_child() is not None or not self.is_sensitive():
            return False
        self.f[0].grab_focus()
        return True

    def press(self, _w, ev):
        """A click on a dot or on the edge: the number nearest to it, the first one while the box is empty"""
        def far(e):
            x = e.translate_coordinates(self, e.get_allocated_width() // 2, 0)
            return abs(x[0] - ev.x)
        (min(self.f, key=far) if self.get() != '' else self.f[0]).grab_focus()
        return True

    def draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW if self.is_sensitive() else FACE)
        edge(cr, 0, 0, W, H, 'sunken')
        for i in range(3):
            fill(cr, 33 + 30 * i, 13, 1, 1, TEXT if self.is_sensitive() else SHADOW)
        return False

    def insert(self, e, new, n, pos):
        if self.busy or new.isdigit():
            return
        e.stop_emission_by_name('insert-text')
        if re.fullmatch(r'\s*\d{1,3}(\.\d{1,3}){3}\s*', new):       # a whole address was pasted
            GLib.idle_add(self.set, new.strip())

    def changed(self, e, i):
        if not self.busy and len(e.get_text()) == 3 and e.has_focus() and i < 3:
            self.f[i + 1].grab_focus()

    def key(self, e, ev, i):
        if ev.keyval in (Gdk.KEY_period, Gdk.KEY_KP_Decimal, Gdk.KEY_space):
            if e.get_text() and i < 3 and not e.get_selection_bounds():
                self.f[i + 1].grab_focus()
            return True
        if ev.keyval == Gdk.KEY_Right and e.get_position() >= len(e.get_text()) and i < 3:
            self.f[i + 1].grab_focus()
            return True
        if ev.keyval in (Gdk.KEY_Left, Gdk.KEY_BackSpace) and i and e.get_position() == 0 and not e.get_selection_bounds():
            self.f[i - 1].grab_focus_without_selecting()
            self.f[i - 1].set_position(-1)
            return True
        return False

    def leave(self, e, ev, i):
        t = e.get_text()
        e.select_region(0, 0)
        lo, hi = self.first if i == 0 else (0, 255)
        if t and not lo <= int(t) <= hi:
            e.set_text(str(hi if int(t) > hi else lo))
            GLib.idle_add(bad, self.get_toplevel(), 23041, t, lo, hi)
        return False

    def get(self):
        """'' when empty, None when incomplete or out of range"""
        t = [e.get_text() for e in self.f]
        if not any(t):
            return ''
        return None if not all(t) or max(map(int, t)) > 255 else '.'.join(str(int(x)) for x in t)

    def set(self, s):
        self.busy = True
        for e, v in zip(self.f, (s.split('.') if s else [''] * 4)):
            e.set_text(v)
        self.busy = False
        return False


def ip_box(lo=0, hi=255):
    return lambda c: IPAddress(lo, hi)


def class_mask(ip):
    a = int(ip.split('.')[0])
    return '255.0.0.0' if a < 128 else '255.255.0.0' if a < 192 else '255.255.255.0'


def mask_of(n):
    return str(ipaddress.IPv4Address((0xffffffff << (32 - n)) & 0xffffffff))


def prefix(mask):
    """prefix length, or None for a mask that is not contiguous"""
    n = bin(int(ipaddress.IPv4Address(mask))).count('1')
    return n if mask_of(n) == mask else None


def check_ip(parent, ip, mask):
    if not ip:
        return bad(parent, 23003 if ip == '' else 23005)
    if not mask:
        return bad(parent, 23004 if mask == '' else 23005)
    a = int(ip.split('.')[0])
    if a == 127:
        return bad(parent, 23006, a, 1, 223)
    if not 1 <= a <= 223:
        return bad(parent, 23007, a, 1, 223)
    p = prefix(mask)
    if p is None:
        return bad(parent, 23066)
    if p < 1:
        return bad(parent, 23002)
    if p < 31:
        n = ipaddress.IPv4Interface('%s/%d' % (ip, p)).network
        if ipaddress.IPv4Address(ip) in (n.network_address, n.broadcast_address):
            return bad(parent, 23005)
    return True


def domain(s):
    return bool(s) and len(s) < 254 and all(re.fullmatch(r'(?!-)[A-Za-z0-9_-]{1,63}(?<!-)', p) for p in s.rstrip('.').split('.'))


def is_default(r):
    return r.get_prefix() == 0 and bool(r.get_next_hop())


class Settings:
    """The IPv4 half of a profile as plain values; write() puts them into a copy of the profile."""

    def __init__(self, con):
        s = con.get_setting_ip4_config() or NM.SettingIP4Config.new()
        self.method = s.get_method() or 'auto'
        self.addrs = [(a.get_address(), a.get_prefix()) for a in (s.get_address(i) for i in range(s.get_num_addresses()))]
        self.gws = [(s.get_gateway(), None)] if s.get_gateway() else []
        for r in (s.get_route(i) for i in range(s.get_num_routes())):
            if is_default(r):
                self.gws.append((r.get_next_hop(), r.get_metric() if r.get_metric() >= 0 else None))
        self.dns = [s.get_dns(i) for i in range(s.get_num_dns())]
        self.search = [s.get_dns_search(i) for i in range(s.get_num_dns_searches())]
        self.metric = s.get_route_metric()
        self.register = s.get_dhcp_send_hostname()
        self.far_gateway = not s.get_never_default()
        self.squeeze = header_compression(con)

    @property
    def dhcp(self):
        return self.method != 'manual'

    def write(self, con):
        old = con.get_setting_ip4_config()
        s = old.duplicate() if old else NM.SettingIP4Config.new()
        had = s.get_num_dns() > 0
        s.clear_addresses()
        s.clear_dns()
        s.clear_dns_searches()
        s.set_property('gateway', None)
        for i in reversed(range(s.get_num_routes())):
            if is_default(s.get_route(i)):
                s.remove_route(i)
        s.set_property('method', self.method)
        for ip, p in (self.addrs if not self.dhcp else []):
            s.add_address(NM.IPAddress.new(INET, ip, p))
        gws = list(self.gws)
        if gws and not self.dhcp and gws[0][1] is None:
            s.set_property('gateway', gws.pop(0)[0])
        for g, m in gws:
            s.add_route(NM.IPRoute.new(INET, '0.0.0.0', 0, g, -1 if m is None else m))
        for d in self.dns:
            s.add_dns(d)
        for d in self.search:
            s.add_dns_search(d)
        if self.dns or had:                         # own servers replace the ones DHCP names, as in Windows
            s.set_property('ignore-auto-dns', self.dhcp and bool(self.dns))
        s.set_property('route-metric', self.metric)
        s.set_property('dhcp-send-hostname', self.register)
        if self.far_gateway == s.get_never_default():
            s.set_property('never-default', not self.far_gateway)
            six = con.get_setting_ip6_config()
            if six is not None and six.get_method() not in ('disabled', 'ignore'):
                six = six.duplicate()
                six.set_property('never-default', not self.far_gateway)
                con.add_setting(six)
        con.add_setting(s)
        if self.squeeze not in (None, header_compression(con)):
            put_header_compression(con, self.squeeze)


PPP_VPN = ('org.freedesktop.NetworkManager.pptp', 'org.freedesktop.NetworkManager.l2tp', 'org.paneless.Dialup')


def header_compression(con):
    """"Use IP header compression" of a PPP connection; None: there is no PPP in it"""
    v, p = con.get_setting_vpn(), con.get_setting_ppp()
    if v is not None:
        return v.get_data_item('no-vj-comp') != 'yes' if v.get_service_type() in PPP_VPN else None
    if con.get_connection_type() == 'pppoe':
        return p is None or not p.get_no_vj_comp()
    return None


def put_header_compression(con, on):
    v = con.get_setting_vpn()
    if v is not None:
        v = v.duplicate()
        v.remove_data_item('no-vj-comp') if on else v.add_data_item('no-vj-comp', 'yes')
        con.add_setting(v)
        return
    p = con.get_setting_ppp()
    p = p.duplicate() if p is not None else NM.SettingPpp.new()
    p.set_property('no-vj-comp', not on)
    con.add_setting(p)


class Advanced(cpl.Sheet):
    """'Advanced TCP/IP Settings'"""

    def __init__(self, parent, st, metric, remote, card=''):
        super().__init__(T(23024), 'network-wired', parent=parent)
        self.st, self.result, self.remote, self.card = st, False, remote, card
        self.shown = str(st.metric) if st.metric >= 0 else '' if metric is None else str(metric)
        a = self.a = DlgPage('netcfgx', '2308', custom={1016: self.two((T(23009), 150), (T(23010), 150)),
                                                        1004: self.two((T(23064), 150), (T(23062), 150))})
        d = self.d = DlgPage('netcfgx', '2322')
        w = DlgPage('netcfgx', '2324')
        o = self.o = DlgPage('netcfgx', '2327')
        if remote:                                  # a dialled connection has the General page in place of IP Settings
            g = self.g = DlgPage('netcfgx', '2330')
            g.check(1030, st.far_gateway)
            g.check(1031, bool(st.squeeze))
            g.sensitive(1031, st.squeeze is not None)
            for i in (1032, 1033, 1035):            # the page of a SLIP link lies over that of a PPP link in one template
                g.w[i].set_no_show_all(True)
                g.w[i].hide()
        for p in (g if remote else a, d, w, o):
            add_page(self, p)
        # IP Settings
        ips, gwl = self.ips, self.gwl = a.w[1016], a.w[1004]
        for r in ([[T(23012), '']] if st.dhcp else [[ip, mask_of(n)] for ip, n in st.addrs]):
            ips.get_model().append(r)
        for g, m in st.gws:
            gwl.get_model().append([g, 'Automatic' if m is None else str(m)])
        a.text(1029, self.shown)
        self.lists(a, ips, (1017, 1018, 1019), self.edit_ip, lambda: not st.dhcp)
        self.lists(a, gwl, (1020, 1021, 1022), self.edit_gw, lambda: not remote)
        # DNS
        self.dns, self.suf = d.w[1040], d.w[1049]
        many = len(st.search) > 1
        for v in st.dns:
            self.dns.get_model().append([None, v, None])
        for v in (st.search if many else []):
            self.suf.get_model().append([None, v, None])
        d.text(1031, '' if many else ''.join(st.search[:1]))
        d.check(1048 if many else 1046, True)
        d.check(1047, True)
        d.sensitive(1047, False)
        d.check(1057, st.register)
        d.sensitive(1057, st.dhcp and not remote)   # the name goes out with the DHCP request
        d.sensitive(1058, False)
        self.lists(d, self.dns, (1041, 1042, 1043), self.edit_dns, lambda: True, (1044, 1045))
        self.lists(d, self.suf, (1050, 1051, 1052), self.edit_suffix, lambda: d.check(1048), (1053, 1054))
        for r in (1046, 1048):
            d.on(r, 'toggled', lambda *_: self.modes())
        self.modes()
        # nothing stands behind WINS and the optional settings
        w.check(1070, True)
        for i in range(1060, 1071):
            w.sensitive(i, False)
        for b, k in ((1064, -1), (1065, 1)):
            self.arrows(w, b, k)
        o.w[1100].set_headers_visible(False)
        for n in (23027, 23058):
            o.w[1100].get_model().append([None, T(n), T(n + 1)])
        o.w[1100].get_selection().connect('changed', self.option)
        o.w[1100].connect('row-activated', lambda *_: self.option_properties())
        o.click(1001, self.option_properties)
        o.w[1100].get_selection().select_path(0)
        fit_sheet(self)
        self.apply.set_no_show_all(True)
        self.show_all()

    def two(self, *cols):
        def build(_c):
            tv = Gtk.TreeView(model=Gtk.ListStore(str, str), enable_search=False)
            for i, (t, w) in enumerate(cols):
                c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
                c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
                c.set_fixed_width(w)
                tv.append_column(c)
            sw = sunken(tv)
            sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            sw.get_selection, sw.get_model, sw.view = tv.get_selection, tv.get_model, tv
            return sw
        return build

    def arrows(self, page, cid, k):
        b = page.w[cid]
        if b.get_child():
            b.remove(b.get_child())
        da = Gtk.DrawingArea()
        da.connect('draw', self.arrow, k)
        b.add(da)

    @staticmethod
    def arrow(w, cr, k):
        x, y = w.get_allocated_width() // 2, w.get_allocated_height() // 2
        c = (0, 0, 0) if w.is_sensitive() else (128, 128, 128)
        for i in range(4):
            j = i if k < 0 else 3 - i
            fill(cr, x - j, y - 4 + i + (4 if k > 0 else 0), 2 * j + 1, 1, c)
        fill(cr, x - 1, y if k < 0 else y - 4, 3, 4, c)
        return False

    def lists(self, page, tv, ids, edit, on, move=()):
        """Add / Edit / Remove (and up / down) under a list"""
        add, ed, rem = ids
        sel, m = tv.get_selection(), tv.get_model()

        def refresh(*_):
            it = sel.get_selected()[1]
            page.sensitive(add, on())
            page.sensitive(ed, on() and it is not None)
            page.sensitive(rem, on() and it is not None)
            for b, end in zip(move, (0, len(m) - 1)):
                page.sensitive(b, on() and it is not None and m.get_path(it)[0] != end)

        def do_add():
            v = edit(None)
            if v:
                sel.select_iter(m.append(v))
            refresh()

        def do_edit():
            it = sel.get_selected()[1]
            v = edit(list(m[it]))
            if v:
                m[it] = v
            refresh()

        def do_remove():
            m.remove(sel.get_selected()[1])
            refresh()

        def shift(k):
            it = sel.get_selected()[1]
            m.swap(it, m.get_iter(m.get_path(it)[0] + k))
            refresh()
        page.click(add, do_add)
        page.click(ed, do_edit)
        page.click(rem, do_remove)
        for b, k in zip(move, (-1, 1)):
            page.click(b, lambda k=k: shift(k))
            self.arrows(page, b, k)
        sel.connect('changed', refresh)
        getattr(tv, 'view', tv).connect('row-activated', lambda *_: page.w[ed].get_sensitive() and do_edit())
        page.refreshers = getattr(page, 'refreshers', []) + [refresh]
        refresh()

    def modes(self):
        d = self.d
        own = d.check(1048)
        d.sensitive(1049, own)
        d.sensitive(1031, not own)
        d.sensitive(1032, not own)
        for r in d.refreshers:
            r()

    def option(self, sel):
        m, it = sel.get_selected()
        self.o.text(1002, m[it][2] if it else '')
        self.o.sensitive(1001, it is not None and self.can_filter(m[it][1]))

    def can_filter(self, name):
        """TCP/IP filtering, for a network card; nothing stands behind IP security here"""
        return name == T(23058) and bool(self.card) and os.path.exists(ipfilter.HELPER)

    def option_properties(self):
        m, it = self.o.w[1100].get_selection().get_selected()
        if it is not None and self.can_filter(m[it][1]):
            ipfilter.show(self, self.card)

    # -- the small boxes: ask(dialog, check) returns what check gives for OK, None for Cancel
    @staticmethod
    def ask(d, check):
        for w in d.page.w.values():                 # Enter is OK, also in the four fields of an address
            for e in getattr(w, 'f', [w]):
                if isinstance(e, Gtk.Entry):
                    e.set_activates_default(True)
        d.show_all()
        out = None
        while out is None and d.run() == Gtk.ResponseType.OK:
            out = check()
        d.destroy()
        return out

    def edit_ip(self, row):
        d = dialog(self, 'netcfgx', '2310', custom={1025: ip_box(1, 223), 1026: ip_box()})
        ip, mask = d.page.w[1025], d.page.w[1026]
        if row:
            ip.set(row[0])
            mask.set(row[1])
        mask.f[0].connect('focus-in-event', guess_mask, ip, mask)

        def check():
            if check_ip(d, ip.get(), mask.get()):
                if not any(r[0] == ip.get() and (not row or r[0] != row[0]) for r in self.ips.get_model()):
                    return [ip.get(), mask.get()]
                bad(d, 23046)
        return self.ask(d, check)

    def edit_gw(self, row):
        d = dialog(self, 'netcfgx', '2309', custom={1027: ip_box(1, 223)})
        d.page.w[1027].set(row[0] if row else '')
        d.page.text(1028, row[1] if row and row[1].isdigit() else '')

        def check():
            g, m = d.page.w[1027].get(), d.page.text(1028).strip()
            if not g:
                bad(d, 23005)
            elif m and not (m.isdigit() and 1 <= int(m) <= 9999):
                bad(d, 23063)
            else:
                return [g, m or 'Automatic']
        return self.ask(d, check)

    def edit_dns(self, row):
        if row and ':' in row[1]:                   # an IPv6 server from elsewhere: kept, but these fields cannot show it
            return None
        d = dialog(self, 'netcfgx', '2304', custom={1055: ip_box(1, 223)})
        d.page.w[1055].set(row[1] if row else '')

        def check():
            if d.page.w[1055].get():
                return [None, d.page.w[1055].get(), None]
            bad(d, 23005)
        return self.ask(d, check)

    def edit_suffix(self, row):
        d = dialog(self, 'netcfgx', '2305')
        d.page.text(1056, row[1] if row else '')

        def check():
            v = d.page.text(1056).strip()
            if domain(v):
                return [None, v, None]
            bad(d, 23022)
        return self.ask(d, check)

    def on_ok(self):
        st, m = self.st, self.a.text(1029).strip()
        own, suffix = self.d.check(1048), self.d.text(1031).strip()

        def wrong(tab, n):
            self.notebook.set_current_page(tab)
            bad(self, n)
        if m and not (m.isdigit() and 1 <= int(m) <= 9999):
            return wrong(0, 23063)
        if not st.dhcp and not len(self.ips.get_model()):
            return wrong(0, 23003)
        if own and not len(self.suf.get_model()):
            return wrong(1, 23021)
        if not own and suffix and not domain(suffix):
            return wrong(1, 23020)
        if not st.dhcp:
            st.addrs = [(r[0], prefix(r[1])) for r in self.ips.get_model()]
        st.gws = [(r[0], int(r[1]) if r[1].isdigit() else None) for r in self.gwl.get_model()]
        if m != self.shown:
            st.metric = int(m) if m else -1
        st.dns = [r[1] for r in self.dns.get_model()]
        st.search = [r[1] for r in self.suf.get_model()] if own else [suffix] if suffix else []
        st.register = self.d.check(1057)
        if self.remote:
            st.far_gateway = self.g.check(1030)
            if st.squeeze is not None:
                st.squeeze = self.g.check(1031)
        self.result = True
        self.destroy()


def guess_mask(_e, _ev, ip, mask):
    if ip.get() and mask.get() == '':
        mask.set(class_mask(ip.get()))
    return False


class TcpIp(cpl.Sheet):
    """'Internet Protocol (TCP/IP) Properties'"""

    def __init__(self, uuid, device='', parent=None):
        self.client, self.uuid, self.device = NM.Client.new(None), uuid, device
        self.con = self.client.get_connection_by_uuid(uuid)
        if self.con is None:
            raise LookupError('no connection ' + uuid)
        self.st = Settings(self.con)
        if self.st.method not in ('auto', 'manual'):
            raise ValueError('ipv4.method ' + self.st.method)      # shared, disabled, link-local: not in this window
        self.remote = self.con.get_connection_type() in ('vpn', 'pppoe', 'gsm', 'cdma', 'wireguard', 'bluetooth')
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        super().__init__('Internet Protocol (TCP/IP) Properties', 'network-wired', parent=parent)
        p = self.p = DlgPage('netcfgx', '2323', custom={1002: ip_box(1, 223), 1003: ip_box(), 1004: ip_box(1, 223),
                                                        1011: ip_box(1, 223), 1012: ip_box(1, 223)})
        add_page(self, p)
        self.load()
        for i in (1000, 1001, 1009, 1010):
            p.on(i, 'toggled', lambda *_: self.modes())
        p.w[1003].f[0].connect('focus-in-event', guess_mask, p.w[1002], p.w[1003])
        p.click(1015, self.advanced)
        fit_sheet(self)
        self.apply.set_no_show_all(True)
        self.show_all()

    def load(self):
        p, st = self.p, self.st
        self.loading = True
        p.check(1000 if st.dhcp else 1001, True)
        ip = st.addrs[0] if st.addrs and not st.dhcp else None
        p.w[1002].set(ip[0] if ip else '')
        p.w[1003].set(mask_of(ip[1]) if ip else '')
        p.w[1004].set(st.gws[0][0] if st.gws and not st.dhcp else '')
        v4 = [d for d in st.dns if ':' not in d]
        p.check(1009 if st.dhcp and not st.dns else 1010, True)
        p.w[1011].set(v4[0] if v4 else '')
        p.w[1012].set(v4[1] if len(v4) > 1 else '')
        self.loading = False
        self.modes()

    def modes(self):
        if self.loading:
            return
        p = self.p
        man = p.check(1001)
        p.sensitive(1001, man or not self.remote)
        for i in (1002, 1003, 1004, 1005, 1006, 1007):
            p.sensitive(i, man)
        if man and p.check(1009):
            p.check(1010, True)                     # without DHCP nobody names a DNS server
        p.sensitive(1009, not man)
        own = p.check(1010)
        for i in (1011, 1012, 1013, 1014):
            p.sensitive(i, own)
        for i, on in ((1002, man), (1003, man), (1004, man), (1011, own), (1012, own)):
            if not on:
                p.w[i].set('')

    def collect(self):
        """Fields -> self.st; False after a message"""
        p, st = self.p, self.st
        if p.check(1001):
            ip, mask, gw = (p.w[i].get() for i in (1002, 1003, 1004))
            if not check_ip(self, ip, mask):
                return False
            if gw is None:
                return bad(self, 23005)
            if st.dhcp:
                st.addrs, st.gws = [], []
            st.method = 'manual'
            st.addrs = [(ip, prefix(mask))] + st.addrs[1:]
            old = st.gws[0] if st.gws else None
            st.gws = ([(gw, old[1] if old and old[0] == gw else None)] if gw else []) + st.gws[1:]
        elif not st.dhcp:
            st.method, st.addrs, st.gws = 'auto', [], []
        if p.check(1010):
            v = [p.w[i].get() for i in (1011, 1012)]
            if None in v:
                return bad(self, 23005)
            v4 = [d for d in st.dns if ':' not in d]
            st.dns = [d for d in v if d] + v4[2:] + [d for d in st.dns if ':' in d]
        else:
            st.dns = []
        return True

    def active(self):
        for a in self.client.get_active_connections():
            if a.get_uuid() == self.con.get_uuid() and a.get_devices():
                return a.get_devices()[0]

    def card(self):
        """the network card of this connection, also while it is not connected; '' = not known"""
        d = self.active()
        names = [self.device, d.get_iface() if d else '', self.con.get_interface_name() or '']
        t = {'802-11-wireless': NM.DeviceType.WIFI, '802-3-ethernet': NM.DeviceType.ETHERNET}.get(self.con.get_connection_type())
        same = [x.get_iface() for x in self.client.get_devices() if x.get_device_type() == t]
        return next((n for n in names + (same if len(same) == 1 else []) if n and os.path.exists('/sys/class/net/' + n)), '')

    def metric(self):
        d = self.active()
        c = d.get_ip4_config() if d else None
        m = [r.get_metric() for r in (c.get_routes() if c else []) if r.get_prefix() == 0 and r.get_metric() >= 0]
        return min(m) if m else None

    def advanced(self):
        keep, p = self.st, self.p
        self.st = copy.deepcopy(keep)
        if p.check(1001) and p.w[1002].get() == '':             # nothing typed yet: start with an empty list
            if self.st.dhcp:
                self.st.method, self.st.addrs, self.st.gws = 'manual', [], []
        elif not self.collect():
            self.st = keep
            return
        w = Advanced(self, self.st, self.metric(), self.remote, '' if self.remote else self.card())

        def closed(_w):
            if w.result:
                self.load()
            else:
                self.st = keep
        w.connect('destroy', closed)

    def on_ok(self):
        if not self.collect():
            return
        if DRY:
            log('would set', vars(self.st))
            self.destroy()
            return
        new = NM.SimpleConnection.new_clone(self.con)
        self.st.write(new)
        try:
            new.verify()
        except GLib.Error as e:
            bad(self, e.message)
            return
        if new.compare(self.con, NM.SettingCompareFlags.EXACT):   # nothing was changed: do not touch the connection
            self.destroy()
            return
        self.old = NM.SimpleConnection.new_clone(self.con)
        self.con.replace_settings_from_connection(new)
        self.set_sensitive(False)
        self.con.commit_changes_async(True, None, self.saved)

    def saved(self, con, res):
        try:
            con.commit_changes_finish(res)
        except GLib.Error as e:
            con.replace_settings_from_connection(self.old)
            self.set_sensitive(True)
            denied = 'PermissionDenied' in (Gio.dbus_error_get_remote_error(e) or '')
            bad(self, 'You do not have sufficient privileges to change the settings of this connection.' if denied else e.message)
            return
        d = self.active()
        now = NM.Client.new(None).get_connection_by_uuid(con.get_uuid())       # what was really stored
        s = now.get_setting_ip4_config() if now else None
        if s is not None and s.get_method() != self.st.method:
            self.replace_profile(d)
            return
        if d is None or self.remote:                # a VPN or dial-up connection takes them when it is dialled again
            self.destroy()
            return
        d.reapply_async(None, 0, 0, None, self.applied)

    def replace_profile(self, d):
        """Setup (and cloud-init on the CD) describe a wired card in a netplan file of their own, with 'dhcp4: true'. netplan
        adds that to what is saved here, and a fixed address would only come on top of the automatic one: a new profile
        takes the place of the old one."""
        new = NM.SimpleConnection.new_clone(self.old)
        self.st.write(new)
        s = new.get_setting_connection()
        s.props.uuid = NM.utils_uuid_generate()
        if s.get_id().startswith('netplan-'):
            s.props.id = 'Local Area Connection'
        s.props.autoconnect_priority = max(1, s.get_autoconnect_priority() + 1)       # should the old one ever come back

        def failed(e):
            self.set_sensitive(True)
            bad(self, e.message)

        def added(client, res):
            try:
                con = client.add_connection_finish(res)
            except GLib.Error as e:
                return failed(e)
            self.uuid = con.get_uuid()
            if d is None:
                return self.con.delete_async(None, deleted)
            client.activate_connection_async(con, d, None, None, activated)

        def activated(client, res):
            try:
                client.activate_connection_finish(res)
            except GLib.Error as e:
                return failed(e)
            self.con.delete_async(None, deleted)

        def deleted(con, res):
            try:
                con.delete_finish(res)
            except GLib.Error as e:
                log('old profile: %s' % e.message)
            self.destroy()
        self.client.add_connection_async(new, True, None, added)

    def applied(self, d, res):
        try:
            d.reapply_finish(res)
        except GLib.Error as e:                     # a change that needs the connection to start again
            log('reapply: %s' % e.message)
            self.client.activate_connection_async(self.con, d, None, None, None)
            GLib.timeout_add(1500, lambda: self.destroy() or False)
            return
        self.destroy()


def find_profile(wifi=False):
    """The saved profile for an adapter that is not connected now ('' = none): the one used last"""
    t = '802-11-wireless' if wifi else '802-3-ethernet'
    c = [c for c in NM.Client.new(None).get_connections() if c.get_connection_type() == t]
    c.sort(key=lambda c: c.get_setting_connection().get_timestamp())
    return c[-1].get_uuid() if c else ''


def show(uuid, device=''):
    return TcpIp(uuid, device)
