# PANELESS Explorer - the Windows 2000 shell namespace on top of GIO.
# Presentation only: real paths are never renamed, they are only *shown* the Windows 2000 way
# (/ = "Local Disk (C:)" = C:\, /home = C:\home (the owner's wish; the Windows name works when typed), ~/Documents = My Documents ...).
import json, os, re, time, pwd, configparser, weakref
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib
import paneless_oldname
import paneless_policy
import paneless_region as region
import netdrives
import netpath
netpath.install(Gio)
import exts
from exts import EXT_NAMES

DESKTOP = 'shell:desktop'
MYCOMPUTER = 'shell:mycomputer'
CONTROLPANEL = 'shell:controlpanel'
NETWORK = 'shell:network'
FOUND = 'shell:found'                 # Search Results: what the Search bar of the window found
NEARME = 'shell:computersnearme'      # My Network Places > Computers Near Me: those that share folders
ENTIRENET = 'shell:entirenetwork'      # My Network Places > Entire Network: what the network answers
TRASH = 'trash:///'
PANELESS_SHARE = os.environ.get('PANELESS_SHARE', '/usr/share/paneless')   # override for tests only
CPL_DIR = os.path.join(PANELESS_SHARE, 'Control Panel')
ADMIN_DIR = os.path.join(PANELESS_SHARE, 'Administrative Tools')
ADMIN_URI = Gio.File.new_for_path(ADMIN_DIR).get_uri()

HOME = os.path.realpath(os.path.expanduser('~'))
_DOMAIN, _, USER = (os.environ.get('USER') or pwd.getpwuid(os.getuid()).pw_name).rpartition('\\')         # KESTREL\ann on a member of a domain
FOLDER = os.path.basename(HOME) if _DOMAIN and os.path.dirname(HOME) == '/home' else USER                 # C:\home\ann.KESTREL


def _xdg(kind, fallback):
    d = None
    try:
        d = GLib.get_user_special_dir(kind)
    except Exception:
        pass
    if d and os.path.realpath(d) != HOME:
        return os.path.realpath(d)
    return os.path.join(HOME, fallback)


DOCS = _xdg(GLib.UserDirectory.DIRECTORY_DOCUMENTS, 'Documents')
PICS = _xdg(GLib.UserDirectory.DIRECTORY_PICTURES, 'Pictures')
MUSIC = _xdg(GLib.UserDirectory.DIRECTORY_MUSIC, 'Music')
VIDEOS = _xdg(GLib.UserDirectory.DIRECTORY_VIDEOS, 'Videos')
DESKDIR = _xdg(GLib.UserDirectory.DIRECTORY_DESKTOP, 'Desktop')
FAVORITES = os.path.join(HOME, 'Favorites')

# Special folders: real path -> (Win2K display name, icon, address-bar path relative to the profile)
SPECIAL = {}
for _p, _v in ((DOCS, ('My Documents', 'folder-documents', 'My Documents')),
               (DESKDIR, ('Desktop', 'user-desktop', 'Desktop')),
               (PICS, ('My Pictures', 'folder-pictures', 'My Documents\\My Pictures')),
               (MUSIC, ('My Music', 'folder-music', 'My Documents\\My Music')),
               (VIDEOS, ('My Videos', 'folder-videos', 'My Documents\\My Videos')),
               (FAVORITES, ('Favorites', 'user-bookmarks', 'Favorites'))):
    if _p not in SPECIAL and _p != HOME:
        SPECIAL[_p] = _v
# folders Win2K shows inside My Documents (only if they live elsewhere on disk)
MYDOCS_CHILDREN = [p for p in (PICS, MUSIC, VIDEOS) if p != DOCS and os.path.dirname(p) != DOCS
                   and SPECIAL.get(p, ('',))[0] != 'My Documents' and p in SPECIAL and SPECIAL[p][1] != 'folder-documents']
# relative address-bar path of a special folder: computed from where it really lives
def _rel(p):
    if p.startswith(DOCS + '/'):
        return 'My Documents\\' + p[len(DOCS) + 1:].replace('/', '\\')
    return None
for _p in list(SPECIAL):
    r = _rel(_p)
    if r:
        SPECIAL[_p] = (SPECIAL[_p][0], SPECIAL[_p][1], r)

PROFILE = 'C:\\home\\' + FOLDER

# ---------------------------------------------------------------------------------------------
# Win2K names for system folders (presentation only, reversible). branding/ puts the C:\ root
# folders at / as symlinks ("/WINNT" -> /usr/share/paneless/drive-c/WINNT, whose entries link to the
# real folders: system32 -> /usr/bin, Fonts -> /usr/share/fonts, Media, Temp, Web\Wallpaper ...;
# "/Program Files" -> /opt). A folder reached by its real path is shown under that Win2K name too,
# and a typed Win2K path goes back to the real folder. Everything else stays C:\ + the path.
DRIVE_C = os.environ.get('PANELESS_DRIVE_C', '/usr/share/paneless/drive-c')   # override for tests only


# "Local Settings" (Win2K's hidden per-user cache folder) is ~/.cache; %TEMP% is its Temp folder, in the
# 8.3 form Win2K gives that variable.  cmd/'s cmdrc sets the same value.
CACHE = os.environ.get('XDG_CACHE_HOME') or os.path.join(HOME, '.cache')
_n, _dot, _end = FOLDER.partition('.') if _DOMAIN else (FOLDER, '', '')                                  # ANN~1.KES
_SHORT_USER = (_n[:6] + '~1' + _dot + _end[:3]).upper().replace(' ', '') if len(_n) > 8 or len(_end) > 3 else FOLDER.upper()
TEMP = 'C:\\home\\' + _SHORT_USER + '\\LOCALS~1\\Temp'
SHORT_NAMES = {'docume~1': 'Documents and Settings', 'progra~1': 'Program Files', 'locals~1': 'Local Settings',
               'applic~1': 'Application Data', 'mydocu~1': 'My Documents', 'common~1': 'Common Files',
               _SHORT_USER.lower(): FOLDER}


def _aliases():
    out, seen = [], {'/', '/home', HOME, CACHE}
    out.append((CACHE, PROFILE + '\\Local Settings'))

    def add(real, win):
        if real not in seen and os.path.isdir(real):
            seen.add(real)
            out.append((real, win))

    # a profile folder Win2K has that XDG keeps hidden under another name
    add(os.path.realpath(GLib.get_user_config_dir()), PROFILE + '\\Application Data')

    def walk(d, win, depth):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            return
        for n in names:
            p, w = os.path.join(d, n), win + '\\' + n
            if os.path.islink(p):
                add(os.path.realpath(p), w)
            elif os.path.isdir(p) and depth < 4:
                add(os.path.realpath(p), w)
                walk(p, w, depth + 1)
    walk(DRIVE_C, 'C:', 0)
    out.sort(key=lambda a: -len(a[0]))
    return out


ALIASES = _aliases()                       # [(real path, 'C:\\Win\\path')], longest real path first

# Windows programs (wine/): C:\Program Files is the per-user Wine prefix's Program Files, where
# installers put their programs (the system's /opt folders are linked into it by paneless-wine).
# "/Program Files" (the C:\ root link) opens it, and its real path is shown as C:\Program Files.
WINE_PF = os.path.join(os.environ.get('PANELESS_WINEPREFIX') or os.environ.get('WINEPREFIX')
                       or os.path.join(HOME, '.wine'), 'drive_c', 'Program Files')
for _p in {WINE_PF, os.path.realpath(WINE_PF)}:
    ALIASES.append((_p, 'C:\\Program Files'))
# the rest of a Windows program's drive C, when one of them asks for a folder there (run-ours)
_p = os.path.realpath(os.path.join(os.path.dirname(WINE_PF), 'windows'))
ALIASES.append((_p, 'C:\\windows'))
# the shared Start menu folder (panelmenus/): Start button > Open All Users
ALL_USERS = os.path.join(PANELESS_SHARE, 'All Users')
ALIASES.append((ALL_USERS, 'C:\\home\\All Users'))
ALIASES.append(('/var/lib/paneless-fax/My Faxes', 'C:\\home\\All Users\\Documents\\My Faxes'))
# Outlook Express's folder has the program's name
OE_DIRS = ('/opt/thunderbird', '/Program Files/thunderbird')
for _p in OE_DIRS + (os.path.join(WINE_PF, 'Outlook Express'),):
    if os.path.isdir(_p):
        ALIASES.append((_p, 'C:\\Program Files\\Outlook Express'))
ALIASES.sort(key=lambda a: -len(a[0]))
ALIAS_REAL = dict(ALIASES)


def wine_redirect(p):
    """'/Program Files/...' -> the Wine Program Files folder, once the prefix exists."""
    if p and (p == '/Program Files' or p.startswith('/Program Files/')) and os.path.isdir(WINE_PF):
        return WINE_PF + p[len('/Program Files'):]
    return p


def _hostname():
    try:
        return os.uname().nodename.split('.')[0].upper()
    except Exception:
        return 'COMPUTER'


# %VARIABLES% that the Address bar, Run and the file dialogs expand (same values as cmd/'s cmdrc)
WIN_ENV = {
    'USERPROFILE': PROFILE, 'HOMEDRIVE': 'C:', 'HOMEPATH': PROFILE[2:], 'SYSTEMDRIVE': 'C:',
    'SYSTEMROOT': 'C:\\WINNT', 'WINDIR': 'C:\\WINNT', 'PROGRAMFILES': 'C:\\Program Files',
    'COMMONPROGRAMFILES': 'C:\\Program Files\\Common Files',
    'ALLUSERSPROFILE': 'C:\\home\\All Users',
    'APPDATA': PROFILE + '\\Application Data', 'TEMP': TEMP, 'TMP': TEMP,
    'USERNAME': USER, 'COMPUTERNAME': _hostname(), 'USERDOMAIN': _DOMAIN or _hostname(), 'OS': 'Windows_NT',
}


def expand_env(text):
    """'%USERPROFILE%\\My Documents' -> 'C:\\home\\<user>\\My Documents'.
    Unknown %NAMES% fall back to the real environment, else stay as typed (like cmd.exe)."""
    def rep(m):
        v = WIN_ENV.get(m.group(1).upper())
        if v is None:
            v = os.environ.get(m.group(1))
        return v if v is not None else m.group(0)
    return re.sub(r'%([^%\s\\/]+)%', rep, text)


def resolve_ci(p):
    """Case-insensitive lookup of each missing component (Win2K paths are case-insensitive)."""
    if not p or os.path.lexists(p):
        return p
    cur = '/'
    for part in p.strip('/').split('/'):
        cand = os.path.join(cur, part)
        if not os.path.lexists(cand):
            try:
                hit = [e for e in os.listdir(cur) if e.lower() == part.lower()]
            except OSError:
                return p
            if not hit:
                return p
            cand = os.path.join(cur, hit[0])
        cur = cand
    return cur

# Live-session / runtime mounts a real C:\ never shows (casper's /rofs, /cdrom, /cow, ...): hidden in
# the C:\ list and the Folders tree only (presentation; nothing is unmounted or moved).
ROOT_NOISE = ('rofs', 'cdrom', 'cow', 'casper', 'isodevice', 'target', 'livecd', 'media', 'mnt', 'snap')


def root_noise(p):
    if not p or os.path.dirname(p) != '/' or p == '/':
        return False
    if os.path.basename(p) in ROOT_NOISE:
        return True
    try:
        return p != '/home' and not os.path.islink(p) and os.path.ismount(p)      # /home on a disk of its own is still C:\home
    except OSError:
        return False

# ---------------------------------------------------------------------------------------------
# Drive letters: C: is "/", other mounts take the letter that the branding udev helper put into
# the volume name ("Removable Disk (D:)"), else the next free one.


def mount_letter(mount):
    m = re.search(r'\(([A-Z]):\)\s*$', mount.get_name() or '')
    return m.group(1) if m else None


def file_type(ctype, name):
    """Linux types an empty file as zero-size; Windows only looks at the extension"""
    if ctype in ('application/x-zerosize', 'inode/x-empty'):
        guess = Gio.content_type_guess(name, None)[0]
        if guess and not Gio.content_type_is_unknown(guess):
            return guess
    if ctype and ctype.startswith('text/plain') and '.' in name.strip('.') and (not known_ext(name) or exts.ending(name) in exts.NOOPEN):
        return 'application/octet-stream'       # x.xyz with text in it: no program is registered, so "XYZ File" and Open With
    return ctype


def known_ext(name):
    """Is this extension registered? By the name alone; Linux would also look into the file."""
    ext = name.rsplit('.', 1)[1].lower()
    guess = Gio.content_type_guess('a.' + ext, None)[0]
    return ext in EXT_NAMES or bool(guess) and not Gio.content_type_is_unknown(guess)


def _dev(obj):
    """'sr0' for a mount, volume or drive on /dev/sr0"""
    for o in (obj, obj.get_volume() if isinstance(obj, Gio.Mount) else None,
              obj.get_drive() if isinstance(obj, (Gio.Mount, Gio.Volume)) else None):
        ident = o.get_identifier('unix-device') if o is not None and hasattr(o, 'get_identifier') else None
        if ident:
            return os.path.basename(ident)
    return ''


def _disc_name(name):
    """GVfs' "Audio Disc", "Blank CD-R Disc" -> "Audio CD", "Compact Disc" (the letter stays)"""
    name = re.sub(r'^Audio Disc\b', 'Audio CD', name)
    return re.sub(r'^Blank .*Disc\b', 'Compact Disc', name)


def unformatted(dev):
    """True only for a disk that is known to be empty: no file system, no encryption, no partition table, no other signature.
    A disk with contents nobody here can read must never be offered for formatting."""
    if not dev or dev.startswith('sr'):
        return False
    try:
        props = Gio.bus_get_sync(Gio.BusType.SYSTEM, None).call_sync(
            'org.freedesktop.UDisks2', '/org/freedesktop/UDisks2', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects', None,
            None, Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
    except GLib.Error:
        return False
    path = '/org/freedesktop/UDisks2/block_devices/' + dev
    me = props.get(path)
    if not me:
        return False
    b = me.get('org.freedesktop.UDisks2.Block', {})
    return (b.get('Size', 0) > 0 and not b.get('IdUsage') and not b.get('IdType') and not b.get('ReadOnly', True)
            and not [i for i in me if i.endswith(('.PartitionTable', '.Encrypted', '.Filesystem', '.Swapspace', '.Partition', '.Loop'))]
            and not [p for p, o in props.items() if path in (o.get('org.freedesktop.UDisks2.Block', {}).get('CryptoBackingDevice'),
                                                            o.get('org.freedesktop.UDisks2.Partition', {}).get('Table'))])


_SIZE_NAME = re.compile(r'^[\d.,]+ ?[kKMGTP]?i?B (Volume|Encrypted|Possibly Encrypted|Drive|Partition|Hard Disk|Removable Media)$')


def _floppy(dev):
    return {'fd0': 'A', 'fd1': 'B'}.get(dev)


PHONES = ('mtp://', 'gphoto2://', 'afc://')


class Drives:
    SIGNALS = ('mount-added', 'mount-removed', 'mount-changed', 'volume-added', 'volume-removed',
               'drive-connected', 'drive-disconnected', 'drive-changed')

    def __init__(self):
        self.monitor = Gio.VolumeMonitor.get()
        self.gone = {}                          # mount folder -> letter, of every removable disk seen by this process

    @staticmethod
    def _given():
        """{device: letter} as the udev helper gave them out (branding/ drive-letter)"""
        letters = {'': None}
        try:
            for l in os.listdir('/run/paneless-drives'):
                if len(l) == 1:
                    with open('/run/paneless-drives/' + l) as f:
                        dev = f.read().strip()
                    letters[dev] = l
                    if dev.startswith('dm-'):             # an unlocked disk: GVfs still names the disk it is on
                        for s in os.listdir('/sys/block/%s/slaves' % dev):
                            letters.setdefault(s, l)
        except OSError:
            pass
        return letters

    def _empty(self, used, free, letters):
        """drives without a disc, card or disk in them, as in Win2K's My Computer"""
        for d in self.monitor.get_connected_drives():
            if d.has_volumes() or not d.is_media_removable():
                continue
            dev = _dev(d)
            letter = _floppy(dev) or letters.get(dev)
            if not letter or letter in used:
                letter = next(l for l in free if l not in used)
            used.add(letter)
            if _floppy(dev):
                yield (letter, '3½ Floppy (%s:)' % letter, None, 'media-floppy', '3½-Inch Floppy Disk', d)
            elif dev.startswith('sr'):
                yield (letter, 'Compact Disc (%s:)' % letter, None, 'drive-optical', 'Compact Disc', d)
            else:
                yield (letter, 'Removable Disk (%s:)' % letter, None, 'drive-removable-media', 'Removable Disk', d)

    def list(self):
        """[(letter, display name, root GFile or None, icon name, kind, volume/mount)]"""
        out = [('C', 'Local Disk (C:)', Gio.File.new_for_path('/'), 'drive-harddisk', 'Local Disk', None)]
        used = {'C'}
        seen_roots = {'/'}
        items = []
        online = []
        phones = {}                              # phones and cameras: a name, never a letter
        for m in self.monitor.get_mounts():
            if m.is_shadowed():
                continue
            root = m.get_root()
            p = root.get_path()
            if p in seen_roots:
                continue
            if p and (p.startswith('/boot') or p.startswith('/snap')):
                continue
            if root.get_uri().startswith(PHONES):
                phones.setdefault(root.get_uri(), m)
                continue
            if not root.get_uri().startswith('file:'):       # a network location: a drive only when it was mapped to a letter
                online.append((netdrives.norm(root.get_uri()) + '/', m))
                continue
            items.append(m)
        for d in netdrives.load()['drives']:
            if d['letter'] in used:
                continue
            used.add(d['letter'])
            m = next((m for base, m in online if (netdrives.norm(d['uri']) + '/').startswith(base)), None) or netpath.path_of(d['uri'])
            out.append((d['letter'], netdrives.label(d['uri'], d['letter']), Gio.File.new_for_uri(d['uri']),
                        'paneless-network-drive' if m else 'paneless-network-drive-off', 'Network Drive', m))
        vols = [v for v in self.monitor.get_volumes() if v.get_mount() is None]
        for v in list(vols):
            u = v.get_activation_root()
            if u and u.get_uri().startswith(PHONES):
                vols.remove(v)
                phones.setdefault(u.get_uri(), v)
        letters = self._given()
        free = [c for c in 'DEFGHIJKLMNOPQRSTUVWXYZ' if c not in letters.values()] + list('DEFGHIJKLMNOPQRSTUVWXYZ')
        for m in items:
            floppy = _floppy(_dev(m))
            letter = floppy or mount_letter(m) or letters.get(_dev(m))
            if letter in used or not letter:
                letter = next(l for l in free if l not in used)
            used.add(letter)
            name = m.get_name() or ''
            kind = 'Removable Disk' if m.can_eject() else 'Local Disk'
            icon = 'drive-removable-media' if m.can_eject() else 'drive-harddisk'
            if re.search(r'\([A-Z]:\)\s*$', name) is None:
                name = '%s (%s:)' % (name or kind, letter)
            drv = m.get_drive()
            if drv and drv.get_identifier('unix-device') and 'sr' in (drv.get_identifier('unix-device') or ''):
                kind, icon = 'Compact Disc', 'drive-optical'
            if floppy:
                name, kind, icon = '3½ Floppy (%s:)' % letter, '3½-Inch Floppy Disk', 'media-floppy'
            out.append((letter, _disc_name(name) if kind == 'Compact Disc' else name, m.get_root(), icon, kind, m))
            if m.get_root().get_path():
                self.gone[m.get_root().get_path()] = letter
        for v in vols:
            name = v.get_name() or 'Removable Disk'
            m = re.search(r'\(([A-Z]):\)\s*$', name)
            floppy = _floppy(_dev(v))
            letter = floppy or (m.group(1) if m else letters.get(_dev(v)))
            if not m:                            # GVfs' "67 MB Encrypted", "16 GB Volume": a disk without a name
                name = _SIZE_NAME.sub('Removable Disk' if v.can_eject() else 'Local Disk', name)
            if letter in used or not letter:
                letter = next(l for l in free if l not in used)
            used.add(letter)
            if not m:
                name = '%s (%s:)' % (name, letter)
            icon = 'drive-removable-media'
            kind = 'Removable Disk'
            ident = v.get_identifier('unix-device') or ''
            if '/sr' in ident:
                icon, kind, name = 'drive-optical', 'Compact Disc', _disc_name(name)
            if floppy:
                name, kind, icon = '3½ Floppy (%s:)' % letter, '3½-Inch Floppy Disk', 'media-floppy'
            out.append((letter, name, None, icon, kind, v))
        for uri, o in phones.items():
            letter = next(l for l in free if l not in used)            # only a key for this list, not shown
            used.add(letter)
            out.append((letter, o.get_name() or 'Portable Device', o.get_root() if isinstance(o, Gio.Mount) else None, 'camera-photo',
                        'Digital Camera' if uri.startswith('gphoto2:') else 'Portable Device', o))
        out += self._empty(used, free, letters)
        out.sort(key=lambda d: d[0])
        return out

    def shown(self):
        """list() without the drives that "Hide these specified drives in My Computer" (gpedit.msc) leaves out"""
        no = paneless_policy.hidden_drives()
        return [d for d in self.list() if d[0] not in no] if no else self.list()

    def for_path(self, path):
        """(letter, mount-root-path, drive display name) of the deepest mount containing path"""
        best = ('C', '/', 'Local Disk (C:)')
        for letter, name, root, icon, kind, obj in self.list():
            rp = root.get_path() if root else None
            if rp and rp != '/' and (path == rp or path.startswith(rp.rstrip('/') + '/')):
                if len(rp) > len(best[1]):
                    best = (letter, rp, name)
        if best[1] == '/' and path.startswith(('/run/media/', '/media/')):   # pulled out while a window shows it: F:\, not C:\run\media
            for rp, letter in self.gone.items():
                if path == rp or path.startswith(rp + '/'):
                    return letter, rp, 'Removable Disk (%s:)' % letter
        return best


DRIVES = Drives()

# ---------------------------------------------------------------------------------------------


def norm_uri(uri):
    uri = netpath.back(uri)
    if uri in (DESKTOP, MYCOMPUTER, CONTROLPANEL, NETWORK, ENTIRENET, NEARME, FOUND) or uri in VFOLDERS:
        return uri
    if uri.startswith('trash:'):
        return uri if uri != 'trash:' and uri != 'trash://' else TRASH
    if uri.startswith('file://') or uri.startswith('/'):
        f = Gio.File.new_for_commandline_arg(uri)
        p = f.get_path()
        if p:
            p = os.path.normpath(p)
            if p == '/Documents and Settings' or p.startswith('/Documents and Settings/'):
                p = '/home' + p[len('/Documents and Settings'):]
            p = wine_redirect(p)
            if p == os.path.realpath(CPL_DIR):
                return CONTROLPANEL
            return Gio.File.new_for_path(p).get_uri()
    if uri in ('computer:///', 'computer:', 'computer://'):
        return MYCOMPUTER
    if uri.startswith('network:'):
        return NETWORK
    return uri


def gfile_for(uri):
    if uri == DESKTOP:
        return Gio.File.new_for_path(DESKDIR)
    if uri == CONTROLPANEL:
        return Gio.File.new_for_path(CPL_DIR)
    if uri in (NETWORK, ENTIRENET, NEARME):
        return Gio.File.new_for_uri('network:///')
    if uri in (MYCOMPUTER, FOUND) or uri in VFOLDERS:
        return None
    if uri.startswith('file:///Program%20Files'):
        p = Gio.File.new_for_uri(uri).get_path()
        if wine_redirect(p) != p:
            return Gio.File.new_for_path(wine_redirect(p))
    return Gio.File.new_for_uri(uri)


def path_of(uri):
    if uri in (MYCOMPUTER, NETWORK, ENTIRENET, NEARME, FOUND) or uri in VFOLDERS or uri.startswith('trash:'):
        return None
    f = gfile_for(uri)
    return f.get_path() if f else None


SERVERS = ('ftp', 'ftps', 'sftp', 'nfs', 'smb', 'dav', 'davs')
WATCHERS = weakref.WeakSet()             # open folders on servers


def fixed_place(f):
    """the top of something: a computer of the network, one of its shares, a disk, a folder a disk is mounted on.  Windows has Cut, Delete and
    Rename grey there, and no command of ours may ever go into it to take its files away one by one"""
    if f is None:
        return True
    uri = netpath.back(f.get_uri())
    scheme = uri.split(':', 1)[0].lower()
    if scheme == 'smb':
        x = netpath.split(uri)
        return not (x and x[2])
    p = f.get_path() if scheme in ('file', '') else None
    if p is None:                                                          # an FTP site, a camera, the Recycle Bin itself: its top
        return not uri.partition('://')[2].partition('/')[2].strip('/')
    if re.fullmatch(r'/run/user/\d+/(gvfs(/[^/]+)?|net(/[^/]+){0,2})/?', p):
        return True
    return p == '/' or os.path.ismount(p)


def touched():
    """a file command of ours has ended: folders on servers look again (local ones notice by themselves)"""
    for m in list(WATCHERS):
        m._schedule_refresh()


def display_name(uri):
    """Window title / tree label of a location (Win2K: folder name only)."""
    uri = netpath.back(uri)
    if uri == DESKTOP:
        return 'Desktop'
    if uri == MYCOMPUTER:
        return 'My Computer'
    if uri == CONTROLPANEL:
        return 'Control Panel'
    if uri == NETWORK:
        return 'My Network Places'
    if uri == ENTIRENET:
        return 'Entire Network'
    if uri == NEARME:
        return 'Computers Near Me'
    if uri == FOUND:
        return 'Search Results'
    if uri in VFOLDERS:
        return VFOLDERS[uri]['title']
    if uri.startswith('trash:'):
        return 'Recycle Bin' if uri.rstrip('/') in ('trash:', 'trash://') else Gio.File.new_for_uri(uri).get_basename()
    p = path_of(uri)
    if p and (os.path.dirname(p).endswith('/gvfs') or p.startswith(netpath.NET + '/')) and not uri.startswith('file:'):
        p = None                 # the share itself: its name on the network, not the name of the mount
    if p:
        if p in SPECIAL:
            return SPECIAL[p][0]
        if p == '/':
            return 'Local Disk (C:)'
        if p == ADMIN_DIR:
            return 'Administrative Tools'
        if p in ALIAS_REAL:
            return ALIAS_REAL[p].rsplit('\\', 1)[1]
        letter, root, dname = DRIVES.for_path(p)
        if root != '/' and p == root:
            return dname
        return os.path.basename(p)
    d = netdrives.for_uri(uri)
    if d:
        return netdrives.label(d['uri'], d['letter'])
    f = Gio.File.new_for_uri(uri)
    if uri.startswith('smb://'):                 # server, share or folder: its own name (GVfs says "Windows shares on ...")
        return win_path(uri).rstrip('\\').rsplit('\\', 1)[-1] or uri
    if uri.startswith(('ftp://', 'ftps://', 'sftp://', 'nfs://')) and f.get_parent() is None:
        return uri.split('://', 1)[1].split('/', 1)[0].rsplit('@', 1)[-1] or uri      # the top of a site: the name of the server, not "/"
    try:
        info = f.query_info('standard::display-name', 0, None)
        return info.get_display_name()
    except Exception:
        return f.get_basename() or uri


def win_path(uri, full=False):
    """Address bar text (full=True: always the C:\\... path, as Properties > Location shows)."""
    uri = netpath.back(uri)
    if uri in (DESKTOP, MYCOMPUTER, CONTROLPANEL, NETWORK, ENTIRENET, NEARME, FOUND) or uri in VFOLDERS or \
            uri.rstrip('/') in ('trash:', 'trash://'):
        return display_name(uri)
    if not uri.startswith('file:'):
        for d in netdrives.load()['drives']:           # Z:\folder on a mapped drive, else \\server\share\folder
            base = netdrives.norm(d['uri'])
            if (netdrives.norm(uri) + '/').startswith(base + '/'):
                rest = netdrives.unc(uri)[len(netdrives.unc(d['uri'])):] if uri.startswith('smb:') else \
                    GLib.uri_unescape_string(re.sub(r'^([a-z]+://)[^/@]*@', r'\1', uri), None)[len(base):]
                return '%s:\\%s' % (d['letter'], rest.replace('/', '\\').strip('\\'))
        if uri.startswith('smb://') and len(uri) > 6:
            return netdrives.unc(uri)
        if uri.startswith(('ftp://', 'ftps://', 'sftp://', 'nfs://')):      # the address as typed, never the folder it is mounted on
            return re.sub(r'^([a-z]+://)[^/@]*@', r'\1', GLib.uri_unescape_string(uri, None) or uri)
        if uri.startswith(PHONES):                # a phone or camera: its own name, then its folders
            top, _, rest = uri.split('://', 1)[1].partition('/')
            return '\\'.join([display_name('%s://%s/' % (uri.split('://', 1)[0], top))] + [GLib.uri_unescape_string(s, None) or s for s in rest.split('/') if s])
    p = path_of(uri)
    if not p:
        return uri
    if p == ADMIN_DIR and not full:
        return display_name(uri)
    if p == DOCS and not full:
        # My Documents is a desktop junction: Win2K's Address bar shows its name, not the path
        return 'My Documents'
    for sp, (name, icon, rel) in SPECIAL.items():
        if p == sp or p.startswith(sp + '/'):
            tail = p[len(sp):].replace('/', '\\')
            return PROFILE + '\\' + rel + tail
    for real, win in ALIASES:
        if p == real or p.startswith(real + '/'):
            return win + p[len(real):].replace('/', '\\')
    if p == HOME or p.startswith(HOME + '/'):
        return PROFILE + p[len(HOME):].replace('/', '\\')
    letter, root, dname = DRIVES.for_path(p)
    rel = p[len(root):] if root != '/' else p
    rel = rel.lstrip('/')
    return '%s:\\%s' % (letter, rel.replace('/', '\\'))


def parse_address(text):
    """Address bar / Run / file dialog input -> location uri (or None). Accepts Win2K paths
    (C:\\..., D:\\, %USERPROFILE%\\..., "My Documents\\sub"), POSIX paths (/..., ~/...) and URIs."""
    t = expand_env(text.strip())
    if len(t) > 1 and t[0] == t[-1] == '"':
        t = t[1:-1].strip()
    if not t:
        return None
    low = t.lower()
    names = {'desktop': DESKTOP, 'my computer': MYCOMPUTER, 'control panel': CONTROLPANEL,
             'my network places': NETWORK, 'entire network': ENTIRENET, 'computers near me': NEARME, 'recycle bin': TRASH, 'my documents': Gio.File.new_for_path(DOCS).get_uri(),
             'my pictures': Gio.File.new_for_path(PICS).get_uri(),
             'administrative tools': Gio.File.new_for_path(ADMIN_DIR).get_uri()}
    if low in names:
        return names[low]
    # "My Documents\Letters", "Desktop\notes.txt": a shell folder name followed by a relative path
    head, sep, tail = t.partition('\\')
    if sep and head.lower() in names:
        base = path_of(names[head.lower()])
        if base:
            return Gio.File.new_for_path(resolve_ci(os.path.join(base, tail.replace('\\', '/').strip('/')))).get_uri()
    m = re.match(r'^([a-zA-Z]):\\?(.*)$', t)
    if m:
        letter = m.group(1).upper()
        rest = re.sub(r'/+', '/', m.group(2).replace('\\', '/')).strip('/')
        prof = 'home/' + FOLDER
        if letter == 'C':
            if '~' in rest:
                rest = '/'.join(SHORT_NAMES.get(c.lower(), c) for c in rest.split('/'))
            rest = re.sub(r'(?i)^documents and settings(?=/|$)', 'home', rest)       # the name Windows 2000 has for it
            if '~' in t:
                if (rest + '/').lower().startswith((prof + '/Local Settings/Temp/').lower()):
                    try:
                        os.makedirs(os.path.join(CACHE, 'Temp'), exist_ok=True)
                    except OSError:
                        pass
            # special folders under the profile
            for sp, (name, icon, rel) in SPECIAL.items():
                r = prof + '/' + rel.replace('\\', '/')
                if rest.lower() == r.lower() or rest.lower().startswith(r.lower() + '/'):
                    return Gio.File.new_for_path(resolve_ci(sp + rest[len(r):])).get_uri()
            def alias(in_profile):
                # Win2K system folders (C:\WINNT\system32 ...): longest Win2K path first
                for real, win in sorted(ALIASES, key=lambda a: -len(a[1])):
                    r = win[3:].replace('\\', '/')
                    if r.lower().startswith(prof.lower() + '/') != in_profile:
                        continue
                    if rest.lower() == r.lower() or rest.lower().startswith(r.lower() + '/'):
                        return Gio.File.new_for_path(resolve_ci(real + rest[len(r):])).get_uri()
                return None
            u = alias(True)
            if u:
                return u
            if rest.lower() == prof.lower() or rest.lower().startswith(prof.lower() + '/'):
                return Gio.File.new_for_path(resolve_ci(HOME + rest[len(prof):])).get_uri()
            # the C:\ root folders exist as symlinks at / on the image (/WINNT/system32): keep that path
            logical = resolve_ci('/' + rest)
            if rest and not rest.lower().startswith('documents and settings') and os.path.exists(logical):
                return Gio.File.new_for_path(logical).get_uri()
            u = alias(False)
            if u:
                return u
            if rest.lower() == 'documents and settings' or rest.lower().startswith('documents and settings/'):
                rest = 'home' + rest[len('documents and settings'):]
            return Gio.File.new_for_path(resolve_ci('/' + rest)).get_uri()
        for l, name, root, icon, kind, obj in DRIVES.list():
            if l == letter and root is not None:
                rp = root.get_path()
                if rest and rp:
                    return Gio.File.new_for_path(resolve_ci(os.path.join(rp, rest))).get_uri()
                return root.resolve_relative_path(rest).get_uri() if rest else root.get_uri()
        return None
    if t.startswith('$'):
        t = os.path.expandvars(t)
    if t.startswith('~'):
        t = os.path.expanduser(t)
    if t.startswith('/'):
        return Gio.File.new_for_path(t).get_uri()
    if re.match(r'^[a-z][a-z0-9+.-]*:', t):
        return norm_uri(t)
    if t.startswith('\\\\'):
        return 'smb:' + t.replace('\\', '/')
    return None


def to_win(path):
    """Real path -> the Windows 2000 path shown for it (C:\\home\\..., D:\\...)."""
    if not path:
        return path
    return win_path(Gio.File.new_for_path(os.path.abspath(path)).get_uri(), full=True)


def from_win(text):
    """Typed Win2K path (or POSIX path) -> real path, or None if it is not a local location."""
    u = parse_address(text)
    return wine_redirect(path_of(u)) if u and u not in (MYCOMPUTER, NETWORK, ENTIRENET, NEARME, FOUND) and u not in VFOLDERS and not u.startswith('trash:') else None


def parent_of(uri):
    uri = netpath.back(uri)
    if uri == DESKTOP:
        return None
    if uri == FOUND:
        return DESKTOP
    if uri in (MYCOMPUTER, NETWORK, ENTIRENET, NEARME, TRASH) or uri.rstrip('/') in ('trash:', 'trash://'):
        return DESKTOP if uri not in (ENTIRENET, NEARME) else NETWORK
    if uri == CONTROLPANEL:
        return MYCOMPUTER
    if uri in VFOLDERS:
        return VFOLDERS[uri].get('parent') or CONTROLPANEL
    if uri.split(':', 1)[0] in SERVERS + ('mtp', 'gphoto2', 'afc'):        # never the folder it is mounted on
        par = getattr(Gio.File.new_for_uri, 'plain', Gio.File.new_for_uri)(uri).get_parent()      # by its address, also while the server is away
        par = par and par.get_uri()
        return par if par and par.split('://', 1)[-1].strip('/') else NETWORK if uri.split(':', 1)[0] in SERVERS else MYCOMPUTER
    p = path_of(uri)
    if p:
        if p == DOCS or p == DESKDIR:
            return DESKTOP
        if p in MYDOCS_CHILDREN:
            return Gio.File.new_for_path(DOCS).get_uri()
        if p == '/':
            return MYCOMPUTER
        letter, root, dname = DRIVES.for_path(p)
        if root != '/' and p == root:
            return MYCOMPUTER
        if p == ADMIN_DIR:
            return CONTROLPANEL
        if p in ALIAS_REAL:
            u = parse_address(ALIAS_REAL[p].rsplit('\\', 1)[0] + '\\')
            if u:
                return u
        return Gio.File.new_for_path(os.path.dirname(p)).get_uri()
    par = Gio.File.new_for_uri(uri).get_parent()
    return par.get_uri() if par else DESKTOP


def location_icon(uri):
    if uri == DESKTOP:
        return 'user-desktop'
    if uri == MYCOMPUTER:
        return 'computer'
    if uri == CONTROLPANEL:
        return 'preferences-system'
    if uri == NETWORK:
        return 'network-workgroup'
    if uri == ENTIRENET:
        return 'paneless-entire-network'
    if uri == NEARME:
        return 'paneless-computers-near-me'
    if uri == FOUND:
        return 'paneless-search-results'           # shell32's icon 134
    if uri in VFOLDERS:
        return VFOLDERS[uri].get('icon') or 'folder'
    if uri.rstrip('/') in ('trash:', 'trash://'):
        return 'user-trash-full' if trash_count() else 'user-trash'
    p = path_of(uri)
    if p:
        if p in SPECIAL:
            return SPECIAL[p][1]
        import briefcase
        if uri.startswith('file:') and briefcase.is_briefcase(p):
            return 'paneless-briefcase'
        if p == '/':
            return 'drive-harddisk'
        if p == ADMIN_DIR:
            return 'applications-administration'
        for letter, name, root, icon, kind, obj in DRIVES.list():
            if root is not None and root.get_path() == p:
                return icon
    return 'folder'


def trash_count():
    try:
        info = Gio.File.new_for_uri(TRASH).query_info('trash::item-count', 0, None)
        return info.get_attribute_uint32('trash::item-count')
    except Exception:
        return 0


# ---------------------------------------------------------------------------------------------
# Win2K file type names

TYPE_NAMES = {
    'inode/directory': 'File Folder',
    'text/plain': 'Text Document',
    'image/bmp': 'Bitmap Image', 'image/x-bmp': 'Bitmap Image', 'image/x-ms-bmp': 'Bitmap Image',
    'image/jpeg': 'JPEG Image', 'image/gif': 'GIF Image', 'image/png': 'PNG Image',
    'image/tiff': 'TIF Image', 'image/x-icon': 'Icon', 'image/vnd.microsoft.icon': 'Icon',
    'text/html': 'HTML Document', 'application/xhtml+xml': 'HTML Document',
    'application/x-desktop': 'Shortcut', 'application/x-executable': 'Application',
    'application/x-sharedlib': 'Application Extension', 'application/x-pie-executable': 'Application',
    'application/x-msdownload': 'Application', 'application/x-ms-dos-executable': 'Application',
    'application/vnd.microsoft.portable-executable': 'Application',
    'audio/x-wav': 'Wave Sound', 'audio/wav': 'Wave Sound', 'audio/vnd.wave': 'Wave Sound',
    'audio/mpeg': 'MP3 Format Sound', 'audio/midi': 'MIDI Sequence', 'audio/x-midi': 'MIDI Sequence',
    'video/x-msvideo': 'Video Clip', 'video/vnd.avi': 'Video Clip', 'video/mpeg': 'Movie Clip', 'video/x-ms-wmv': 'Windows Media file',
    'application/pdf': 'Adobe Acrobat Document', 'application/rtf': 'Rich Text Format',
    'text/rtf': 'Rich Text Format', 'application/msword': 'Microsoft Word Document',
    'application/vnd.ms-excel': 'Microsoft Excel Worksheet',
    'application/x-shellscript': 'SH File', 'text/x-python': 'PY File', 'text/x-python3': 'PY File',
    'application/x-msdos-program': 'MS-DOS Batch File', 'application/x-bat': 'MS-DOS Batch File',
    'font/ttf': 'TrueType Font file', 'application/x-font-ttf': 'TrueType Font file',
    'application/x-msinfo': 'MSInfo Document', 'text/x-log': 'Text Document', 'application/x-zerosize': None,
    'inode/symlink': 'Shortcut',
}


def type_name(content_type, name, is_dir=False):
    if is_dir:
        return 'File Folder'
    import openlist
    own = openlist.own_name(content_type)             # Folder Options > File Types > Advanced
    if own:
        return own
    ext = name.rsplit('.', 1)[1].lower() if '.' in name.lstrip('.') else ''
    if ext in EXT_NAMES:
        return EXT_NAMES[ext]
    t = TYPE_NAMES.get(content_type)
    if t:
        return t
    if ext:
        return ext.upper() + ' File'
    if content_type and content_type.startswith('text/'):
        return 'File'
    return 'File'


def fmt_kb(size):
    """Details view Size column: '1,234 KB'."""
    kb = (size + 1023) // 1024
    if size > 0 and kb == 0:
        kb = 1
    return region.number(kb) + ' KB'


def fmt_bytes(n):
    """StrFormatByteSize: 'N bytes', '1.23 KB', '12.3 MB', '123 GB'."""
    if n < 1024:
        return '%d bytes' % n
    for unit in ('KB', 'MB', 'GB', 'TB'):
        n /= 1024.0
        if n < 1024 or unit == 'TB':
            if n < 10:
                s = region.number(int(n * 100) / 100.0, 2)
            elif n < 100:
                s = region.number(int(n * 10) / 10.0, 1)
            else:
                s = '%d' % int(n)
            return '%s %s' % (s, unit)


def fmt_bytes_exact(n):
    return region.number(n) + ' bytes'


def fmt_date(ts):
    """'12/22/2026 4:15 PM'"""
    if not ts:
        return ''
    return region.stamp(ts)


def fmt_date_long(ts):
    """Properties dialog: 'Friday, December 04, 2026, 4:15:07 PM'"""
    if not ts:
        return ''
    return region.full(ts)


# ---------------------------------------------------------------------------------------------
# .desktop launchers (Control Panel applets, shortcuts)

def read_desktop(path):
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    try:
        with open(path, encoding='utf-8') as f:
            cp.read_string(paneless_oldname.shortcut(f.read()))          # one that release 23 made, on a stick or in a network folder
        return dict(cp['Desktop Entry'])
    except Exception:
        return {}


def own_link(p):
    """a symbolic link of the user, which stands for a Windows shortcut (not /WINNT and the like)"""
    try:
        return bool(p) and os.path.islink(p) and os.lstat(p).st_uid == os.getuid() and '/Start Menu/' not in p
    except OSError:
        return False


DOS = 'user.DOSATTRIB'           # what Wine and Samba keep a file's Windows attributes in


SHARES = '/etc/samba/shares.json'
_shares = [None, frozenset()]


def shared_folders():
    """paths of the folders shared on the network (Properties > Sharing), re-read when the list changes"""
    try:
        now = os.stat(SHARES).st_mtime_ns
        if now != _shares[0]:
            with open(SHARES) as f:
                _shares[:] = [now, frozenset(s['path'] for s in json.load(f)['shares'] if not s['name'].endswith('$'))]
    except (OSError, ValueError, KeyError, TypeError):
        _shares[:] = [None, frozenset()]
    return _shares[1]


def system_file(p):
    """the System attribute (attrib +s)"""
    try:
        return bool(int(os.getxattr(p, DOS).split(b'\0')[0], 16) & 4)
    except (OSError, ValueError):
        return False


def read_only(p):
    """the Read-only attribute.  A folder only carries the mark, as on Windows: files can still be put into it."""
    if os.path.isdir(p):
        try:
            if int(os.getxattr(p, DOS).split(b'\0')[0], 16) & 1:
                return True
        except (OSError, ValueError):
            pass
    return not os.stat(p).st_mode & 0o200


def set_read_only(p, on):
    m = os.stat(p).st_mode
    if not os.path.isdir(p):
        os.chmod(p, m & ~0o222 if on else m | 0o200)
        return
    try:
        v = int(os.getxattr(p, DOS).split(b'\0')[0], 16)
    except (OSError, ValueError):
        v = 0x10
    v = v | 1 if on else v & ~1
    if on or v != 0x10:
        os.setxattr(p, DOS, b'0x%x' % v)
    else:
        try:
            os.removexattr(p, DOS)
        except OSError:
            pass
    if not on and not m & 0o200:
        os.chmod(p, m | 0o200)


def shortcut_name(gf):
    """What a message calls this file: a shortcut by its name, not by the name of its .desktop file."""
    b = gf.get_basename()
    return b.endswith('.desktop') and gf.get_path() and read_desktop(gf.get_path()).get('Name') or b


# Folder descriptions for the web view pane (Win2K wording)
FOLDER_INFO = {
    MYCOMPUTER: 'Displays the files and folders on your computer',
    CONTROLPANEL: 'Use the settings in Control Panel to personalize your computer.',
    NETWORK: 'Displays computers and files on your network, and Web folders on the Internet.',
    TRASH: 'This folder contains files and folders that you have deleted from your computer.',
}


def folder_json(path):
    """apps/ folder description (<dir>/.paneless-folder.json, schema paneless-folder/1) or {}."""
    import json
    try:
        with open(os.path.join(path, '.paneless-folder.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d if str(d.get('schema', '')).startswith('paneless-folder/') else {}
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------------------------------------
# Virtual shell folders (Printers, Fonts, ...): <share>/Shell Folders/<Name>/.paneless-folder.json, the same
# file format as Control Panel's plus uri, provider (class in shellfolders.py), parent, cpl (its Control
# Panel applet), aliases, clsid, replaces (a Win2K path it stands for) and fallback_exec.
VFOLDERS = {}           # uri -> description
VFOLDER_PATHS = {}      # real path -> uri


def _load_vfolders():
    base = os.path.join(PANELESS_SHARE, 'Shell Folders')
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return
    for n in names:
        d = folder_json(os.path.join(base, n))
        if str(d.get('uri', '')).startswith('shell:') and d.get('provider') and d.get('title'):
            VFOLDERS[d['uri']] = d
            for real, win in ALIASES:
                if win == d.get('replaces'):
                    VFOLDER_PATHS[real] = d['uri']


_load_vfolders()


def cpl_location(path):
    """Control Panel launcher (.desktop) -> the folder it stands for (Printers, Administrative Tools), else None."""
    name = os.path.basename(path or '')[:-8]
    if name == 'admintools' and os.path.isdir(ADMIN_DIR):
        return Gio.File.new_for_path(ADMIN_DIR).get_uri()
    return next((u for u, d in VFOLDERS.items() if d.get('cpl') == name), None)


def no_control_panel():
    return paneless_policy.on('NoControlPanel') or paneless_policy.on('NoSetFolders')


def closed(uri):
    """does a policy of gpedit.msc keep Explorer from opening this place?  Only Explorer: what a user may read is up to the permissions"""
    if uri == CONTROLPANEL:
        return no_control_panel()
    if uri in VFOLDERS:
        return uri == 'shell:offlinefiles' and paneless_policy.on('NoCacheViewer') or uri in ('shell:printers', 'shell:ncpa') and paneless_policy.on('NoSetFolders')
    no = paneless_policy.closed_drives()
    if not no:
        return False
    if uri.startswith('drive:'):
        return uri[6:7] in no
    p = path_of(uri)
    if p:
        return not (os.path.realpath(p) + '/').startswith(PANELESS_SHARE + '/') and DRIVES.for_path(p)[0] in no
    return any(d[0] in no and d[2] is not None and (norm_uri(uri) + '/').startswith(d[2].get_uri().rstrip('/') + '/') for d in DRIVES.list() if d[4] == 'Network Drive')


def cpl_folders():
    """The folders inside Control Panel, as the Folders tree lists them."""
    out = [Gio.File.new_for_path(ADMIN_DIR).get_uri()] if os.path.isdir(ADMIN_DIR) else []
    out += [u for u in VFOLDERS if parent_of(u) == CONTROLPANEL]
    out = [u for u in out if paneless_policy.cpl_shown(VFOLDERS.get(u, {}).get('cpl') or 'admintools', display_name(u))]
    return sorted(out, key=lambda u: display_name(u).casefold())


def vfolder_at(uri):
    """C:\\WINNT\\Fonts opened as a folder is the Fonts folder."""
    return VFOLDER_PATHS.get(path_of(uri), uri) if VFOLDER_PATHS and uri.startswith('file:') else uri


def vfolder_named(text):
    """Explorer's Address bar: 'Printers', 'Control Panel\\Fonts', 'C:\\WINNT\\Fonts' -> uri or None. (Not in
    parse_address: the file dialogs use that one, and there 'Fonts' is a file name.)"""
    k = text.strip().strip('"').rstrip('\\').lower()
    for u, d in VFOLDERS.items():
        t = d['title'].lower()
        if k in (t, 'control panel\\' + t, str(d.get('replaces', '')).lower() or t):
            return u
    return None


def alias_uri(name):
    """'printers', 'ncpa.cpl' or a shell class id '::{2227A280-...}' (the last one of a path) -> uri or None."""
    k = name.strip().lower()
    m = re.findall(r'::(\{[0-9a-f-]+\})', k)
    for u, d in VFOLDERS.items():
        if k in d.get('aliases', ()) or (m and m[-1] == str(d.get('clsid', '')).lower()):
            return u
    return None


def fs_location(uri):
    """Properties 'Location:' - the real parent folder as a Windows path."""
    if netpath.back(uri or '').startswith('smb:'):
        return win_path(parent_of(uri), full=True)
    gf = gfile_for(norm_uri(uri)) if uri else None
    par = gf.get_parent() if gf is not None and gf.get_path() else None
    if par is not None:                       # folders of ours that stand for one of Windows'
        for real, win in ((ADMIN_DIR, 'C:\\home\\All Users\\Start Menu\\Programs\\Administrative Tools'),
                          (os.path.join(PANELESS_SHARE, 'nethood'), PROFILE + '\\NetHood'), (netdrives.PLACES, PROFILE + '\\NetHood')):
            if par.get_path() == real:
                return win
    if par is None:
        return win_path(parent_of(norm_uri(uri)) or '') if uri else ''
    return win_path(par.get_uri(), full=True)
