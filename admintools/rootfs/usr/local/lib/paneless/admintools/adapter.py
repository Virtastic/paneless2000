"""What the driver of a network adapter lets one change: the properties of the Advanced page (netcfgx.dll 1505). No GTK.

read(card) lists only what the driver reports as changeable, with the value it has now. paneless-adapter-helper sets and keeps them. Only root
may ask a driver about waking the computer: the helper leaves the answer in /run/paneless/adapter when a card appears."""
import json
import os
import re
import subprocess

STATE = '/run/paneless/adapter'
CARD = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,14}')
ON_OFF = [('on', 'Enabled'), ('off', 'Disabled')]
# link mode: the bit "ethtool advertise" knows it by
MODES = {'10baseT/Half': 0x1, '10baseT/Full': 0x2, '100baseT/Half': 0x4, '100baseT/Full': 0x8, '1000baseT/Half': 0x10, '1000baseT/Full': 0x20,
         '2500baseT/Full': 0x800000000000, '5000baseT/Full': 0x1000000000000, '10000baseT/Full': 0x1000}


class Prop:
    """key; the text in the list; values [(value, text)], or None and most for a number; value now"""

    def __init__(self, key, label, value, values=None, most=0):
        self.key, self.label, self.value, self.values, self.most = key, label, value, values, most

    def right(self, v):
        """can this value be set?"""
        if self.values is None:
            return isinstance(v, str) and re.fullmatch(r'[1-9]\d{0,5}', v) is not None and int(v) <= self.most
        return v in [k for k, _t in self.values]


def ask(*a):
    try:
        r = subprocess.run(a, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
                           env={'PATH': '/usr/sbin:/usr/bin', 'LC_ALL': 'C'})
        return r.stdout if r.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def wireless(card):
    return os.path.isdir('/sys/class/net/%s/phy80211' % card)


def mode_text(m):
    speed, duplex = re.match(r'(\d+)base\w*/(\w+)', m).groups()
    n = int(speed)
    return '%s/%s Duplex' % ('%g Gbps' % (n / 1000) if n >= 1000 else '%d Mbps' % n, duplex)


def speed(card):
    t = ask('ethtool', card)
    m = re.search(r'Supported link modes:(.*?)\n\t\w', t, re.S)
    have = [x for x in m.group(1).split() if x in MODES] if m else []
    if len(have) < 2 or 'Supports auto-negotiation: Yes' not in t:
        return None
    m = re.search(r'Advertised link modes:(.*?)\n\t\w', t, re.S)
    sent = [x for x in m.group(1).split() if x in MODES] if m else []
    if 'Auto-negotiation: on' in t:
        now = sent[0] if len(sent) == 1 else 'auto'
    else:
        s, d = re.search(r'Speed: (\d+)Mb/s', t), re.search(r'Duplex: (\w+)', t)
        now = next((x for x in have if s and d and x == '%sbaseT/%s' % (s.group(1), d.group(1))), '')
    return Prop('speed', 'Link Speed & Duplex', now, [('auto', 'Auto Detect')] + [(x, mode_text(x)) for x in have])


def wake(card):
    try:
        with open('%s/%s.json' % (STATE, card)) as f:
            v = json.load(f).get('wake')
    except (OSError, ValueError, AttributeError):
        v = None
    return Prop('wake', 'Wake on Magic Packet', v, ON_OFF) if v in ('on', 'off') else None


def read(card):
    """[Prop], in the order of the list"""
    if not CARD.fullmatch(card) or not os.path.exists('/sys/class/net/' + card):
        return []
    out, k = [], ask('ethtool', '-k', card)
    for key, name, label in (('rx', 'rx-checksumming', 'Receive Checksum Offload'), ('tx', 'tx-checksumming', 'Transmit Checksum Offload'),
                             ('tso', 'tcp-segmentation-offload', 'TCP Segmentation Offload')):
        m = re.search(r'^%s: (on|off)$' % name, k, re.M)            # "[fixed]" behind it: the driver does not let anybody change it
        if m:
            out.append(Prop(key, label, m.group(1), ON_OFF))
    if wireless(card):
        m = re.search(r'Power save: (on|off)', ask('iw', 'dev', card, 'get', 'power_save'))
        if m:
            out.append(Prop('save', 'Power Save Mode', m.group(1), ON_OFF))
    else:
        out.append(speed(card))
        m = re.search(r'^RX:\s+(on|off)\nTX:\s+(on|off)$', ask('ethtool', '-a', card), re.M)
        if m:
            out.append(Prop('flow', 'Flow Control', '-'.join(m.groups()), [('on-on', 'Receive and Transmit'), ('on-off', 'Receive'),
                                                                            ('off-on', 'Transmit'), ('off-off', 'Disabled')]))
        m = re.search(r'EEE status: (\w+)', ask('ethtool', '--show-eee', card))
        if m and m.group(1) != 'not':
            out.append(Prop('eee', 'Energy Efficient Ethernet', 'off' if m.group(1) == 'disabled' else 'on', ON_OFF))
    g = ask('ethtool', '-g', card)
    for key, name, label in (('rxbuf', 'RX', 'Receive Buffers'), ('txbuf', 'TX', 'Transmit Buffers')):
        n = re.findall(r'^%s:\s+(\d+)$' % name, g, re.M)            # what is possible, what it is now
        if len(n) == 2 and int(n[0]) > 1:
            out.append(Prop(key, label, n[1], most=int(n[0])))
    out.append(wake(card))
    return sorted((p for p in out if p is not None), key=lambda p: p.label)


def device(card):
    """the device in sysfs that carries this connection, '' for one without a card"""
    p = '/sys/class/net/%s/device' % card
    return os.path.realpath(p) if CARD.fullmatch(card) and os.path.exists(p) else ''


def card_of(syspath):
    """the connection of a device in sysfs"""
    try:
        return next((c for c in sorted(os.listdir('/sys/class/net')) if device(c) == syspath), '')
    except OSError:
        return ''
