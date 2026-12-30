"""Auditing of files and folders (Security > Advanced > Auditing): what is recorded, where it is kept, and which entry an access belongs to.

/etc/paneless/audit.json    {"paths": {PATH: {"protected": bool, "entries": [entry...]}}}, for administrators only, as in Windows
/etc/paneless/audit-policy  "Audit object access" of the Local Security Policy: 1 = Success, 2 = Failure, 3 = both, 0 = nothing
/etc/paneless/audit-categories.json  {"history": [[time, {category: 0 to 3}], ...]}: the other categories, and since when.  The system's own
                          programs always write into the journal; the Security Log holds what was to be audited at the time it happened
entry: {"who": "Everyone" | "user:NAME" | "group:NAME", "type": 1 success | 2 failure | 3 all, "mask": rights, "scope": 48 to 54, "only": bool}
The numbers of the scopes are those of their names in rshx32.dll; the rights are Windows' own bits."""
import grp
import json
import os
import pwd

STORE, POLICY, HELPER = '/etc/paneless/audit.json', '/etc/paneless/audit-policy', '/usr/local/libexec/paneless-audit-helper'
SUCCESS, FAILURE = 1, 2
READ, WRITE, APPEND, READ_EA, WRITE_EA, EXECUTE, DELETE_CHILD, READ_ATTR, WRITE_ATTR = (1 << i for i in range(9))
DELETE, READ_CONTROL, WRITE_DAC, WRITE_OWNER = (1 << i for i in range(16, 20))
# the list of the entry's window, in its order, with rshx32.dll's words
RIGHTS = (('Traverse Folder / Execute File', EXECUTE), ('List Folder / Read Data', READ), ('Read Attributes', READ_ATTR), ('Read Extended Attributes', READ_EA),
          ('Create Files / Write Data', WRITE), ('Create Folders / Append Data', APPEND), ('Write Attributes', WRITE_ATTR), ('Write Extended Attributes', WRITE_EA),
          ('Delete Subfolders and Files', DELETE_CHILD), ('Delete', DELETE), ('Read Permissions', READ_CONTROL), ('Change Permissions', WRITE_DAC), ('Take Ownership', WRITE_OWNER))
ALL = sum(b for _t, b in RIGHTS)
GROUPS = (('Full Control', ALL), ('Modify', ALL & ~(DELETE_CHILD | WRITE_DAC | WRITE_OWNER)), ('Read & Execute', EXECUTE | READ | READ_ATTR | READ_EA | READ_CONTROL),
          ('Read', READ | READ_ATTR | READ_EA | READ_CONTROL), ('Write', WRITE | APPEND | WRITE_ATTR | WRITE_EA))
# names of msobjs.dll, as the event shows them
NAMES = ((DELETE, 'DELETE'), (READ_CONTROL, 'READ_CONTROL'), (WRITE_DAC, 'WRITE_DAC'), (WRITE_OWNER, 'WRITE_OWNER'), (READ, 'ReadData (or ListDirectory)'),
         (WRITE, 'WriteData (or AddFile)'), (APPEND, 'AppendData (or AddSubdirectory or CreatePipeInstance)'), (READ_EA, 'ReadEA'), (WRITE_EA, 'WriteEA'),
         (EXECUTE, 'Execute/Traverse'), (DELETE_CHILD, 'DeleteChild'), (READ_ATTR, 'ReadAttributes'), (WRITE_ATTR, 'WriteAttributes'))
SCOPES = {48: 'This folder only', 49: 'This folder, subfolders and files', 50: 'This folder and subfolders', 51: 'This folder and files', 52: 'Subfolders and files only',
          53: 'Subfolders only', 54: 'Files only'}
SELF, DIRS, FILES = 1, 2, 4
REACH = {48: SELF, 49: SELF | DIRS | FILES, 50: SELF | DIRS, 51: SELF | FILES, 52: DIRS | FILES, 53: DIRS, 54: FILES}
MOST = 100                                                      # paths with entries of their own
# places every program reads all the time, and those the record itself is written to: recording them would never end
NOT_HERE = ('/proc', '/sys', '/dev', '/run', '/var/log', '/var/tmp', '/tmp')


def possible(path):
    return path != '/' and not any(path == p or path.startswith(p + '/') for p in NOT_HERE)


CATEGORIES = '/etc/paneless/audit-categories.json'
# category of the Security Log: what is audited while nobody has chosen anything
STANDARD = {'Account Logon': 0, 'Account Management': 3, 'Logon/Logoff': 3, 'Policy Change': 0, 'Privilege Use': 3, 'Detailed Tracking': 0, 'System Event': 3}
KEPT = 500                                                      # changes of the policy that are remembered; older events go by the oldest of them


def history():
    """[(time, {category: value})], oldest first; [] when nobody has chosen anything or the file is damaged"""
    try:
        with open(CATEGORIES, encoding='utf-8') as f:
            h = json.loads(f.read(1 << 20))['history']
        return sorted(((float(t), {k: v for k, v in d.items() if k in STANDARD and type(v) is int and 0 <= v <= 3}) for t, d in h), key=lambda x: x[0])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return []


def category(name, when=None, known=None):
    """what is audited in this category now, or was at that time: 1 = Success, 2 = Failure, 3 = both, 0 = nothing"""
    v = STANDARD[name]
    for t, d in history() if known is None else known:
        if when is not None and t > when:
            break
        v = d.get(name, v)
    return v


def policy():
    try:
        v = open(POLICY, encoding='ascii').read().strip()
        return int(v) if v in ('0', '1', '2', '3') else FAILURE
    except (OSError, ValueError):
        return FAILURE


def load():
    """{path: {"protected", "entries"}}; PermissionError for everybody who is no administrator"""
    try:
        with open(STORE, encoding='utf-8') as f:
            return checked(json.load(f)['paths'])
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return {}


def known(who):
    kind, _, n = who.partition(':') if isinstance(who, str) else ('', '', '')
    try:
        return who == 'Everyone' or bool(kind == 'user' and pwd.getpwnam(n) or kind == 'group' and grp.getgrnam(n))
    except (KeyError, ValueError):
        return False


def entry(e):
    if not (isinstance(e, dict) and set(e) == {'who', 'type', 'mask', 'scope', 'only'} and isinstance(e['who'], str) and e['who'].isprintable() and len(e['who']) < 200
            and type(e['type']) is int and e['type'] in (1, 2, 3) and type(e['mask']) is int and 0 < e['mask'] and not e['mask'] & ~ALL
            and type(e['scope']) is int and e['scope'] in SCOPES and type(e['only']) is bool):
        raise ValueError('entry')
    return e


def checked(paths):
    out = {}
    for p, d in paths.items():
        if not (p.startswith('/') and os.path.normpath(p) == p and '\0' not in p and possible(p) and set(d) == {'protected', 'entries'} and type(d['protected']) is bool
                and isinstance(d['entries'], list) and len(d['entries']) <= 50):
            raise ValueError('path')
        out[p] = {'protected': d['protected'], 'entries': [entry(e) for e in d['entries']]}
    return out


def reaches(e, base, path, folder):
    """does the entry of `base` count for `path`?"""
    if path == base:
        return bool(REACH[e['scope']] & SELF)
    if e['only'] and os.path.dirname(path) != base:
        return False
    return bool(REACH[e['scope']] & (DIRS if folder else FILES))


def inherited(paths, path, folder):
    """[(entry, folder it comes from)] of what the folders above hand down"""
    out, at = [], path
    while at != '/' and not paths.get(at, {}).get('protected'):
        at = os.path.dirname(at)
        out += [(e, at) for e in paths.get(at, {}).get('entries', []) if reaches(e, at, path, folder)]
    return out


def effective(paths, path, folder):
    return [e for e in paths.get(path, {}).get('entries', []) if reaches(e, path, path, folder)] + [e for e, _from in inherited(paths, path, folder)]


def wanted(paths, policy_):
    """is there anything to record?"""
    return any(e['type'] & policy_ for d in paths.values() for e in d['entries'])


def said(mask, folder):
    """a mask in the word the list has for it"""
    return next((t for t, b in GROUPS if mask == b), None) or (next((t for t, b in RIGHTS if mask == b), None)) or 'Special'
