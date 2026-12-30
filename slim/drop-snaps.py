#!/usr/bin/env python3
"""drop-snaps.py ROOT NAME...: take stock snaps out of an image that has never been started (preseeded snapd).

Same result as if Ubuntu had never put them in: package files, seed entry, units, profiles, and their part of snapd's state
(snaps, connections, cookies and the tasks that wait for the first start). ROOT is the finished system in the chroot (chroot-setup.sh)
or the unpacked live layer (build.sh), which brings whole copies of snapd's state and seed list. Never for a system that was started: use `snap remove`."""
import json, os, re, shutil, sys

root, drop = sys.argv[1].rstrip('/'), set(sys.argv[2:])
assert drop and not drop & {'snapd', 'core24', 'ubuntu-desktop-bootstrap'}, 'Setup needs snapd and core24'
gone = 0
N = '(?:%s)' % '|'.join(sorted(map(re.escape, drop), key=len, reverse=True))
U = '(?:%s)' % '|'.join(sorted((re.escape(n.replace('-', '\\x2d')) for n in drop), key=len, reverse=True))


def rm(p):
    global gone
    if os.path.islink(p) or os.path.isfile(p): os.unlink(p)
    elif os.path.isdir(p): shutil.rmtree(p)
    else: return
    gone += 1


def clean(folder, pattern):
    d = root + folder
    if not os.path.isdir(d) or os.path.islink(d): return
    for n in sorted(os.listdir(d)):
        if re.fullmatch(pattern, n): rm(d + '/' + n)


# ---- snapd's state
p = root + '/var/lib/snapd/state.json'
ids = set()
if os.path.exists(p):
    st = os.stat(p); s = json.load(open(p)); d = s['data']; T = s['tasks']
    assert d.get('preseeded') and not d.get('seeded'), 'this system has been started: use snap remove'
    ids = {v['sequence'][-1].get('snap-id') or v['sequence'][-1].get('side-info', {}).get('snap-id') for n, v in d['snaps'].items() if n in drop and v.get('sequence')} - {None}
    d['snaps'] = {n: v for n, v in d['snaps'].items() if n not in drop}
    d['conns'] = {k: v for k, v in d.get('conns', {}).items() if not any(e.split(':')[0] in drop for e in k.split())}
    d['snap-cookies'] = {k: v for k, v in d.get('snap-cookies', {}).items() if v not in drop}

    def owner(t):
        x = t.get('data', {})
        hs = x.get('hook-setup', {}).get('snap')
        si = x.get('snap-setup', {}).get('side-info', {}).get('name')
        names = {hs, si, x.get('plug', {}).get('snap'), x.get('slot', {}).get('snap')} - {None}
        names |= set(re.findall(r'"([a-z0-9][a-z0-9-]*)"', t.get('summary', '')))
        return names
    out = {i for i, t in T.items() if owner(t) & drop}
    out |= {i for i, t in T.items() if t.get('data', {}).get('snap-setup-task') in out}
    keep = {i: t for i, t in T.items() if i not in out}

    def through(i, key, seen):             # a kept task that waited for a dropped one now waits for what that one waited for
        r = []
        for j in T[i].get(key) or ():
            if j in seen: continue
            seen.add(j); r += [j] if j not in out else through(j, key, seen)
        return r
    for i, t in keep.items():
        for key in ('wait-tasks', 'halt-tasks'):
            if t.get(key): t[key] = through(i, key, set())
    for i, t in keep.items():
        assert all(i in (keep[j].get('halt-tasks') or ()) for j in t.get('wait-tasks') or ()), 'task %s: waits do not match' % i
    s['tasks'] = keep
    for c in s['changes'].values(): c['task-ids'] = [i for i in c['task-ids'] if i in keep]
    left = json.dumps({'s': d['snaps'], 'c': d['conns'], 'k': d['snap-cookies'], 't': keep})
    bad = [n for n in drop if re.search(r'"%s[":]' % re.escape(n), left)]
    if bad: print('  !! snapd state still names', *bad)
    with open(p, 'w') as f: json.dump(s, f, separators=(',', ':'))
    os.chmod(p, st.st_mode & 0o7777); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns)); gone += 1

# ---- the list of snaps for the first start
p = root + '/var/lib/snapd/seed/seed.yaml'
if os.path.exists(p):
    parts = re.split(r'(?m)^(?=  -(?: |$))', open(p).read())
    keep = [x for x in parts if not re.search(r'(?m)^  (?:- |  )name: %s\s*$' % N, x)]
    names = re.findall(r'(?m)^  (?:- |  )name: (\S+)', ''.join(keep))
    assert parts[0].startswith('snaps:') and {'snapd', 'core24'} <= set(names) and not drop & set(names), 'seed.yaml has another layout'
    with open(p, 'w') as f: f.write(''.join(keep))

# ---- files
S = '/var/lib/snapd/'
for d in ('snaps', 'seed/snaps', 'seed/assertions'): clean(S + d, N + r'_\d+\.(snap|assert)')
clean(S + 'apparmor/profiles', r'snap(-update-ns)?\.%s(\..*)?' % N)
clean(S + 'cgroup', r'snap\.%s\.device' % N); clean(S + 'cookie', r'snap\.' + N); clean(S + 'inhibit', N + r'\.lock'); clean(S + 'sequence', N + r'\.json')
clean(S + 'mount', r'snap\.%s\.(user-)?fstab' % N); clean(S + 'seccomp/bpf', r'snap\.%s\..*' % N); clean(S + 'desktop/applications', N + r'_.*\.desktop')
clean('/etc/udev/rules.d', r'70-snap\.%s\.rules' % N)
for i in ids: rm(root + '/var/cache/snapd/aux/%s.json' % i)
c = root + '/var/cache/apparmor'
for d in os.listdir(c) if os.path.isdir(c) else (): clean('/var/cache/apparmor/' + d, r'snap(-update-ns)?\.%s(\..*)?' % N)
for base in ('/etc/systemd/system', '/etc/systemd/user'):
    for d, _, _ in list(os.walk(root + base)): clean(d[len(root):], r'(snap-%s-\d+\.mount|snap\.%s\..*)' % (U, N))
d = root + S + 'dbus-1/services'
for n in os.listdir(d) if os.path.isdir(d) else ():
    if re.search(r'(snap\.|/snap/bin/)%s\b|SNAP=%s\b|X-Snap=%s\b' % (N, N, N), open(d + '/' + n).read()): rm(d + '/' + n)
d = root + S + 'desktop/applications'
if os.path.isdir(d) and os.listdir(d) == ['mimeinfo.cache']: rm(d + '/mimeinfo.cache')
for d in ('/snap', '/var/snap'): clean(d, N)
d = root + '/snap/bin'
if os.path.isdir(d):
    clean('/snap/bin', N + r'(\..*)?')
    for n in os.listdir(d):
        if os.path.islink(d + '/' + n) and re.match(N + r'(\.|$)', os.readlink(d + '/' + n)): rm(d + '/' + n)

# ---- nothing may be left
left = [os.path.join(d, n)[len(root):] for base in ('/etc/systemd', '/etc/udev/rules.d', '/snap', '/var/snap', S, '/var/cache/apparmor')
        for d, ds, fs in os.walk(root + base) for n in ds + fs if re.search(r'(^|[._-])(%s|%s)([._-]|$)' % (N, U), n) and 'desktop-bootstrap' not in n and not n.startswith('paneless-')
        and not (base == '/var/cache/apparmor' and not n.startswith('snap'))]       # Firefox and Thunderbird as ordinary programs have a profile too
if left: print('  !! left over:', *left[:8])
print('drop-snaps: %d snaps, %d files and folders' % (len(drop), gone))
