"""NET USER, GROUP, LOCALGROUP, ACCOUNTS, VIEW and TIME with /DOMAIN, and members of this computer's groups that belong to a domain.
winnet asks here first; None means that the question is about this computer alone. The directory is read with the Kerberos ticket of whoever
types the command, so everybody sees what the domain lets him see, and a user of this computer sees nothing, as in Windows."""
import json
import re
import subprocess
import time

import w2kdomain
from w2kdomain import Fault, quoted

USER = '(&(objectCategory=person)(objectClass=user)%s)'
BIT = '(groupType:1.2.840.113556.1.4.803:=%d)'
KIND = {'group': 2, 'localgroup': 4}
FILETIME = 11644473600


def answer(N, name, a):
    low = [x.lower() for x in a]
    if name == 'member':
        return w2kdomain.member()
    if name == 'localgroup' and '/domain' not in low and w2kdomain.member() and any('\\' in x for x in a):
        return members(N, a, low)
    asked = next((x for x in a if re.match(r'(?i)/domain(:|$)', x)), None)
    if asked is None or name not in ('user', 'group', 'localgroup', 'accounts', 'view', 'time') or ':' in asked and name not in ('view', 'time'):
        return None
    d = w2kdomain.member()
    rest = [x for x in a if x is not asked]
    try:
        if name == 'view':
            return view(N, d, asked.partition(':')[2])
        if name == 'time':
            return clock(N, d, asked.partition(':')[2], rest)
        N.out(N.msg(3693, d['realm'] if d else 'WORKGROUP') + '\n')
        if not d:
            raise Fault(1355)
        if len(rest) > 1 or any(x.startswith('/') for x in rest):
            N.err('The accounts of a domain are changed on its domain controller.\n')
            return 2
        return {'user': user, 'group': group, 'localgroup': group, 'accounts': accounts}[name](N, d, *([name] if 'group' in name else []), *rest)
    except Fault as f:
        N.err(N.msg(3502, f.error) + '\n\n' + str(f) + '\n')
        return 2


def server(d):
    dc = w2kdomain.controller(d)
    if not dc:
        raise Fault(1355)
    return dc, dc.split('.')[0].upper()


def listing(N, title, names, star=''):
    N.out('\n' + title + '\n\n' + N.RULE)
    if star:
        for n in names:
            N.out(star + n)
    else:
        N.table(names)
    return N.done()


def user(N, d, name=None):
    dc, short = server(d)
    if name is None:
        found = w2kdomain.directory(USER % '', ['sAMAccountName'], dc)
        return listing(N, N.msg(4380, short), sorted((x['sAMAccountName'][0] for x in found if x.get('sAMAccountName')), key=str.lower))
    want = ('sAMAccountName displayName name description comment userAccountControl accountExpires pwdLastSet msDS-UserPasswordExpiryTimeComputed userWorkstations '
            'scriptPath profilePath homeDirectory lastLogon memberOf primaryGroupID').split()
    x = w2kdomain.directory(USER % '(sAMAccountName=%s)' % quoted(name), want, dc)
    if not x:
        return N.fail(2221)
    x = {k: v if k == 'memberOf' else v[0] for k, v in x[0].items()}
    flags, pair = int(x.get('userAccountControl', '0')), N.pair

    def when(v, never='Never'):
        try:
            t = int(v) // 10000000 - FILETIME
        except (TypeError, ValueError):                         # Samba writes some of them out: Sun, 27 Dec 2026 14:43:10 EST
            try:
                t = time.mktime(time.strptime(re.sub(r'\s+[A-Z]{2,5}$', '', v or ''), '%a, %d %b %Y %H:%M:%S'))
            except ValueError:
                return never
        return never if t <= 0 or t > 253402300800 else N.region.stamp(time.localtime(t))
    pair('User name', x['sAMAccountName'])
    pair('Full Name', x.get('displayName') or x.get('name', ''))
    pair('Comment', x.get('description', ''))
    pair("User's comment", x.get('comment', ''))
    pair('Country code', '000 (System Default)')
    pair('Account active', 'No' if flags & 2 else 'Yes')
    pair('Account expires', when(x.get('accountExpires')))
    N.out()
    pair('Password last set', when(x.get('pwdLastSet')))
    pair('Password expires', when(x.get('msDS-UserPasswordExpiryTimeComputed')))
    pair('Password required', 'No' if flags & 32 else 'Yes')
    N.out()
    pair('Workstations allowed', x.get('userWorkstations', 'All'))
    pair('Logon script', x.get('scriptPath', ''))
    pair('User profile', x.get('profilePath', ''))
    pair('Home directory', x.get('homeDirectory', ''))
    pair('Last logon', when(x.get('lastLogon')))
    N.out()
    kinds = {}
    for g in w2kdomain.directory('(|%s)' % ''.join('(distinguishedName=%s)' % quoted(dn) for dn in x['memberOf']), ['sAMAccountName', 'groupType'], dc) \
            if x.get('memberOf') else ():
        kinds.setdefault('local' if int(g.get('groupType', ['2'])[0]) & 4 else 'global', []).append(g['sAMAccountName'][0])
    if x.get('primaryGroupID'):
        kinds.setdefault('global', []).append(primary(x['primaryGroupID'], dc))
    for title, k in (('Local Group Memberships', 'local'), ('Global Group memberships', 'global')):
        g = sorted(filter(None, kinds.get(k, [])), key=str.lower) or ['None'] * (k == 'global')
        for i in range(0, max(1, len(g)), 2):
            pair('' if i else title, ''.join('%-21s' % ('*' + y) for y in g[i:i + 2]).rstrip())
    return N.done()


def primary(rid, dc):
    m = re.search(r'S-1-5-21-[\d-]+', w2kdomain.state().get('sid', ''))
    found = w2kdomain.directory('(&(objectClass=group)(objectSid=%s-%s))' % (m.group(0), rid), ['sAMAccountName'], dc) if m and rid.isdigit() else []
    return found[0]['sAMAccountName'][0] if found else ''


def group(N, d, name, one=None):
    dc, short = server(d)
    kind = '(&(objectClass=group)%s%%s)' % (BIT % KIND[name])
    if one is None:
        found = w2kdomain.directory(kind % '', ['sAMAccountName'], dc)
        return listing(N, N.msg(4400 if name == 'group' else 4405, short), sorted((x['sAMAccountName'][0] for x in found), key=str.lower), '*')
    x = w2kdomain.directory(kind % '(sAMAccountName=%s)' % quoted(one), ['sAMAccountName', 'description', 'distinguishedName', 'objectSid'], dc)
    if not x:
        if name == 'group':
            return N.fail(2220)
        raise Fault(1376)
    x = {k: v[0] for k, v in x[0].items()}
    rid = x.get('objectSid', '').rpartition('-')[2]
    who = w2kdomain.directory('(|(memberOf=%s)%s)' % (quoted(x['distinguishedName']), '(primaryGroupID=%s)' % rid if rid.isdigit() else ''), ['sAMAccountName'], dc)
    N.pair(N.msg(4401 if name == 'group' else 4406).strip(), x['sAMAccountName'], 15)
    N.pair('Comment', x.get('description', ''), 15)
    N.out('\n' + N.msg(4403).strip() + '\n\n' + N.RULE)
    names = sorted((y['sAMAccountName'][0] for y in who if y.get('sAMAccountName')), key=str.lower)
    if name == 'group':
        N.table(names)
    else:
        for n in names:
            N.out(n)
    return N.done()


def accounts(N, d):
    dc, _short = server(d)
    want = 'maxPwdAge minPwdAge minPwdLength pwdHistoryLength lockoutThreshold lockoutDuration lockOutObservationWindow forceLogoff'.split()
    x = {k: v[0] for k, v in (w2kdomain.directory('(objectClass=domainDNS)', want, dc) or [{}])[0].items()}

    def age(k, unit):                                           # a negative number of 100 nanoseconds; Samba writes it out: 41 days, 23 hours ...
        v = x.get(k, '0')
        if re.fullmatch(r'-?\d+', v):
            return 0 if int(v) in (0, -2 ** 63) else abs(int(v)) // 10000000 // unit
        n = {u: int(c) for c, u in re.findall(r'(\d+) (day|hour|minute|second)s?', v)}
        return round((n.get('day', 0) * 86400 + n.get('hour', 0) * 3600 + n.get('minute', 0) * 60 + n.get('second', 0)) / unit)
    lock = int(x.get('lockoutThreshold', '0'))
    for k, v in ((4570, 'Never'), (4572, age('minPwdAge', 86400)), (4573, age('maxPwdAge', 86400) or 'Unlimited'), (4574, x.get('minPwdLength', '0')),
                 (4575, x.get('pwdHistoryLength', '0') if x.get('pwdHistoryLength', '0') != '0' else 'None'), (4578, lock or 'Never'),
                 (4579, age('lockoutDuration', 60) or 'Never'), (4580, age('lockOutObservationWindow', 60)), (4576, 'PRIMARY')):
        N.pair(N.msg(k).strip(), v, 54)
    return N.done()


def view(N, d, dom):
    if not dom:
        names = w2kdomain.domains() if d else []
        if not names:
            N.out(N.msg(3683) + '\n')
            return 0
        N.out('Domain\n\n' + N.RULE)
        for n in names:
            N.out(n)
        return N.done()
    if not d or dom.upper() not in (d['domain'], d['realm'].upper()):
        raise Fault(1355 if d else 53)
    dc, _short = server(d)
    found = w2kdomain.directory('(objectClass=computer)', ['sAMAccountName', 'description'], dc)
    N.out(N.msg(4700) + '\n\n' + N.RULE)
    for x in sorted(found, key=lambda x: x['sAMAccountName'][0]):
        N.out(('%-22s %s' % ('\\\\' + x['sAMAccountName'][0].rstrip('$').upper(), x.get('description', [''])[0])).rstrip())
    return N.done()


def clock(N, d, dom, rest):
    if not d or dom and dom.upper() not in (d['domain'], d['realm'].upper()):
        return N.fail(3913, dom or 'WORKGROUP')
    dc, short = server(d)
    m = re.search(r'(?m)^Server time offset:[ \t]*(-?\d+)', w2kdomain.run(['net', 'ads', 'info', '-S', dc], 15))
    if not m:
        return N.fail(3913, d['domain'])
    N.out(N.msg(3910, '\\\\' + short, N.region.stamp(time.localtime(time.time() + int(m.group(1))))) + '\n')
    if any(x.lower() == '/set' for x in rest):                  # chrony takes the time from the domain by itself
        return N.syserr(5)
    return N.done()


def members(N, a, low):
    """NET LOCALGROUP Administrators KESTREL\\ann /ADD"""
    names, add = [x for x in a if not x.startswith('/')], '/add' in low
    if len(names) < 2 or add == ('/delete' in low or '/del' in low):
        return None
    inner = {v: k for k, v in N.group_names().items()}
    g = next((x for x in inner if x.lower() == names[0].lower()), None)
    if g is None:
        N.err(N.msg(3502, 1376) + '\n\nThe specified local group does not exist.\n')
        return 2
    for n in names[1:]:
        if '\\' not in n:
            return None                                         # accounts of this computer: winnet's own way
        now = w2kdomain.access()
        name = next((x for x in now if x.lower() == w2kdomain.account(n).lower()), w2kdomain.account(n))
        have = set(now.get(name, {}).get('groups', []))
        if (inner[g] in have) == add:
            N.err(N.msg(3502, 1378 if add else 1377) + '\n\n' + ('The specified account name is already a member of the local group.' if add else
                  'The specified account name is not a member of the local group.') + '\n')
            return 2
        have = have | {inner[g]} if add else have - {inner[g]}
        p = subprocess.run(['pkexec', '--disable-internal-agent', w2kdomain.HELPER], capture_output=True, text=True,
                           input=json.dumps({'do': 'access', 'account': name, 'groups': sorted(have)} if have else {'do': 'access-remove', 'account': name}))
        try:
            said = json.loads(p.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            said = {}
        if not said.get('ok'):
            if said.get('error') == 1317:
                return N.fail(3780, n)
            return N.syserr(5)
    return N.done()
