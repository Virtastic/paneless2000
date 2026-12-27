"""Finding 9: our rules in Ubuntu's firewall are found by their comment, also after a power cut has emptied /run"""
from lib import *
import shlex
NOTE = 'Incoming Connections'


class T(Case):
    def setUp(self):
        super().setUp()
        self.rules, d = [], self.d                                   # [(rule, comment)] as ufw keeps them on the disk
        def run(*a, **k):
            self.calls.append((a, None))
            if a[0] != 'ufw':
                return subprocess.CompletedProcess(a, 0, '', '')
            if a[1:] == ('show', 'added'):
                return subprocess.CompletedProcess(a, 0, 'Added user rules (see \'ufw status\' for running firewall):\n' + ''.join(
                    'ufw %s%s\n' % (r, " comment '%s'" % c if c else '') for r, c in self.rules), '')
            v, note = list(a[1:]), ''
            if 'comment' in v:
                v, note = v[:v.index('comment')], v[-1]
            gone = 'delete' in v
            v = [x for x in v if x != 'delete']
            m = re.fullmatch(r'allow proto (\w+) from any to any port (\d+)', ' '.join(v))
            rule = 'allow %s/%s' % (m[2], m[1]) if m else 'allow to any proto esp' if v == 'allow proto esp from any to any'.split() else ' '.join(v)      # as ufw 0.36 shows them
            self.rules = [x for x in self.rules if x[0] != rule] + ([] if gone else [(rule, note)])
            return subprocess.CompletedProcess(a, 0, '', '')
        d.run = run
        def flag(p, v=None):
            if p == '/etc/ufw/ufw.conf':
                return 'ENABLED=yes'
            if p.startswith('/etc/ufw/user'):
                return ''.join('### tuple ### %s %s\n' % (r, 'comment=' + c.encode().hex() if c else '') for r, c in self.rules)
            try:
                with open(p, 'w' if v is not None else 'r') as f:
                    return f.write(v) if v is not None else f.read().strip()
            except OSError:
                return ''
        d.flag = flag
        d.charon_pid = lambda: None

    def test_power_cut(self):
        self.rules = [('allow 22/tcp', ''), ('allow 1701/udp', 'mine')]
        before = list(self.rules)
        self.d.ufw(True, True)
        self.assertEqual(len([1 for _r, c in self.rules if c == NOTE]), 4)
        self.assertIn(('allow 1701/udp', 'mine'), self.rules)         # the owner's own rule stays his
        shutil.rmtree(self.ras.RUN), os.makedirs(self.ras.CALLERS)    # the power went: /run is empty
        self.d.stop()                                                 # what the helper runs when the icon is deleted
        self.assertEqual(self.rules, before)

    def test_nothing_is_written_twice(self):
        self.d.ufw(True, True)
        self.calls.clear()
        for x in (self.ras.RUN + '/ufw',):                          # after a start of the computer
            os.path.exists(x) and os.unlink(x)
        self.d.ufw.__dict__.update(seen=None)
        self.d.ufw(True, True)
        self.assertEqual([a for a, _t in self.calls if a[0] == 'ufw' and a[1:] != ('show', 'added')], [])

    def test_access_taken_away(self):
        self.d.ufw(True, True)
        shutil.rmtree(self.ras.RUN), os.makedirs(self.ras.CALLERS)
        self.d.ufw(True, False)
        self.assertNotIn('route', ' '.join(r for r, c in self.rules))


if __name__ == '__main__':
    unittest.main()
