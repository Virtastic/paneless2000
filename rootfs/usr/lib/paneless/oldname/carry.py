#!/usr/bin/python3 -I
"""Settings from before the change of this system's internal name (release 24) are carried over to the new one, and back when the update is removed.
  carry.py home [--back]    the account that runs it: at each logon (Xsession.d/19paneless-oldname), and for every account while the update is installed
Always run as the person, never as root in his folder: a link in it then leads to nothing he could not open himself.
Every file is replaced whole (new file beside it, written to the disk, renamed) and every step looks first: it can be cut off anywhere and run again.
Only the places listed here are looked at. A person's documents, and paths into his own folders inside a settings file, are never changed."""
import errno, glob, hashlib, json, os, re, signal, stat, subprocess, sys, time
sys.dont_write_bytecode = True
sys.path += [os.path.dirname(os.path.abspath(__file__)), '/usr/lib/python3/dist-packages']       # the update brings its own copy
import paneless_oldname as O                                                            # noqa: E402

TMP, BIG = '.carry-tmp', 48 << 20


# ------------------------------------------------------------------ files (also used by the update's engine)
def name(n, back=False):
    """a file name with the other name in it"""
    return O.to_old(n) if back else O.to_new(n)


def settings(path):
    """the contents if it is a settings text, else None: no program, picture, database, key or certificate"""
    try:
        with open(path, 'rb') as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode) or os.fstat(f.fileno()).st_size > BIG: return None
            b = f.read()
    except OSError: return None
    return None if b'\0' in b or b'-----BEGIN ' in b else b


def isdir(p): return os.path.isdir(p) and not os.path.islink(p)


def rewrite(path, data):
    """new contents; rights, owner, dates and attributes stay"""
    st = os.stat(path, follow_symlinks=False); d, n = os.path.split(path); t = '%s/.%s%s' % (d, n[:200], TMP)
    if os.path.lexists(t): os.unlink(t)
    fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with open(fd, 'wb') as f:
            f.write(data)
            if (st.st_uid, st.st_gid) != (os.geteuid(), os.getegid()):
                try: os.fchown(fd, st.st_uid, st.st_gid)
                except PermissionError: os.fchown(fd, -1, st.st_gid)
            for a in os.listxattr(path, follow_symlinks=False):
                try: os.setxattr(fd, a, os.getxattr(path, a, follow_symlinks=False))
                except OSError as e:
                    if e.errno not in (errno.EPERM, errno.ENOTSUP): raise
            os.fchmod(fd, stat.S_IMODE(st.st_mode)); f.flush(); os.fsync(fd)
        os.utime(t, ns=(st.st_atime_ns, st.st_mtime_ns)); os.replace(t, path)
    except BaseException:
        if os.path.lexists(t): os.unlink(t)
        raise


def relink(path, to):
    d, n = os.path.split(path); t = '%s/.%s%s' % (d, n[:200], TMP); st = os.lstat(path)
    if os.path.lexists(t): os.unlink(t)
    os.symlink(to, t)
    if os.geteuid() == 0: os.lchown(t, st.st_uid, st.st_gid)
    os.replace(t, path)


def move(old, new, aside):
    """old gets the name new. Both there: folders are put together, of two files the later one counts and the other is kept in `aside`."""
    if not os.path.lexists(old): return
    if not os.path.lexists(new):
        os.makedirs(os.path.dirname(new), exist_ok=True); os.rename(old, new); return
    if isdir(old) and isdir(new):
        for n in os.listdir(old): move(old + '/' + n, new + '/' + n, aside + '/' + os.path.basename(new))
        os.rmdir(old); return
    a, b = os.lstat(old), os.lstat(new); os.makedirs(aside, mode=0o700, exist_ok=True); keep = '%s/%s' % (aside, os.path.basename(new)); n = 1
    while os.path.lexists(keep): n += 1; keep = '%s/%s.%d' % (aside, os.path.basename(new), n)
    if a.st_mtime_ns <= b.st_mtime_ns or isdir(new): os.rename(old, keep)
    else: os.rename(new, keep); os.rename(old, new)


class Carry:
    def __init__(self, back=False, trusted=None):
        self.back, self.word, self.done, self.failed, self.trusted = back, O.word(back), 0, [], trusted

    def has(self, s): return self.word in (s.decode('latin-1') if isinstance(s, bytes) else s).lower()

    def text(self, p):
        """the words inside one file or link"""
        try:
            if os.path.islink(p):
                t = os.readlink(p); n = O.text(t, self.back) if self.has(t) else t
                if n != t: relink(p, n); self.done += 1
                return
            b = settings(p)
            if b is None or not self.has(b): return
            n = O.text(b, self.back)
            if n == b: return
            if p.endswith('.desktop') and self.trusted: self.trusted(p, b, n)
            rewrite(p, n); self.done += 1
        except OSError as e: self.failed.append('%s: %s' % (p, e))

    def rename(self, p, aside):
        """the word in the last part of the name -> the name it has now"""
        d, n = os.path.split(p); m = name(n, self.back)
        if m == n: return p
        try: move(p, d + '/' + m, aside); self.done += 1
        except OSError as e: self.failed.append('%s: %s' % (p, e)); return p
        return d + '/' + m

    def tree(self, top, aside, skip=lambda p: False, names=True):
        """everything inside top; not top itself"""
        try: inside = sorted(os.listdir(top))
        except OSError as e:
            if e.errno not in (errno.ENOENT, errno.ENOTDIR): self.failed.append('%s: %s' % (top, e))
            return
        for n in inside:
            p = top + '/' + n
            if n.endswith(TMP):
                if not isdir(p): os.unlink(p)                            # from a cut
                continue
            if names: p = self.rename(p, aside)
            if skip(p): continue
            if isdir(p): self.tree(p, aside, skip, names)
            else: self.text(p)


# ------------------------------------------------------------------ one account
# inside our own folders: what is a person's work or data, or made again when it is missing, is not touched
WORK = re.compile(r'/(%s|%s)(-games)?/(offline/files|clipbook|shellnew|cards|prefixes|wine|logs|mht|temp|exe-icons|netauth|win2k-assets|aside)(/|$)' % (O.NEW, O.OLD))
# only the first level is looked at: folders and files of ours beside those of other programs
LEVEL = ('.config', '.local/share', '.local/state', '.cache', '.themes', '.icons', '.wine')
# settings of the desktop: names and words, all the way down
TREES = ('.config/gtk-2.0', '.config/gtk-3.0', '.config/gtk-4.0', '.config/fontconfig', '.config/Thunar', '.config/environment.d', '.config/systemd/user',
         '.config/autostart', '.config/menus', '.config/qt5ct', '.config/qt6ct', '.local/share/applications', '.local/share/mime/packages', '.local/share/desktop-directories',
         '.local/share/flatpak/overrides')
FILES = ('.config/mimeapps.list', '.config/kdeglobals', '.config/Trolltech.conf', '.config/user-dirs.dirs', '.config/picom.conf', '.gtkrc-2.0', '.Xresources', '.xscreensaver',
         '.wine/system.reg', '.wine/user.reg', '.wine/userdef.reg', '.wine/dosdevices/*', '.local/share/*-games/wine/*/*.reg', '.config/libreoffice/*/user/registrymodifications.xcu')
MOZILLA = ('.config/mozilla/firefox/*', '.mozilla/firefox/*', '.thunderbird/*', '.config/thunderbird/*')


def desktop_folder(home, conf):
    try: m = re.search(r'^XDG_DESKTOP_DIR="(?:\$HOME/)?([^"]+)"', open(conf + '/user-dirs.dirs').read(), re.M); return os.path.join(home, m[1])
    except (OSError, TypeError): return home + '/Desktop'


def trust():
    """The desktop starts a shortcut without asking while its checksum is noted. A new text needs a new note, but only where the old one was right;
    the note is written first, so after a cut either text still counts."""
    try:
        import gi; from gi.repository import Gio, GLib                   # noqa: F401
    except ImportError: return None
    KEY = 'metadata::xfce-exe-checksum'; h = lambda b: hashlib.sha256(b).hexdigest()
    def note(p, old, new):
        f = Gio.File.new_for_path(p)
        try:
            if f.query_info(KEY, 0, None).get_attribute_string(KEY) in (h(old), h(new)): f.set_attribute_string(KEY, h(new), 0, None)
        except GLib.Error: pass
    return note


def gsettings(c, conf):
    """values in dconf, a database of its own. Only when the word is in it."""
    try:
        with open(conf + '/dconf/user', 'rb') as f:
            if not c.has(f.read()): return
    except OSError: return
    try:
        import gi; from gi.repository import Gio, GLib                   # noqa: F401
        src = Gio.SettingsSchemaSource.get_default()
        for s in src.list_schemas(True)[0]:
            g = Gio.Settings.new(s)
            for k in src.lookup(s, True).list_keys():
                v = g.get_user_value(k)
                if v is None or not c.has(v.print_(True)): continue
                if g.set_value(k, GLib.Variant.parse(v.get_type(), O.text(v.print_(True), c.back))): c.done += 1
        Gio.Settings.sync()
    except Exception as e: c.failed.append('dconf: %r' % e)


def home(back=False, logon=False):
    H = os.path.expanduser('~'); conf = os.environ.get('XDG_CONFIG_HOME') or H + '/.config'
    if os.geteuid() == 0 or not os.path.isdir(H): return None
    if logon:                                                            # left over from an earlier session: it would write its old values over the new ones
        for p in glob.glob('/proc/[0-9]*'):
            try:
                with open(p + '/comm') as f:
                    if os.stat(p).st_uid == os.getuid() and f.read().strip() == 'xfconfd': os.kill(int(p[6:]), signal.SIGTERM)
            except OSError: pass
    c = Carry(back, trust()); aside = '%s/.local/share/%s/aside' % (H, name(O.NEW, back)); mine = name(O.NEW, back)
    c.tree(conf + '/xfce4', aside)                                       # first: the panel's buttons
    for d in LEVEL:
        top = H + '/' + d
        try: found = sorted(os.listdir(top))
        except OSError: continue
        for n in found:
            p = c.rename(top + '/' + n, aside) if c.has(n) else top + '/' + n
            if isdir(p) and mine in os.path.basename(p).lower() and d != '.wine':
                c.tree(p, aside, WORK.search, names=not p.endswith('-games'))
            elif isdir(p) and d == '.icons':                             # pointer sets that were made here: a note about their shadow
                for q in glob.glob(glob.escape(p) + '/*'):
                    if c.has(os.path.basename(q)): c.text(c.rename(q, aside))
    for d in TREES: c.tree(H + '/' + d, aside)
    for pat in FILES:
        for p in glob.glob(H + '/' + pat): c.text(p)
    for pat in MOZILLA:
        for d in glob.glob(H + '/' + pat):
            for n in ('prefs.js', 'user.js', 'handlers.json', 'xulstore.json'): c.text(d + '/' + n)
            c.tree(d + '/chrome', aside)
    for p in glob.glob(glob.escape(desktop_folder(H, conf)) + '/*.desktop'): c.text(p)
    gsettings(c, conf)
    if c.done:
        os.sync()
        if os.path.isdir(H + '/.local/share/mime/packages'): subprocess.run(['update-mime-database', H + '/.local/share/mime'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if logon:                                                        # the person's own service manager has read the old names already
            subprocess.run(['systemctl', '--user', 'stop', c.word + '-*'], stderr=subprocess.DEVNULL)
            subprocess.run(['systemctl', '--user', 'daemon-reload'], stderr=subprocess.DEVNULL)
            for w in glob.glob('%s/systemd/user/*.target.wants/%s-*' % (conf, mine)):
                subprocess.run(['systemctl', '--user', 'start', '--no-block', os.path.basename(w)], stderr=subprocess.DEVNULL)
    if c.done or c.failed:
        try:
            os.makedirs('%s/%s' % (conf, mine), exist_ok=True)
            with open('%s/%s/carry.log' % (conf, mine), 'a') as f: print(time.strftime('%Y-%m-%d %H:%M:%S'), 'settings carried over:', c.done, *['\n   not: ' + x for x in c.failed], file=f)
        except OSError: pass
    return c


def main(a):
    if not a or a[0] != 'home': print(__doc__); return 2
    c = home('--back' in a, '--logon' in a)
    if c is None: return 3
    if '--logon' not in a: print(json.dumps({'done': c.done, 'failed': c.failed}))
    return 1 if c.failed else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
