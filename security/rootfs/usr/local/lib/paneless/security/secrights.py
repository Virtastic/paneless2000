#!/usr/bin/python3 -I
"""User Rights Assignment of Local Security Policy: who may log on at this computer, change its time, shut it down, and who may eject disks.

/etc/paneless/rights.json holds only what differs from a fresh system (everybody may read it):
  "logon", "deny-logon", "time", "shutdown"   lists of 'Everyone', 'user:NAME', 'group:NAME'
  "eject"                                     0 Administrators, 1 and Power Users, 2 and whoever sits at the computer
Everything else is made from it, at every change and again before the logon screen of every start (paneless-rights.service), so a power
failure in between leaves nothing half done:
  /etc/polkit-1/rules.d/05-paneless-rights.rules   time, shutdown, eject.  It only ever says no, or asks for the user's own password
                                                 (AUTH_SELF); it never lets anybody do something without a password
  /run/paneless-logon-rights                       what pam_access obeys, through our profile paneless-logon-rights of pam-auth-update

Nobody can be kept out for good: a set that leaves no administrator who can log on is refused; when it becomes one later (the last such
account is deleted), the next start lets everybody log on; root and the consoles of the F8 menu never ask this file; a missing or
damaged file, or a module that is gone, refuses nobody.  As in Windows "deny" is stronger than "allow"."""
import fcntl
import grp
import importlib.util
import json
import os
import pwd
import re
import subprocess
import sys

STORE, RULES, ACCESS, PROFILE = '/etc/paneless/rights.json', '/etc/polkit-1/rules.d/05-paneless-rights.rules', '/run/paneless-logon-rights', 'paneless-logon-rights'
PENDING = '/etc/paneless/rights.pending'
ADMINS, EVERYBODY = 'group:sudo', ('Everyone', 'group:users')        # whoever has an account here is one of the Users
DEFAULT = {'logon': [ADMINS, 'group:users'], 'deny-logon': [], 'time': [ADMINS], 'shutdown': [ADMINS, 'group:users'], 'eject': 2}
NAME = re.compile(r'(?:user|group):[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}')
LAST = 'You cannot deny all administrators from logging on locally.'
SHUTDOWN = ['org.freedesktop.login1.' + a + b for a in ('power-off', 'reboot', 'halt') for b in ('', '-multiple-sessions', '-ignore-inhibit')] + \
    ['org.freedesktop.login1.set-reboot-' + a for a in ('parameter', 'to-firmware-setup', 'to-boot-loader-menu', 'to-boot-loader-entry')]      # who may do these may restart, says logind ("imply")
TIME = ['org.freedesktop.timedate1.set-time', 'org.freedesktop.timedate1.set-ntp']
EJECT = ['org.freedesktop.udisks2.eject-media', 'org.freedesktop.udisks2.power-off-drive']
EVENT = {'logon': 'SeInteractiveLogonRight', 'deny-logon': 'SeDenyInteractiveLogonRight', 'time': 'SeSystemtimePrivilege', 'shutdown': 'SeShutdownPrivilege'}


class Refused(Exception):
    pass


def valid(key, v):
    if key == 'eject':
        return type(v) is int and 0 <= v <= 2
    return key in DEFAULT and isinstance(v, list) and len(v) <= 100 and len(set(map(str, v))) == len(v) and \
        all(isinstance(w, str) and (w == 'Everyone' or NAME.fullmatch(w)) for w in v)


def read():
    """What applies now; a damaged file, or a damaged line in it, counts as not there"""
    try:
        with open(STORE, encoding='utf-8') as f:
            d = json.loads(f.read(1 << 18))
    except (OSError, ValueError, RecursionError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {k: d[k] if k in d and valid(k, d[k]) else v for k, v in DEFAULT.items()}


def groups(user):
    p = pwd.getpwnam(user)
    out = set()
    for g in os.getgrouplist(user, p.pw_gid):
        try:
            out.add('group:' + grp.getgrgid(g).gr_name)
        except KeyError:
            pass
    return out | {'user:' + user}


def meant(who, user):
    return any(w in EVERYBODY for w in who) or bool(groups(user) & set(who))


def may_log_on(d, user):
    return not meant(d['deny-logon'], user) and meant(d['logon'], user)


# ---------------------------------------------------------------- from here on as root
def rules():
    """acctpolicy.py beside this file: writes files whole and switches PAM profiles with a way back"""
    spec = importlib.util.spec_from_file_location('acctpolicy', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'acctpolicy.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def an_administrator(d):
    """Is there an administrator with an account that works who may log on at the computer?"""
    try:
        with open('/etc/shadow', encoding='utf-8', errors='replace') as f:
            shadow = {x[0]: x for x in (line.rstrip('\n').split(':') for line in f) if len(x) >= 9}
    except OSError:
        return False
    today = int(__import__('time').time() // 86400)
    for p in pwd.getpwall():
        s = shadow.get(p.pw_name)
        if not s or not 1000 <= p.pw_uid < 60000 or s[1][:1] in ('!', '*') or p.pw_shell.endswith(('nologin', 'false')) or s[7].isdigit() and int(s[7]) <= today:
            continue
        if ADMINS in groups(p.pw_name) and may_log_on(d, p.pw_name):
            return True
    return False


def access(d):
    """The text pam_access reads: the first line that fits decides"""
    def names(who):
        return 'ALL' if any(w in EVERYBODY for w in who) else ','.join('(%s)' % w[6:] if w.startswith('group:') else w[5:] for w in who)
    out = ['# made at every start from ' + STORE, '+:root:ALL']
    if d['deny-logon']:
        out.append('-:%s:ALL' % names(d['deny-logon']))
    if d['logon']:
        out.append('+:%s:ALL' % names(d['logon']))
    return '\n'.join(out + ['-:ALL:ALL']) + '\n'


def script(d):
    """polkit's rule; the lists go in as JSON, the names in them have been checked"""
    parts = []
    test = 'function listed(subject, who) {\n    return who.some(function(w) {\n        return w == "Everyone" || w == "group:users" || w == "user:" + subject.user ||' \
           ' w.indexOf("group:") == 0 && subject.isInGroup(w.substring(6));\n    });\n}\n'
    if d['shutdown'] != DEFAULT['shutdown'] and not any(w in EVERYBODY for w in d['shutdown']):
        parts.append('    if (%s.indexOf(action.id) >= 0 && !listed(subject, %s))\n        return polkit.Result.NO;' % (json.dumps(SHUTDOWN), json.dumps(d['shutdown'])))
    if d['time'] != DEFAULT['time']:
        parts.append('    if (%s.indexOf(action.id) >= 0) {\n        if (!listed(subject, %s))\n            return polkit.Result.NO;\n        if (!subject.isInGroup("sudo") && subject.local && '
                     'subject.active)\n            return polkit.Result.AUTH_SELF;\n    }' % (json.dumps(TIME), json.dumps(d['time'])))
    if d['eject'] != 2:
        parts.append('    if (%s.indexOf(action.id) >= 0 && !subject.isInGroup("sudo"))\n        return polkit.Result.NO;' % json.dumps(EJECT))
    if not parts:
        return ''
    # the system itself and the logon screen, whose Shutdown button has a policy of its own
    return '// Local Security Policy, User Rights Assignment: made from %s, changes made here are lost\n%spolkit.addRule(function(action, subject) {\n' \
           '    if (subject.user == "root" || subject.user == "lightdm")\n        return polkit.Result.NOT_HANDLED;\n%s\n    return polkit.Result.NOT_HANDLED;\n});\n' % (STORE, test, '\n'.join(parts))


def profile(a, on, force=False):
    """our lines in /etc/pam.d/common-account, by pam-auth-update"""
    def there():
        return ACCESS in a.text(a.PAM + 'common-account')
    if there() == on:
        return
    if on and not (os.path.exists(a.MODULES + 'pam_access.so') and os.path.exists(a.PROFILES + PROFILE)):
        raise Refused('The logon settings of this computer could not be changed.')
    if not force and not a.clean():
        raise Refused('The logon settings of this computer were changed by hand and cannot be changed here.')
    before = a.text(a.PAM + 'common-account')
    a.run('pam-auth-update', *(['--force'] if force else []), '--enable' if on else '--disable', PROFILE)
    after = a.text(a.PAM + 'common-account')
    if there() != on or 'pam_unix.so' not in after or 'pam_permit.so' not in after:
        a.write(a.PAM + 'common-account', before)
        a.run('pam-auth-update', '--force', '--disable' if on else '--enable', PROFILE)
        raise Refused('The logon settings of this computer could not be changed.')
    a.sync_folder(a.PAM + 'common-account')


def apply(d, a, force=False):
    limited = (d['logon'], d['deny-logon']) != (DEFAULT['logon'], DEFAULT['deny-logon'])
    if limited and not an_administrator(d):
        print('user rights: no administrator could log on, so everybody may', file=sys.stderr)
        a.write(ACCESS, '+:ALL:ALL\n')
    elif limited:
        a.write(ACCESS, access(d))
    with a.exclusive():
        profile(a, limited, force)
    if not limited and os.path.exists(ACCESS):
        os.unlink(ACCESS)
    text = script(d)
    if text:
        a.write(RULES, text)
        os.chmod(RULES, 0o644)
    elif os.path.exists(RULES):
        os.unlink(RULES)


def store(d, a):
    new = {k: v for k, v in d.items() if v != DEFAULT[k]}
    if new:
        a.write(STORE, json.dumps(new, indent=1) + '\n')
    elif os.path.exists(STORE):
        os.unlink(STORE)
        a.sync_folder(STORE)


def locked():
    fd = os.open('/run/paneless-rights.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd


def change(new):
    """{right: value}, None = as in a fresh system.  Everything or nothing -> [(right, name, given?)]"""
    if not isinstance(new, dict) or not new or not all(k in DEFAULT and (v is None or valid(k, v)) for k, v in new.items()):
        raise Refused('The parameter is incorrect.')
    for v in new.values():
        for w in v if isinstance(v, list) else ():
            kind, _, n = w.partition(':')
            try:
                if kind == 'user' and not 1000 <= pwd.getpwnam(n).pw_uid < 60000 or kind == 'group' and not grp.getgrnam(n):
                    raise KeyError
            except KeyError:
                raise Refused('The user or group %s could not be found.' % n) from None
    a, _lock, old = rules(), locked(), read()
    d = {**old, **{k: DEFAULT[k] if v is None else v for k, v in new.items()}}
    for k in ('logon', 'time', 'shutdown'):                                     # the same names in another order are no change
        if set(d[k]) == set(DEFAULT[k]):
            d[k] = DEFAULT[k]
    if not an_administrator(d) and an_administrator(old):
        raise Refused(LAST)
    half = os.path.exists(PENDING)
    a.write(PENDING, '')                                                        # a power failure from here on: the next start may put its own half-written lines right
    store(d, a)
    try:
        apply(d, a, half)
    except (Refused, OSError):
        store(old, a)
        apply(old, a, True)
        os.unlink(PENDING)
        raise
    os.unlink(PENDING)
    a.sync_folder(PENDING)
    return [(EVENT[k], w, w in d[k]) for k in EVENT for w in sorted(set(d[k]) ^ set(old[k]))]


def main(word):
    if word == ['start']:
        a, _lock = rules(), locked()
        try:
            apply(read(), a, os.path.exists(PENDING))
            if os.path.exists(PENDING):
                os.unlink(PENDING)
        except (Refused, OSError) as e:
            print('user rights:', e, file=sys.stderr)
    elif word == ['off']:                               # the update that brought this is being removed
        a, _lock = rules(), locked()
        store(DEFAULT, a)
        apply(DEFAULT, a)
    elif word == ['show']:
        print(json.dumps(read()))
    else:
        sys.exit('usage: secrights.py start | off | show')


if __name__ == '__main__':
    main(sys.argv[1:])
