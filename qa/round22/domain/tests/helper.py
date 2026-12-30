#!/usr/bin/python3 -I
"""helper.py [FOLDER]: paneless-domain-helper of FOLDER (default: this part's own files) in a folder of its own, every command faked. The power is cut at every
single write of joining and leaving; then come the cases of the review of 2026-12-27 (numbers 1 to 8). Changes nothing on this computer, needs no rights.
0 = everything passed."""
import contextlib, json, os, re, shutil, sys, tempfile, time, types
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else HERE + '/..') + '/rootfs/domain/rootfs/usr/local/'
BASE = tempfile.mkdtemp(prefix='paneless-domain-test-'); R = BASE + '/root'; failed = []


def load(name, path):
    s = re.sub(r"'(/(?:etc|var|run|home|usr/share/pam-configs|usr/lib/\*/security)\b)", lambda m: "'" + R + m.group(1), open(path).read())
    m = types.ModuleType(name); m.__file__ = path; sys.modules[name] = m
    exec(compile(s.replace("sys.path.insert(0, '/usr/local/lib/paneless/domain')", ''), path, 'exec'), m.__dict__); return m


W = load('w2kdomain', TOP + 'lib/paneless/domain/w2kdomain.py'); H = load('helper', TOP + 'libexec/paneless-domain-helper')
STEP, MODE, calls = [0, None], {}, []


def tick():
    STEP[0] += 1
    if STEP[1] is not None and STEP[0] == STEP[1]: os._exit(99)


def wrap(mod, name):
    f = getattr(mod, name)

    def g(*a, **k):
        if any(isinstance(x, (str, os.PathLike)) and str(x).startswith(R) for x in a) or k.get('dir_fd'): tick()
        return f(*a, **k)
    setattr(mod, name, g)


for m, n in ((os, 'replace'), (os, 'rename'), (os, 'unlink'), (shutil, 'copy2'), (os, 'rmdir')): wrap(m, n)
os.fsync = lambda fd: None; os.sync = lambda: None
real = types.SimpleNamespace(grp=H.grp, pwd=H.pwd, run=H.run)


def w(p, t):
    os.makedirs(os.path.dirname(R + p), exist_ok=True); open(R + p, 'w').write(t)


def get(p): return open(R + p).read() if os.path.exists(R + p) else ''


PAMF = ['common-' + n for n in ('auth', 'account', 'password', 'session', 'session-noninteractive')]
RESOLVED = '/etc/systemd/resolved.conf.d/50-primary-suffix.conf'


def fake(argv, text=None, seconds=0, **e):
    calls.append(argv); c = types.SimpleNamespace(returncode=0, stdout='', stderr='')
    if argv[0] == 'pam-auth-update':
        for f in PAMF: tick(); w('/etc/pam.d/' + f, 'auth x pam_unix.so\n' + 'auth x pam_localuser.so\nauth x pam_winbind.so\n' * ('--enable' in argv))
        for n in ('auth', 'account', 'password', 'session', 'session-noninteractive', 'seen'): tick(); w('/var/lib/pam/' + n, 'domain\n' if '--enable' in argv and n != 'seen' else 'unix\n')
    elif argv[0] == 'systemctl':
        p = '/etc/systemd/system/multi-user.target.wants/winbind.service'; tick()
        if argv[1] == 'enable': w(p, 'on')
        elif os.path.exists(R + p): os.unlink(R + p)
    elif argv[0] == H.NETID:                                                             # in the order of the real one: hosts, resolved.conf.d, hostname
        if MODE.get('netid'): c.returncode = 1; return c
        d = json.loads(text); tick(); w('/etc/hosts', '127.0.0.1 localhost\n127.0.1.1 ' + (d['name'] + '.' + d['suffix'] + ' ' if d['suffix'] else '') + d['name'] + '\n')
        tick()
        if d['suffix']: w(RESOLVED, '[Resolve]\nDomains=%s\n' % d['suffix'])
        else:
            with contextlib.suppress(FileNotFoundError): os.unlink(R + RESOLVED)
        tick(); w('/etc/hostname', d['name'] + '\n')
    elif argv[:2] in (['net', 'getlocalsid'], ['net', 'getdomainsid']): c.stdout = 'SID for domain X is: S-1-5-21-1-2-3\n'
    return c


def net(args, user, password, seconds=0):
    tick()
    if MODE.get('refuse'): return types.SimpleNamespace(returncode=1, stdout='', stderr='LOGON_FAILURE')
    if args[0] == 'join': w('/var/lib/samba/private/secrets.tdb', 'DOMAIN SECRET')
    return types.SimpleNamespace(returncode=0, stdout='', stderr='')


H.run, H.net, H.check_clock, H.grp = fake, net, lambda d: None, types.SimpleNamespace(getgrall=lambda: [])
H.look_up = lambda n, *a: {'domain': 'KESTREL', 'realm': 'kestrel.test', 'dc': 'eyrie.kestrel.test'}
JOIN = lambda: H.join({'domain': 'kestrel.test', 'user': 'Administrator', 'password': 'x', 'name': None, 'suffix': True})
LEAVE = lambda: H.leave({'workgroup': 'WORKGROUP'})


def fresh():
    shutil.rmtree(R, ignore_errors=True); MODE.clear()
    w('/etc/samba/smb.conf', '[global]\n   workgroup = WORKGROUP\n   server role = standalone server\n[data]\n   path = /x\n')
    w('/etc/nsswitch.conf', 'passwd:         files systemd\ngroup:          files systemd\nhosts: files dns\n')
    w('/etc/hostname', 'PC\n'); w('/etc/hosts', '127.0.0.1 localhost\n127.0.1.1 PC\n'); w('/var/lib/samba/private/secrets.tdb', 'LOCAL SECRET')
    for p in ('/var/lib/samba/x', '/etc/chrony/sources.d/x', '/etc/systemd/system/multi-user.target.wants/x', '/etc/systemd/resolved.conf.d/x', '/etc/polkit-1/rules.d/x', '/run/x',
              '/etc/systemd/system/sysinit.target.wants/paneless-domain-boot.service', '/usr/lib/x86_64-linux-gnu/security/pam_winbind.so',
              '/usr/share/pam-configs/winbind', '/usr/share/pam-configs/paneless-domain'): w(p, '')
    fake(['pam-auth-update']); os.makedirs(H.DIR)


def tree():
    out = {}
    for a, b, c in os.walk(R):
        out.update({os.path.join(a, f)[len(R):]: open(os.path.join(a, f)).read() for f in c if not os.path.join(a, f).startswith(R + '/run/')})
        if not b and not c: out[a[len(R):] + '/'] = ''
    return out


def child(fn, cut=None):
    sys.stdout.flush(); pid = os.fork()
    if pid == 0:
        STEP[:] = [0, cut]; null = os.open('/dev/null', os.O_WRONLY); os.dup2(null, 2)
        try: fn()
        except BaseException as e: open(BASE + '/said', 'w').write('%s %s' % (type(e).__name__, e)); os._exit(3)
        open(BASE + '/steps', 'w').write(str(STEP[0])); os._exit(0)
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])


differ = lambda a, b: sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def check(number, what, ok, more=''):
    print('%s  %-3s %s%s' % ('pass' if ok else 'FAIL', number, what, '' if ok else ': %s' % (more,)))
    if not ok: failed.append(number)


# ---------------------------------------------------------------- the power cut at every write
fresh(); clean = tree(); child(JOIN); n = int(open(BASE + '/steps').read()); joined, bad = tree(), []
for i in range(1, n + 1):
    fresh(); child(JOIN, i); r = child(H.boot); t = tree()
    if r or t not in (clean, joined): bad.append((i, r, differ(t, clean)[:3]))
check('1', 'joining cut at each of %d writes: member or as before' % n, not bad, bad[:4])
fresh(); child(JOIN); child(LEAVE); n = int(open(BASE + '/steps').read()); child(H.boot); left, bad = tree(), []
for i in range(1, n + 1):
    fresh(); child(JOIN); member = tree(); child(LEAVE, i); begun = os.path.exists(H.JOURNAL) or not os.path.exists(H.STATE); r = child(H.boot); t = tree()
    if r or t != (left if begun else member): bad.append((i, r, differ(t, left if begun else member)[:3]))
check('1', 'leaving cut at each of %d writes: left, or still a member if it had not begun' % n, not [b for b in bad if b[2] != [RESOLVED]], [b for b in bad if b[2] != [RESOLVED]][:4])
check('6', 'leaving cut at each write: the DNS suffix of the domain is gone', not [b for b in bad if RESOLVED in b[2]], [b for b in bad if RESOLVED in b[2]])
check('1', 'left: everything as before joining', left == clean, differ(left, clean))

# ---------------------------------------------------------------- 1: nothing that is missing keeps a computer in a domain
for what, do in (('smb.conf without a workgroup', lambda: w('/etc/samba/smb.conf', re.sub('(?m)^.*workgroup.*\n', '', get('/etc/samba/smb.conf')))),
                 ('smb.conf is gone', lambda: os.unlink(R + '/etc/samba/smb.conf')), ('Samba is gone', lambda: (shutil.rmtree(R + '/etc/samba'), shutil.rmtree(R + '/var/lib/samba'))),
                 ('a copy is missing in before/', lambda: [os.unlink(H.OLD + '/' + x) for x in os.listdir(H.OLD) if x != 'list.json']),
                 ('the name helper refuses', lambda: MODE.update(netid=1))):
    fresh(); child(JOIN); do(); r = child(LEAVE)
    check('1', 'leave: ' + what, r == 0 and not os.path.exists(H.STATE) and not os.path.exists(H.JOURNAL) and 'security = ads' not in get('/etc/samba/smb.conf') and 'pam_winbind' not in get('/etc/pam.d/common-auth'), open(BASE + '/said').read() if r else 'state')
OWN = 'auth x pam_unix.so\nset later by the owner (lockout policy)\n'
fresh(); child(JOIN); secrets = H.restore_files


def full(where, *a):
    if where == H.OLD: raise OSError(28, 'No space left on device')
    secrets(where, *a)


H.restore_files = full; r = child(LEAVE); w('/etc/pam.d/common-auth', OWN)
child(H.boot); kept = get('/etc/pam.d/common-auth') == OWN; H.restore_files = secrets; r2 = child(H.boot)
check('1', 'leave stopped by a full disk: logon rules set afterwards survive the next starts, and it ends', kept and get('/etc/pam.d/common-auth') == OWN and not r2 and not os.path.exists(H.STATE), (get('/etc/pam.d/common-auth'), r2))

# ---------------------------------------------------------------- 2: a second try after a helper that was stopped
fresh(); child(JOIN); n = int(open(BASE + '/steps').read()); bad = []
for i in range(1, n):
    fresh(); child(JOIN, i); was = os.path.exists(H.STATE); MODE['refuse'] = 1; child(JOIN); MODE.clear(); child(H.boot); t = tree()
    if t != (joined if was else clean): bad.append((i, differ(t, clean)[:3]))
check('2', 'second join (refused) after a helper killed at each of its writes: as before', not bad, bad[:3])
for i in range(n, 0, -1):                                                                # the last write before it counted as joined
    fresh(); child(JOIN, i)
    if os.path.exists(H.JOURNAL) and not os.path.exists(H.STATE): break
copies = lambda: {k: v for k, v in tree().items() if k.startswith('/var/lib/paneless/domain/undo/')}
keep, undo = copies(), H.undo_join
H.undo_join = lambda: (_ for _ in ()).throw(OSError(28, 'full')); r = child(JOIN); H.undo_join = undo
check('2', 'the first change cannot be undone now: the second is refused, its copies stay', r == 3 and keep and copies() == keep and not os.path.exists(H.STATE), (r, len(keep), differ(copies(), keep)[:3]))

# ---------------------------------------------------------------- 3: whose logon script
def says(*a, **k):
    argv = a[0]
    if '--dsgetdcname=kestrel.test' in argv: return '\\\\files.kestrel.test\n\\\\10.77.0.66\n1\n'          # what a member server put into DNS
    return MODE.get('ping', '') if '--ping-dc' in argv else ''


KD, plain = {'domain': 'KESTREL', 'realm': 'kestrel.test', 'name': 'PC'}, W.run
W.run = says; MODE['ping'] = 'checking the NETLOGON for domain[KESTREL] dc connection to "eyrie.kestrel.test" succeeded\n'
check('3', 'the controller is the other end of winbind\'s own channel', W.controller(KD) == 'eyrie.kestrel.test', W.controller(KD)); MODE.clear()
check('3', 'no channel: no controller, so no logon script', W.controller(KD) is None, W.controller(KD)); W.run = plain

# ---------------------------------------------------------------- 4: names of the domain in sudo
groups = {'sudo': (27, ['test']), 'users': (100, ['test'])}
ids = {'KESTREL\\adm%03d' % i: 1001000 + i for i in range(1, 201)}
def admin_groups():
    H.grp = NS(getgrgid=lambda g: NS(gr_name='KESTREL\\domain admins'), getgrall=lambda: [NS(gr_name=g, gr_gid=i, gr_mem=list(m)) for g, (i, m) in groups.items()])
    H.pwd = NS(getpwnam=lambda q: NS(pw_name=q, pw_uid=ids[q], pw_gid=1000512, pw_dir=R + '/home/x')); H.os.getgrouplist = lambda a, b: [1000512]
    W.member = lambda *a: KD; W.reachable = lambda *a: True; W.access = lambda: {'KESTREL\\domain admins': {'kind': 'group', 'groups': ['sudo', 'users']}}
    H.name_service = H.group_policy = lambda d: None
    H.machine = lambda argv, *a, **k: 'distinguishedName: CN=Domain Admins\n' if 'distinguishedName' in argv else ''.join('sAMAccountName: %s\n' % n.split('\\')[1] for n in ids)

    def run(argv, *a, **k):
        if argv[0] == 'gpasswd':
            m = groups[argv[3]][1]; m.append(argv[2]) if argv[1] == '-a' else m.remove(argv[2])
        return NS(returncode=0, stdout='', stderr='')
    H.run = run


def main(*argv):
    sys.argv = ['helper'] + list(argv); H.main()


def names():
    return [n for n in groups['sudo'][1] if '\\' in n]


def many():
    H.os.geteuid = lambda: 0; H.fcntl = types.SimpleNamespace(flock=lambda *a: None, LOCK_EX=2); admin_groups(); main('--policy'); a = len(names())
    for n in list(ids)[:12]: main('--token', n)
    b, last = len(names()), list(ids)[11] in names(); main('--policy'); c = len(names())
    w('/etc/samba/smb.conf', '[global]\n   winbind offline logon = yes\n'); w('/var/lib/paneless/domain/state.json', json.dumps(dict(KD, before={})))
    main('--boot'); e = len(names()); w('/etc/samba/smb.conf', '[global]\n   winbind offline logon = no\n'); main('--boot')
    open(BASE + '/said', 'w').write(json.dumps([a, b, last, c, e, len(names()), 'test' in groups['sudo'][1]]))


NS = types.SimpleNamespace; fresh(); r = child(many); got = json.loads(open(BASE + '/said').read()) if r == 0 else [open(BASE + '/said').read()]
check('4', '200 administrators in the domain, 12 logged on here: at most 10 in sudo, the last one among them, none at start without cached logons', got == [0, 10, True, 10, 10, 0, True], got)

script = TOP + 'libexec/paneless-domain-admins'; got = None
if os.path.exists(script):                                                              # the controller has just gone: winbind keeps everybody waiting who asks for a name of the domain
    w('/etc/group', 'root:x:0:\nsudo:x:27:test,KESTREL\\ann,KESTREL\\bob\nusers:x:100:eve\n'); w('/etc/passwd', 'root:x:0:0::/:/x\ntest:x:1000:1000::/:/x\neve:x:1001:1001::/:/x\nann:x:1002:1002::/:/x\n')
    t = open(script).read().replace("'/etc/", "'" + R + '/etc/'); slow = 'import pwd, time\npwd.getpwnam = lambda n: time.sleep(40)\n'
    quick = "import pwd, types\ndef f(n):\n    if n.endswith('bob'): raise KeyError\n    return types.SimpleNamespace(pw_uid=1001104)\npwd.getpwnam = f\n"
    at = time.monotonic(); a = real.run([sys.executable, '-I', '-c', slow + t]).stdout.split(); at = time.monotonic() - at; got = a, real.run([sys.executable, '-I', '-c', quick + t]).stdout.split(), at < 4
check('4', 'no controller: the password box waits 2 s at most, then names the administrators of this computer', got == (['1000'], ['1000', '1001104'], True), got)

# ---------------------------------------------------------------- 5: a short name
fresh(); r = child(lambda: H.join({'domain': 'KESTREL', 'user': 'Administrator', 'password': 'x', 'name': None, 'suffix': True}))
check('5', 'the helper joins only a full domain name', r == 3 and not os.path.exists(H.STATE), r)
seen = []
real_run, W.subprocess = W.subprocess, NS(run=lambda argv, **k: seen.append(argv), DEVNULL=None, TimeoutExpired=KeyError, CompletedProcess=None, PIPE=None); W.net(['join'], 'a', 'b'); W.subprocess = real_run
check('5', 'a password for the domain goes out with Kerberos or not at all', '--use-kerberos=required' in seen[0], seen)


class Any(types.ModuleType):
    def __getattr__(self, n): return Any(n)
    def __call__(self, *a, **k): return Any('x')
    def __or__(self, o): return self


def window(answer):
    """netid.py's join() with a domain that a stranger's DHCP server led to -> what the user sees, in that order"""
    events = []
    for n in ('gi', 'gi.repository', 'cplbase', 'w2kdlg'): sys.modules[n] = Any(n)
    N = types.ModuleType('netid'); path = TOP.replace('/domain/rootfs/usr/local/', '/cplreal/rootfs/usr/lib/paneless/cpl2/netid.py'); exec(compile(open(path).read(), path, 'exec'), N.__dict__)
    N.Gtk = Any('Gtk'); N.Gtk.ResponseType = NS(YES=1, NO=2); N.Gtk.MessageDialog = lambda **k: (events.append(k['text']), NS(set_default_response=lambda r: None, run=lambda: answer, destroy=lambda: None))[1]
    W.state = lambda: {}; W.look_up = lambda n: {'domain': 'KESTREL', 'realm': 'kestrel.evil.test', 'dc': 'trap.kestrel.evil.test'}; N.w2kdomain = W
    N.busy = lambda d, fn, *a: fn(*a); N.names = lambda: ('PC', ''); N.message = lambda *a, **k: None; N.fill = N.S = lambda *a: ''
    N.credentials = lambda *a: (events.append('password'), ('u', 'p'))[1]; N.domain_do = lambda d, **k: (events.append(k['domain']), {'ok': True})[1]
    N.join(NS(), 'KESTREL', 'PC', '', True); return events


state = W.state; yes, no = window(1), window(2); W.state = state
check('5', 'full name and controller are shown before the password is typed; No ends it', 'kestrel.evil.test' in yes[0] and 'trap.kestrel.evil.test' in yes[0] and yes[1:] == ['password', 'kestrel.evil.test'] and len(no) == 1, (yes, no))

# ---------------------------------------------------------------- 7: names that the domain sends
bad = []
for n in ('KESTREL\\x,ann', 'KESTREL\\x:0:ann', 'KESTREL\\a\nroot2:x:0:ann', 'KESTREL\\../ann', 'KESTREL\\..', 'KESTREL\\a/b', 'KESTREL\\a\x85b', 'KESTREL\\'):
    def gpasswd():
        H.pwd = NS(getpwnam=lambda q: NS(pw_name=q, pw_uid=1001200, pw_gid=1000513)); H.os.getgrouplist = lambda a, b: [1000513]
        H.grp = NS(getgrgid=lambda g: NS(gr_name='KESTREL\\domain users'), getgrall=lambda: [NS(gr_name=g, gr_gid=i, gr_mem=[]) for g, i in (('users', 100), ('plugdev', 46))])
        H.w2kdomain.access = lambda: {'KESTREL\\domain users': {'kind': 'group', 'groups': H.USERS}}
        calls.clear(); H.token(n)
        if any(c[0] == 'gpasswd' for c in calls): raise SystemExit(1)
    fresh()
    if child(gpasswd): bad.append(n)
check('7', 'no name with a comma, colon, slash, ".." or control character reaches gpasswd', not bad, bad)

# ---------------------------------------------------------------- 8: libpam-winbind removed while joined, and back
SO = R + '/usr/lib/x86_64-linux-gnu/security/pam_winbind.so'
fresh(); child(JOIN); os.unlink(SO); child(lambda: H.tidy(True)); off = 'pam_winbind' not in get('/etc/pam.d/common-auth'); open(SO, 'w').close(); child(lambda: H.tidy(True))
check('8', 'pam_winbind.so removed: the logon files stop naming it', off); check('8', 'installed again: the member logs on to the domain again', off and 'pam_winbind' in get('/etc/pam.d/common-auth'))
w('/etc/pam.d/common-auth', 'auth x pam_unix.so\nauth x pam_winbind.so krb5_auth\n'); child(lambda: H.tidy(True))
check('8', "the package's own profile, without pam_localuser in front, does not stay on", 'pam_localuser.so\nauth x pam_winbind.so' in get('/etc/pam.d/common-auth'))
shutil.rmtree(BASE); print('FAILED: ' + ' '.join(sorted(set(failed))) if failed else 'all passed'); sys.exit(bool(failed))
