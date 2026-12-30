"""Findings 5, 6, 7, 8: the rules, with real packets.  Two network namespaces of the test's own, joined by a cable; a second cable is called ras0"""
from lib import *
import ipaddress, signal, socket, time
HERE, THERE, REQ = '10.99.0.1', '10.99.0.2', 2000170


class Net:
    def __init__(self):
        self.peer = subprocess.Popen(['unshare', '-n', 'sleep', '600'])
        self.me = subprocess.Popen(['unshare', '-n', 'sleep', '600'])
        time.sleep(0.5)
        for c in ('link add w0 type veth peer name w1 netns %d' % self.peer.pid, 'link add ras0 type veth peer name p0 netns %d' % self.peer.pid,
                  'addr add %s/24 dev w0' % HERE, 'addr add 192.168.120.1 peer 192.168.120.2 dev ras0', 'link set w0 up', 'link set ras0 up', 'link set lo up'):
            self.ip(self.me, c)
        for c in ('addr add %s/24 dev w1' % THERE, 'addr add 192.168.120.2 peer 192.168.120.1 dev p0', 'addr add 192.168.120.9/32 dev p0', 'link set w1 up', 'link set p0 up', 'link set lo up'):
            self.ip(self.peer, c)
        for ns in (self.me, self.peer):
            for i in ('all', 'w0', 'w1', 'ras0', 'p0'):
                self.sh(ns, 'echo 0 > /proc/sys/net/ipv4/conf/%s/rp_filter 2>/dev/null; true' % i)

    def sh(self, ns, cmd, **k):
        return subprocess.run(['nsenter', '-t', str(ns.pid), '-n', 'sh', '-c', cmd], capture_output=True, text=True, **k)

    def ip(self, ns, cmd):
        p = self.sh(ns, 'ip ' + cmd)
        assert not p.returncode, (cmd, p.stderr)

    def sa(self, reqid, port=1701):
        """one pair of transport-mode SAs, on both sides, for the flow to or from this port"""
        for ns in (self.me, self.peer):
            self.ip(ns, 'xfrm state flush'), self.ip(ns, 'xfrm policy flush')
            if reqid is None:
                continue
            for a, b, spi in ((THERE, HERE, '0x101'), (HERE, THERE, '0x102')):
                self.ip(ns, 'xfrm state add src %s dst %s proto esp spi %s reqid %d mode transport enc "cbc(aes)" 0x%s auth "hmac(sha256)" 0x%s' % (a, b, spi, reqid, '11' * 16, '22' * 32))
                d = 'in' if (b == HERE) == (ns is self.me) else 'out'
                sel = 'dport' if b == HERE else 'sport'
                self.ip(ns, 'xfrm policy add src %s dst %s proto udp %s %d dir %s tmpl src %s dst %s proto esp reqid %d mode transport' % (a, b, sel, port, d, a, b, reqid))

    SEND = 'import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.setsockopt(1,2,1);s.bind(("%s",%d));s.sendto(b"x",("%s",%d))'
    HEAR = 'import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.setsockopt(1,2,1);s.bind(("%s",%d));s.settimeout(1.5);print("ready",flush=True)\ntry:\n print(s.recv(9))\nexcept OSError: print("none")'

    def passes(self, frm, src, sport, to, dst, dport):
        h = subprocess.Popen(['nsenter', '-t', str(to.pid), '-n', 'python3', '-c', self.HEAR % (dst, dport)], stdout=subprocess.PIPE, text=True)
        h.stdout.readline()
        self.sh(frm, "python3 -c '%s'" % (self.SEND % (src, sport, dst, dport)))
        return "b'x'" in h.communicate()[0]

    def close(self):
        for p in (self.peer, self.me):
            p.kill(), p.wait()


@unittest.skipUnless(os.geteuid() == 0, 'needs root')
class T(Case):
    def setUp(self):
        super().setUp()
        self.net = Net()
        self.addCleanup(self.net.close)
        n, real = self.net, self.d.run
        self.d.run = lambda *a, **k: real('nsenter', '-t', str(n.me.pid), '-n', *a, **k) if a[0] == 'nft' else subprocess.CompletedProcess(a, 0, '', '')
        self.d.ufw = lambda *a: None
        self.flags = {}
        self.ras.own_networks = lambda: [('w0', ipaddress.ip_network('10.99.0.0/24')), ('w9', ipaddress.ip_network('10.98.0.0/24'))]
        def flag(p, v=None):
            if v is not None:
                self.flags[p] = v
                return len(v)
            return self.flags.get(p, '0' if p.startswith('/proc/sys') else '')
        self.d.flag = flag
        self.s = self.d.Service()
        self.s.lan, self.s.net = '', ('192.168.120.1', '192.168.120.2')

    def on(self, **tcp):
        self.assertTrue(self.s.firewall({'tcpip': {'access': True, **tcp}}), self.said)

    def into(self, sport=40000):
        return self.net.passes(self.net.peer, THERE, sport, self.net.me, HERE, 1701)

    def out(self, sport=1701, dport=40000):
        return self.net.passes(self.net.me, HERE, sport, self.net.peer, THERE, dport)

    def test_5_only_our_ipsec_reaches_l2tp(self):
        self.assertTrue(self.into(), 'the test itself: the cable works')
        self.on()
        self.assertFalse(self.into(), 'in the clear')
        self.net.sa(REQ)
        self.assertTrue(self.into(), 'our own caller')
        self.assertTrue(self.out(), 'the answer to our own caller')
        self.net.sa(None)
        self.assertFalse(self.into(), 'in the clear, for a flow that began inside IPSec')
        self.assertFalse(self.out(), 'an answer in the clear')
        self.net.sa(77)
        self.assertFalse(self.into(41000), 'the IPSec of another connection')
        self.assertFalse(self.out(1701, 41000), 'to somebody else\'s IPSec')

    def test_5_dialling_out_beside_it(self):
        self.on()
        self.net.sa(77, 0)
        self.assertTrue(self.net.passes(self.net.me, HERE, 45000, self.net.peer, THERE, 1701))
        self.assertTrue(self.net.passes(self.net.peer, THERE, 1701, self.net.me, HERE, 45000))

    def test_6_rules_before_forwarding(self):
        real, seen = self.d.run, []
        self.d.run = lambda *a, **k: (seen.append(dict(self.flags)) if a[:2] == ('nft', '-f') else None, real(*a, **k))[1]
        self.on()
        self.assertEqual(seen[0], {}, 'forwarding was on before the rules were there')
        self.assertEqual({k for k, v in self.flags.items() if v == '1'}, {'/proc/sys/net/ipv4/conf/%s/forwarding' % i for i in ('w0', 'w9')})

    def test_6_nothing_stays_on_when_nft_fails(self):
        for before in (False, True):
            if before:
                self.on()
            real, self.d.run = self.d.run, lambda *a, **k: subprocess.CompletedProcess(a, 1, '', 'no')
            self.assertFalse(self.s.firewall({'tcpip': {'access': True}}))
            self.d.run = real
            self.assertNotIn('1', self.flags.values())
            self.assertFalse(os.path.exists(self.ras.RUN + '/forward'))

    def test_7_only_the_address_that_was_given(self):
        n = self.net
        self.on()
        self.assertTrue(n.passes(n.peer, '192.168.120.2', 5000, n.me, '192.168.120.1', 6000))
        self.assertFalse(n.passes(n.peer, '192.168.120.9', 5000, n.me, '192.168.120.1', 6000), 'another source address')
        self.assertFalse(n.passes(n.peer, THERE, 5000, n.me, '192.168.120.1', 6001) and self.crossed(), 'an address of the network card')

    def crossed(self):
        """the packet above went by the cable w1 when the routes say so: only one that came by ras0 counts"""
        return 'dev p0' in self.net.sh(self.net.peer, 'ip route get 192.168.120.1 from %s' % THERE).stdout

    def test_7_address_the_caller_chose(self):
        n = self.net
        self.ras.callers = lambda: [{'address': '192.168.120.9', 'iface': 'ras0', 'pid': 1}]
        self.on(own=True)
        self.assertTrue(n.passes(n.peer, '192.168.120.9', 5000, n.me, '192.168.120.1', 6000))
        self.assertFalse(n.passes(n.peer, '192.168.120.2', 5000, n.me, '192.168.120.1', 6000))

    def test_8_rules_are_missed(self):
        """the whole loop: the rules vanish while it listens"""
        d, s, on = self.d, self.s, []
        self.ras.write(self.ras.CONF, json.dumps({'users': [], 'vpn': True, 'tcpip': {}}))
        s.charon, real = lambda: True, d.time.sleep
        s.settings = lambda cfg: False
        d.stop = lambda srv: None
        there = lambda: bool(self.net.sh(self.net.me, 'nft list table inet paneless_ras').stdout)
        s.xl2tpd = lambda want: (on.append((want, there())), want)[1]
        clock = types.SimpleNamespace(monotonic=time.monotonic, time=time.time)
        ticks = []
        def sleep(n):
            ticks.append(n)
            if len(ticks) == 15:
                self.net.sh(self.net.me, 'nft flush ruleset')
                on.append('flushed')
            if len(ticks) > 60:
                s.end = True
        clock.sleep = sleep
        d.time = clock
        d.signal = types.SimpleNamespace(signal=lambda *a: None, SIGTERM=15, SIGHUP=1)
        s.serve()
        d.time = time
        after = on[on.index('flushed') + 1:]
        self.assertFalse(after[0][0], 'it went on listening without the rules')
        self.assertTrue(all(ok for want, ok in after if want), 'it listened before the rules were back')
        self.assertTrue(any(want for want, _ok in after), 'it never listened again')


if __name__ == '__main__':
    unittest.main()
