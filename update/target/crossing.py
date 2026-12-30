"""The update that changes this system's internal name (release 23 or older -> 24 or newer), and the way back. Used by the engine; see DESIGN.md, "The new name".
Nothing of it happens while people work: Setup only checks and unpacks, then the computer starts once into systemd's offline update mode (system-update.target:
no logon, no other service), does everything there and starts again. Until then the old system is untouched, afterwards the new one is complete.
The engine's plan covers every file (archived, idempotent, undone by the archive). This adds what the lists of releases cannot know: files that programs and
people made on this computer under the old name, state folders, and each account's settings (oldname/carry.py, run as the person)."""
import glob, hashlib, os, pwd, re, shutil, stat, subprocess, sys, tempfile
import paneless_oldname as O
import carry

HERE = os.path.dirname(os.path.abspath(__file__))
RELEASE_WAS = '/usr/share/%s/release' % O.OLD
STATE_WAS, STATE = '/var/lib/' + O.OLD, '/var/lib/' + O.NEW
BEFORE, PREV = STATE + '/update/before', STATE + '/update/prev'             # the older update program's own state, and its package: for the way back
HOOK, HOOKLIB = '/etc/X11/Xsession.d/19%s-carry' % O.OLD, '/usr/local/lib/%s-carry' % O.OLD          # left on a computer that went back: accounts that were away
LINK = '/system-update'                                                 # systemd.offline-updates(7)
# Settings that are searched for the word, in names and in texts
PLACES = ('/etc', '/var/lib/AccountsService/users', '/var/lib/samba/private', '/var/lib/samba/usershares', '/var/lib/pam', '/var/spool/cron', '/var/lib/flatpak/overrides', '/var/lib/systemd/timers',
          '/var/lib/systemd/deb-systemd-helper-enabled', '/var/lib/systemd/deb-systemd-user-helper-enabled', '/boot/grub')
# Programs people had installed by us (install-games): only files with the word in their names
MADE = ('/usr/local', '/usr/share/applications', '/usr/share/icons/hicolor', '/usr/share/desktop-directories', '/usr/share/%s-games')
# whole folders that get the other name in one step; %s is the word
MOVES = ('/var/lib/%s', '/var/lib/%s-*', '/var/cache/%s-*', '/var/cache/%s', '/opt/%s-games', '/var/log/%s*', '/var/log/lightdm/%s*', '/var/lib/lightdm/.cache/%s*')
NOT = re.compile(r'^/etc/((passwd|group|shadow|gshadow|subuid|subgid)-?|hostname|hosts|fstab|mtab|machine-id|ld\.so\.cache|resolv\.conf|\.pwd\.lock|alternatives/.*|ssl/.*|rc[0-9S]\.d/.*|udev/hwdb\.bin|xml/.*)$'
                 r'|^/boot/grub/(grub\.cfg|grubenv|fonts/|locale/|[^/]*-(efi|pc)/|themes/).*|/__pycache__/|\.pyc$|\.w2k-|\.carry-tmp$')
JUNK = re.compile(r'/(__pycache__/.*|icon-theme\.cache|gschemas\.compiled|\.uuid|fonts\.(dir|scale))$|\.pyc$')
CACHES = ('/usr/share/%s/All Users', '/usr/share/%s/update', '/usr/lib/%s/update')           # made again under the other name; the last two are the few old paths in our own package


def here():
    """is this a computer with the old name?"""
    return os.path.exists(RELEASE_WAS)


def walk(places):
    for top in places:
        if os.path.lexists(top) and not carry.isdir(top): yield top; continue
        for d, dirs, files in os.walk(top):
            for n in [n for n in dirs if os.path.islink(d + '/' + n)] + files: yield d + '/' + n


def attributes(p):
    out = {}
    for a in os.listxattr(p, follow_symlinks=False): out[a] = os.getxattr(p, a, follow_symlinks=False).hex()
    return out


def entry(p, look, store, back=False, asis=False):
    """what the file at p becomes: an entry like those of the plan, its contents put into the folder `store`; the same text -> the same hash"""
    e = look(p); e = {k: e[k] for k in ('t', 's', 'm', 'u', 'g', 'mt') if k in e}
    if e['t'] == 'l': e['s'] = 'link:' + O.text(e['s'][5:], back); return e
    b = None if asis else carry.settings(p); b = O.text(b, back) if b is not None else open(p, 'rb').read(); e['s'] = hashlib.sha256(b).hexdigest()
    if not os.path.exists(store + '/' + e['s']):
        with open(store + '/' + e['s'] + '.part', 'wb') as f: f.write(b); f.flush(); os.fsync(f.fileno())
        os.replace(store + '/' + e['s'] + '.part', store + '/' + e['s'])
    x = attributes(p)
    return {**e, 'x': x} if x else e


def extras(known, look, store, back=False):
    """[(path, what it becomes)] for files with the word that the plan does not know: made by programs or people on this computer"""
    out, w = [], O.word(back)
    for p in walk(PLACES + tuple(m % w if '%s' in m else m for m in MADE)):
        if p in known or NOT.search(p) or p in (HOOK, RELEASE_WAS): continue
        named = w in p.lower() and carry.name(p, back) != p
        if not named and not p.startswith(PLACES): continue
        try:
            if os.path.islink(p): inside = O.text(os.readlink(p), back) != os.readlink(p)
            elif not stat.S_ISREG(os.lstat(p).st_mode): continue
            else: b = carry.settings(p); inside = b is not None and w.encode() in b.lower() and O.text(b, back) != b
            if not named and not inside: continue
            e = entry(p, look, store, back)
        except FileNotFoundError: continue                                  # a lock or a queue file that has just gone
        if named: out += [(carry.name(p, back), e), (p, {'t': '-', 's': '-'})]
        else: out.append((p, e))
    return out


def moves(back=False, log=lambda *a: None):
    """State folders get the other name. A rename each, so an encrypted folder (its key belongs to the folder) and everything else inside stays what it is."""
    w = O.word(back); c = carry.Carry(back); aside = (STATE_WAS if back else STATE) + '/aside'
    old, new = (BEFORE, STATE_WAS + '/update') if back else (STATE_WAS + '/update', BEFORE)
    if os.path.isdir(old) and not os.path.lexists(new): os.makedirs(os.path.dirname(new), exist_ok=True); os.rename(old, new)
    for m in MOVES:
        for p in sorted(glob.glob(m % w)):
            if p == STATE and back:                                          # our own state lies in it until the very end
                for n in sorted(os.listdir(p)):
                    if n != 'update': carry.move(p + '/' + n, STATE_WAS + '/' + n, aside)
            else: carry.move(p, carry.name(p, back), aside)
    skip = re.compile(r'^/var/lib/[^/]+/(efs|update|aside|appimages/[^/]+/|domain/cache)(/|$)').search
    for m in MOVES[:2]:
        for p in sorted(glob.glob(m % O.word(not back))):
            if carry.isdir(p) and not p.endswith('-games'): c.tree(p, aside, skip)
    for f in c.failed: log('!! state:', f)


def sweep(back=False, log=lambda *a: None):
    """What is left of the folders with the other name: things that are made again, and empty folders. Anything else stays and is written down."""
    w = O.word(back)
    for c in CACHES:
        if os.path.isdir(c % w) and not (back and c.endswith('/update')): shutil.rmtree(c % w, ignore_errors=True)
    for top in sorted({p for g in ('/usr/*/*', '/usr/share/*/*', '/usr/share/fonts/*/*', '/usr/local/*/*', '/etc/*', '/etc/*/*', '/var/lib/*', '/usr/lib/python3/dist-packages/__pycache__/*') for p in glob.glob(g) if w in p.lower()}):
        if JUNK.search(top) and not carry.isdir(top): os.unlink(top); continue
        if not carry.isdir(top) or back and top.startswith(STATE): continue
        for d, dirs, files in os.walk(top, topdown=False):
            for n in files:
                if JUNK.search(d + '/' + n): os.unlink(d + '/' + n)
                else: log('left', d + '/' + n)
            try: os.rmdir(d)
            except OSError: pass


def people():
    """accounts of this computer whose folder is here"""
    return [u for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000 and os.path.isdir(u.pw_dir) and os.stat(u.pw_dir).st_uid == u.pw_uid]


def accounts(back=False, log=lambda *a: None, step=lambda i, n: None):
    """Each account's settings, as that account. Who cannot be done now is done at his next logon. -> names of those"""
    left, all_ = [], people()
    for i, u in enumerate(all_):
        step(i, len(all_)); t = tempfile.mkdtemp(prefix='w2k-settings-', dir='/run'); os.chown(t, u.pw_uid, u.pw_gid)
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=u.pw_dir, USER=u.pw_name, LOGNAME=u.pw_name, SHELL='/bin/sh', XDG_RUNTIME_DIR=t, GVFS_DISABLE_FUSE='1')
        try:
            r = subprocess.run(['dbus-run-session', '--', 'python3', '-I', '-W', 'ignore', HERE + '/carry.py', 'home', *(['--back'] if back else [])], env=env, cwd='/', user=u.pw_uid, group=u.pw_gid,
                               extra_groups=os.getgrouplist(u.pw_name, u.pw_gid), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors='replace', timeout=300, start_new_session=True)
            ok = r.returncode == 0; log('settings of', u.pw_name, r.stdout.strip()[-1500:], '' if ok else r.stderr.strip()[-800:])
        except (OSError, subprocess.TimeoutExpired) as e: ok = False; log('!! settings of', u.pw_name, repr(e))
        if not ok: left.append(u.pw_name)
        shutil.rmtree(t, ignore_errors=True)
    return left


def away():
    """may there be accounts whose folder is not here now? Members of a domain, folders on the network, or somebody's folder without an account"""
    known = {os.path.realpath(u.pw_dir) for u in people()}
    return any(1000 <= u.pw_uid < 60000 and not os.path.isdir(u.pw_dir) for u in pwd.getpwall()) or \
        any(os.path.isdir(d + '/.config/' + O.NEW) and os.path.realpath(d) not in known for d in glob.glob('/home/*') + glob.glob('/home/*/*'))


def leave_hook():
    """The way back, for accounts that were away: the old system knows nothing of the new names, so the small program stays there for their next logon."""
    os.makedirs(HOOKLIB, exist_ok=True)
    for n in ('carry.py', 'paneless_oldname.py'): shutil.copyfile(HERE + '/' + n, HOOKLIB + '/' + n); os.chmod(HOOKLIB + '/' + n, 0o644)
    with open(HOOK + '.part', 'w') as f: f.write('timeout 60 /usr/bin/python3 -I %s/carry.py home --back --logon >/dev/null 2>&1 || true\n' % HOOKLIB)
    os.chmod(HOOK + '.part', 0o644); os.replace(HOOK + '.part', HOOK)
