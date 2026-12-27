"""Finding 2: callers have a counter of their own, and the account's rules hold for MS-CHAP v2 as well"""
from lib import *
import time
DAY = int(time.time() // 86400)


class T(Case):
    def setUp(self):
        super().setUp()
        r = self.ras
        r.person, r.pam_check = lambda u: u in ('joe', 'ann'), lambda *a, **k: self.pam(*a)
        self.pam = lambda user, pw: ''
        r.write(r.CONF, json.dumps({'users': ['joe', 'ann'], 'protect': True}))
        r.write(r.HASHES, json.dumps({u: {'nt': r.nt_hash('right').hex(), 'of': r.stamp('$y$x')} for u in ('joe', 'ann')}), 0o600)
        self.now, real = time.time(), time
        clock = types.SimpleNamespace(time=lambda: self.now, sleep=lambda n: None, monotonic=real.monotonic)
        r.time = self.d.time = clock
        self.shadow()

    def shadow(self, last=DAY, most=99999, idle='', end='', field='$y$x'):
        text = ''.join('%s:%s:%s:0:%s:7:%s:%s:\n' % (u, field, last, most, idle, end) for u in ('joe', 'ann'))
        self.ras.open = lambda p, *a, **k: io.StringIO(text) if p == '/etc/shadow' else open(p, *a, **k)

    def ask(self, pw, user='joe', pap=False):
        ch = b'\1' * 8
        how = 'Password: ' + pw if pap else 'LANMAN-Challenge: %s\nNT-response: %s' % (ch.hex(), self.ras.challenge_response(ch, self.ras.nt_hash(pw)).hex())
        sys.stdin, out = io.StringIO('Username: %s\n%s\n.\n' % (user, how)), io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                self.d.auth()
        finally:
            sys.stdin = sys.__stdin__
        return 'Authenticated: Yes' in out.getvalue()

    def test_right_and_wrong(self):
        self.assertTrue(self.ask('right'))
        self.assertFalse(self.ask('wrong'))
        self.assertTrue(self.ask('right'))

    def test_guessing_is_stopped(self):
        for _ in range(500):
            self.assertFalse(self.ask('wrong'))
        self.assertFalse(self.ask('right'), 'after 500 wrong passwords in a row the next try is still looked at')
        self.assertTrue(self.ask('right', 'ann'), 'somebody else is kept out, too')

    def test_pause_grows_and_ends(self):
        waits = []
        for _ in range(14):
            self.assertFalse(self.ask('wrong'))
            n = 0
            while not self.looked_at():
                self.now, n = self.now + 1, n + 1
                self.assertLess(n, 3600)
            waits.append(n)
        self.assertEqual(waits[:3], [0, 0, 0])
        self.assertEqual(waits, sorted(waits))
        self.assertEqual(max(waits), 1800)
        self.assertTrue(self.ask('right'))
        self.assertFalse(self.ask('wrong'))
        self.assertTrue(self.ask('right'), 'the right password did not set the counter back')

    def looked_at(self):
        """would a password be compared now?"""
        try:
            return float(json.load(open(self.ras.TRIES))['joe'][2]) <= self.now
        except (OSError, KeyError):
            return True

    def test_counter_is_root_only_and_on_the_disk(self):
        self.ask('wrong')
        self.assertEqual(os.stat(self.ras.TRIES).st_mode & 0o777, 0o600)
        self.assertTrue(self.ras.SECRET in self.ras.TRIES)

    def test_hanging_up_in_the_middle_counts(self):
        class Gone(BaseException):
            pass
        def gone(*a):
            raise Gone
        real, self.ras.challenge_response = self.ras.challenge_response, gone
        for _ in range(4):
            self.now += 0.01
            try:
                sys.stdin = io.StringIO('Username: joe\nLANMAN-Challenge: %s\nNT-response: %s\n.\n' % ('01' * 8, '00' * 24))
                self.d.auth()
            except Gone:
                pass
            finally:
                sys.stdin = sys.__stdin__
        self.ras.challenge_response = real
        self.assertFalse(self.ask('right'))

    def test_account_rules(self):
        for what, k in (('must change it at the next logon', {'last': 0}), ('too old', {'last': DAY - 400, 'most': 30}), ('inactive', {'last': DAY - 400, 'most': 30, 'idle': 5}),
                        ('expired', {'end': 1}), ('disabled', {'field': '!$y$x'})):
            self.shadow(**k)
            self.assertFalse(self.ask('right'), what)
        self.shadow(last=DAY - 10, most=30)
        self.assertTrue(self.ask('right'))

    def test_pam_is_asked_before_yes(self):
        self.pam = lambda user, pw: 'Authentication token is no longer valid' if pw is None else ''
        self.assertFalse(self.ask('right'))

    def test_account_lockout_policy(self):
        r = self.ras
        r.ACCOUNTS = self.tmp + '/security'
        os.makedirs(r.ACCOUNTS)
        for says, may in (('True', False), ('None', False), ('1/0', False), ('False', True)):
            sys.modules.pop('acctpolicy', None)
            with open(r.ACCOUNTS + '/acctpolicy.py', 'w') as f:
                f.write('def locked_out(user, now=None):\n    return %s\n' % says)
            self.assertEqual(self.ask('right'), may, says)
        sys.modules.pop('acctpolicy', None)

    def test_pap_does_not_feed_the_counter_of_local_logons(self):
        real = load('rascore2', LIB + 'rascore.py')
        with open(path('shellnet/rootfs/etc/pam.d/' + real.pam_check.__defaults__[-1])) as f:
            text = re.sub(r'(?m)^#.*\n', '', f.read())
        self.assertIn('pam_unix.so', text)
        self.assertIn('common-account', text)
        self.assertNotRegex(text, 'faillock|common-auth')
        self.ras.write(self.ras.CONF, json.dumps({'users': ['joe'], 'protect': False}))
        self.pam = lambda user, pw: '' if pw in ('right', None) else 'Authentication failure'
        self.assertTrue(self.ask('right', pap=True))
        for _ in range(30):
            self.ask('wrong', pap=True)
        self.assertFalse(self.ask('right', pap=True))


if __name__ == '__main__':
    unittest.main()
