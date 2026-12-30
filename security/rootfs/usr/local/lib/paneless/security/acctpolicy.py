#!/usr/bin/python3 -I
"""Account policies of this computer: Password Policy and Account Lockout Policy of Local Security Policy, `net accounts`, and the
texts with which every place that takes a new password refuses one.

Nothing is kept in a file of our own: read() asks the files the system itself obeys.
  history             pam_pwhistory    /etc/paneless/password-history.conf
  min_len, complex    pam_pwquality    /etc/security/pwquality.conf.d/90-paneless.conf
  max_age, min_age, warn               /etc/login.defs (new accounts) and /etc/shadow (every account there is)
  threshold, duration, reset           pam_faillock     /etc/paneless/lockout.conf
The modules come into /etc/pam.d only through pam-auth-update and our own profiles (/usr/share/pam-configs/paneless-*), all of them off
until a policy needs them: with every policy at its standard the files are Ubuntu's own, letter for letter.

As root (paneless-lusrmgr-helper, after the password question) change() writes.  What is wanted is noted first (PENDING): after a power
failure in the middle `acctpolicy.py finish` completes it at the next start, before the logon screen; `acctpolicy.py check` runs after
every change of the installed packages and takes a rule away whose module is gone, so that nobody is kept out.

Who may never be kept out: a lockout is kept in /run and ends with a restart; root (Safe Mode, the recovery console) is never locked;
an administrator is let in again after 30 minutes even if the lockout has no end; an account that cannot change its password does not
expire.
"""
import contextlib
import fcntl
import json
import os
import pwd
import re
import struct
import subprocess
import sys
import time

PAM, DEFS, PROFILES = '/etc/pam.d/', '/etc/login.defs', '/usr/share/pam-configs/'
QUALITY, HISTORY, LOCKOUT = '/etc/security/pwquality.conf.d/90-paneless.conf', '/etc/paneless/password-history.conf', '/etc/paneless/lockout.conf'
PENDING, TALLY = '/etc/paneless/account-policy.pending', '/run/faillock/'
MODULES = '/usr/lib/x86_64-linux-gnu/security/'
LOCK_PROFILES = ('paneless-lockout-check', 'paneless-lockout-count', 'paneless-lockout-reset')
SHORTEST = 6             # the system itself never takes a shorter password from a user (pam_unix), whatever the policy says
FOREVER = 99999          # days: login.defs' own word for "never"
ADMIN_END = 1800         # seconds after which an administrator is let in again when a lockout has no end
# policy: (lowest, highest, value in a fresh system).  lowest and highest are the original's, except min_len (0 there)
RANGE = {'history': (0, 24, 0), 'max_age': (0, 999, 0), 'min_age': (0, 998, 0), 'min_len': (SHORTEST, 14, SHORTEST), 'complex': (0, 1, 0),
         'threshold': (0, 999, 0), 'duration': (0, 99999, 0), 'reset': (1, 99999, 1), 'warn': (0, 999, 7)}
# netmsg.dll 2245 and 2246, msgina.dll 1511, 1513, 1824, 1510, 1584, 1603
REFUSED = ('The password does not meet the password policy requirements. Check the minimum password length, password complexity and '
           'password history requirements.')
TOO_NEW = 'The password of this user is too recent to change.'
TOO_NEW_DAYS = 'Your password is %d days old, but it must be %d days old before it can be changed.'
NEEDS = 'Your password must be at least %d characters and cannot repeat any of your previous %d passwords.  Please type a different password.'
NEEDS_MORE = ('Your password must be at least %d characters; cannot repeat any of your previous %d passwords; must contain capitals, numerals or '
              'punctuation; and cannot contain your account or full name.  Please type a different password.')
NO_CHANGE = 'You do not have permission to change your password.'
EXPIRED = 'Your account has expired.  Please see your system administrator.'
TIMES = 'Your account has time restrictions that prevent you from logging on at this time.  Please try again later.'       # logonhours.py
NOT_HERE = 'The local policy of this system does not permit you to logon interactively.'
LOCKED_OUT = 'Unable to log you on because your account has been locked out, please contact your administrator.'


# ---------------------------------------------------------------- reading (needs no rights)
def text(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def pam_has(service, module):
    return re.search(r'^[^#\n]*\b' + re.escape(module) + r'\b', text(PAM + service), re.M) is not None


def conf(path):
    return {k: int(v) for k, v in re.findall(r'^\s*(\w+)\s*=\s*(\d+)\s*$', text(path), re.M)}


def defs(key, default):
    m = re.findall(r'^%s\s+(-?\d+)' % key, text(DEFS), re.M)
    return int(m[-1]) if m else default


def read():
    """What applies now.  duration and reset are None while accounts are not locked out"""
    q = conf(QUALITY) if pam_has('common-password', 'pam_pwquality.so') else None
    h = conf(HISTORY) if pam_has('common-password', 'pam_pwhistory.so') else None
    f = conf(LOCKOUT) if pam_has('common-auth', 'pam_faillock.so') else None
    top = defs('PASS_MAX_DAYS', FOREVER)
    out = {'history': (h or {}).get('remember', 0), 'max_age': 0 if top < 0 or top > 9999 else top, 'min_age': max(0, defs('PASS_MIN_DAYS', 0)),
           'min_len': max(SHORTEST, (q or {}).get('minlen', SHORTEST)), 'complex': int((q or {}).get('minclass', 0) >= 3),
           'warn': max(0, defs('PASS_WARN_AGE', 7)), 'threshold': (f or {}).get('deny', 0), 'duration': None, 'reset': None}
    if out['threshold']:
        out['duration'], out['reset'] = f.get('unlock_time', 600) // 60, max(1, f.get('fail_interval', 900) // 60)
    return out


def refusal():
    """What Winlogon says when it does not take a new password"""
    p = read()
    return (NEEDS_MORE if p['complex'] else NEEDS) % (p['min_len'], p['history'])


def ages(user=None):
    """(days since the last change or None, days before a change is allowed, days until it must be changed or None) of one's own account"""
    try:
        out = subprocess.run(['chage', '-i', '-l'] + ([user] if user else [pwd.getpwuid(os.getuid()).pw_name]), capture_output=True, text=True, timeout=5,
                             env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'}).stdout
    except (OSError, subprocess.SubprocessError):
        return None, 0, None
    lines = [l.partition(':')[2].strip() for l in out.splitlines()]
    if len(lines) < 7:
        return None, 0, None

    def days(d):
        try:
            return (time.mktime(time.strptime(d, '%Y-%m-%d')) - time.mktime(time.localtime()[:3] + (0,) * 6)) / 86400
        except (ValueError, OverflowError):
            return None
    last, end = days(lines[0]), days(lines[1])
    return None if last is None else max(0, round(-last)), max(0, int(lines[4]) if lines[4].isdigit() else 0), None if end is None else round(end)


def too_new(user=None):
    """The text when one's own password may not be changed yet, None when it may"""
    age, least, _end = ages(user)
    if least >= FOREVER:
        return NO_CHANGE
    return TOO_NEW_DAYS % (age, least) if age is not None and age < least else None


def why_not(system_text):
    """Our text for what chpasswd or passwd (LC_ALL=C) wrote when the rules refused a password, None for anything else"""
    t = system_text.lower()
    if 'wait longer' in t:
        return TOO_NEW
    return REFUSED if re.search(r'bad password|already used|longer password|too short|too simple|too similar|palindrome|unchanged|is the same', t) else None


def logon_refused(messages):
    """What Winlogon says about a refused logon, from what PAM said; None: the usual words about name and password"""
    t = ' '.join(m for m in messages or () if m).lower()
    if 'account is locked' in t:
        return LOCKED_OUT
    if 'account has expired' in t:
        return EXPIRED
    if 'time restrictions' in t:
        return TIMES
    if 'local policy of this system' in t:                          # User Rights Assignment (secrights.py)
        return NOT_HERE
    return NO_CHANGE if 'wait longer' in t else None


def locked_out(user, now=None):
    """True or False, None when this user may not know.  Counted as pam_faillock counts it"""
    if not read()['threshold']:
        return False
    c = conf(LOCKOUT)
    try:
        with open(os.path.join(TALLY, user), 'rb') as f:
            b = f.read(65536)
    except FileNotFoundError:
        return False if os.path.isdir(TALLY) or not os.path.exists(TALLY) else None
    except OSError:
        return None
    times = [t for _s, _r, status, t in struct.iter_unpack('<52sHHQ', b[:len(b) // 64 * 64]) if status & 1]
    if not times:
        return False
    end, last = c.get('unlock_time', 600), max(times)
    if not end and is_admin(user):
        end = ADMIN_END
    if sum(last - t < c.get('fail_interval', 900) for t in times) < c['deny']:
        return False
    return not end or last + end >= (now or time.time())


def is_admin(user):
    import grp
    try:
        g = grp.getgrnam('sudo')
        return user in g.gr_mem or pwd.getpwnam(user).pw_gid == g.gr_gid
    except KeyError:
        return False


def suggest(now, key, value):
    """The other policies that have to change with this one, as {policy: value} ("Suggested Value Changes")"""
    out = {}
    if key == 'threshold' and value and not now['threshold']:
        out = {'duration': 30, 'reset': 30}
    elif key == 'threshold' and not value:
        out = {'duration': None, 'reset': None} if now['threshold'] else {}
    elif key in ('duration', 'reset') and value is not None and not now['threshold']:
        out = {'threshold': 5, 'reset' if key == 'duration' else 'duration': 30}
        if key == 'duration' and 0 < value < 30 or key == 'reset' and value > 30:
            out['reset' if key == 'duration' else 'duration'] = value
    elif key == 'duration' and value and now['reset'] > value:
        out = {'reset': value}
    elif key == 'reset' and now['duration'] and value > now['duration']:
        out = {'duration': value}
    elif key == 'max_age' and value and now['min_age'] >= value:
        out = {'min_age': value - 1}
    elif key == 'min_age' and now['max_age'] and value >= now['max_age']:
        out = {'max_age': value + 1}
    return out


# ---------------------------------------------------------------- writing (root)
class Refused(Exception):
    pass


ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C.UTF-8', 'DEBIAN_FRONTEND': 'noninteractive', 'HOME': '/root'}


def run(*argv):
    p = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, env=ENV)
    return p.returncode, (p.stdout + p.stderr).strip()


def write(path, data, mode=0o644):
    """The whole file at once: after a power failure there is the old one or the new one"""
    if text(path) == data and os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    tmp = path + '.paneless-new'
    if os.path.lexists(tmp):
        os.unlink(tmp)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(data)
        f.flush()
        os.fchmod(f.fileno(), mode)
        os.fsync(f.fileno())
    os.replace(tmp, path)
    sync_folder(path)


def sync_folder(path):
    fd = os.open(os.path.dirname(path), os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)


def checked(new):
    """The complete set of policies, or Refused.  Never a set that keeps everybody out"""
    p = read()
    for k, v in new.items():
        if k not in RANGE or v is not None and (isinstance(v, bool) or not isinstance(v, int) or not RANGE[k][0] <= v <= RANGE[k][1]) \
                or v is None and k not in ('duration', 'reset'):
            raise Refused('Invalid value.')
        p[k] = v
    if not p['threshold']:
        p['duration'] = p['reset'] = None
    elif p['duration'] is None or p['reset'] is None or p['duration'] and p['reset'] > p['duration']:
        raise Refused('Invalid value.')
    if p['max_age'] and p['min_age'] >= p['max_age']:
        raise Refused('Invalid value.')
    return p


def wanted_profiles(p):
    return {'paneless-password-quality': bool(p['complex'] or p['min_len'] > SHORTEST), 'paneless-password-history': bool(p['history']),
            **{n: bool(p['threshold']) for n in LOCK_PROFILES}}


def in_use():
    """The profiles of ours whose lines are in /etc/pam.d"""
    auth, pw = text(PAM + 'common-auth'), text(PAM + 'common-password')
    return {'paneless-password-quality': 'pam_pwquality.so enforce_for_root' in pw, 'paneless-password-history': HISTORY in pw,
            'paneless-lockout-check': 'preauth conf=' + LOCKOUT in auth, 'paneless-lockout-count': 'authfail conf=' + LOCKOUT in auth,
            'paneless-lockout-reset': 'authsucc conf=' + LOCKOUT in auth}


def sound(service):
    """True if the file is one that lets people in: the password itself is asked, every module exists, every jump ends in the file"""
    lines = [l for l in text(PAM + service).splitlines() if l.strip() and not l.lstrip().startswith('#')]
    unix = False
    for i, l in enumerate(lines):
        m = re.match(r'(\w+)\s+(\[[^]]*\]|\w+)\s+(\S+\.so)\b', l)
        if not m:
            return False
        if not os.path.exists(MODULES + m[3]):
            return False
        if any(i + int(n) >= len(lines) for n in re.findall(r'=(\d+)', m[2])):
            return False
        if m[3] == 'pam_unix.so':
            j = re.search(r'success=(\d+)', m[2])
            after = lines[i + int(j[1]) + 1] if j else ''
            unix = 'pam_permit.so' in after and 'pam_deny.so' in lines[i + int(j[1])]
    return unix


def clean():
    """True if pam-auth-update would work: nobody has changed these files by hand"""
    return 'Local modifications' not in run('pam-auth-update', '--package')[1]


def pam(want):
    """Switch our profiles, then look at what came out; what was there before comes back if it is not sound"""
    now = in_use()
    on, off = [n for n, v in want.items() if v and not now[n]], [n for n, v in want.items() if not v and now[n]]
    if not on and not off:
        return
    kept = {s: text(PAM + s) for s in ('common-auth', 'common-password')}
    args = (['--enable'] + on if on else []) + (['--disable'] + off if off else [])
    if 'Local modifications' in run('pam-auth-update', *args)[1]:
        run('pam-auth-update', '--force', *args)                    # only after our own power failure: change() asks clean() first
    if in_use() != want or not all(sound(s) for s in kept):
        for s, t in kept.items():
            write(PAM + s, t)
        run('pam-auth-update', '--force', *(['--disable'] + on if on else []), *(['--enable'] + off if off else []))
        raise Refused('The logon settings of this computer could not be changed.')
    for s in kept:
        sync_folder(PAM + s)


def login_defs(p):
    t = text(DEFS)
    if not t:
        return
    for k, v in (('PASS_MAX_DAYS', p['max_age'] or FOREVER), ('PASS_MIN_DAYS', p['min_age']), ('PASS_WARN_AGE', p['warn'])):
        t, n = re.subn(r'^%s[ \t]+\S+[ \t]*$' % k, '%s\t%d' % (k, v), t, flags=re.M)
        if not n:
            t += '%s%s\t%d\n' % ('' if t.endswith('\n') else '\n', k, v)
    write(DEFS, t)


def shadow():
    """{name: its fields} of the accounts of people"""
    people = {q.pw_name for q in pwd.getpwall() if 1000 <= q.pw_uid < 60000}
    return {f[0]: f for f in (l.split(':') for l in text('/etc/shadow').splitlines()) if f[0] in people and len(f) >= 9}


def never_expires(f):
    """"Password never expires" is an empty field; 99999 is the policy "Password will not expire" """
    return f[4] in ('', '-1')


def cannot_change(f):
    return f[3] == str(FOREVER)


def accounts(p, only=None):
    """The ages of the accounts there are.  An account that cannot change its password would be kept out when it expired: it does not"""
    for n, f in shadow().items():
        if only and n != only:
            continue
        a, top = [], str(FOREVER if cannot_change(f) else p['max_age'] or FOREVER)
        if not never_expires(f) and f[4] != top:
            a += ['-M', top]
        if not cannot_change(f) and (f[3] or '0') != str(p['min_age']):
            a += ['-m', str(p['min_age'])]
        if (f[5] or '-1') != str(p['warn']):
            a += ['-W', str(p['warn'])]
        if a and run('chage', *a, n)[0]:
            raise Refused('The ages of the passwords could not be changed.')


def apply(p):
    want = wanted_profiles(p)
    if want['paneless-password-quality']:
        if not os.path.exists(MODULES + 'pam_pwquality.so'):
            raise Refused('The part of Windows that checks new passwords is not installed.')
        write(QUALITY, '# Local Security Policy, Password Policy\nminlen = %d\nminclass = %d\nusercheck = %d\ngecoscheck = %d\ndictcheck = 0\ndifok = 0\n'
              % (p['min_len'], 3 if p['complex'] else 0, p['complex'], p['complex']))
    if p['history']:
        write(HISTORY, '# Local Security Policy, Password Policy\nremember = %d\n' % p['history'])
    if p['threshold']:
        # root is never locked out.  Without an end an administrator would be, so he is let in again after a while
        write(LOCKOUT, '# Local Security Policy, Account Lockout Policy\ndeny = %d\nfail_interval = %d\nunlock_time = %d\nlocal_users_only\n%s'
              % (p['threshold'], p['reset'] * 60, p['duration'] * 60,
                 '' if p['duration'] else 'even_deny_root\nadmin_group = sudo\nroot_unlock_time = %d\n' % ADMIN_END))
        run('systemd-tmpfiles', '--create', '/usr/lib/tmpfiles.d/paneless-lockout.conf')
    pam(want)
    for path, used in ((QUALITY, want['paneless-password-quality']), (HISTORY, p['history']), (LOCKOUT, p['threshold'])):
        if not used and os.path.exists(path):
            os.unlink(path)
    login_defs(p)
    accounts(p)


@contextlib.contextmanager
def exclusive():
    fd = os.open('/run/paneless-account-policy.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def change(new):
    """One change of the administrator: {policy: value}.  Everything or nothing"""
    with exclusive():
        before, p = read(), checked(new)
        if wanted_profiles(p) != in_use() and not os.path.exists(PENDING) and not clean():
            raise Refused('The logon settings of this computer were changed by hand and cannot be changed here.')
        write(PENDING, json.dumps(p))
        try:
            apply(p)
        except (Refused, OSError):
            try:
                write(PENDING, json.dumps(before))
                apply(before)
                os.unlink(PENDING)
            except (Refused, OSError):
                pass                                                # tried again at the next start
            raise
        os.unlink(PENDING)
        sync_folder(PENDING)


def finish():
    """At the start of the computer: complete what a power failure interrupted"""
    if not os.path.exists(PENDING):
        return
    with exclusive():
        try:
            p = json.loads(text(PENDING))
            if set(p) != set(RANGE):
                raise ValueError
            apply(checked(p))
        except (ValueError, TypeError, Refused) as e:
            print('account policy: not completed:', e, file=sys.stderr)
        os.unlink(PENDING)


def check(repair):
    """After the packages of the system changed -> 0 nothing to do, 10 something was (or has to be) put right"""
    use, bad = in_use(), []
    if use['paneless-password-quality'] and not os.path.exists(MODULES + 'pam_pwquality.so'):
        bad += ['paneless-password-quality']
    if use['paneless-password-history'] and not os.path.exists(MODULES + 'pam_pwhistory.so'):
        bad += ['paneless-password-history']
    if any(use[n] for n in LOCK_PROFILES) and not (os.path.exists(MODULES + 'pam_faillock.so') and all(use[n] for n in LOCK_PROFILES)):
        bad += LOCK_PROFILES
    if 'pam_pwquality.so' in text(PAM + 'common-password') and not use['paneless-password-quality']:
        bad += ['pwquality']                                        # Ubuntu's own rules for passwords, which nobody here asked for
    if bad and repair:
        run('pam-auth-update', '--disable', *bad)
    if bad:
        print('account policy:', ' '.join(bad))
    return 10 if bad else 0


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) == 2 else ''
    if what == 'finish':
        finish()
    elif what in ('check', 'repair'):
        sys.exit(check(what == 'repair'))
    elif what == 'off':                                 # the update that brought this is being removed: a fresh system's values again
        try:
            change({k: v[2] for k, v in RANGE.items() if k not in ('duration', 'reset')})
        except Refused as e:
            sys.exit(str(e))
    elif what == 'show':
        print(json.dumps(read()))
    else:
        sys.exit('usage: acctpolicy.py finish | check | repair | off | show')
