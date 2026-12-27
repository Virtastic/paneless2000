"""Finding 1: "Automatic" with a preshared key never dials by PPTP. Finding "also": nothing unchecked reaches Ubuntu's L2TP plugin"""
import re

from lib import *


class T(unittest.TestCase):
    def setUp(self):
        for k in ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS'):
            os.environ.pop(k, None)
        class G:
            timeout_add = staticmethod(lambda ms, f, *a: 1)
        self.nc = load('netconns', CPL + 'netconns.py')
        self.Any = fakes(cplbase={'GLib': G}, w2kdlg={'S': lambda r, n, d='': d or str(n)}, trayconf={'get': lambda k, d=None: d, 'number': lambda k, d: d})
        self.dl = load('dialer', CPL + 'dialer.py')
        self.addCleanup(lambda: [sys.modules.pop(n, None) for n in ('cplbase', 'w2kdlg', 'trayconf', 'dialer', 'netconns')])

    def dial(self, key, lines):
        nc = self.nc
        s = nc.l2tp_profile('Work', '11111111-1111-1111-1111-111111111111', 'vpn.example', True, True, key)
        s['connection']['type'] = nc.V('s', 'vpn')
        d, did = self.dl.Dialer.__new__(self.dl.Dialer), []
        d.nm, d.c, d.busy, d.error, d.way, d.through, d.heard, d.look, d.active, d.win, d.doing = self.Any(), nc.Conn('/x', s), True, 0, 'l2tp', False, False, 0, '/a', None, ''
        d.activate, d.fail, d.say = lambda: did.append('dials ' + d.way), did.append, lambda t: None
        for l in lines:
            d.line(l)
        d.failed(0), d.failed(0, True)
        return did

    def test_blocked(self):
        self.assertEqual(self.dial('a preshared key of some length', ['giving up after 5 retransmits'])[0], 792)

    def test_impostor(self):
        self.assertEqual(self.dial('a preshared key of some length', ['received packet: from 1.2.3.4', 'received INVALID_HASH_INFORMATION error notify'])[0], 789)

    def test_without_a_key_as_before(self):
        nc = self.nc
        s = nc.l2tp_profile('Work', '11111111-1111-1111-1111-111111111111', 'vpn.example', True, True, None)
        s['connection']['type'] = nc.V('s', 'vpn')
        d, did = self.dl.Dialer.__new__(self.dl.Dialer), []
        d.nm, d.c, d.user, d.pw, d.save, d.kept, d.win, d.tick = self.Any(), nc.Conn('/x', s), 'joe', 'x', False, False, None, 0
        self.dl.Log, self.dl.option = lambda cb: None, lambda *a: False
        d.with_agent = lambda uuid, pw, then: then()
        d.nm.update_keeping = lambda c, s, done: done('')
        d.activate = lambda: did.append(d.way)
        d.start()
        self.assertEqual(did, ['pptp'])

    def test_values_for_the_plugin(self):
        nc = self.nc
        good = {'gateway': 'vpn.example', 'user': 'DOM\\joe smith', 'ipsec-ike': 'aes256-sha256-modp2048,aes128-sha1-modp2048!', 'ipsec-enabled': 'yes'}
        def bad(**k):
            data = {**good, **{a.replace('_', '-'): b for a, b in k.items()}}
            return nc.bad_l2tp({'vpn': {'service-type': nc.V('s', nc.L2TP), 'data': nc.V('a{ss}', data)}})
        self.assertEqual(bad(), '')
        self.assertEqual(bad(gateway='2001:db8::1'), '')
        self.assertEqual(bad(gateway='10.0.0.1'), '')
        for k in ({'ipsec_ike': 'aes256\n  leftupdown=/tmp/x'}, {'ipsec_esp': 'aes256 #'}, {'gateway': 'a\n b'}, {'gateway': 'a b'}, {'gateway': '%any'},
                  {'user': 'joe\nplugin /tmp/x.so'}, {'user': 'a"b'}, {'domain': 'x\ny'}, {'ipsec_remote_id': '@x\nright=1.2.3.4'}, {'machine_cert': '/x\n'}, {'mtu': '1400\nmru 1111'}):
            self.assertTrue(bad(**k), k)

    def test_strongswan_runs_no_scripts(self):
        # profiles made by other programs do not pass our check: ours is the last word in the order in which strongSwan reads the files
        d = path('shellnet/rootfs/etc/strongswan.d/charon/')
        names = [n for n in (os.listdir(d) if os.path.isdir(d) else []) if re.search(r'updown \{\s*load = no\s*\}', open(d + n).read())]
        self.assertTrue(names and max(names + ['updown.conf']) == names[0], names)


if __name__ == '__main__':
    unittest.main()
