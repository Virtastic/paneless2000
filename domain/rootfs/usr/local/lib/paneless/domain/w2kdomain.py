"""Membership of a Windows 2000 domain (Active Directory), as every window and command of ours sees it. Nothing here changes this computer;
that is done by /usr/local/libexec/paneless-domain-helper, which uses this file too.

A user of the domain is DOMAIN\\name here, also for the system itself (Samba's winbind with the separator "\\"). A user of this computer never has
a backslash in the name, so the two can never be mistaken for each other, even when both are called "ann"."""
import ctypes as C
import json
import os
import pwd
import re
import shutil
import socket
import subprocess
import tempfile
import time

STATE = '/var/lib/paneless/domain/state.json'
ACCESS = '/var/lib/paneless/domain/access.json'
POLICY, MESSAGE = '/var/lib/paneless/domain/policy.json', '/var/lib/paneless/domain/logon-message.json'
HELPER = '/usr/local/libexec/paneless-domain-helper'
FIRST_ID = 1000000                                              # numbers of domain users and groups begin here (idmap range in the helper)
ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C.UTF-8'}


def possible():
    """the parts that a member of a domain needs are installed"""
    return all(os.path.exists(p) for p in (HELPER, '/usr/sbin/winbindd', '/usr/bin/net'))


def _json(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def boot_id():
    try:
        with open('/proc/sys/kernel/random/boot_id') as f:
            return f.read().strip()
    except OSError:
        return ''


def state():
    """{'domain': 'KESTREL', 'realm': 'kestrel.test', ...} of the domain that this computer was joined to, {} in a workgroup"""
    d = _json(STATE)
    return d if d.get('domain') and d.get('realm') else {}


def member():
    """the same, but only once the computer was restarted after joining: before that nobody can log on to the domain"""
    d = state()
    return d if d and d.get('boot') != boot_id() else {}


def access():
    """{'KESTREL\\\\ann': {'kind': 'user', 'id': 1001104, 'groups': ['sudo', ...]}, ...}: what the administrator gave to accounts of the domain"""
    return _json(ACCESS).get('accounts', {})


def policy():
    """what the group policy of the domain asks of this computer, as far as it is supported (paneless-domain-helper --policy)"""
    return _json(POLICY) if member() else {}


def computer():
    return socket.gethostname().split('.')[0].upper()


LOOKUP = 8                                                      # seconds for the question who somebody is


def run(argv, seconds=10):
    """what the command prints, '' if it fails or does not end in time"""
    try:
        p = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, env=ENV, timeout=seconds)
        return p.stdout if p.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return ''


def domains(seconds=5):
    """the domain of this computer first, then those it trusts, in order"""
    d = member()
    if not d:
        return []
    own, more = d['domain'], []
    for line in run(['wbinfo', '-m', '--verbose'], seconds).splitlines()[1:]:
        # columns: Domain Name, DNS Domain, Trust Type (Workstation = this one, Local = this computer), ...
        w = line.split()
        if w and w[0].upper() not in (own.upper(), computer(), 'BUILTIN') and 'Local' not in w[1:4]:
            more.append(w[0].upper())
    return [own] + sorted(set(more))


def split(name):
    """'KESTREL\\\\ann' -> ('KESTREL', 'ann'); 'ann' -> ('', 'ann')"""
    dom, back, user = name.rpartition('\\')
    return (dom, user) if back else ('', name)


def is_domain(name):
    return '\\' in name


def absent(name):
    """True: nobody can say who this is, because no domain controller answers and the account was never here. winbind takes a minute for each
    question about such a name, and LightDM asks several: the logon box would stay grey for minutes, also for the accounts of this computer."""
    began = time.monotonic()
    if run(['getent', 'passwd', '--', name], LOOKUP) or time.monotonic() - began < LOOKUP - 1:
        return False                                             # known, or answered: no such name
    dom, user = split(name)
    return not (dom and os.path.isdir('/home/%s.%s' % (user, dom))) and not reachable()


def folded(name):
    """how winbind writes an account: the domain in capitals, the name in small letters"""
    dom, user = split(name)
    return '%s\\%s' % (dom.upper(), user.lower()) if dom else name


def account(text, dom=''):
    """What was typed into a "User name" box and chosen in the domain box -> the system's name of the account.
    user@domain and DOMAIN\\user say themselves which domain they mean, as in Windows."""
    text = text.strip()
    d = state()
    if '\\' in text:
        dom, _, text = text.partition('\\')
    elif '@' in text and d:
        name, _, realm = text.rpartition('@')
        if realm.lower() == d['realm'].lower() or realm.upper() == d['domain']:
            return folded('%s\\%s' % (d['domain'], name))
        return run(['getent', 'passwd', '--', text], LOOKUP).partition(':')[0] or text     # a domain that ours trusts, or a principal name of its own
    if d and dom.lower() == d['realm'].lower():
        dom = d['domain']
    if not dom or dom in ('.', 'LOCALHOST') or dom.upper() == computer():
        return text
    return folded('%s\\%s' % (dom, text))


def shown(name):
    """for sentences such as "Only KESTREL\\\\ann can unlock this computer" -> (domain or computer, user)"""
    dom, user = split(name)
    return dom or computer(), user


def me():
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        return os.environ.get('USER', '')


def logged_on_domain():
    """%USERDOMAIN%"""
    return shown(me())[0]


def profiles():
    """the accounts of the domain that have a folder in C:\\home, as pwd entries; the others are none of this computer's business"""
    out = []
    if member():
        for f in os.scandir('/home'):
            try:
                if '.' in f.name and f.is_dir(follow_symlinks=False) and f.stat(follow_symlinks=False).st_uid >= FIRST_ID:
                    p = pwd.getpwuid(f.stat(follow_symlinks=False).st_uid)
                    if p.pw_dir == f.path:
                        out.append(p)
            except (OSError, KeyError):
                pass
    return out


# --------------------------------------------------------------- questions to the domain, for the lists of users and groups
def _listing(kind, dom, seconds):
    out = []
    for line in run(['wbinfo', '-u' if kind == 'user' else '-g', '--domain=' + dom], seconds).splitlines():
        if '\\' in line and line.count('\\') == 1 and not re.search(r'[\x00-\x1f]', line):
            out.append(line)
    return sorted(out, key=str.lower)


def users(dom, seconds=20):
    return _listing('user', dom, seconds)


def groups(dom, seconds=20):
    return _listing('group', dom, seconds)


def sid(name):
    """-> (SID, 'user' | 'group') of an account of the domain, or None"""
    m = re.match(r'(S-1-[\d-]+) SID_(USER|DOM_GROUP|ALIAS|DOMAIN_LOCAL_GROUP|WKN_GROUP)\b', run(['wbinfo', '-n', name], 10))
    return (m.group(1), 'user' if m.group(2) == 'USER' else 'group') if m else None


def reachable(seconds=6):
    """True if a domain controller answers now"""
    return bool(run(['wbinfo', '--ping-dc'], seconds))


class _Error(C.Structure):
    _fields_ = [('nt_status', C.c_uint32), ('nt_string', C.c_char_p), ('pam_error', C.c_int32), ('display_string', C.c_char_p), ('authoritative', C.c_uint8)]


def ticket():
    """the user's Kerberos ticket (a file), None after a logon with cached information and for users of this computer"""
    path = os.environ.get('KRB5CCNAME', '').removeprefix('FILE:')
    try:
        return path if os.stat(path).st_uid == os.getuid() else None
    except OSError:
        return None


def samba(argv, tkt, seconds):
    """one of Samba's programs with the user's ticket. It must not ask for a password, so it gets no terminal. Every packet is signed with a key
    that only the computer of that name in the domain can have: nobody on the way can change what it says. That says nothing about WHICH
    computer of the domain it is; what only a controller may say is asked of the one that controller() names."""
    try:
        return subprocess.run(argv[:1] + ['--use-krb5-ccache=' + tkt, '--use-kerberos=required', '--client-protection=sign'] + argv[1:], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, errors='replace', env=dict(os.environ, LC_ALL='C.UTF-8'), timeout=seconds, start_new_session=True)
    except (OSError, subprocess.SubprocessError):
        return None


def controller(d):
    """The full name of the domain controller that winbind talks to, None without one. Not what DNS or a broadcast names: any computer with an
    account in the domain could stand there and still have a valid ticket. winbind's own channel (NETLOGON) is opened with the password of this
    computer, which only a controller knows, so the name of its other end is one."""
    m = re.search(r'^checking the NETLOGON for domain\[([^\]]*)\] dc connection to "([A-Za-z0-9.-]+)" succeeded$', run(['wbinfo', '--ping-dc'], 8).strip())
    return m.group(2).lower() if m and m.group(1).upper() == d['domain'] and m.group(2).lower().endswith('.' + d['realm'].lower()) else None


def quoted(value):
    """for a search in the directory (RFC 4515)"""
    return re.sub(r'[\\*()\x00]', lambda m: '\\%02x' % ord(m.group(0)), value)


def directory(what, wanted, dc=None, seconds=20):
    """search the directory with the user's ticket -> [{attribute: [values]}, ...]; Fault 5 without a ticket, 1355 without a controller"""
    d, tkt = member(), ticket()
    if not tkt:
        raise Fault(5)
    dc = dc or controller(d)
    p = samba(['net', 'ads', 'search', '-S', dc, what] + list(wanted), tkt, seconds) if dc else None
    if p is None:
        raise Fault(1355)
    if p.returncode:
        raise fault(p)
    names, out, now = {w.lower(): w for w in wanted}, [], {}
    for line in p.stdout.splitlines()[1:] + ['']:
        k, colon, v = line.partition(': ')
        if colon and k.lower() in names:
            now.setdefault(names[k.lower()], []).append(v.strip())
        elif not line.strip() and now:
            out.append(now)
            now = {}
    return out


def reason(name, password):
    """Why the domain does not let somebody in: the NTSTATUS that winbind gives (0 = it does), None without an answer. The network answers, so
    not in the thread that paints."""
    class Response(C.Structure):
        _fields_ = [('challenge', C.c_uint8 * 8), ('nt_length', C.c_uint32), ('nt_data', C.c_void_p), ('lm_length', C.c_uint32), ('lm_data', C.c_void_p)]

    class Password(C.Union):
        _fields_ = [('plaintext', C.c_char_p), ('hash', C.c_uint8 * 32), ('response', Response)]

    class Params(C.Structure):
        _fields_ = [('account_name', C.c_char_p), ('domain_name', C.c_char_p), ('workstation_name', C.c_char_p), ('flags', C.c_uint32),
                    ('parameter_control', C.c_uint32), ('level', C.c_int), ('password', Password)]

    try:
        lib = C.CDLL('libwbclient.so.0')
        dom, user = split(name)
        p, info, error = Params(), C.c_void_p(), C.POINTER(_Error)()
        p.account_name, p.domain_name, p.level = user.encode(), dom.encode(), 1
        p.password.plaintext = password.encode()
        got = lib.wbcAuthenticateUserEx(C.byref(p), C.byref(info), C.byref(error))
        return error.contents.nt_status if error else 0 if got == 0 else None
    except (OSError, AttributeError, UnicodeEncodeError):
        return None


LOGON = {n: 'Logon failure: ' + t for n, t in {                 # why "Run As Other User" could not log on (kernel32.dll)
    0xC000006E: 'user account restriction.', 0xC0000071: 'the specified account password has expired.', 0xC0000072: 'account currently disabled.',
    0xC000006F: 'account logon time restriction violation.', 0xC0000070: 'user not allowed to log on to this computer.'}.items()}
LOGON.update({0xC0000193: "The user's account has expired.", 0xC0000224: "The user's password must be changed before logging on the first time.",
              0xC0000234: 'The referenced account is currently locked out and may not be logged on to.',
              0xC000005E: 'There are currently no logon servers available to service the logon request.'})


def sentence(said):
    """Winlogon's words when the domain did not take a new password, from what pam_winbind wrote; None: it was something else"""
    m = re.search(r'must be at least (\d+) characters; cannot repeat any of your previous (\d+) passwords(; must contain capitals)?', said)
    if m:
        return _rules(int(m.group(1)), int(m.group(2)), m.group(3))
    if re.search(r'recently changed and cannot be changed again', said):
        return TOO_SOON
    return AWAY_CHANGE % state().get('domain', '') if re.search(r'(?i)no (primary )?domain controllers? (found|available)|no logon servers', said) else None


def _rules(shortest, history, mixed):                           # msgina.dll 1824, 1513
    if mixed:
        return ('Your password must be at least %d characters; cannot repeat any of your previous %d passwords; must contain capitals, '
                'numerals or punctuation; and cannot contain your account or full name.  Please type a different password.' % (shortest, history))
    return 'Your password must be at least %d characters and cannot repeat any of your previous %d passwords.  Please type a different password.' % (shortest, history)


TOO_SOON = 'The password on this account cannot be changed at this time.'                                      # 1521
AWAY_CHANGE = 'The system cannot change your password now because the domain %s is not available.'             # 1516


def change_password(name, old, new):
    """The user changes the password of an account of the domain; nobody's rights are needed but the old password.
    -> ('ok' | 'badold' | 'says:' + Winlogon's sentence, Samba's words)"""
    class Word(C.Union):
        _fields_ = [('plaintext', C.c_char_p), ('room', C.c_uint64 * 4)]

    class Params(C.Structure):
        _fields_ = [('account_name', C.c_char_p), ('domain_name', C.c_char_p), ('flags', C.c_uint32), ('level', C.c_int), ('old', Word), ('new', Word)]

    class Policy(C.Structure):
        _fields_ = [('shortest', C.c_uint32), ('history', C.c_uint32), ('properties', C.c_uint32), ('expire', C.c_uint64), ('min_age', C.c_uint64)]
    dom = split(name)[0]
    p, error, why, policy = Params(), C.POINTER(_Error)(), C.c_int(0), C.POINTER(Policy)()
    p.account_name, p.domain_name, p.level = name.encode(), dom.encode(), 1             # winbindd reads only the first of the two
    p.old.plaintext, p.new.plaintext = old.encode(), new.encode()
    got = C.CDLL('libwbclient.so.0').wbcChangeUserPasswordEx(C.byref(p), C.byref(error), C.byref(why), C.byref(policy))
    if got == 0:
        return 'ok', ''
    status, said = (error.contents.nt_status, (error.contents.nt_string or b'').decode()) if error else (0, '')
    said = '%s %d' % (said, why.value)
    if status in (0xC000006A, 0xC000006D, 0xC0000064):          # wrong password, logon failure, no such user
        return 'badold', said
    if status == 0xC000006C and policy:
        o = policy.contents
        return 'says:' + (TOO_SOON if why.value == 0 and o.min_age else _rules(o.shortest, o.history, o.properties & 1)), said
    if status in (0xC000005E, 0xC0000233, 0xC00000CB):          # no controller
        return 'says:' + AWAY_CHANGE % dom, said
    return {0xC0000022: 'says:You do not have permission to change your password.',
            0xC0000234: 'says:Unable to log you on because your account has been locked out, please contact your administrator.',
            0xC0000072: 'says:Your account has been disabled.  Please see your system administrator.'}.get(status, 'failed'), said


# --------------------------------------------------------------- talking to a domain with somebody's name and password
LABEL = r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?'
ERRORS = {                                                      # kernel32.dll, netmsg.dll
    5: 'Access is denied.',
    53: 'The network path was not found.',
    1210: 'The format of the specified computer name is invalid.',
    1317: 'The specified user does not exist.',
    1319: 'The specified group does not exist.',
    1326: 'Logon failure: unknown user name or bad password.',
    1327: 'Logon failure: user account restriction.',
    1330: 'Logon failure: the specified account password has expired.',
    1331: 'Logon failure: account currently disabled.',
    1376: 'The specified local group does not exist.',
    1355: 'The specified domain either does not exist or could not be contacted.',
    1398: 'There is a time difference between the client and server.',
    1789: 'The trust relationship between this workstation and the primary domain failed.',
    1793: "The user's account has expired.",
    1907: "The user's password must be changed before logging on the first time.",
    1909: 'The referenced account is currently locked out and may not be logged on to.',
    2202: 'The specified username is invalid.',
    2692: 'This machine is not currently joined to a domain.',
    8557: ('Your computer could not be joined to the domain. You have exceeded the maximum number of computer accounts you are allowed to create '
           'in this domain. Contact your system administrator to have this limit reset or increased.')}


class Fault(Exception):
    """error: number of the Windows error; text: what Samba said"""
    def __init__(self, error, text=''):
        super().__init__(ERRORS.get(error, ERRORS[5]))
        self.error, self.text = error, text


SAID = ((r'clock skew|KRB5KRB_AP_ERR_SKEW|TIME_DIFFERENCE_AT_DC', 1398),
        (r'password.{0,20}(must|has to) (be )?change|PASSWORD_MUST_CHANGE', 1907),
        (r'password (has )?expired|PASSWORD_EXPIRED', 1330),
        (r'ACCOUNT_EXPIRED|account has expired', 1793),
        (r'currently disabled|account (is )?disabled|ACCOUNT_DISABLED', 1331),
        (r'locked out|ACCOUNT_LOCKED_OUT|credentials have been revoked', 1909),
        (r'quota|MACHINE_ACCOUNT_QUOTA|maximum number of (computer )?accounts', 8557),
        (r'logon.failure|LOGON_FAILURE|Preauthentication failed|invalid credentials|WRONG_PASSWORD|NO_SUCH_USER|not found in kerberos database|username or auth', 1326),
        (r'access.?denied|insufficient (access|rights)|access rights|ACCESS_DENIED|constraint violation', 5),
        (r'no logon servers|NO_LOGON_SERVERS|DOMAIN_CONTROLLER_NOT_FOUND|failed to find DC|cannot find KDC|unable to reach|timeout|IO_TIMEOUT|unreachable|refused', 1355))


def fault(r, standard=5):
    """Samba's words -> the number of the Windows error"""
    text = (r.stderr + r.stdout).strip()
    return Fault(next((n for pattern, n in SAID if re.search(pattern, text, re.I)), standard), text[-600:])


def net(args, user, password, seconds=90):
    """net ads ..., with the password in memory only: a file that never had a name, readable by this process and its child. Kerberos or nothing:
    the older ways to log on would hand something to a server that has not shown that it belongs to the domain."""
    fd = os.memfd_create('pw', 0)
    try:
        os.write(fd, password.encode() + b'\n')
        return subprocess.run(['net', 'ads'] + args + ['--use-kerberos=required', '-U', user], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace',
                              env=dict(ENV, LC_ALL='C', PASSWD_FILE='/proc/self/fd/%d' % fd), pass_fds=(fd,), timeout=seconds)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, '', 'NT_STATUS_IO_TIMEOUT')
    finally:
        os.close(fd)


def look_up(name):
    """a domain controller for the name that was typed -> {'domain', 'realm', 'dc'}. A short name is tried in the DNS domains this computer
    searches, then on the network by broadcast."""
    name, tries = name.strip().strip('.'), [name]
    if '.' not in name:
        try:
            with open('/etc/resolv.conf') as f:
                found = [s for line in re.findall(r'(?m)^search[ \t]+(.*)$', f.read()) for s in line.split() if s != '.']
        except OSError:
            found = []
        tries = ['%s.%s' % (name, s) for s in found] + [s for s in found if '.' in s.strip('.')] + [name]
        m = re.search(r'(?m)^(\d+(?:\.\d+){3}) %s<1c>' % re.escape(name.upper()), run(['nmblookup', '--option=disable netbios=no', name.upper() + '#1C'], 15))
        tries += [m.group(1)] if m else []
    for t in tries:
        text = run(['net', 'ads', 'lookup', '-S', t], 25)

        def get(k):
            m = re.search(r'(?m)^%s:[ \t]*(\S+)' % re.escape(k), text)
            return m.group(1) if m else ''
        d = {'domain': get('Pre-Win2k Domain').upper(), 'realm': get('Domain').lower(), 'dc': get('Domain Controller').lower()}
        if re.fullmatch(r'%s(\.%s)+' % (LABEL, LABEL), d['realm']) and re.fullmatch(r'[A-Z0-9][A-Z0-9!@#$^&()_.{}~-]{0,14}', d['domain']) \
                and re.fullmatch(r'%s(\.%s)*' % (LABEL, LABEL), d['dc']) and (name.lower() == d['realm'] or name.upper() == d['domain']):
            return d
    raise Fault(1355)


def check_clock(d):
    m = re.search(r'(?m)^Server time offset:[ \t]*(-?\d+)', run(['net', 'ads', 'info', '-S', d['dc']], 30))
    if m and abs(int(m.group(1))) > 290:                        # Kerberos allows five minutes
        raise Fault(1398, m.group(1))


def who(user, d):
    """what was typed as the account -> user@REALM of the domain it says, else of the one that is joined"""
    if not user or re.search(r'[\x00-\x1f\x7f%]|^-', user):            # Samba would read the part after a % as the password
        raise Fault(2202)
    if '\\' in user:
        dom, _, user = user.partition('\\')
        if dom.upper() not in (d['domain'], d['realm'].upper()):
            return '%s\\%s' % (dom, user)
    return user if '@' in user else '%s@%s' % (user, d['realm'].upper())


def ask(domain, user, password, accounts=()):
    """The wizard's question before anything is changed: is the password right, and which of these accounts does the domain know?
    -> {'domain', 'realm', 'dc', 'known': [...]}; Fault otherwise. No rights needed: Samba works in a folder of its own."""
    d = look_up(domain)
    check_clock(d)
    own = tempfile.mkdtemp(prefix='paneless-domain-', dir=os.environ.get('XDG_RUNTIME_DIR') or None)
    try:
        with open(own + '/smb.conf', 'w') as f:
            f.write('[global]\nworkgroup = %s\nrealm = %s\nsecurity = ads\nlog file = /dev/null\n' % (d['domain'], d['realm'].upper()))
            f.write(''.join('%s = %s\n' % (k, own) for k in ('private dir', 'lock directory', 'state directory', 'cache directory', 'pid directory')))
        ask = lambda n: net(['search', '(sAMAccountName=%s)' % re.sub(r'[\\*()\x00]', lambda m: '\\%02x' % ord(m.group(0)), n), 'sAMAccountName', '-S', d['dc'],
                             '-s', own + '/smb.conf'], who(user, d), password)
        known = []
        for n in accounts or ('Administrators',):
            p = ask(n)
            if p.returncode:
                raise fault(p, 1326)
            if re.search(r'(?mi)^sAMAccountName:', p.stdout):
                known.append(n)
        return dict(d, known=known)
    finally:
        shutil.rmtree(own, ignore_errors=True)
