"""NetworkManager backend (libnm through GObject introspection) + a mock for tests.

Everything the Win2K UI needs is reduced to `Adapter` records (one per Wi-Fi / Ethernet
device, named the Win2K way) and `Network` records (one per SSID).  Every state-changing
call goes through NetworkManager's D-Bus API, so NetworkManager does the polkit checks
exactly as it does for nm-applet.  Secrets are handed to NetworkManager and never logged.
"""
import fcntl
import json
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time
import uuid as uuidlib

import gi
gi.require_version('NM', '1.0')
from gi.repository import GLib, NM  # noqa: E402

from . import common  # noqa: E402

# NM 802.11 security flag bits (NM80211ApSecurityFlags)
KEY_PSK, KEY_8021X, KEY_SAE, KEY_OWE, KEY_OWE_TM, KEY_SUITE_B = 0x100, 0x200, 0x400, 0x800, 0x1000, 0x2000
AP_PRIVACY = 0x1

NAMES_FILE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'network-names')
STATE_DIR = os.path.join(GLib.get_user_runtime_dir(), 'paneless-net')
ACT_FILE = os.path.join(STATE_DIR, 'activated.json')
DIAL = 'conn:'                 # key of a dialled connection: this and its uuid; in:INTERFACE for somebody who has dialled in to this computer
PART = 'paneless-vpn-part-'      # shellfolders netconns.py: the PPTP attempt of an "Automatic" VPN connection, this and the uuid it stands for
CPL2_LIB = os.environ.get('PANELESS_CPL2_LIB', '/usr/lib/paneless/cpl2')


def link_speed_kbit(iface):
    """Wired link speed when NM reports none: sysfs (ethtool's source), else 100 Mbps. A Win2K NIC
    driver must always report a link speed (NDIS OID_GEN_LINK_SPEED), so the Status dialog never
    showed a blank Speed; virtio/USB adapters without one get the classic "100.0 Mbps"."""
    try:
        with open('/sys/class/net/%s/speed' % iface) as f:
            mbps = int(f.read().strip())
        if mbps > 0:
            return mbps * 1000
    except (OSError, ValueError):
        pass
    return 100000


def address_age(iface):
    """Seconds since the connection got its first address that it still has (None: it has none). The kernel keeps the time at which each
    address was made (IFA_CACHEINFO, the "created" stamp); NetworkManager takes all of them away when a connection ends, and a renewed
    lease leaves the stamp alone. NetworkManager itself has no time of activation to offer."""
    try:
        index = socket.if_nametoindex(iface)
        with socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 0) as s:
            s.settimeout(1)
            s.bind((0, 0))
            s.send(struct.pack('=IHHII', 24, 22, 0x301, 1, 0) + struct.pack('=BBBBI', 0, 0, 0, 0, 0))       # RTM_GETADDR, dump
            made = []
            while True:
                data, at = s.recv(65536), 0
                while at + 16 <= len(data):
                    size, kind = struct.unpack_from('=IH', data, at)
                    if kind in (2, 3) or size < 16:                 # error, or the end of the list
                        now = time.clock_gettime(time.CLOCK_MONOTONIC)
                        return max(0.0, now - min(made) / 100.0) if made else None
                    if kind == 20 and struct.unpack_from('=I', data, at + 20)[0] == index:
                        p = at + 24
                        while p + 4 <= at + size:
                            n, t = struct.unpack_from('=HH', data, p)
                            if n < 4:
                                break
                            if t == 6:                              # IFA_CACHEINFO: preferred, valid, created, updated (1/100 s since the start)
                                made.append(struct.unpack_from('=4I', data, p + 4)[2])
                            p += (n + 3) & ~3
                    at += (size + 3) & ~3
    except (OSError, struct.error):
        return None


def interface_address(iface, request=0x8915):
    """IPv4 address of an interface (SIOCGIFADDR), or of the computer at the other end of the line (0x8917, SIOCGIFDSTADDR); '' without one"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            return socket.inet_ntoa(fcntl.ioctl(s.fileno(), request, struct.pack('256s', iface.encode()[:15]))[20:24])
    except OSError:
        return ''


def pppd_log(iface, since):
    """What pppd wrote about the line it opened as this interface. Administrators may read the system's log; for everyone else it is empty."""
    try:
        t = subprocess.run(['journalctl', '-q', '-b', '-t', 'pppd', '-o', 'short', '--no-pager', '--since=@%d' % (since - 120)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5, text=True, errors='replace').stdout
    except (OSError, subprocess.SubprocessError):
        return ''
    pid = re.findall(r'pppd\[(\d+)\]: Using interface %s$' % re.escape(iface), t, re.M)
    return '\n'.join(l for l in t.splitlines() if 'pppd[%s]' % pid[-1] in l) if pid else ''


def ipsec_cipher(since):
    """'AES_CBC_256' : what strongSwan agreed on for the packets of the tunnel that was opened at this time; '' for who may not read the log"""
    try:
        t = subprocess.run(['journalctl', '-q', '-b', '-o', 'cat', '--no-pager', '--since=@%d' % (since - 60), '--until=@%d' % (since + 3),
                            '--grep=selected proposal: ESP:'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=5, text=True, errors='replace').stdout
    except (OSError, subprocess.SubprocessError):
        return ''
    found = re.findall(r'selected proposal: ESP:([A-Z0-9_]+)', t)
    return found[-1] if found else ''


def ipsec_words(cipher):
    """a string number of netshell.dll, or words made like it"""
    if cipher in ('', 'DES_CBC', '3DES_CBC'):
        return {'DES_CBC': 23096, '3DES_CBC': 23098}.get(cipher, '')
    bits = re.search(r'_(56|1\d\d|2\d\d)$', cipher)
    return 'IPSec, ESP %s%s' % (cipher.split('_')[0], '-' + bits.group(1) if bits else '')


def incoming():
    """rasconf.py of the Control Panel: who has dialled in; None when that part is not installed"""
    if CPL2_LIB not in sys.path:
        sys.path.append(CPL2_LIB)
    try:
        import rasconf
        return rasconf
    except ImportError:
        return None


class Adapter:
    """One Win2K 'connection' (= one network adapter)."""
    def __init__(self, **kw):
        self.key = ''              # stable id (iface)
        self.name = ''             # "Wireless Network Connection"
        self.kind = 'ethernet'     # 'wifi' | 'ethernet'
        self.iface = ''
        self.state = 'disconnected'  # connected|connecting|disconnected|unplugged|disabled
        self.speed_kbit = 0
        self.strength = None       # 0-100 (wifi)
        self.ssid = ''
        self.product = ''
        self.hw = ''
        self.uuid = None           # active (or last used) connection profile
        self.since = None          # epoch of activation
        self.__dict__.update(kw)

    @property
    def type_text(self):
        return 'LAN Connection'

    @property
    def status_text(self):
        return {'connected': 'Connected', 'connecting': 'Connecting...',
                'disconnected': 'Disconnected' if self.kind == 'wifi' else 'Network cable unplugged',
                'unplugged': 'Network cable unplugged', 'disabled': 'Disabled'}[self.state]

    @property
    def folder_status(self):
        return {'connected': 'Enabled', 'connecting': 'Connecting', 'disabled': 'Disabled',
                'unplugged': 'Network cable unplugged',
                'disconnected': 'Not connected' if self.kind == 'wifi' else 'Network cable unplugged'
                }[self.state]


class Network:
    def __init__(self, **kw):
        self.ssid = ''
        self.strength = 0
        self.sec = 'open'          # open|wep|wpa-psk|sae|owe|enterprise
        self.sec_text = 'Open'
        self.connected = False
        self.saved = False
        self.ap_path = None
        self.frequency = 0
        self.__dict__.update(kw)


def load_names():
    d = {}
    try:
        for line in open(NAMES_FILE, encoding='utf-8'):
            if '=' in line:
                k, v = line.rstrip('\n').split('=', 1)
                d[k.strip()] = v.strip()
    except OSError:
        pass
    return d


def save_name(key, name):
    d = load_names()
    d[key] = name
    os.makedirs(os.path.dirname(NAMES_FILE), exist_ok=True)
    with open(NAMES_FILE, 'w', encoding='utf-8') as f:
        for k, v in sorted(d.items()):
            f.write('%s=%s\n' % (k, v))


def win2k_names(adapters):
    """Win2K naming: 'Local Area Connection', 'Local Area Connection 2', ...; Wi-Fi gets
    'Wireless Network Connection' (the name Windows used once it knew about Wi-Fi)."""
    custom = load_names()
    count = {'wifi': 0, 'ethernet': 0}
    for a in adapters:
        count[a.kind] += 1
        base = 'Wireless Network Connection' if a.kind == 'wifi' else 'Local Area Connection'
        a.name = custom.get(a.key) or (base if count[a.kind] == 1 else '%s %d' % (base, count[a.kind]))


def classify(flags, wpa, rsn):
    if (rsn | wpa) & (KEY_8021X | KEY_SUITE_B):
        return 'enterprise', ('WPA3-Enterprise' if rsn & KEY_SUITE_B else
                              'WPA2-Enterprise' if rsn & KEY_8021X else 'WPA-Enterprise')
    if rsn & KEY_SAE and rsn & KEY_PSK:
        return 'wpa-psk', 'WPA2/WPA3-Personal'
    if rsn & KEY_SAE:
        return 'sae', 'WPA3-Personal'
    if rsn & KEY_PSK:
        return 'wpa-psk', 'WPA2-Personal'
    if wpa & KEY_PSK:
        return 'wpa-psk', 'WPA-Personal'
    if rsn & KEY_OWE:
        return 'owe', 'Open (encrypted)'
    if flags & AP_PRIVACY:
        return 'wep', 'WEP'
    return 'open', 'Open'


def valid_key(sec, key):
    if sec in ('wpa-psk', 'sae'):
        if len(key) == 64 and all(c in '0123456789abcdefABCDEF' for c in key):
            return True
        return 8 <= len(key) <= 63 if sec == 'wpa-psk' else len(key) >= 1
    if sec == 'wep':
        return len(key) in (5, 13) or (len(key) in (10, 26) and all(
            c in '0123456789abcdefABCDEF' for c in key)) or len(key) > 0
    return True


def read_activation_times():
    try:
        return json.load(open(ACT_FILE))
    except (OSError, ValueError):
        return {}


def write_activation_times(d):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = ACT_FILE + '.%d' % os.getpid()
        json.dump(d, open(tmp, 'w'))
        os.replace(tmp, ACT_FILE)
    except OSError:
        pass


def sysfs_packets(iface, what='packets'):
    """(sent, received); what: packets, bytes or errors"""
    out = []
    for k in ('tx_' + what, 'rx_' + what):
        try:
            out.append(int(open('/sys/class/net/%s/statistics/%s' % (iface, k)).read()))
        except (OSError, ValueError):
            out.append(0)
    return tuple(out)


def prefix_to_mask(p):
    m = (0xffffffff << (32 - p)) & 0xffffffff if p else 0
    return '.'.join(str((m >> s) & 255) for s in (24, 16, 8, 0))


# ============================================================================ real backend
class NMBackend:
    def __init__(self):
        self.client = NM.Client.new(None)
        self.listeners = []
        self._acts = read_activation_times()
        self._pending = None
        c = self.client
        for sig in ('device-added', 'device-removed', 'active-connection-added',
                    'active-connection-removed', 'connection-added', 'connection-removed',
                    'notify::wireless-enabled', 'notify::connectivity'):
            c.connect(sig, self._changed)
        for sig in ('device-added', 'device-removed'):
            c.connect(sig, self._line)
        self._hooked = set()
        self._hook_devices()
        self._hook_dialups()

    # ---------------------------------------------------------------- events
    def _hook_devices(self):
        for d in self.client.get_devices():
            if d.get_path() in self._hooked:
                continue
            self._hooked.add(d.get_path())
            d.connect('state-changed', self._changed)
            d.connect('notify::active-connection', self._changed)
            if isinstance(d, NM.DeviceWifi):
                d.connect('notify::active-access-point', self._changed)
                d.connect('notify::bitrate', self._changed)
                d.connect('access-point-added', self._changed)
                d.connect('access-point-removed', self._changed)

    def _hook_dialups(self):
        for ac in self.client.get_active_connections():
            if ac.get_path() not in self._hooked:
                self._hooked.add(ac.get_path())
                ac.connect('state-changed', self._changed)
                ac.connect('notify::ip4-config', self._changed)

    def _changed(self, *a):
        self._hook_devices()
        self._hook_dialups()
        for cb in list(self.listeners):
            cb()

    def _line(self, _client, d):
        """the line of a caller: who he is stands there a moment after the interface"""
        if (d.get_iface() or '').startswith('ras'):
            GLib.timeout_add_seconds(3, lambda: self._changed() and False)

    def subscribe(self, cb):
        self.listeners.append(cb)

    # ---------------------------------------------------------------- reading
    def _devices(self):
        out = []
        for d in self.client.get_devices():
            t = d.get_device_type()
            if t not in (NM.DeviceType.WIFI, NM.DeviceType.ETHERNET):
                continue
            if d.get_state() == NM.DeviceState.UNMANAGED or not d.get_managed():
                continue
            out.append(d)
        out.sort(key=lambda d: (0 if d.get_device_type() == NM.DeviceType.ETHERNET else 1,
                                d.get_iface()))
        return out

    def device(self, key):
        for d in self._devices():
            if d.get_iface() == key:
                return d
        return None

    def adapters(self):
        res = []
        now = time.time()
        live = set()
        for d in self._devices():
            st = d.get_state()
            wifi = d.get_device_type() == NM.DeviceType.WIFI
            a = Adapter(key=d.get_iface(), iface=d.get_iface(), kind='wifi' if wifi else 'ethernet',
                        product=' '.join(x for x in (d.get_vendor(), d.get_product()) if x) or
                        d.get_description() or d.get_iface(),
                        hw=d.get_hw_address() or '')
            if st == NM.DeviceState.ACTIVATED:
                a.state = 'connected'
            elif NM.DeviceState.PREPARE <= st <= NM.DeviceState.SECONDARIES:
                a.state = 'connecting'
            elif st == NM.DeviceState.UNAVAILABLE:
                if wifi:
                    a.state = 'disabled' if not self.client.wireless_get_enabled() else 'disconnected'
                else:
                    a.state = 'unplugged'
            elif st == NM.DeviceState.DISCONNECTED and not wifi and (not d.get_autoconnect() or self._held(d)):
                a.state = 'disabled'
            else:
                a.state = 'disconnected'
            ac = d.get_active_connection()
            if ac:
                a.uuid = ac.get_uuid()
                if a.state == 'connected':
                    k = ac.get_path()
                    live.add(k)
                    if k not in self._acts:
                        self._acts[k] = now
                        write_activation_times(self._acts)
                    age = address_age(a.iface)
                    a.since = self._acts[k] if age is None else now - age       # else: when one of our programs first saw it
            else:
                a.uuid = self._last_uuid(d)
            if wifi:
                ap = d.get_active_access_point()
                a.speed_kbit = d.get_bitrate()
                if ap:
                    a.strength = ap.get_strength()
                    s = ap.get_ssid()
                    a.ssid = NM.utils_ssid_to_utf8(s.get_data()) if s else ''
            else:
                a.speed_kbit = (d.get_speed() or 0) * 1000 or link_speed_kbit(a.iface)
            res.append(a)
        if set(self._acts) - live and live:
            self._acts = {k: v for k, v in self._acts.items() if k in live}
            write_activation_times(self._acts)
        win2k_names(res)
        return res

    def _profiles(self, d):
        # (NMDevice.filter_connections() crashes PyGObject: GPtrArray ownership bug)
        for c in self.client.get_connections():
            try:
                if d.connection_compatible(c):
                    yield c
            except GLib.Error:
                continue

    def _held(self, d):
        """Was the connection disabled before the computer was started again? Then no profile of the card connects by itself."""
        s = [c.get_setting_connection() for c in self._profiles(d)]
        return bool(s) and not any(x.get_autoconnect() for x in s if x)

    def _keep(self, c, on, then):
        """Disable and Enable last, as in Windows: the profile connects by itself or not. `then` comes in any case."""
        s = c.get_setting_connection() if c else None
        if s is None or s.get_autoconnect() == on:
            return then()
        s.set_property('autoconnect', on)

        def fin(con, res, *_):
            try:
                con.commit_changes_finish(res)
            except GLib.Error:                  # not allowed to change it: disabled until the next start, then
                pass
            then()
        c.commit_changes_async(True, None, fin, None)

    def _last_uuid(self, d):
        best, ts = None, -1
        for c in self._profiles(d):
            sc = c.get_setting_connection()
            if sc and sc.get_timestamp() > ts:
                best, ts = c.get_uuid(), sc.get_timestamp()
        return best

    def packets(self, a):
        return sysfs_packets(a.iface, 'bytes' if a.kind == 'dial' else 'packets')

    def errors(self, a):
        return sysfs_packets(a.iface, 'errors')

    # ---------------------------------------------------------------- connections that are dialled: VPN, broadband, direct cable
    def dialups(self, uuid=None):
        """The open VPN and broadband connections and the callers; with a uuid only that one, of any kind. Windows counts them in bytes, not in packets."""
        res = self.callers(uuid)
        if (uuid or '').startswith('in:'):
            return res
        for ac in self.client.get_active_connections():
            typ, stands = ac.get_connection_type(), self.stands_for(ac)
            if uuid not in (ac.get_uuid(), stands) if uuid else typ not in ('vpn', 'pppoe', 'wireguard'):
                continue
            st = ac.get_state()
            if st not in (NM.ActiveConnectionState.ACTIVATING, NM.ActiveConnectionState.ACTIVATED):
                continue
            a = Adapter(key=DIAL + stands, name=ac.get_id(), uuid=stands, active=ac.get_uuid(), kind='dial', product=typ, iface='',
                        state='connected' if st == NM.ActiveConnectionState.ACTIVATED else 'connecting')
            devs = ac.get_devices()
            ip = ac.get_ip4_config()
            mine = {x.get_address() for x in ip.get_addresses()} if ip else set()
            if a.state == 'connected':
                # the tunnel has an interface of its own, which NetworkManager does not name: it is the one with the connection's address
                a.iface = next((n for _i, n in socket.if_nameindex() if mine and interface_address(n) in mine), devs[0].get_iface() if devs else '')
                age = address_age(a.iface) if a.iface else None
                a.since = time.time() - age if age is not None else None
            if devs:                                          # as fast as the card below it
                d = devs[0]
                a.speed_kbit = d.get_bitrate() if isinstance(d, NM.DeviceWifi) else link_speed_kbit(d.get_iface())
            a.gateway = ip.get_gateway() or '' if ip else ''
            if devs and devs[0].get_iface() == 'lo':          # a modem's call (dialup.py): what the modem said
                try:
                    with open('/run/paneless-dialup/said') as f:
                        a.speed_kbit = int((re.findall(r'^CONNECT (\d+)$', f.read(), re.M) or ['0'])[-1]) / 1000 or None
                except (OSError, ValueError):
                    a.speed_kbit = None
            res.append(a)
        return res

    @staticmethod
    def stands_for(ac):
        """the uuid of the connection as the user knows it"""
        c = ac.get_connection()
        s = c.get_setting_connection() if c else None
        mark = (s.get_stable_id() if s else None) or ''
        return mark[len(PART):] if mark.startswith(PART) else ac.get_uuid()

    @staticmethod
    def callers(uuid=None):
        """who has dialled in to this computer (Incoming Connections)"""
        ras, res = incoming(), []
        if ras is None or uuid and not uuid.startswith(ras.IN):
            return res
        cfg = ras.config() or {}
        for c in ras.callers():
            key = ras.IN + c['iface']
            if uuid in (None, key) and (uuid or cfg.get('tray', True)):         # "Show icon in taskbar when connected" is one tick for all of them
                res.append(Adapter(key=DIAL + key, name=c.get('user') or cfg.get('name', ''), uuid=key, kind='dial', product='incoming', iface=c['iface'],
                                   state='connected', since=c.get('since'), speed_kbit=100000, caller=c))
        return res

    def dial_details(self, a):
        """{string number of netshell.dll: value} for the Details page. Only what this computer really knows: a row without a value is left out,
        as in the original."""
        if a.product == 'incoming':
            c = a.caller
            res = {23063: 23057, 23064: 23059, 23072: c.get('auth') and {'PAP': 23076}.get(c['auth'], 23080), 23074: ipsec_words(c.get('cipher', '')),
                   23075: 23105, 23065: c.get('local'), 23066: c.get('address'), 23068: c.get('from')}
            return {k: v for k, v in res.items() if v}
        c = next((c for c in self.client.get_connections() if c.get_uuid() == a.active), None)
        vpn = c.get_setting_vpn() if c else None
        service = vpn.get_service_type() if vpn else ''
        l2tp = service.endswith('.l2tp')
        ppp = a.product == 'pppoe' or l2tp or service.endswith(('.pptp', '.Dialup'))
        res = {23063: 23057 if ppp else 'WireGuard' if a.product == 'wireguard' else service.rsplit('.', 1)[-1].replace('openvpn', 'OpenVPN'), 23064: 23059}
        if a.product == 'wireguard':
            res[23073] = 'ChaCha20-Poly1305'                  # it has no other
        if l2tp and vpn.get_data_item('ipsec-enabled') == 'yes':
            res[23074] = ipsec_words(ipsec_cipher(a.since or time.time()))
        if ppp:
            log = pppd_log(a.iface, a.since or time.time())
            sp = c.get_setting_ppp() if c else None
            if vpn:
                left = [n for k, n in (('mschapv2', 23080), ('mschap', 23078), ('chap', 23079), ('pap', 23076), ('eap', 23081))
                        if vpn.get_data_item('refuse-' + k) != 'yes']
                mppe = any(vpn.get_data_item(k) == 'yes' for k in ('require-mppe', 'require-mppe-40', 'require-mppe-128'))
            else:
                left = [n for k, n in (('mschapv2', 23080), ('mschap', 23078), ('chap', 23079), ('pap', 23076), ('eap', 23081))
                        if not (sp and getattr(sp.props, 'refuse_' + k))]
                mppe = bool(sp and (sp.props.require_mppe or sp.props.require_mppe_128))
            if re.search(r': PAP authentication succeeded', log):
                left = [23076]
            elif re.search(r': CHAP authentication succeeded', log):
                left = [n for n in left if n in (23080, 23078, 23079)]
            if mppe:                                          # the keys come from MS CHAP
                left = [n for n in left if n in (23080, 23078)]
            if len(left) == 1:
                res[23072] = left[0]
            m = re.search(r'MPPE (\d+)-bit', log)
            if m:
                res[23073] = {'128': 23095, '56': 23093, '40': 23094}.get(m.group(1), 'MPPE ' + m.group(1))
            elif log and not mppe:
                res[23073] = 23105
            m = re.search(r'(Deflate|BSD-Compress|Predictor)\b.*compression enabled', log)
            if m or log:
                res[23075] = m.group(1) if m else 23105
            res[23113] = 23115                                # NetworkManager opens one line only
        if res.get(23074) and res.get(23073) == 23105:        # IPSec encrypts, so there is no second encryption inside
            del res[23073]
        far = interface_address(a.iface, 0x8917) if a.iface else ''
        near = interface_address(a.iface) if a.iface else ''
        res[23065] = far if far not in ('', '0.0.0.0', near) else getattr(a, 'gateway', '')
        res[23066] = near
        return {k: v for k, v in res.items() if v}

    def hang_up(self, a, done=None):
        if a.product == 'incoming':
            def ask():
                rc, out = incoming().helper({'do': 'disconnect', 'iface': a.iface})
                GLib.idle_add(lambda: rc not in (126, 127) and done and done(not rc, '' if not rc else str(out)) and False)
            threading.Thread(target=ask, daemon=True).start()
            return None
        ac = next((x for x in self.client.get_active_connections() if x.get_uuid() == a.active), None)
        if ac is None:
            return done and done(True, '')

        def fin(c, res, *_):
            try:
                c.deactivate_connection_finish(res)
                done and done(True, '')
            except GLib.Error as e:
                done and done(False, e.message)
        self.client.deactivate_connection_async(ac, None, fin, None)

    def connectivity_portal(self):
        return self.client.get_connectivity() == NM.ConnectivityState.PORTAL

    def connectivity_uri(self):
        try:
            return self.client.connectivity_check_get_uri()
        except Exception:
            return None

    def ip_details(self, a):
        """Support tab / Details... data."""
        d = self.device(a.key)
        info = {'Physical Address': (a.hw or '').replace(':', '-'), 'IP Address': '',
                'Subnet Mask': '', 'Default Gateway': '', 'DHCP Server': '',
                'Lease Obtained': '', 'Lease Expires': '', 'DNS Servers': [],
                'WINS Server': '', 'Address Type': ''}
        if not d:
            return info
        ip4 = d.get_ip4_config()
        if ip4:
            addrs = ip4.get_addresses()
            if addrs:
                info['IP Address'] = addrs[0].get_address()
                info['Subnet Mask'] = prefix_to_mask(addrs[0].get_prefix())
            info['Default Gateway'] = ip4.get_gateway() or ''
            info['DNS Servers'] = list(ip4.get_nameservers() or [])
        ac = d.get_active_connection()
        method = None
        if ac and ac.get_connection():
            s4 = ac.get_connection().get_setting_ip4_config()
            method = s4.get_method() if s4 else None
        info['Address Type'] = {'auto': 'Assigned by DHCP', 'manual': 'Manually Configured',
                                'link-local': 'Automatic Private Address',
                                'shared': 'Shared'}.get(method, 'Assigned by DHCP' if ip4 else '')
        dh = d.get_dhcp4_config()
        if dh:
            o = dh.get_options() or {}
            info['DHCP Server'] = o.get('dhcp_server_identifier', '')
            try:
                exp = int(o.get('expiry', 0))
                lt = int(o.get('dhcp_lease_time', 0))
                if exp:
                    info['Lease Expires'] = time.strftime('%m/%d/%Y %I:%M:%S %p', time.localtime(exp))
                    if lt:
                        info['Lease Obtained'] = time.strftime('%m/%d/%Y %I:%M:%S %p',
                                                               time.localtime(exp - lt))
            except ValueError:
                pass
        return info

    def networks(self, a):
        d = self.device(a.key)
        if not isinstance(d, NM.DeviceWifi):
            return []
        conns = [c for c in self.client.get_connections() if c.get_setting_wireless()]
        saved = set()
        for c in conns:
            s = c.get_setting_wireless().get_ssid()
            if s:
                saved.add(bytes(s.get_data()))
        active = d.get_active_access_point()
        act_ssid = bytes(active.get_ssid().get_data()) if active and active.get_ssid() else None
        best = {}
        for ap in d.get_access_points():
            s = ap.get_ssid()
            if not s or not s.get_data():
                continue
            raw = bytes(s.get_data())
            if raw in best and best[raw].strength >= ap.get_strength():
                continue
            sec, text = classify(ap.get_flags(), ap.get_wpa_flags(), ap.get_rsn_flags())
            best[raw] = Network(ssid=NM.utils_ssid_to_utf8(raw), raw=raw, strength=ap.get_strength(),
                                sec=sec, sec_text=text, connected=(raw == act_ssid and
                                                                   a.state == 'connected'),
                                saved=raw in saved, ap_path=ap.get_path(),
                                frequency=ap.get_frequency())
        return sorted(best.values(), key=lambda n: (not n.connected, -n.strength, n.ssid.lower()))

    def wireless_enabled(self):
        return self.client.wireless_get_enabled()

    # ---------------------------------------------------------------- actions
    def _set_wireless(self, on, done=None):
        def fin(c, res, *_):
            try:
                c.dbus_set_property_finish(res)
                done and done(True, '')
            except GLib.Error as e:
                done and done(False, e.message)
        self.client.dbus_set_property(NM.DBUS_PATH, NM.DBUS_INTERFACE, 'WirelessEnabled',
                                      GLib.Variant('b', on), -1, None, fin, None)

    def disable(self, a, done=None):
        d = self.device(a.key)
        if a.kind == 'wifi':
            return self._set_wireless(False, done)
        if not d:
            return

        def fin(dev, res, *_):
            try:
                dev.disconnect_finish(res)
                done and done(True, '')
            except GLib.Error as e:
                done and done(False, e.message)
        try:
            d.set_autoconnect(False)
        except Exception:
            pass
        ac = d.get_active_connection()
        self._keep(ac and ac.get_connection(), False, lambda: d.disconnect_async(None, fin, None))

    def enable(self, a, done=None):
        d = self.device(a.key)
        if a.kind == 'wifi':
            return self._set_wireless(True, done)
        if not d:
            return
        try:
            d.set_autoconnect(True)
        except Exception:
            pass
        uuid = self._last_uuid(d) if self._held(d) else None
        c = self.client.get_connection_by_uuid(uuid) if uuid else None
        self._keep(c, True, lambda: self.client.activate_connection_async(c, d, None, None, self._act_done(done), None))

    def _act_done(self, done, watch=True, add=False):
        def fin(c, res, *_):
            try:
                ac = (c.add_and_activate_connection_finish(res) if add
                      else c.activate_connection_finish(res))
            except GLib.Error as e:
                done and done(False, e.message)
                return
            if not watch or not done:
                done and done(True, '')
                return
            self._watch(ac, done)
        return fin

    def _watch(self, ac, done):
        fired = [False]

        def check(*_):
            if fired[0]:
                return False
            st = ac.get_state()
            if st == NM.ActiveConnectionState.ACTIVATED:
                fired[0] = True
                done(True, '')
            elif st in (NM.ActiveConnectionState.DEACTIVATED, NM.ActiveConnectionState.DEACTIVATING):
                fired[0] = True
                reason = ac.get_state_reason()
                done(False, 'no-secrets' if reason == NM.ActiveConnectionStateReason.NO_SECRETS
                     else 'failed')
            return False
        ac.connect('state-changed', check)
        check()
        GLib.timeout_add_seconds(90, lambda: (not fired[0] and (fired.__setitem__(0, True) or
                                                               done(False, 'timeout'))) and False)

    def scan(self, a, done=None):
        d = self.device(a.key)
        if isinstance(d, NM.DeviceWifi):
            def fin(dev, res, *_):
                try:
                    dev.request_scan_finish(res)
                except GLib.Error:
                    pass
                done and done()
            d.request_scan_async(None, fin, None)
        elif done:
            GLib.idle_add(lambda: (done(), False)[1])

    def saved_connection(self, raw_ssid):
        best, ts = None, -1
        for c in self.client.get_connections():
            w = c.get_setting_wireless()
            if w and w.get_ssid() and bytes(w.get_ssid().get_data()) == raw_ssid:
                t = c.get_setting_connection().get_timestamp()
                if t > ts:
                    best, ts = c, t
        return best

    def _wifi_settings(self, ssid_raw, sec, key, hidden=False):
        con = NM.SimpleConnection.new()
        sc = NM.SettingConnection.new()
        sc.set_property(NM.SETTING_CONNECTION_ID, NM.utils_ssid_to_utf8(ssid_raw))
        sc.set_property(NM.SETTING_CONNECTION_UUID, str(uuidlib.uuid4()))
        sc.set_property(NM.SETTING_CONNECTION_TYPE, '802-11-wireless')
        con.add_setting(sc)
        sw = NM.SettingWireless.new()
        sw.set_property(NM.SETTING_WIRELESS_SSID, GLib.Bytes.new(ssid_raw))
        sw.set_property(NM.SETTING_WIRELESS_MODE, 'infrastructure')
        if hidden:
            sw.set_property(NM.SETTING_WIRELESS_HIDDEN, True)
        con.add_setting(sw)
        if sec not in ('open',):
            ss = NM.SettingWirelessSecurity.new()
            if sec == 'wep':
                ss.set_property(NM.SETTING_WIRELESS_SECURITY_KEY_MGMT, 'none')
                ss.set_property(NM.SETTING_WIRELESS_SECURITY_AUTH_ALG, 'open')
                hexkey = len(key) in (10, 26) and all(c in '0123456789abcdefABCDEF' for c in key)
                ss.set_property(NM.SETTING_WIRELESS_SECURITY_WEP_KEY_TYPE,
                                NM.WepKeyType.KEY if (hexkey or len(key) in (5, 13))
                                else NM.WepKeyType.PASSPHRASE)
                ss.set_wep_key(0, key)
            elif sec == 'enterprise':
                ss.set_property(NM.SETTING_WIRELESS_SECURITY_KEY_MGMT, 'wpa-eap')
                s8 = key.write(None, sc.get_uuid())           # cpl2 eap.Auth
                con.add_setting(s8)
            else:
                ss.set_property(NM.SETTING_WIRELESS_SECURITY_KEY_MGMT, sec)   # wpa-psk|sae|owe
                if sec in ('wpa-psk', 'sae'):
                    ss.set_property(NM.SETTING_WIRELESS_SECURITY_PSK, key)
            con.add_setting(ss)
        return con

    def connect_wifi(self, a, net, key, done, hidden=False):
        """Connect `a` to `net` (Network, or for hidden: Network with ssid+sec only)."""
        d = self.device(a.key)
        raw = getattr(net, 'raw', None) or net.ssid.encode()
        existing = self.saved_connection(raw)
        if existing and not key:
            self.client.activate_connection_async(existing, d, net.ap_path, None,
                                                  self._act_done(done), None)
            return
        if existing and key and net.sec != 'enterprise':
            ss = existing.get_setting_wireless_security()
            if ss:
                if net.sec == 'wep':
                    ss.set_wep_key(0, key)
                else:
                    ss.set_property(NM.SETTING_WIRELESS_SECURITY_PSK, key)

                def saved(c, res, *_):
                    try:
                        c.commit_changes_finish(res)
                    except GLib.Error as e:
                        done(False, e.message)
                        return
                    self.client.activate_connection_async(existing, d, net.ap_path, None,
                                                          self._act_done(done), None)
                existing.commit_changes_async(True, None, saved, None)
                return
        con = self._wifi_settings(raw, net.sec, key, hidden)
        self.client.add_and_activate_connection_async(con, d, None if hidden else net.ap_path,
                                                      None, self._act_done(done, add=True), None)


# ============================================================================ mock backend
class MockBackend:
    """Deterministic fake hardware for screenshots/tests (PANELESS_NET_MOCK=1)."""
    def dialups(self, uuid=None):
        return []

    def __init__(self):
        self.listeners = []
        self.t0 = time.time() - (2 * 3600 + 17 * 60 + 41)
        self._wifi_on = True
        self._eth_disabled = False
        self._connected = 'HomeNet'
        self._nets = [
            Network(ssid='HomeNet', strength=78, sec='wpa-psk', sec_text='WPA2-Personal', saved=True),
            Network(ssid='NETGEAR47', strength=61, sec='sae', sec_text='WPA3-Personal'),
            Network(ssid='CoffeeShop Guest', strength=44, sec='open', sec_text='Open'),
            Network(ssid='CORP-WLAN', strength=37, sec='enterprise', sec_text='WPA2-Enterprise'),
            Network(ssid='linksys', strength=18, sec='wep', sec_text='WEP'),
        ]

    def subscribe(self, cb):
        self.listeners.append(cb)

    def _changed(self):
        for cb in list(self.listeners):
            cb()

    def adapters(self):
        wifi = Adapter(key='wlan0', iface='wlan0', kind='wifi',
                       product='Intel Corporation Wireless 7265', hw='00:00:5E:00:53:7C')
        if not self._wifi_on:
            wifi.state = 'disabled'
        elif self._connected:
            wifi.state = 'connected'
            wifi.ssid = self._connected
            wifi.strength = next((n.strength for n in self._nets if n.ssid == self._connected), 70)
            wifi.speed_kbit = 54000
            wifi.since = self.t0
            wifi.uuid = 'mock-uuid'
        else:
            wifi.state = 'disconnected'
        eth = Adapter(key='enx00e04c680001', iface='enx00e04c680001', kind='ethernet',
                      product='Realtek USB 10/100 LAN', hw='00:E0:4C:68:00:01',
                      state='disabled' if self._eth_disabled else 'unplugged')
        res = [eth, wifi]
        win2k_names(res)
        return res

    def packets(self, a):
        if a.state != 'connected':
            return (0, 0)
        t = time.time() - self.t0
        return (int(t * 3.1) + int(time.time() * 2) % 3, int(t * 4.7) + int(time.time() * 3) % 5)

    def ip_details(self, a):
        if a.state != 'connected':
            return {'Physical Address': a.hw.replace(':', '-'), 'Address Type': '', 'IP Address': '',
                    'Subnet Mask': '', 'Default Gateway': '', 'DHCP Server': '', 'Lease Obtained': '',
                    'Lease Expires': '', 'DNS Servers': [], 'WINS Server': ''}
        return {'Physical Address': a.hw.replace(':', '-'), 'Address Type': 'Assigned by DHCP',
                'IP Address': '192.168.0.104', 'Subnet Mask': '255.255.255.0',
                'Default Gateway': '192.168.0.1', 'DHCP Server': '192.168.0.1',
                'Lease Obtained': '12/22/2026 9:02:11 AM', 'Lease Expires': '12/23/2026 9:02:11 AM',
                'DNS Servers': ['192.168.0.1'], 'WINS Server': ''}

    def networks(self, a):
        for n in self._nets:
            n.connected = (n.ssid == self._connected and self._wifi_on)
        return sorted(self._nets, key=lambda n: (not n.connected, -n.strength))

    def wireless_enabled(self):
        return self._wifi_on

    def connectivity_portal(self):
        return self._connected == 'CoffeeShop Guest'

    def connectivity_uri(self):
        return 'http://connectivity-check.ubuntu.com/'

    def disable(self, a, done=None):
        if a.kind == 'wifi':
            self._wifi_on = False
        else:
            self._eth_disabled = True
        GLib.timeout_add(300, lambda: (self._changed(), done and done(True, ''), False)[2])

    def enable(self, a, done=None):
        if a.kind == 'wifi':
            self._wifi_on = True
        else:
            self._eth_disabled = False
        GLib.timeout_add(300, lambda: (self._changed(), done and done(True, ''), False)[2])

    def scan(self, a, done=None):
        GLib.timeout_add(800, lambda: (done and done(), False)[1])

    def connect_wifi(self, a, net, key, done, hidden=False):
        def fin():
            if net.sec in ('wpa-psk', 'sae', 'wep') and not net.saved and key == 'wrong':
                done(False, 'no-secrets')
            else:
                self._connected = net.ssid
                net.saved = True
                self.t0 = time.time()
                self._changed()
                done(True, '')
            return False
        GLib.timeout_add(1500, fin)


def backend():
    if common.MOCK:
        return MockBackend()
    return NMBackend()
