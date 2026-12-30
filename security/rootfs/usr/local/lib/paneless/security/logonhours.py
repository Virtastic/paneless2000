#!/usr/bin/python3 -I
"""Logon hours and logon script of the local accounts (net user /times and /scriptpath, the Profile page).

/etc/paneless/logon-hours.json    {account: [seven numbers, Sunday first; bit h: the hour that begins at h:00 is allowed]}; no entry: always
/etc/paneless/logon-hours.conf    the same for pam_time, made from it.  Only the ways to log on are in it (LOGON): Unlock, Run As for another
                                program, scheduled tasks and sudo go on, so that nobody is kept from open work
/etc/paneless/logon-scripts.json  {account: file}

The module comes into /etc/pam.d/common-account only through pam-auth-update and our profile paneless-logon-hours, and only while somebody has
logon hours.  An administrator always gets in: the profile passes the group sudo by, whatever stands in the file, and set_hours() refuses one.
As root (paneless-lusrmgr-helper); `logonhours.py finish` completes at the next start what a power failure interrupted."""
import importlib.util
import json
import os
import re
import sys

_s = importlib.util.spec_from_file_location('acctpolicy', '/usr/local/lib/paneless/security/acctpolicy.py')
A = importlib.util.module_from_spec(_s)
_s.loader.exec_module(A)

HOURS, CONF, SCRIPTS, PENDING = ('/etc/paneless/logon-' + n for n in ('hours.json', 'hours.conf', 'scripts.json', 'hours.pending'))
PROFILE, FILE = 'paneless-logon-hours', 'common-account'
LOGON = 'lightdm|lightdm-autologin|login|sshd|remote'
DAYS = ('Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa')
ALWAYS = [0xFFFFFF] * 7


def _json(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def good(v):
    return isinstance(v, list) and len(v) == 7 and all(type(x) is int and 0 <= x <= 0xFFFFFF for x in v)


def hours(user):
    v = _json(HOURS).get(user)
    return v if good(v) else ALWAYS


def script(user):
    v = _json(SCRIPTS).get(user)
    return v if isinstance(v, str) else ''


def ranges(bits):
    """24 bits -> [(from, to)]"""
    out, h = [], 0
    while h < 24:
        if bits >> h & 1:
            a = h
            while h < 24 and bits >> h & 1:
                h += 1
            out.append((a, h))
        h += 1
    return out


def conf(d):
    out = ['# net user /times: made from logon-hours.json, changes made by hand are lost']
    for n in sorted(d):
        t = ['%s%02d00-%02d00' % (DAYS[i], a, b) for i, bits in enumerate(d[n]) for a, b in ranges(bits)]
        out.append('%s;*;%s;%s' % (LOGON, n, '|'.join(t) or '!Al0000-2400'))
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------- root
def in_use():
    return CONF in A.text(A.PAM + FILE)


def sound():
    """every module of the file is there and every jump lands on a line of it"""
    lines = [l for l in A.text(A.PAM + FILE).splitlines() if l.strip() and not l.lstrip().startswith('#')]
    unix = False
    for i, l in enumerate(lines):
        m = re.match(r'(\w+)\s+(\[[^]]*\]|\w+)\s+(\S+\.so)\b', l)
        if not m or not os.path.exists(A.MODULES + m[3]) or any(i + int(n) + 1 >= len(lines) for n in re.findall(r'=(\d+)', m[2])):
            return False
        unix = unix or m[3] == 'pam_unix.so'
    return unix


def pam(on):
    if on == in_use():
        return
    was = A.text(A.PAM + FILE)
    p = A.run('pam-auth-update', '--enable' if on else '--disable', PROFILE)[1]
    if 'Local modifications' in p:
        A.run('pam-auth-update', '--force', '--enable' if on else '--disable', PROFILE)
    if in_use() != on or not sound():
        A.write(A.PAM + FILE, was)
        raise A.Refused('The logon settings of this computer could not be changed.')
    A.sync_folder(A.PAM + FILE)


def apply(d):
    """The rules first, then the module that reads them; the other way round when they go"""
    if d:
        A.write(CONF, conf(d))
        pam(True)
        A.write(HOURS, json.dumps(d, indent=1) + '\n')
    else:
        pam(False)
        for f in (HOURS, CONF):
            if os.path.exists(f):
                os.unlink(f)


def _change(d):
    with A.exclusive():
        old = {n: v for n, v in _json(HOURS).items() if good(v)}
        if d == old and in_use() == bool(d):
            return
        if bool(d) != in_use() and not A.clean():
            raise A.Refused('The logon settings of this computer were changed by hand and cannot be changed here.')
        A.write(PENDING, json.dumps(d))
        try:
            apply(d)
        except (A.Refused, OSError):
            try:
                apply(old)
            except (A.Refused, OSError):
                pass
            os.unlink(PENDING)
            raise
        os.unlink(PENDING)
        A.sync_folder(PENDING)


def set_hours(user, v):
    if not good(v):
        raise A.Refused('Invalid value.')
    if v != ALWAYS and A.is_admin(user):
        raise A.Refused('An administrator can always log on to this computer. Logon hours cannot be set for %s.' % user)
    d = {n: x for n, x in _json(HOURS).items() if good(x)}
    d.pop(user, None)
    if v != ALWAYS:
        d[user] = v
    _change(d)


SCRIPT = re.compile(r'(?:[A-Za-z]:\\)?[^\x00-\x1f\x7f/:*?"<>|%]{1,240}\.(?:bat|cmd)', re.I)


def set_script(user, v):
    if not isinstance(v, str) or v and (not SCRIPT.fullmatch(v) or '..' in v.split('\\')):
        raise A.Refused('A logon script must be a batch file (.bat or .cmd).')
    d = {n: x for n, x in _json(SCRIPTS).items() if isinstance(x, str) and n != user}
    if v:
        d[user] = v
    if d:
        A.write(SCRIPTS, json.dumps(d, indent=1) + '\n')
    elif os.path.exists(SCRIPTS):
        os.unlink(SCRIPTS)


def follow(user, new):
    """the account has another name, or (None) is gone"""
    d = _json(SCRIPTS)
    if user in d:
        v = d.pop(user)
        if new:
            d[new] = v
        A.write(SCRIPTS, json.dumps(d, indent=1) + '\n')
    d = {n: x for n, x in _json(HOURS).items() if good(x)}
    if user in d:
        v = d.pop(user)
        if new:
            d[new] = v
        _change(d)


def finish():
    if not os.path.exists(PENDING):
        return
    d = _json(PENDING)
    with A.exclusive():
        try:
            apply({n: v for n, v in d.items() if good(v) and re.fullmatch('[a-z_][a-z0-9_-]{0,31}', n)})
        except A.Refused as e:
            print('logon hours: not completed:', e, file=sys.stderr)
        os.unlink(PENDING)


if __name__ == '__main__':
    if sys.argv[1:] == ['finish']:
        finish()
    elif sys.argv[1:] == ['off']:                       # the update that brought this is being removed
        _change({})
    else:
        sys.exit('usage: logonhours.py finish | off')
