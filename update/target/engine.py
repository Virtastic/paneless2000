#!/usr/bin/python3 -I
"""Root side of the update setup (Service Pack Setup). See update/DESIGN.md in the project.
  engine launch [--no-window]   postinst / pkexec: start the service for the person who gave the password, open the wizard on his screen
  engine serve                  the service: a socket only that person can open; takes the words info, start, undo, cancel, bye
  engine resume                 at the start of the computer: finish (or take back) what was cut off, clean up after a good start
  engine offline                the same in systemd's offline update mode: the update that changes the internal name (crossing.py)
  engine busy                   exit 1 while an update is half done
  engine status                 what is installed, as text
Log: /var/log/svcpack.log"""
import fcntl, glob, grp, hashlib, json, os, pwd, re, shutil, signal, socket, stat, struct, subprocess, sys, tarfile, threading, time
sys.path.insert(0, '/usr/lib/paneless/update')
sys.dont_write_bytecode = True
sys.path.append('/usr/lib/python3/dist-packages')
import debfile                                                                          # noqa: E402
import paneless_oldname as oldname                                                      # noqa: E402
import crossing                                                                         # noqa: E402  the update that brings the new internal name

SHARE, V, RUN = '/usr/share/paneless/update', '/var/lib/paneless/update', '/run/paneless-update'
STAGE, PLAN, PENDING, CLEANUP = V + '/stage', V + '/plan.json', V + '/pending', V + '/cleanup'
RELFILE, LOG, DPKG = '/usr/share/paneless/release', '/var/log/svcpack.log', '/var/lib/dpkg'
ENV = dict(PATH='/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin', LC_ALL='C.UTF-8', HOME='/root', DEBIAN_FRONTEND='noninteractive', NEEDRESTART_MODE='l',
           DPKG_FRONTEND_LOCKED='1', W2K_ENGINE='1', APT_LISTCHANGES_FRONTEND='none')
QUIET = dict(ENV, SYSTEMD_OFFLINE='1')      # for dpkg: a new package must not start its service with its own settings; the restart afterwards does what is right
TMP = '.w2k-tmp'
TRIES = 3
MANY = 6, 20                # the same over the change of name, there and back: a power cut counts too, and half way back is no place to stop


class Stop(Exception): """Setup cannot go on; the text is for the person at the screen."""
class Cancelled(Exception): pass


# ------------------------------------------------------------------ helpers
def log(*a):
    line = time.strftime('%Y-%m-%d %H:%M:%S ') + re.sub('(?i)paneless|' + oldname.OLD, 'windows', ' '.join(map(str, a))) + '\n'      # people may open it: no internal names
    try:
        with open(LOG, 'a') as f: f.write(line); f.flush(); os.fsync(f.fileno())
    except OSError: pass


def run(*cmd, timeout=900, quiet=False, **kw):
    if cmd[0][:1] == '/' and not os.path.exists(cmd[0]) and os.path.exists(oldname.to_old(cmd[0])): cmd = (oldname.to_old(cmd[0]), *cmd[1:])      # going back to a release with the old name
    if cmd[:2] == ('/usr/bin/python3', '-I') and not os.path.exists(cmd[2]): cmd = (*cmd[:2], oldname.to_old(cmd[2]), *cmd[3:])
    try: r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', timeout=timeout, env=QUIET if cmd[0] == 'dpkg' else ENV, **kw)
    except (OSError, subprocess.TimeoutExpired) as e: log('!!', *cmd, repr(e)); return 99, str(e)
    if not quiet: log('run', *cmd, '->', r.returncode, ('| ' + ' | '.join(r.stdout.strip().splitlines()[-4:]))[:600] if r.stdout.strip() else '')
    return r.returncode, r.stdout


def fsync_dir(d):
    fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def save(path, obj, mode=0o600):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(os.open(path + TMP, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), 'w') as f: json.dump(obj, f); f.flush(); os.fsync(f.fileno())
    os.replace(path + TMP, path); fsync_dir(os.path.dirname(path))


def load(path, default=None):
    try: return json.load(open(path))
    except (OSError, ValueError): return default


def drop(path):
    try: os.unlink(path); fsync_dir(os.path.dirname(path))
    except FileNotFoundError: pass


def sha(path, algo='sha256'):
    with open(path, 'rb') as f: return hashlib.file_digest(f, algo).hexdigest()


def look(p):
    """What is at p now: {'t': f|l|d|-, 's': hash or link:target, m, u, g, mt}."""
    try: s = os.lstat(p)
    except (FileNotFoundError, NotADirectoryError): return {'t': '-', 's': '-'}
    d = {'m': stat.S_IMODE(s.st_mode), 'u': s.st_uid, 'g': s.st_gid}
    if stat.S_ISLNK(s.st_mode): return {'t': 'l', 's': 'link:' + os.readlink(p), **d}
    if stat.S_ISDIR(s.st_mode): return {'t': 'd', 's': 'd', **d}
    if not stat.S_ISREG(s.st_mode): return {'t': '?', 's': '?', **d}
    return {'t': 'f', 's': sha(p), 'mt': int(s.st_mtime), 'n': s.st_size, **d}


def ids(e):
    """uid, gid of an entry: names (from an image) or numbers (from this machine)."""
    u, g = e.get('u', 0), e.get('g', 0)
    try: u = u if isinstance(u, int) else pwd.getpwnam(u).pw_uid
    except KeyError: u = 0
    try: g = g if isinstance(g, int) else grp.getgrnam(g).gr_gid
    except KeyError: g = 0
    return u, g


def put(p, e, src, sync=True):
    """Make p what e says: temp file, fsync, rename. src: folder with the contents by hash. sync=False: the caller writes thousands of new files to the disk at once"""
    if e['t'] == '-':
        if os.path.lexists(p): os.unlink(p) if not os.path.isdir(p) or os.path.islink(p) else os.rmdir(p)
        return
    if e['t'] == 'd':
        if os.path.lexists(p) and (not os.path.isdir(p)): os.unlink(p)
        os.makedirs(p, exist_ok=True)
        if not os.path.islink(p): os.chown(p, *ids(e)); os.chmod(p, e['m'])
        return
    d, n = os.path.split(p); os.makedirs(d, exist_ok=True); t = '%s/.%s%s' % (d, n[:200], TMP)
    if os.path.lexists(t): os.unlink(t)
    if e['t'] == 'l': os.symlink(e['s'][5:], t); os.lchown(t, *ids(e))
    else:
        with open(src + '/' + e['s'], 'rb') as a, open(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as b:
            shutil.copyfileobj(a, b, 1 << 20); os.fchown(b.fileno(), *ids(e)); os.fchmod(b.fileno(), e['m']); 
            for k, v in e.get('x', {}).items(): os.setxattr(b.fileno(), k, bytes.fromhex(v))
            b.flush()
            if sync: os.fsync(b.fileno())
        os.utime(t, (e.get('mt', time.time()),) * 2)
    if os.path.isdir(p) and not os.path.islink(p): os.rmdir(p)          # only an empty folder can make room
    try: os.replace(t, p)
    except OSError: os.unlink(t); raise


def pretty(p, package=False):
    """File name as the wizard shows it: EXPLORER.DLL. Names of packages are shown as cabinet files."""
    n = re.sub(r'(?i)lib(?=paneless|marco|x)|(paneless|paneless|xubuntu|ubuntu|linux|gnome|xfce4?|xf(?=desktop))[-_.]?|\.cpython-\d+|(\.(pyc|py|so[.\d]*))$', lambda m: '.dll' if m[2] else '', os.path.basename(p)).strip('-_.') or 'setup'
    n = re.sub(r'-[\d.]+(-\d+)?$', '', n) + '.CAB' if package else n if '.' in n else n + '.INF'
    return n.upper()[:40]


def status_field(pk, field):
    return subprocess.run(['dpkg-query', '-W', '-f', '${db:Status-Abbrev}\t${%s}' % field, pk], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=ENV).stdout.partition('\t')


def version(pk):
    st, _, v = status_field(pk, 'Version')
    return v if st[1:2] in 'iWtUF' and st[1:2] else None         # installed or half way: never "removed"


def older(a, b): return subprocess.run(['dpkg', '--compare-versions', a, 'lt', b], env=ENV).returncode == 0
def canon(p): return re.sub(r'^/(bin|sbin|lib|lib64)/', r'/usr/\1/', p)
def diversions():
    try: l = open(DPKG + '/diversions', errors='surrogateescape').read().splitlines()
    except OSError: l = []
    return {canon(a): canon(b) for a, b, c in zip(l[::3], l[1::3], l[2::3]) if c == ':'}


class Stock:
    """Is a file byte for byte what the installed package shipped? Then it is not the owner's work."""
    def __init__(self): self.md5 = None
    def __call__(self, p, cur):
        if self.md5 is None:
            self.md5 = {}
            for f in glob.glob(DPKG + '/info/*.md5sums'):
                for l in open(f, errors='surrogateescape'): h, _, n = l.rstrip('\n').partition('  '); self.md5.setdefault(canon('/' + n), set()).add(h)
            for m in re.finditer(r'^ (/\S+) ([0-9a-f]{32})', open(DPKG + '/status', errors='surrogateescape').read(), re.M): self.md5.setdefault(canon(m[1]), set()).add(m[2])
        return cur['t'] == 'f' and canon(p) in self.md5 and sha(p, 'md5') in self.md5[canon(p)]


def power():
    """(has a battery, plugged in, per cent)"""
    bat, ac, pct, draining = False, False, 100, False
    for d in glob.glob('/sys/class/power_supply/*'):
        r = lambda n: open(d + '/' + n).read().strip() if os.path.exists(d + '/' + n) else ''
        try:
            if r('type') == 'Battery' and r('scope') != 'Device': bat, pct = True, int(r('capacity') or 100); draining = draining or r('status') == 'Discharging'; ac = ac or r('status') in ('Charging', 'Full')
            elif r('type') in ('Mains', 'USB') and r('online') == '1': ac = True
        except (OSError, ValueError): pass
    return bat, ac and not draining or not bat, pct          # a charger that is too weak counts as none


def eve():
    try: return open('/sys/class/dmi/id/product_name').read().strip().lower() == 'eve'
    except OSError: return False


def load_about():
    try: return dict(re.findall(r'^(\w+)=(.*)$', open(SHARE + '/about').read(), re.M))
    except OSError: return {}


def relinfo():
    for f in (RELFILE, crossing.RELEASE_WAS):
        try: return dict(re.findall(r'^(\w+)=(.*)$', open(f).read(), re.M))
        except OSError: pass
    return {}


def fresh(ops, p):
    """did the update bring this program? Not if it only has another name since then"""
    by = {o['p']: o for o in ops}; o, was = by.get(p), by.get(oldname.to_old(p))
    return bool(o) and o['before']['t'] == '-' and not (was and was['before']['t'] != '-')


# ------------------------------------------------------------------ the work
def unsent():
    """users with files changed offline that are not on their server yet; only looks, never follows a link"""
    out = []
    for u in pwd.getpwall():
        if 1000 <= u.pw_uid < 60000:
            for d, _dirs, files in os.walk(os.path.join(u.pw_dir, '.local/share/paneless/offline/files')):
                for n in files:
                    try: mark = os.getxattr(os.path.join(d, n), 'user.offline.dirty', follow_symlinks=False)
                    except OSError: continue
                    if mark == b'1' and u.pw_name not in out: out.append(u.pw_name)
                if u.pw_name in out: break
    return out


class Engine:
    def __init__(self, report=lambda **k: None):
        self.report, self.cancel, self.lock, self.index = report, threading.Event(), None, None
        self.pct, self.title, self.undoing, self.at_boot, self.end = 0, '', False, False, None

    # -- small things
    def step(self, pct, title=None, detail=''):
        self.pct = max(self.pct, pct); self.title = title or self.title
        if self.undoing: self.title = {'Installing files': 'Restoring files', 'Finishing installation': 'Finishing removal'}.get(self.title, self.title); detail = detail.replace('Installing file', 'Restoring file').replace('after install', 'after removal')
        self.report(type='progress', pct=round(self.pct, 1), title=self.title, detail=detail)

    def check_cancel(self):
        if self.cancel.is_set(): raise Cancelled()

    def take_lock(self, wait=600):
        """dpkg's own lock: apt (which is still installing our package at first), Windows Update and we never work at the same time."""
        if self.lock: return
        f, t = open(DPKG + '/lock-frontend', 'w'), time.time()
        while True:
            try: fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except OSError:
                if time.time() - t > wait: raise Stop('Another installation is in progress. Complete that installation before proceeding with this install.')
                time.sleep(.3)
        self.lock = f

    def drop_lock(self):
        if self.lock: self.lock.close(); self.lock = None

    def healthy(self):
        if run('dpkg', '--audit', quiet=True)[1].strip() or os.listdir(DPKG + '/updates'):
            run('dpkg', '--force-confdef', '--force-confold', '--configure', '-a')
            if run('dpkg', '--audit')[1].strip(): raise Stop('An earlier installation did not finish. Open Windows Update to repair it, then run Setup again.')

    def archive(self, n=None): return '%s/archive/%d' % (V, n or self.index['release'])

    # -- 1. payload
    def unpack(self):
        """Every file of the payload against its checksum; the index against the package's own."""
        want = open(SHARE + '/index.sha256').read().strip()
        shutil.rmtree(STAGE, ignore_errors=True); os.makedirs(STAGE + '/b', mode=0o700); os.chmod(V, 0o755)
        try:
            with tarfile.open(SHARE + '/payload.tar.xz', 'r|xz') as t:
                done = 0
                for m in t:
                    data = t.extractfile(m).read()
                    if m.name == 'index.json':
                        if hashlib.sha256(data).hexdigest() != want: raise Stop('The update file is damaged. Copy it again, then run Setup again.')
                        self.index = json.loads(data); self.names = {e['s']: pretty(p) for p, e in self.index['files'].items() if e['t'] == 'f'} | {d['s']: pretty(d['package'], True) for d in self.index['debs']}
                    else:
                        h = m.name[2:]
                        if not re.fullmatch('[0-9a-f]{64}', h) or hashlib.sha256(data).hexdigest() != h: raise Stop('The update file is damaged. Copy it again, then run Setup again.')
                    with open(STAGE + '/' + m.name, 'wb') as f: f.write(data)
                    done += len(data); self.check_cancel()
                    if self.index: self.step(100 * done / max(self.index['bytes'], 1), 'Extracting Files', 'i386\\' + self.names.get(m.name[2:], 'UPDATE.INF'))
        except (tarfile.TarError, OSError, EOFError, ValueError) as e:
            log('payload:', repr(e))
            if isinstance(e, OSError) and e.errno == 28: raise Stop('There is not enough free space on drive C.')
            raise Stop('The update file is damaged. Copy it again, then run Setup again.')
        need = {e['s'] for e in self.index['files'].values() if e['t'] == 'f'} | {d['s'] for d in self.index['debs']}
        if not self.index or any(not os.path.exists(STAGE + '/b/' + h) for h in need): raise Stop('The update file is damaged. Copy it again, then run Setup again.')
        os.makedirs(STAGE + '/debs')
        for d in self.index['debs']: os.link(STAGE + '/b/' + d['s'], '%s/debs/%s_%s_%s.deb' % (STAGE, d['package'], d['version'].replace(':', '%3a'), d['arch']))
        run('sync', '-f', STAGE, quiet=True)

    # -- 2. version
    def identify(self):
        """(release on this machine, share of files that match it). Without a release file: by the files themselves."""
        ix = self.index; now = {p: look(p)['s'] for p, e in ix['files'].items() if e['t'] in 'flw'}
        score = {r: sum(now[p] == ix['files'][p]['old'][str(r)] for p in now) / max(len(now), 1) for r in ix['from']}
        best = max(score, key=lambda r: (score[r], r)); said = int(relinfo().get('RELEASE') or 0)
        log('identify: says', said, 'match', {k: round(v, 3) for k, v in score.items()}, 'already new', sum(now[p] == (e.get('s') or '-') for p, e in ix['files'].items() if p in now), 'of', len(now))
        return (said, 1.0) if said else (best, score[best])

    def check(self):
        ix = self.index; osr = dict(re.findall(r'^(\w+)="?([^"\n]*)', open('/etc/os-release').read(), re.M))
        have, share = self.identify()
        if have > ix['release']: raise Stop('The version of Windows 2000 on this computer is newer than the update you are trying to install. There is no need to install this update.')
        if have == ix['release']: raise Stop('%s is already installed on this computer.' % ix['name'])
        if share < .6 or osr.get('VERSION_ID') != ix['os'] or (have not in ix['from'] and have < min(ix['from'])):
            raise Stop('Setup has detected that the version of the system installed on this computer does not match the update you are applying.')
        if have not in ix['from']: have = max(r for r in ix['from'] if r < have)
        return have

    def check_power(self):
        bat, ac, pct = power()
        if bat and not ac and pct < 50: raise Stop('This computer is running on battery power (%d%%). Connect it to an electrical outlet, then run Setup again.' % pct)

    # -- 3. plan
    def make_plan(self, have):
        """Decide every file and package from what is on the machine now. Nothing is changed here."""
        ix, stock, ops, notes, div = self.index, Stock(), [], [], diversions(); n = len(ix['files'])
        aside = {t for p, t in ix['divert']['add']}; cross = crossing.here(); again = {p for p, t in ix['divert']['add']}; files = ix['files']; aside |= {canon(oldname.to_old(t)) for t in aside if cross}
        for p, t in ix['divert']['drop']:              # a file of ours goes, the package's own comes back
            if p not in again and div.get(p) == t and look(p)['t'] in 'fl' and look(t)['t'] == 'f':
                new = look(t); shutil.copyfile(t, STAGE + '/b/' + new['s']); ops.append({'p': p, 'c': 'program', 'before': look(p), 'after': {k: new[k] for k in ('t', 's', 'm', 'u', 'g', 'mt')}})
        for i, (p, e) in enumerate(sorted(ix['files'].items())):
            if canon(p) in aside: continue
            if i % 20 == 0: self.step(8 + 4 * i / n, 'Inspecting your current configuration', 'Performing inventory'); self.check_cancel()
            q = oldname.to_old(p) if cross else p; was_e = files.get(q) if q != p else None                # the same file under its old name
            cur, c, new = look(p), e['c'], {'t': '-', 's': '-'} if e['t'] in ('w', 'xd') else {k: e[k] for k in ('t', 's', 'm', 'u', 'g', 'mt') if k in e}
            if e['t'] == 'd': new['s'] = 'd'
            op = {'p': p, 'c': c, 'before': cur, 'after': new}
            if e['t'] == 'xd':
                if cur['t'] == 'd': ops.append(op)
                continue
            if cur['s'] == new['s']:
                if new['t'] in 'fd' and (cur['m'] != new['m'] or (cur['u'], cur['g']) != ids(new)) and (e['old'][str(have)] != '-'): ops.append(op)
                continue
            if e['t'] == 'd':
                if cur['t'] == '-': ops.append(op)
                continue
            was = e['old'][str(have)]
            if cross and new['t'] == '-' and oldname.to_new(p) != p and files.get(oldname.to_new(p), {'t': 'w'})['t'] in 'fl':          # it goes on under the new name, with what the owner changed in it (below)
                if cur['t'] in 'fl': ops.append(op)
                continue
            if was_e and new['t'] in 'fl' and cur['t'] == '-' and c in ('config', 'art'):
                now, then = look(q), was_e['old'][str(have)]
                if now['t'] == '-' and then not in '-w': notes.append(['kept', p, 'was deleted on this computer']); continue
                if now['t'] in 'fl' and now['s'] not in was_e['old'].values() and not stock(q, now): op['after'] = crossing.entry(q, look, STAGE + '/b', asis=c != 'config'); ops.append(op); notes.append(['kept', p, 'was changed on this computer']); continue
            if cur['s'] == 'link:%s.distrib' % os.path.basename(p) or cur['s'] == 'link:%s' % os.path.basename(div.get(p, '//')): notes.append(['kept', p, "the package's own version is in use"]); continue
            if cur['t'] == '-':
                if new['t'] == '-': continue
                if was != '-' and was != 'w' and c in ('config', 'art'): notes.append(['kept', p, 'was deleted on this computer']); continue
            elif cur['t'] in 'd?': notes.append(['kept', p, 'something else is there']); continue
            elif cur['s'] not in e['old'].values() and not stock(p, cur):
                if c in ('config', 'art'):
                    notes.append(['kept', p, 'was changed on this computer'])
                    if cross and c == 'config' and cur['t'] in 'fl':
                        mine = crossing.entry(p, look, STAGE + '/b')
                        if mine['s'] != cur['s']: ops.append({**op, 'after': mine})                   # the names in it
                    if c == 'config' and new['t'] == 'f': d = p + '.dpkg-dist'; ops.append({'p': d, 'c': c, 'before': look(d), 'after': {**new, 'm': new['m'] & 0o666}})
                    continue
                if c == 'program': notes.append(['replaced', p, 'had been changed on this computer; the old one is in the archive'])
            ops.append(op)
        # owner took files out of paneless-reapply's care: they stay out
        man = '/usr/share/paneless/reapply/manifest.json'; man_was = oldname.to_old(man)
        if cross and man in files and man_was in files and files[man]['t'] == 'f' and look(man_was)['s'] not in files[man_was]['old'].values():
            for op in ops:
                if op['p'] == man:
                    gone = set(map(oldname.to_new, ix['reapply'])) - {oldname.to_new(e['path']) for e in (load(man_was) or {'files': []})['files']}
                    m = load('%s/b/%s' % (STAGE, op['after']['s'])); m['files'] = [e for e in m['files'] if e['path'] not in gone]; b = json.dumps(m, indent=0, sort_keys=True).encode()
                    h = hashlib.sha256(b).hexdigest(); open(STAGE + '/b/' + h, 'wb').write(b); op['after']['s'] = h; notes.append(['merged', man, '%d entries stay out' % len(gone)])
        for op in ops:
            if op['p'] == man and op['after']['t'] == 'f' and op['before']['s'] not in ix['files'][man]['old'].values() and op['before']['t'] == 'f':
                mine = {e['path'] for e in (load(man) or {'files': []})['files']}; gone = set(ix['reapply']) - mine
                m = load('%s/b/%s' % (STAGE, op['after']['s'])); m['files'] = [e for e in m['files'] if e['path'] not in gone]; b = json.dumps(m, indent=0, sort_keys=True).encode()
                h = hashlib.sha256(b).hexdigest(); open(STAGE + '/b/' + h, 'wb').write(b); op['after']['s'] = h; notes.append(['merged', man, '%d entries stay out' % len(gone)])
        # Pixelbook: copies that its setup made follow the kit
        if eve():
            for src, dst in ix['eve']['copies'].items():
                e = ix['files'].get(src); cur = look(dst)
                if e and e['t'] == 'f' and cur['t'] == 'f' and cur['s'] != e['s']:
                    if cur['s'] in e['old'].values(): ops.append({'p': dst, 'c': 'config', 'before': cur, 'after': {**{k: e[k] for k in ('t', 's', 'u', 'g', 'mt')}, 'm': cur['m']}})
                    else: notes.append(['kept', dst, 'was changed on this computer'])
        if cross:
            self.step(12, 'Inspecting your current configuration', 'Performing inventory'); by = {o['p'] for o in ops}
            for p, after in crossing.extras(set(files), look, STAGE + '/b'):
                if p not in by: ops.append({'p': p, 'c': 'config', 'before': look(p), 'after': after}); by.add(p)
            for p in (crossing.RELEASE_WAS, crossing.HOOK, *glob.glob(crossing.HOOKLIB + '/*')):                    # an earlier way back
                if look(p)['t'] == 'f' and p not in by: ops.append({'p': p, 'c': 'program', 'before': look(p), 'after': {'t': '-', 's': '-'}})
            for o in ops:                                                                      # the archive keeps attributes too
                if o['before']['t'] == 'f' and (x := crossing.attributes(o['p'])): o['before']['x'] = x
        body = ('RELEASE=%d\nNAME=%s\nBUILT=%s\n' % (ix['release'], ix['name'], ix['built'])).encode(); h = hashlib.sha256(body).hexdigest(); open(STAGE + '/b/' + h, 'wb').write(body)
        last = {'p': RELFILE, 'c': 'state', 'before': look(RELFILE), 'after': {'t': 'f', 's': h, 'm': 0o644, 'u': 0, 'g': 0, 'mt': int(time.time())}}
        pk = []
        for d in ix['debs']:
            v = version(d['package']); was = d['old'][str(have)]
            if v is None and was != '-': notes.append(['kept', d['package'], 'package was removed on this computer']); continue
            if v is not None and not older(v, d['version']) and not (v == d['version'] and debfile.pkgsum([''], d['package']) != d['sum']):      # same version, other build: contents decide
                if v != d['version']: notes.append(['kept', d['package'], 'package is newer here: %s, the update has %s' % (v, d['version'])])
                continue
            pk.append({**{k: d[k] for k in ('package', 'version', 'arch', 'auto', 'sum')}, 'before': v, 'before_sum': debfile.pkgsum([''], d['package']), 'file': '%s/debs/%s_%s_%s.deb' % (STAGE, d['package'], d['version'].replace(':', '%3a'), d['arch'])})
        gone = [p for p in ix['drop'] if version(p)]
        if pk:
            rc, out = run('apt-get', '-s', '-y', '-o', 'Debug::NoLocking=1', '--no-install-recommends', '--reinstall', 'install', *[x['file'] for x in pk])
            extra = [m for m in re.findall(r'^Inst (\S+)', out, re.M) if m.split(':')[0] not in [x['package'] for x in pk]]; rem = [m for m in re.findall(r'^Remv (\S+)', out, re.M) if m.split(':')[0] not in ix['drop']]
            if rc or extra or rem: log('packages do not fit', rc, extra, rem, out[-1500:]); raise Stop('Setup cannot update the programs on this computer because they do not fit together with other installed programs. No files were changed. See C:\\WINNT\\svcpack.log.')
        if gone:
            out = run('apt-get', '-s', '-y', '-o', 'Debug::NoLocking=1', 'remove', *gone)[1]
            if set(m.split(':')[0] for m in re.findall(r'^Remv (\S+)', out, re.M)) - set(gone): notes += [['kept', p, 'other programs need this package'] for p in gone]; gone = []
        have_div = diversions()
        plan = {'release': ix['release'], 'name': ix['name'], 'from': have, 'ops': ops, 'last': last, 'packages': pk, 'remove': gone, 'notes': notes, 'steps': ix['steps'],
                'crossing': cross, 'divert': {'add': [x for x in ix['divert']['add'] if x[0] not in have_div or [x[0], have_div[x[0]]] in [list(y) for y in ix['divert']['drop']]], 'drop': [x for x in ix['divert']['drop'] if have_div.get(x[0]) == x[1]]},
                'alts': self.plan_alts(), 'users': [u for u in ix['users']], 'groups': ix['groups'], 'eve_ucm': eve() and any(p.startswith(tuple(ix['eve']['ucm'])) for p in ix['files']),
                'eve_rerun': eve() and any(have < r <= ix['release'] for r in ix['eve']['rerun']), 'links': service_links()}
        for x in notes: log(*x)
        log('plan: %d files, packages: %s' % (len(ops), ' '.join('%s %s->%s' % (x['package'], x['before'], x['version']) for x in pk) or 'none'))
        return plan

    def plan_alts(self):
        out = []; cross = crossing.here()
        for name, new in self.index['alts'].items():
            try: cur = open(DPKG + '/alternatives/' + name).read()
            except OSError: cur = ''
            now = os.readlink('/etc/alternatives/' + name) if os.path.islink('/etc/alternatives/' + name) else ''
            ch = alt_choices(new['text']); mine = alt_choices(cur)
            add = [[new['link'], name, p, *v] for p, v in ch.items() if p not in mine]
            drop_ = [[new['link'], name, p, *v] for p, v in mine.items() if cross and oldname.to_new(p) != p and oldname.to_new(p) in ch]
            to = new['now'] if new['mode'] == 'manual' else oldname.to_new(now) if drop_ and cur.startswith('manual') else ''
            if add or drop_ or (new['mode'] == 'manual' and now != new['now']): out.append({'name': name, 'add': add, 'drop': drop_, 'set': to, 'before': now, 'was_auto': cur.startswith('auto')})
        return out

    def space(self, plan):
        kern = [k for k in glob.glob('/boot/initrd.img-*') if re.search(r'-generic$|-\d+$', k)]
        old = sum(o['before'].get('n', 0) for o in plan['ops']); need = self.index['bytes'] * 2 + old * 2 + 200 * 2**20; boot = sum(os.path.getsize(k) for k in kern) * 1.2 + 50 * 2**20
        s = shutil.disk_usage(V).free; b = shutil.disk_usage('/boot').free
        if os.stat('/boot').st_dev == os.stat(V).st_dev: need += boot
        elif b < boot: raise Stop('There is not enough free space on the startup partition. Setup needs %d MB.' % (boot // 2**20))
        if s < need: raise Stop('There is not enough free space on drive C. Setup needs %d MB, and %d MB is available. Free some space, for example with Disk Cleanup, then run Setup again.' % (need // 2**20, s // 2**20))

    # -- 4. archive
    def make_archive(self, plan):
        """What will be replaced, by hash, and the installed versions of the packages as .deb files."""
        A = self.archive(); shutil.rmtree(A, ignore_errors=True); os.makedirs(A + '/b', mode=0o700); os.chmod(V + '/archive', 0o700)
        todo = [o for o in plan['ops'] + [plan['last']] if o['before']['t'] == 'f']
        for i, o in enumerate(todo):
            self.step(14 + 11 * i / len(todo), 'Backing up files', 'Backing up file ' + pretty(o['p'])); self.check_cancel()
            d = A + '/b/' + o['before']['s']
            if os.path.exists(d): continue
            shutil.copyfile(o['p'], d + TMP)
            if sha(d + TMP) != o['before']['s']: raise Stop('A file changed while Setup was reading it. No files were changed. Run Setup again.')
            os.replace(d + TMP, d)
        for i, x in enumerate([x for x in plan['packages'] if x['before']]):
            self.step(25 + 5 * i / len(plan['packages']), 'Backing up files', 'Backing up file ' + pretty(x['package'], True)); self.check_cancel()
            x['undo'] = debfile.repack(x['package'], [''], A + '/debs', diversions(), lenient=True)
            if not x['undo']: raise Stop('Setup could not archive your current files. No files were changed.')
        for pk in plan['remove'] if plan.get('crossing') else []:                  # it comes back with the old name
            d = debfile.repack(pk, [''], A + '/debs', diversions(), lenient=True)
            if not d: raise Stop('Setup could not archive your current files. No files were changed.')
            plan.setdefault('removed', []).append({'package': pk, 'undo': d})
        save(A + '/undo.json', plan); run('sync', '-f', A, quiet=True)

    # -- 5. doing it
    def apply(self, plan, src=None):
        """Idempotent: looks at each file first, so it can be cut off anywhere and done again."""
        src = src or STAGE + '/b'; ops = plan['ops']; n = max(len(ops), 1); T = 'Installing files'
        for u, tool in [(g, 'groupadd') for g in plan['groups']] + [(u, 'useradd') for u in plan['users']]:
            try: (grp.getgrnam if tool == 'groupadd' else pwd.getpwnam)(u)
            except KeyError: run(tool, '--system', *(['--no-create-home', '--shell', '/usr/sbin/nologin'] + (['-g', u] if u in {g.gr_name for g in grp.getgrall()} else []) if tool == 'useradd' else []), u)
        for p, t in plan['divert']['add']: self.divert(p, t)
        gone = [o for o in ops if o['after']['t'] == '-']; here = [o for o in ops if o['after']['t'] != '-']; many = plan.get('crossing')
        if many: here.sort(key=lambda o: o['before']['t'] != '-'); first = sum(o['before']['t'] == '-' for o in here)                 # what is new first: nothing uses it yet
        for i, o in enumerate(here + sorted(gone, key=lambda o: o['p'], reverse=True)):      # new things first, then what goes, deepest first
            self.step(30 + 25 * i / n, T, ('Installing file ' if o['after']['t'] != '-' else 'Removing file ') + pretty(o['p']))
            if many and i == first: os.sync()
            if many and i == len(here): self.alternatives(plan)                # the start picture: a start after a cut shows the new one, not the one that goes now
            self.one(o['p'], o['before'], o['after'], src, many and i < first)
        self.packages(plan, 55, 70); again = {p for p, t in plan['divert']['add']}
        for p, t in plan['divert']['drop']:
            if p in diversions() and p not in again:
                run('dpkg-divert', '--local', '--no-rename', '--remove', p)
                if os.path.lexists(t): os.replace(t, p)
        self.step(70, 'Updating the registry keys', '')
        self.alternatives(plan)
        for a in plan['alts']:
            for x in a.get('drop', []): run('update-alternatives', '--remove', x[1], x[2])
        if plan.get('crossing'): crossing.moves(log=log)
        keep = {o['p'] for o in ops} | set(plan['links'])                      # a new package switches its own services on; ours decide
        if any(not x['before'] for x in plan['packages']):
            for l in service_links():
                if l not in keep: log('service link of a new package taken away:', l); drop(l)
        self.actions(plan, src)
        put(plan['last']['p'], plan['last']['after'], src)

    def alternatives(self, plan, back=False):
        for a in plan['alts']:
            for x in a.get('drop', []) if back else a['add']: run('update-alternatives', '--install', x[0], x[1], x[2], x[3], *[y for s in x[4] for y in ['--slave', *s]])
            if not back and a['set']: run('update-alternatives', '--set', a['name'], a['set'])
            if back and not a['was_auto'] and a['before']: run('update-alternatives', '--set', a['name'], a['before'])

    def divert(self, p, t):
        """The package's own file moves aside, as it is on this machine now (it may be newer than the one in the image)."""
        have = diversions().get(p)
        if have == t: return
        if have:                                                                 # the same diversion under another name
            run('dpkg-divert', '--local', '--no-rename', '--remove', p)
            if os.path.lexists(have): os.replace(have, t)
        elif os.path.lexists(w := oldname.to_old(t)) and w != t or os.path.lexists(w := oldname.to_new(t)) and w != t: os.replace(w, t)      # cut off between the two
        elif Stock()(p, look(p)) and not os.path.lexists(t): shutil.copy2(p, t + TMP); s = os.stat(p); os.chown(t + TMP, s.st_uid, s.st_gid); os.replace(t + TMP, t); os.sync()
        run('dpkg-divert', '--local', '--no-rename', '--divert', t, '--add', p)

    def one(self, p, before, after, src, alone=False):
        """alone: a new file while nothing else runs (crossing.py), so whatever is there is our own from before a cut, perhaps not whole"""
        cur = look(p)
        if cur['s'] == after['s'] and (after['t'] not in 'fd' or (cur['m'], cur['u'], cur['g']) == (after['m'], *ids(after))): return
        if cur['s'] not in (before['s'], after['s']) and not (alone and cur['t'] in 'fl'): log('kept', p, 'changed while Setup was running'); return
        try: put(p, after, src, not alone)
        except OSError as e:
            if e.errno == 39: log('kept', p, 'folder is not empty')
            else: raise

    def packages(self, plan, a, b):
        todo = [x for x in plan['packages'] if version(x['package']) != x['version'] or debfile.pkgsum([''], x['package']) != x['sum'] or status_field(x['package'], 'Version')[0][:3] != 'ii ']
        if os.listdir(DPKG + '/updates') or run('dpkg', '--audit', quiet=True)[1].strip(): run('dpkg', '--force-confdef', '--force-confold', '--configure', '-a')
        todo = [x for x in todo if not (version(x['package']) and older(x['version'], version(x['package'])))]
        if todo and self.dpkg([x['file'] for x in todo], a, b): raise RuntimeError('dpkg failed')
        for x in plan['packages']:
            if not x['before']: run('apt-mark', 'auto' if x['auto'] else 'manual', x['package'])
        if plan['remove']: run('dpkg', '--remove', *[p for p in plan['remove'] if version(p)] or ['--help'])

    def dpkg(self, files, a, b, *extra):
        """0 if all went well. A group that fails does not keep the others from being tried: the undo needs as much as possible in its place."""
        groups, done, rc = debfile.waves(files), 0, 0
        for g in groups: rc = self.dpkg_group(g, a + (b - a) * done / len(files), a + (b - a) * (done + len(g)) / len(files), *extra) or rc; done += len(g)
        return rc

    def dpkg_group(self, files, a, b, *extra):
        r, w = os.pipe(); lf = subprocess.Popen(['sed', '-u', 's/paneless\\|%s/windows/gI' % oldname.OLD], stdin=subprocess.PIPE, stdout=open(LOG, 'a'), stderr=subprocess.DEVNULL, start_new_session=True).stdin; i = 0; own = {os.path.basename(f).split('_')[0] for f in files}; log('dpkg -i', *map(os.path.basename, files))
        p = subprocess.Popen(['dpkg', '--auto-deconfigure', '--force-confdef', '--force-confold', *extra, '--status-fd', str(w), '-i', *files], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, env=QUIET, pass_fds=(w,)); os.close(w)
        for line in open(r, errors='replace'):
            m = re.match(r'status: (\S+): (unpacked|installed|half-installed)', line)
            if m and m[1].split(':')[0] in own: i += 1; self.step(min(b, a + (b - a) * i / (3 * len(files))), 'Installing files', 'Installing file ' + pretty(m[1].split(':')[0], True))
        rc = p.wait(); lf.close(); log('dpkg ->', rc); return rc

    def actions(self, plan, src):
        """Everything that is made from other files, for the folders that changed."""
        P = [o['p'] for o in plan['ops']]; pk = plan['packages']; hit = lambda *x: any(re.search(y, p) for p in P for y in x)
        for x in pk:
            for f in glob.glob('%s/info/%s*.list' % (DPKG, x['package'])): P += open(f, errors='surrogateescape').read().splitlines()
        S = lambda c, d='': self.step(c, 'Updating the registry keys', d)
        if hit(r'^/usr/share/glib-2.0/schemas/'): S(71); run('glib-compile-schemas', '/usr/share/glib-2.0/schemas')
        for t in sorted({m[1] for p in P if (m := re.match(r'(/usr/share/icons/[^/]+)/', p))}):
            S(72)
            if os.path.exists(t + '/index.theme'): run('gtk-update-icon-cache', '-f', '-t', '-q', t)
        for d in ('/usr/share/applications', '/usr/local/share/applications'):
            if hit('^' + d): S(74); run('update-desktop-database', '-q', d)
        if hit('^/usr/share/mime/packages/'): S(75); run('update-mime-database', '/usr/share/mime')
        if hit('^/usr/share/fonts/', '^/etc/fonts/', '^/usr/local/share/fonts/'): S(76); run('fc-cache', '-f')
        if hit(r'^/usr/lib/.*\.so', r'^/etc/ld\.so\.conf'): S(77); run('ldconfig')
        if hit(r'immodules|gtk-3\.0/3\.0\.0/immodules'): run('sh', '-c', '/usr/lib/x86_64-linux-gnu/libgtk-3-0t64/gtk-query-immodules-3.0 --update-cache')
        if hit(r'hwdb\.d/'): S(77); run('systemd-hwdb', 'update')
        if hit(r'udev/rules\.d/'): run('udevadm', 'control', '--reload')
        if hit(r'^/etc/dconf/'): run('dconf', 'update')
        if hit(r'systemd/', r'^/etc/systemd'): run('systemctl', 'daemon-reload')
        if hit('^/usr/share/themes/PANELESS/', '^/etc/fonts/', '^/usr/share/wine/fonts/', '/paneless-win2k/tahomabd'): S(78); run('/usr/local/lib/paneless/futureapps/flatpak-share')
        if hit('^/usr/share/%s-games/' % oldname.OLD) and not os.path.isdir('/usr/share/paneless-games'): pass
        elif hit('^/usr/share/paneless-games/'):      # install-games works with copies of these two; without the games there are none
            for n in ('paneless-game', 'paneless-games-folders'):
                if os.path.isfile('/usr/local/bin/' + n): run('install', '-m755', '/usr/share/paneless-games/' + n, '/usr/local/bin/' + n)
        if hit('/applications/', '/startmenu/', '/panelmenus/', 'stock-apps'): S(79); run('/usr/local/lib/paneless/panelmenus/allusers')
        if plan['eve_rerun']: run('/usr/local/sbin/pixelbook-setup')
        elif plan['eve_ucm']: run('/usr/local/sbin/pixelbook-setup', '--ucm-only')
        if eve() and run('/usr/local/sbin/pixelbook-setup', '--ucm-check')[0]: log('!! speaker profile is not the reviewed one; pinning it again'); run('/usr/local/sbin/pixelbook-setup', '--ucm-only')
        if hit('^/usr/share/wine/fonts/', '/wine/real-tahoma-bold', '/paneless-win2k/tahomabd'): run('/usr/lib/paneless/wine/real-tahoma-bold.sh')
        S(80); run('/usr/local/sbin/paneless-reapply')
        for o in plan['ops']: self.one(o['p'], o['before'], o['after'], src)      # nothing of the above may have taken one back
        os.sync()
        if hit(r'^/usr/share/plymouth/', r'^/etc/plymouth/', r'^/(etc|usr/lib)/(modprobe|modules-load|dracut|initramfs-tools|plymouth)', r'udev/(rules|hwdb)\.d/', '^/usr/lib/firmware/', '^/usr/sbin/plymouthd'): self.initrds()
        if hit(r'^/etc/grub\.d/', r'^/etc/default/grub', '^/usr/share/paneless/grub/'): self.bootmenu()

    def swap(self, new, live):
        """Boot files: the old one stays under a second name until the next good start, because GRUB does not read ext4's journal."""
        with open(new, 'rb') as f: os.fsync(f.fileno())
        old = live + '.w2k-old'
        if os.path.exists(live) and not os.path.exists(old): os.link(live, old)
        os.replace(new, live); fsync_dir(os.path.dirname(live)); os.sync()

    def initrds(self):
        ks = [os.path.basename(k)[8:] for k in sorted(glob.glob('/boot/vmlinuz-*')) if not k.endswith(('.w2k-old', '.old')) and os.path.isdir('/lib/modules/' + os.path.basename(k)[8:])]
        for i, k in enumerate(ks):
            self.step(82 + 14 * i / len(ks), 'Finishing installation', 'Running processes after install'); live = '/boot/initrd.img-' + k; new = live + '.w2k-new'
            rc, out = run('dracut', '--force', new, k); lst = run('lsinitrd', new, quiet=True) if not rc else (1, '')
            if rc or lst[0] or not any(w + '.plymouth' in lst[1] for w in oldname.both('paneless')) or (os.path.exists(live) and os.path.getsize(new) < os.path.getsize(live) * .6): log('!! new', live, 'is not usable, the old one stays'); drop(new); continue
            os.chmod(new, stat.S_IMODE(os.stat(live).st_mode) if os.path.exists(live) else 0o600); self.swap(new, live)

    def bootmenu(self):
        self.step(96, 'Finishing installation', 'Running processes after install'); live = '/boot/grub/grub.cfg'; new = live + '.w2k-new'
        rc, out = run('grub-mkconfig', '-o', new)
        if rc or not os.path.exists(new) or not re.search(r'^\s*linux\s', open(new, errors='replace').read(), re.M) or run('grub-script-check', new)[0]: log('!! new boot menu is not usable, the old one stays', out[-400:]); drop(new); return
        os.chmod(new, stat.S_IMODE(os.stat(live).st_mode)); self.swap(new, live)

    # -- whole runs
    def install(self, keep_archive=True):
        """The wizard's Next on the last question."""
        if os.path.exists(PENDING): raise Stop('Setup is still updating this computer. Restart it, then try again.')
        self.take_lock(); inh = inhibit()
        try:
            self.step(0, 'Inspecting your current configuration', 'Inspecting:'); self.check_power(); self.healthy()
            if not self.index or not os.path.isdir(STAGE + '/debs'): self.unpack(); self.pct = 0
            have = self.check(); plan = self.make_plan(have)
            self.step(12, 'Checking for necessary space', 'Estimating space for installation'); self.space(plan)
            if plan['crossing']: self.check_cancel(); self.at_restart({'phase': 'planned', 'release': plan['release'], 'keep_archive': bool(keep_archive)}); stop_inhibit(inh); return self.report(**self.end)
            self.make_archive(plan); plan['keep_archive'] = bool(keep_archive); save(PLAN, plan); os.sync(); self.check_cancel()
        except BaseException:
            if not os.path.exists(PENDING):
                drop(PLAN)
                if self.index: shutil.rmtree(self.archive(), ignore_errors=True)
            stop_inhibit(inh); raise
        save(PENDING, {'phase': 'applying', 'tries': 0, 'release': plan['release']}); self.report(type='nocancel')
        try: self.finish()
        finally: stop_inhibit(inh)
        self.report(**self.end)                       # last of all: Finish restarts the computer, and nothing may hold that up

    def at_restart(self, pend):
        """All of it happens at the next start of the computer, before anybody can log on and with nothing else running (crossing.py)."""
        save(PENDING, {'tries': 0, 'offline': True, 'jumps': 0, **pend}); offline_next(); os.sync(); log('goes on at the next start:', pend['phase'], pend['release'])
        self.step(100, 'Finishing installation', ''); self.end = dict(type='done', kept=[], ok=True)

    def planned(self, pend):
        """The start after Setup: decide again, because people went on working. Nothing is changed before the plan and the archive are complete."""
        try:
            if pend['tries'] >= TRIES: raise Stop('Setup was interrupted.')
            pend['tries'] += 1; save(PENDING, pend); self.index = load(STAGE + '/index.json'); self.healthy(); have = self.check()
            plan = self.make_plan(have); self.space(plan); self.make_archive(plan); plan['keep_archive'] = pend['keep_archive']; save(PLAN, plan); os.sync()
        except Exception as e:
            log('!! nothing was changed:', repr(e)); save(V + '/failed', {'name': (load(STAGE + '/index.json') or {}).get('name', 'Update'), 'undo': True}, 0o644)
            drop(PLAN); drop(PENDING); shutil.rmtree(self.archive(pend['release']), ignore_errors=True); shutil.rmtree(STAGE, ignore_errors=True); save(CLEANUP, {'remove': True, 'wait': True}); raise
        save(PENDING, {**pend, 'phase': 'applying', 'tries': 0})

    def finish(self):
        """Carry out PLAN; also after a cut. After TRIES starts that did not get through: take it back."""
        pend = load(PENDING, {})
        if pend.get('phase') == 'undoing': return self.undo_run(pend)
        if pend.get('phase') == 'planned': self.planned(pend); pend = load(PENDING, {})
        plan = load(PLAN)
        if not plan: log('!! no plan, nothing can be finished'); drop(PENDING); raise Stop('Setup did not finish.')
        pend['tries'] = pend.get('tries', 0) + 1; save(PENDING, pend); log('applying, try', pend['tries'])
        if pend['tries'] > (MANY[0] if plan.get('crossing') else TRIES): return self.give_up(plan)
        try: self.apply(plan)
        except Exception as e:
            log('!! failed:', repr(e))
            if isinstance(e, OSError) and e.errno not in (5, 28, 30): pass
            return self.give_up(plan)
        if plan.get('crossing'):
            for x in plan.get('removed', []):                                                     # dpkg still lists the package that has a new name; its last script has nothing to do then
                if status_field(x['package'], 'Version')[0][1:2] == 'c': run('dpkg', '--purge', x['package'])
            crossing.accounts(log=log, step=lambda i, n: self.step(96.5, 'Finishing installation', 'Saving personal settings')); crossing.sweep(log=log)
        self.step(97, 'Finishing installation', 'Performing cleanup')
        inst = [x for x in load(V + '/installed.json', []) if x['release'] != plan['release']] + [{'release': plan['release'], 'name': plan['name'], 'from': plan['from'], 'date': time.strftime('%Y-%m-%d'), 'time': int(time.time()), 'archive': plan['keep_archive'],
                'size': sum(os.path.getsize(f) for f in glob.glob(self.archive(plan['release']) + '/*/*')) if plan['keep_archive'] else 0}]
        save(V + '/installed.json', inst, 0o644); save(V + '/steps.json', {'release': plan['release'], 'from': plan['from'], 'steps': plan['steps']}, 0o644); save(CLEANUP, {}); os.sync()
        drop(PENDING); drop(PLAN); drop(V + '/failed'); shutil.rmtree(STAGE, ignore_errors=True)
        if not plan['keep_archive']: shutil.rmtree(self.archive(plan['release']), ignore_errors=True)
        try: os.truncate(SHARE + '/payload.tar.xz', 0)          # done with it
        except OSError: pass
        os.sync(); log('done: release', plan['release']); self.step(100, 'Finishing installation', '')
        self.end = dict(type='done', kept=[x[1] for x in plan['notes'] if x[0] == 'kept' and x[1].startswith('/')], ok=True)

    def give_up(self, plan):
        log('taking the update back'); save(PENDING, {'phase': 'undoing', 'tries': 0, 'release': plan['release'], 'failed': True}); self.undo_run(load(PENDING))

    def uninstall(self, release):
        inst = load(V + '/installed.json', [])
        if not inst or inst[-1]['release'] != release or not inst[-1]['archive']: raise Stop('The files that are needed to remove this update were not archived.')
        efs = '/usr/local/libexec/paneless-efs-helper'                              # without it and its packages nobody could open an encrypted file any more
        if os.path.exists(efs) and fresh((load(self.archive(release) + '/undo.json') or {}).get('ops', []), efs) and run('env', '-u', 'PKEXEC_UID', efs, 'left')[0]:
            raise Stop('This computer has encrypted files, which could not be opened any more without this update. Clear "Encrypt contents to secure data" in the Properties of every encrypted file and folder, also of other users, and then remove the update.')
        off = '/usr/lib/paneless/offline/offlined.py'                               # without it nothing brings files changed offline to their server
        if os.path.exists(off) and fresh((load(self.archive(release) + '/undo.json') or {}).get('ops', []), off) and (who := unsent()):
            raise Stop('Files that were changed while working offline are not on the network yet (%s). Click Synchronize on the Tools menu of a folder window, also as the other users, and then remove the update.' % ', '.join(who))
        self.take_lock(); inh = inhibit()
        try:
            self.check_power(); self.healthy()
            if (load(self.archive(release) + '/undo.json') or {}).get('crossing'): self.report(type='nocancel'); self.undoing = True; self.at_restart({'phase': 'undoing', 'release': release})
            else: save(PENDING, {'phase': 'undoing', 'tries': 0, 'release': release}); self.report(type='nocancel'); self.undo_run(load(PENDING))
        finally: stop_inhibit(inh)
        self.report(**self.end)

    def undo_run(self, pend):
        pend['tries'] = pend.get('tries', 0) + 1; save(PENDING, pend); A = self.archive(pend['release']); plan = load(A + '/undo.json'); src = A + '/b'
        if not plan or pend['tries'] > (MANY[1] if plan.get('crossing') else TRIES): log('!! undo given up'); save(V + '/failed', {'name': plan['name'] if plan else 'Update', 'undo': False}, 0o644); drop(PENDING); raise Stop('Setup could not restore all files. See C:\\WINNT\\svcpack.log.')
        log('undo of release', pend['release'], 'try', pend['tries']); self.undoing = True; n = max(len(plan['ops']), 1)
        acct = '/usr/local/lib/paneless/security/acctpolicy.py'                      # its rules for logons and passwords must not outlive it
        if os.path.exists(acct) and fresh(plan['ops'], acct): run('/usr/bin/python3', '-I', acct, 'off')
        hrs = '/usr/local/lib/paneless/security/logonhours.py'                       # logon hours would go on, with no window left that takes them away
        if os.path.exists(hrs) and fresh(plan['ops'], hrs): run('/usr/bin/python3', '-I', hrs, 'off')
        sr = '/usr/local/lib/paneless/security/secrights.py'                         # who may log on, shut down, set the clock: everybody as before
        if os.path.exists(sr) and fresh(plan['ops'], sr): run('/usr/bin/python3', '-I', sr, 'off')
        dom = '/usr/local/libexec/paneless-domain-helper'                            # a member of a domain goes back to its workgroup while the program for it is there
        if os.path.exists(dom) and fresh(plan['ops'], dom): run('/usr/bin/python3', '-I', dom, '--leave')
        for h in ('efs', 'quota', 'ras', 'ics', 'audit', 'print', 'tcpfilter', 'adapter'):                                              # what they switched on goes with them: PAM profile, units, quotas of the drives, open ports, forwarded calls
            h = '/usr/local/libexec/paneless-%s-helper' % h
            if os.path.exists(h) and fresh(plan['ops'], h): run('env', '-u', 'PKEXEC_UID', h, 'off')
        for h, cmd in (('/usr/local/libexec/paneless-hibernate', None), ('/usr/local/libexec/paneless-printhours', None), ('/usr/local/libexec/paneless-wsdd', None), ('/usr/local/libexec/paneless-ups', ('systemctl', 'disable', '--now', 'paneless-ups.service')), ('/usr/local/libexec/paneless-messenger', ('systemctl', 'disable', '--now', 'paneless-messenger.service')),
                       ('/usr/local/libexec/paneless-remote-shutdown', ('sh', '-c', "echo '{\"do\": \"remote-shutdown\", \"accounts\": []}' | PKEXEC_UID=0 /usr/local/libexec/paneless-share-helper")),
                       ('/usr/lib/systemd/system/paneless-sfc.service', ('/usr/local/libexec/paneless-sfc-helper', 'cancel')),
                       ('/usr/local/libexec/paneless-cmdtools-helper', ('sh', '-c', "echo '{\"servers\": []}' | /usr/local/libexec/paneless-cmdtools-helper sntp")),
                       ('/usr/lib/paneless/fax/paneless-faxd', ('systemctl', 'disable', '--now', 'paneless-fax.service')),
                       ('/usr/lib/cups/backend/panelessfax', ('sh', '-c', "lpstat -v 2>/dev/null | sed -n 's|^device for \\([A-Za-z0-9_-]*\\): panelessfax:/.*|\\1|p' | while read -r p; do lpadmin -x \"$p\"; done"))):     # C:\hiberfil.sys is as large as the memory
            if os.path.exists(h) and fresh(plan['ops'], h): run(*(cmd or (h, 'off')))
        since = self.since(plan, A) if plan.get('crossing') else []; again = {p for p, t in plan['divert']['drop']}
        for p, t in plan['divert']['drop']: self.divert(p, t)
        # /etc/apparmor.d/local: a removed package leaves its profile behind (a settings file), and AppArmor reports an error without the file that it includes
        new = [o for o in plan['ops'] if o['before']['t'] == '-' and not o['p'].startswith('/etc/apparmor.d/local/')]   # put back first, then take away what was new, deepest first
        first = [o for o in plan['ops'] if o['before']['t'] != '-']; many = plan.get('crossing'); k = 0
        if many: first.sort(key=lambda o: o['after']['t'] != '-'); k = sum(o['after']['t'] == '-' for o in first)
        for i, o in enumerate(first + sorted(new, key=lambda o: o['p'], reverse=True)):
            if many and i == k: os.sync()
            if many and i == len(first): self.alternatives(plan, True)
            self.step(5 + 45 * i / n, 'Restoring files', 'Restoring file ' + pretty(o['p'])); self.back(o, src, many and i < k)
        have = diversions()
        for p, t in plan['divert']['add']:
            if p in have and p not in again:
                run('dpkg-divert', '--local', '--no-rename', '--remove', p)
                if os.path.lexists(t): os.replace(t, p)
        if os.listdir(DPKG + '/updates') or run('dpkg', '--audit', quiet=True)[1].strip(): run('dpkg', '--force-confdef', '--force-confold', '--configure', '-a')
        def ours(x):
            """Is it still as the update left it, or half way? A version that came later stays; one that the owner removed stays away."""
            st, _, v = status_field(x['package'], 'Version')
            if st[:1] != 'i' and x['before'] or st[1:2] in ('', 'n', 'c'): return False
            if st[1:2] == 'H' or st[2:3] == 'R': return True                        # cut off while dpkg was unpacking it: it may have no version now
            if st[:3] != 'ii ': return v in (x['version'], x['before'])
            return v == x['version'] and debfile.pkgsum([''], x['package']) != x['before_sum']
        half = [x['file'] for x in plan['packages'] if plan.get('removed') and not x['before'] and re.match('.(H|.R)', status_field(x['package'], 'Version')[0]) and os.path.exists(x['file'])]
        if half: self.dpkg(half, 50, 52)                                        # cut off while it took the place of the package with the old name: only whole can it be taken off again
        old = [x['undo'] for x in plan['packages'] if x.get('undo') and ours(x)]; new = [x['package'] for x in plan['packages'] if not x['before'] and ours(x)]
        look2 = [x['undo'] for x in plan['packages'] if x['package'] == 'wine-paneless-look' and x.get('undo') in old]
        if look2 and run('dpkg', '--compare-versions', version('wine-paneless-look') or '0', 'ge', '10.0~repack-12ubuntu1+paneless2', quiet=True)[0] == 0:
            pend['readd'] = look2; save(PENDING, pend); run('dpkg', '--remove', 'wine-paneless-look')        # it puts Wine's stock files back itself; dpkg would delete them on the way down to +paneless1
        old += [f for f in pend.get('readd', []) if f not in old]                                          # taken off before a power cut
        if plan.get('removed') and new: run('dpkg', '--remove', '--force-remove-reinstreq', *new); new = []                 # the old package cannot come while the one that took its place is there
        old += [x['undo'] for x in plan.get('removed', []) if version(x['package']) is None and x['undo'] not in old]
        if old and self.dpkg(old, 50, 68, '--force-downgrade') and self.dpkg(old, 50, 68, '--force-downgrade'): log('!! some packages could not be put back')
        if new and not set(m.split(':')[0] for m in re.findall(r'^Remv (\S+)', run('apt-get', '-s', '-y', '-o', 'Debug::NoLocking=1', 'remove', *new)[1], re.M)) - set(new): run('dpkg', '--remove', *new)
        for x in plan['packages'] if plan.get('removed') else []:
            if not x['before'] and status_field(x['package'], 'Version')[0][1:2] == 'c': run('dpkg', '--purge', x['package'])        # as on the way here
        if run('dpkg', '--audit', quiet=True)[1].strip(): log('!! packages are not in order after the undo'); pend['broken'] = True
        self.alternatives(plan, True)
        for a in plan['alts']:
            for x in a['add']: run('update-alternatives', '--remove', x[1], x[2])
            if a['was_auto']: run('update-alternatives', '--auto', a['name'])
        back = {**plan, 'ops': [{'p': o['p'], 'before': o['after'], 'after': o['before']} for o in plan['ops'] if not o['p'].startswith('/etc/apparmor.d/local/')], 'eve_rerun': False}
        if plan.get('crossing'):
            crossing.moves(True, log)
            for p, e in since:
                if e['t'] == '-' or look(p)['s'] != e['s']: put(p, e, A + '/since')
        self.actions(back, src); self.back(plan['last'], src)
        if plan.get('crossing'): return self.returned(pend, plan)
        inst = [x for x in load(V + '/installed.json', []) if x['release'] != pend['release']]
        save(V + '/installed.json', inst, 0o644); save(CLEANUP, {'remove': not inst}); drop(V + '/steps.json')
        if pend.get('broken'): save(V + '/failed', {'name': plan['name'], 'undo': False}, 0o644)
        elif pend.get('failed') and self.at_boot: save(V + '/failed', {'name': plan['name'], 'undo': True}, 0o644)       # userstep tells it at the next logon
        os.sync(); drop(PENDING); drop(PLAN); shutil.rmtree(A, ignore_errors=True); shutil.rmtree(STAGE, ignore_errors=True); log('undone: release', pend['release'])
        self.step(100, 'Finishing installation', ''); self.end = dict(type='done', kept=[], ok=not pend.get('failed'), undone=True)
        self.demote()

    def since(self, plan, A):
        """What has been set since the update, under the old names: the release that comes back shall have it. Worked out once, before anything is put back."""
        f = A + '/since.json'
        if (l := load(f)) is not None: return l
        shutil.rmtree(A + '/since', ignore_errors=True); os.makedirs(A + '/since', mode=0o700); ops = {o['p']: o for o in plan['ops']}
        still = {p for p, o in ops.items() if look(p)['s'] == o['after']['s']}; out = []
        if load(V + '/installed.json', []):                                             # taken back while it was going in: nobody has used it
            out = [[p, e] for p, e in crossing.extras(still, look, A + '/since', back=True)]
            for p, o in ops.items():                                                    # deleted or switched off since then
                q = oldname.to_old(p)
                if q != p and o['c'] == 'config' and o['after']['t'] != '-' and look(p)['t'] == '-': out.append([q, {'t': '-', 's': '-'}])
        save(f, out); run('sync', '-f', A, quiet=True); return out

    def returned(self, pend, plan):
        """The end of the way back over the change of name: accounts, and the update program that was here before."""
        left = crossing.accounts(True, log, lambda i, n: self.step(97, 'Finishing installation', 'Saving personal settings'))
        if left or crossing.away(): crossing.leave_hook()
        crossing.sweep(True, log); prev = sorted(glob.glob(crossing.PREV + '/*.deb')); name_ = {'name': plan['name'], 'undo': not pend.get('broken')}; v = V; bad = pend.get('failed') or pend.get('broken')
        os.sync(); log('undone: release', pend['release'])
        if prev:                                                                        # it has the same package name: this program goes with it
            v = crossing.STATE_WAS + '/update'; os.makedirs(v, exist_ok=True); save(v + '/cleanup', {})
            if bad: save(v + '/failed', name_, 0o644)
            run('dpkg', '--force-downgrade', '--force-confdef', '--force-confold', '-i', prev[-1])
            f = oldname.to_old(SHARE) + '/payload.tar.xz'
            if not os.path.exists(f): os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w').close()
            run('systemctl', 'daemon-reload'); shutil.rmtree(V, ignore_errors=True); crossing.sweep(True, log)
            try: os.rmdir(crossing.STATE)
            except OSError: pass
        else:
            save(V + '/installed.json', [], 0o644); save(CLEANUP, {'remove': True, 'wait': True}); drop(V + '/steps.json')
            if bad: save(V + '/failed', name_, 0o644)
            os.sync(); drop(PENDING); drop(PLAN); shutil.rmtree(self.archive(pend['release']), ignore_errors=True); shutil.rmtree(STAGE, ignore_errors=True); self.demote()
        self.step(100, 'Finishing installation', ''); self.end = dict(type='done', kept=[], ok=not pend.get('failed'), undone=True)

    def back(self, o, src, alone=False):
        cur = look(o['p']); left = '%s/.%s%s' % (os.path.dirname(o['p']), os.path.basename(o['p'])[:200], TMP)
        if os.path.lexists(left): os.unlink(left)                          # from a cut while it was being written
        if cur['s'] == o['before']['s'] and (cur['t'] not in 'fd' or (cur['m'], cur['u'], cur['g']) == (o['before']['m'], o['before']['u'], o['before']['g'])): return
        if cur['s'] != o['after']['s'] and not (alone and cur['t'] in 'fl'): log('kept', o['p'], 'changed since the update'); return
        try: put(o['p'], o['before'], src, not alone)
        except OSError as e: log('kept', o['p'], repr(e))

    def demote(self):
        """The setup program stays for now, but as version 0: so apt takes any update file again, this one too (it would say "already installed" and do nothing)."""
        try:
            self.take_lock(); f = SHARE + '/payload.tar.xz'
            if os.path.exists(f): os.truncate(f, 0)
            d = debfile.repack(debfile.PACKAGE, [''], V + '/self', {}, lenient=True, version='0')
            if d: run('dpkg', '--force-downgrade', '-i', d)
        except Exception as e: log('!! demote:', repr(e))
        shutil.rmtree(V + '/self', ignore_errors=True)

    def remove_self(self):
        """The setup package goes when it is not needed: cancelled, or nothing left to undo. Old boot files wait for a good start first."""
        prev = sorted(glob.glob(crossing.PREV + '/*.deb')) if crossing.here() else []
        if prev: self.take_lock(); run('dpkg', '--force-downgrade', '-i', prev[-1]); shutil.rmtree(V, ignore_errors=True); return       # the update was not wanted: the older one's program comes back
        if os.path.exists(CLEANUP): save(CLEANUP, {'remove': True}); return self.demote()
        self.take_lock(); run('dpkg', '--purge', debfile.PACKAGE); shutil.rmtree(V, ignore_errors=True)
        try: os.rmdir(os.path.dirname(V))
        except OSError: pass

    def cleanup(self):
        """After a good start with the new boot files."""
        if os.path.islink(crossing.LINK) and os.readlink(crossing.LINK) == V: drop(crossing.LINK)
        for f in glob.glob('/boot/*.w2k-old') + glob.glob('/boot/*.w2k-new') + glob.glob('/boot/grub/*.w2k-old') + glob.glob('/boot/grub/*.w2k-new*') + glob.glob('/usr/share/glib-2.0/schemas/gschemas.compiled.??????'): drop(f)      # the last: glib's own temp file after a cut
        have, src = '/boot/grub/themes/ntldr/', '/usr/share/%s/grub/themes/ntldr/' % (oldname.OLD if crossing.here() else 'paneless')
        for d in glob.glob(have + '*x*') if os.path.isdir(src) else []:                  # copies of theme sizes that this release does not have
            if re.fullmatch(r'\d+x\d+', os.path.basename(d)) and not os.path.exists(src + os.path.basename(d)) and os.path.isdir(d) and not os.path.islink(d): shutil.rmtree(d, ignore_errors=True)
        if (load(CLEANUP) or {}).get('wait'): save(CLEANUP, {'remove': True}); return            # this start is the one that tells what happened
        gone = (load(CLEANUP) or {}).get('remove') and not load(V + '/installed.json', []); drop(CLEANUP); log('cleaned up after a good start')
        if gone and (version(debfile.PACKAGE) == '0' or crossing.here()): self.remove_self()


def alt_choices(text):
    """{path: [priority, [[slave link, slave name, slave path]...]]} from /var/lib/dpkg/alternatives/NAME."""
    l = text.split('\n'); i, sl, out = 2, [], {}
    while i + 1 < len(l) and l[i]: sl.append((l[i], l[i + 1])); i += 2
    i += 1
    while i < len(l) and l[i]:
        out[l[i]] = [l[i + 1], [[lk, nm, l[i + 2 + k]] for k, (nm, lk) in enumerate(sl) if l[i + 2 + k]]]; i += 2 + len(sl)
    return out


def service_links(): return sorted(p for r in ('/etc/systemd/system', '/etc/systemd/user') for p in glob.glob(r + '/**', recursive=True) if os.path.islink(p))


def inhibit():
    """No sleep, shutdown or lid switch while files are being replaced."""
    try: return subprocess.Popen(['systemd-inhibit', '--what=shutdown:sleep:handle-lid-switch', '--who=Windows 2000 Setup', '--why=Setup is updating Windows', 'cat'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError: return None


def stop_inhibit(p):
    if p:
        p.stdin.close()
        try: p.wait(5)
        except subprocess.TimeoutExpired: p.kill()


# ------------------------------------------------------------------ service
class Server:
    def __init__(self):
        self.clients, self.guard, self.worker, self.last, self.left = [], threading.Lock(), None, None, time.time(); self.engine = Engine(self.send); self.did = False
        own = load(RUN + '/owner.json', {}); self.uid = own.get('uid', 0); os.makedirs(RUN, exist_ok=True); os.chmod(RUN, 0o755); path = RUN + '/sock'
        if os.path.exists(path): os.unlink(path)
        self.s = socket.socket(socket.AF_UNIX); old = os.umask(0o177); self.s.bind(path); os.umask(old); os.chown(path, self.uid, 0); self.s.listen(4); self.s.settimeout(1)

    def send(self, **k):
        if k['type'] in ('progress', 'done', 'error', 'nocancel'): self.last = k
        data = (json.dumps(k) + '\n').encode()
        with self.guard:
            for c in list(self.clients):
                try: c.sendall(data)
                except OSError: self.clients.remove(c)

    def work(self, fn, *a):
        if self.worker and self.worker.is_alive(): return
        def go():
            try: fn(*a)
            except Stop as e: log('stopped:', e); self.send(type='error', text=str(e), pending=os.path.exists(PENDING))
            except Cancelled: log('cancelled'); self.send(type='cancelled'); self.bye()
            except Exception as e:
                import traceback; log('!!', traceback.format_exc()); self.send(type='error', text='Setup did not finish because of an error (%s). See C:\\WINNT\\svcpack.log.' % type(e).__name__, pending=os.path.exists(PENDING))
        self.engine.pct = 0; self.did = True; self.worker = threading.Thread(target=go, daemon=False); self.worker.start()

    def prepare(self):
        """While the welcome page is on the screen: wait for apt, then find out whether this update fits here."""
        e = self.engine
        if os.path.exists(PENDING): raise Stop('Setup is still updating this computer. Restart it, then try again.')
        if not os.path.getsize(SHARE + '/payload.tar.xz'): raise Stop('Windows 2000 is already up to date with this update. To run Setup again, open the update file.')
        try: e.unpack(); e.take_lock(); e.check()
        except BaseException: e.index = None; shutil.rmtree(STAGE, ignore_errors=True); raise
        e.drop_lock(); self.send(type='ready')

    def bye(self):
        """Closed without installing: nothing stays behind."""
        self.engine.index = None; shutil.rmtree(STAGE, ignore_errors=True)
        if not os.path.exists(PENDING):
            if not load(V + '/installed.json', []): self.engine.remove_self()
            elif version(debfile.PACKAGE) != '0' and int(load_about().get('RELEASE', 0)) != load(V + '/installed.json')[-1]['release']: self.engine.demote()      # an update that was not wanted: free its space
        os._exit(0)

    def talk(self, c):
        cred = struct.unpack('3i', c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if cred[1] not in (0, self.uid): c.close(); return
        with self.guard: self.clients.append(c)
        if os.path.exists(PENDING): c.sendall(b'{"type": "nocancel"}\n')
        if self.last and (self.last['type'] != 'progress' or self.worker and self.worker.is_alive()): c.sendall((json.dumps(self.last) + '\n').encode())
        try:
            for line in c.makefile('r'):
                w = line.split()
                if not w: continue
                if w[0] == 'info' and not (self.worker and self.worker.is_alive()): self.work(self.prepare)
                elif w[0] == 'start': self.join(); self.engine.cancel.clear(); self.work(self.engine.install, 'archive' in w[1:])
                elif w[0] == 'undo' and len(w) == 2 and w[1].isdigit() and not (self.worker and self.worker.is_alive()): self.work(self.engine.uninstall, int(w[1]))      # already going on: just listen
                elif w[0] == 'cancel': self.engine.cancel.set()
                elif w[0] == 'bye' and not os.path.exists(PENDING) and not (self.worker and self.worker.is_alive()): self.bye()
        except (OSError, ValueError): pass
        with self.guard:
            if c in self.clients: self.clients.remove(c)
        self.left = time.time()

    def join(self):
        if self.worker: self.worker.join()

    def loop(self):
        if os.path.exists(PENDING): log('going on after a cut'); self.work(self.resume)
        while True:
            try: c, _ = self.s.accept(); c.settimeout(None); threading.Thread(target=self.talk, args=(c,), daemon=True).start()
            except TimeoutError: pass
            if not self.clients and not (self.worker and self.worker.is_alive()) and time.time() - self.left > 120: log('nobody there, service ends'); self.bye() if not os.path.exists(PENDING) else None; return

    def resume(self):
        if load(PENDING, {}).get('offline'): raise Stop('Setup is still updating this computer. Restart it, then try again.')
        self.engine.take_lock(); inh = inhibit()
        try: self.engine.finish()
        finally: stop_inhibit(inh)
        self.send(**self.engine.end)


def offline_next():
    """the next start is systemd's offline update mode"""
    if os.path.lexists(crossing.LINK): os.unlink(crossing.LINK)
    os.symlink(V, crossing.LINK); fsync_dir('/')


def jump():
    """An update that has to run alone was cut off, or the mode was not entered: start into it again. A few times, then it goes on right here."""
    pend = load(PENDING, {})
    if not pend.get('offline') or pend.get('jumps', 0) >= TRIES: return False
    pend['jumps'] = pend.get('jumps', 0) + 1; save(PENDING, pend); offline_next(); os.sync(); log('starting again into the update mode', pend['jumps'])
    if run('systemctl', 'reboot', '--no-block')[0]: return False
    time.sleep(90); return True


def keep_unit():
    """The way back takes this program's own service file away while it runs. systemd then forgets the long time limit and the restart afterwards at its next reload, and ends us in the last second
    (release 22 after an update file: the start stood still at 97 %). A copy in /run counts instead, until the restart."""
    u = 'paneless-update-offline.service'
    try: os.makedirs('/run/systemd/system', exist_ok=True); shutil.copyfile('/usr/lib/systemd/system/' + u, '/run/systemd/system/' + u)
    except OSError as e: log('!! no copy of the service file:', repr(e))


def boot_resume(offline=False):
    if offline and os.path.lexists(crossing.LINK): os.unlink(crossing.LINK); fsync_dir('/')          # first of all: whatever happens now, the next start is a normal one
    if offline: keep_unit()
    if not offline and os.path.exists(PENDING) and jump(): return
    def show(**k):
        if k['type'] == 'progress':
            t = 'Please wait while Windows updates your files... %d%%' % k['pct']
            if t != show.last: show.last = t; subprocess.run(['plymouth', 'display-message', '--text=' + t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    show.last = ''; e = Engine(show); e.at_boot = True
    crossed = load(PENDING, {}).get('offline')
    if os.path.exists(PENDING):
        log('start of the computer: going on'); e.take_lock(60)
        try: e.finish()
        except Exception as x: log('!!', repr(x))
        subprocess.run(['plymouth', 'hide-message', '--text=' + show.last], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # In a normal start: what runs now still has the other names. In the update mode: the unit's own SuccessAction is gone when the way back has replaced its file
        if crossed or offline: run('systemctl', 'reboot', '--no-block'); time.sleep(0 if offline else 90)
        # this start still used the old boot files: they are cleaned up at the next one
    elif os.path.exists(CLEANUP): e.cleanup()


def launch(window=True):
    """Whoever gave the password (pkexec or sudo) owns the wizard; his screen is found through the program that asked."""
    if not crossing.here():                                                 # the two old paths in this package are for releases up to 23 only
        for f in ('/usr/lib/paneless/update/setup', '/usr/share/paneless/update/about'):
            old = oldname.to_old(f)
            if old == f: continue
            drop(old)
            for d in (os.path.dirname(old), os.path.dirname(os.path.dirname(old))):
                try: os.rmdir(d)                                            # only while empty
                except OSError: pass
    pid, uid, env = os.getpid(), None, {}
    for k in ('PKEXEC_UID', 'SUDO_UID'):
        if os.environ.get(k): uid = int(os.environ[k])
    for _ in range(30):
        try: pid = int(re.search(r'^PPid:\s+(\d+)', open('/proc/%d/status' % pid).read(), re.M)[1]); raw = open('/proc/%d/environ' % pid, 'rb').read(); own = os.stat('/proc/%d' % pid).st_uid
        except (OSError, TypeError): break
        if pid <= 1: break
        e = dict(x.split('=', 1) for x in raw.decode(errors='surrogateescape').split('\0') if '=' in x)
        if uid is None: uid = next((int(e[k]) for k in ('PKEXEC_UID', 'SUDO_UID') if e.get(k, '').isdigit()), None)
        if uid is not None and own == uid and e.get('DISPLAY'): env = e; env['W2K_FROM'] = str(pid); break
    if uid is None: print('Windows 2000 update files are ready. Open the update file from the desktop to run Setup.'); return
    os.makedirs(RUN, exist_ok=True); save(RUN + '/owner.json', {'uid': uid}); subprocess.run(['systemctl', 'daemon-reload'], stderr=subprocess.DEVNULL)
    subprocess.run(['systemctl', 'reset-failed', 'paneless-update.service'], stderr=subprocess.DEVNULL); subprocess.run(['systemctl', 'restart' if not os.path.exists(PENDING) else 'start', '--no-block', 'paneless-update.service'])
    if not window or not env: return
    p = pwd.getpwuid(uid); ok = re.compile(r'(DISPLAY|XAUTHORITY|DBUS_SESSION_BUS_ADDRESS|LANG|LANGUAGE|LC_\w+|XDG_\w+|GTK\w*|GDK_\w+|NO_AT_BRIDGE|DESKTOP_SESSION|SESSION_MANAGER|W2K_FROM|PANELESS_\w+)$')
    env = {k: v for k, v in env.items() if ok.match(k)}; env.update(HOME=p.pw_dir, USER=p.pw_name, LOGNAME=p.pw_name, SHELL=p.pw_shell, PATH='/usr/local/bin:/usr/bin:/bin')
    old = oldname.to_old('/usr/lib/paneless/update/setup')                  # Windows Update of release 23 waits for a program with this name
    subprocess.Popen([old if crossing.here() and os.path.exists(old) else '/usr/lib/paneless/update/setup'], env=env, user=uid, group=p.pw_gid, extra_groups=os.getgrouplist(p.pw_name, p.pw_gid), cwd='/', start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(a):
    if a[:1] == ['busy']: return 1 if os.path.exists(PENDING) else 0
    if a[:1] == ['status']: print(relinfo(), load(V + '/installed.json', []), load(PENDING, {}) if os.access(PENDING, os.R_OK) else os.path.exists(PENDING)); return 0
    if os.geteuid(): print(__doc__); return 2
    os.umask(0o022)
    if a[:1] == ['launch']: launch('--no-window' not in a)
    elif a == ['serve']: signal.signal(signal.SIGPIPE, signal.SIG_IGN); Server().loop()
    elif a == ['resume']: boot_resume()
    elif a == ['offline']: boot_resume(True)
    else: print(__doc__); return 2
    return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
