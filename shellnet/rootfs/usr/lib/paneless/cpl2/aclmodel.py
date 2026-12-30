"""Allow and Deny of Windows 2000 on the access control lists of Linux, for the Security page (security.py).

Linux has no refusals, but it looks at a user's own entry first, then at his groups, and at "others" only when neither exists. So a refusal
becomes the entry that is left when it has been taken off: what a user may = everything allowed to him, his groups and Everyone, less everything
denied to him, his groups and Everyone. A member of a refused group who would come in through another group gets an entry of his own.

What was ticked is kept beside the file (attribute user.paneless.deny) and counts only as long as the list is still the one made from it; without
it, an entry that may less than Everyone is shown as a refusal, which is what it is. Not covered: root, and members of a group of the domain who
are in a second group as well (their names are not known here)."""
import grp
import json
import os
import pwd

import paneless_oldname as oldname                               # release 23 kept it under the old name: losing it would lose a refusal

EVERYONE = 'Everyone'
NAME = 'user.paneless.deny'
P = 8                                                            # may change the rights: the owner always, whatever is denied


def members(g):
    try:
        x = grp.getgrnam(g)
    except KeyError:
        return set()
    return set(x.gr_mem) | {p.pw_name for p in pwd.getpwall() if p.pw_gid == x.gr_gid}


def make(rows, own, of=members):
    """rows {who: (allow, deny)}, own: the owner -> the list {who: bits}"""
    ea, ed = rows.get(EVERYONE, (0, 0))
    groups = {w: v for w, v in rows.items() if w.startswith('group:')}
    inside = {g: of(g[6:]) for g in groups}
    out = {g: (a | ea) & ~(d | ed) & 7 for g, (a, d) in groups.items()}
    out[EVERYONE] = ea & ~ed & 7
    listed = {w[5:] for w in rows if w.startswith('user:')}
    for u in listed | {own[5:]} | {n for m in inside.values() for n in m}:
        w = 'user:' + u
        mine = [g for g in groups if u in inside[g]]
        a, d = rows.get(w, (0, 0))
        for g in mine:
            a, d = a | groups[g][0], d | groups[g][1]
        may = (a | ea) & ~(d | ed) & 7
        plain = out[EVERYONE]
        if mine:
            plain = 0
            for g in mine:
                plain |= out[g]
        if u in listed or w == own or may != plain:
            out[w] = may
    return out


def denies(rows):
    return any(d for _a, d in rows.values())


def explain(path, raw, own, of=members):
    """raw {who: bits} as the list is -> rows {who: (allow, deny)} as they were ticked"""
    for kept in oldname.allxattr(path, NAME, follow_symlinks=False):     # two, when an older release has set the list last: the one that fits it
        try:
            d = json.loads(kept)
            rows = {w: (int(a), int(n)) for w, (a, n) in d['rows'].items()}
            now = {w: b & 7 for w, b in raw.items() if b & 7 or w != EVERYONE}
            if {w: b for w, b in d['list'].items() if b or w != EVERYONE} == now:
                if own in rows and not rows[own][1] & P:
                    rows[own] = (rows[own][0] | P, rows[own][1])
                return rows
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    every, other = raw.get(EVERYONE, 0) & 7, {}
    for g in raw:
        if g.startswith('group:'):
            for u in of(g[6:]):
                other['user:' + u] = other.get('user:' + u, 0) | raw[g] & 7
    return {w: (b, 0 if w == EVERYONE else (every | other.get(w, 0)) & ~b) for w, b in raw.items()}      # what he would get without his own entry


def remember(path, rows, raw):
    """raw: the list that was made from them. Without a refusal there is nothing to remember"""
    if os.environ.get('PANELESS_CPL_DRYRUN'):
        return
    try:
        if denies(rows):
            oldname.setxattr(path, NAME, json.dumps({'rows': rows, 'list': {w: b & 7 for w, b in raw.items()}}).encode(), follow_symlinks=False)
        elif oldname.hasxattr(path, NAME, follow_symlinks=False):
            oldname.removexattr(path, NAME, follow_symlinks=False)
    except OSError:
        pass                                                     # a file system without attributes: explain() reads the list itself


def _test():
    of = {'staff': {'ann', 'bob'}, 'temps': {'bob', 'cy'}}.get
    f = lambda rows: make(rows, 'user:me', lambda g: of(g) or set())      # noqa: E731
    base = {'user:me': (15, 0), EVERYONE: (5, 0)}
    assert f(base) == {'user:me': 7, EVERYONE: 5}
    assert f(dict(base, **{'user:bob': (0, 7)}))['user:bob'] == 0
    r = f(dict(base, **{'group:staff': (7, 0), 'group:temps': (0, 7)}))
    assert r == {'user:me': 7, EVERYONE: 5, 'group:staff': 7, 'group:temps': 0, 'user:bob': 0}, r      # bob: refused although staff may
    r = f({'user:me': (15, 0), EVERYONE: (5, 0), 'group:staff': (0, 4), 'user:ann': (7, 0)})
    assert r['user:ann'] == 3 and r['group:staff'] == 1 and 'user:bob' not in r, r
    assert f({'user:me': (15, 0), EVERYONE: (7, 2)}) == {'user:me': 5, EVERYONE: 5}
    x = explain('/nonexistent', {'user:me': 15, 'user:bob': 0, EVERYONE: 5}, 'user:me')
    assert x == {'user:me': (15, 0), 'user:bob': (0, 5), EVERYONE: (5, 0)}, x
    x = explain('/nonexistent', {'user:me': 15, 'user:bob': 0, 'group:staff': 6, EVERYONE: 4}, 'user:me', lambda g: of(g) or set())
    assert x['user:bob'] == (0, 6) and f(x)['user:bob'] == 0, x
    print('ok')


if __name__ == '__main__':
    _test()
