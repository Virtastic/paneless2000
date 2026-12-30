# PANELESS Explorer - making shortcuts: a link to a file or folder is a symbolic link, one to a program, a drive or a Web page
# is a .desktop file
import hashlib, os, re
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib
import paneless_oldname
import shellns as ns

BAD = '\\/:*?"<>|'


def trust(path):
    """the desktop starts a shortcut without asking when this checksum is right"""
    try:
        with open(path, 'rb') as f:
            h = hashlib.sha256(f.read()).hexdigest()
        Gio.File.new_for_path(path).set_attribute_string('metadata::xfce-exe-checksum', h, 0, None)
    except (OSError, GLib.Error):
        pass


SYSTEM = ('/usr/', '/etc/', '/opt/', '/var/lib/', '/snap/')
HOME = os.path.realpath(os.path.expanduser('~'))
OWN = tuple(HOME + d for d in ('/.local/share/applications/', '/.local/share/flatpak/', '/.config/'))      # programs were installed there


MENUS = ('/usr/share/applications', '/usr/local/share/applications', '/usr/share/paneless/desktop', '/usr/share/paneless/Control Panel',
         '/usr/share/paneless/Administrative Tools', '/usr/share/paneless/All Users', '/etc/skel/Desktop', '/var/lib/snapd/desktop/applications',
         '/var/lib/flatpak/exports/share/applications')


def app(path):
    """the program a shortcut starts, like Gio.DesktopAppInfo.new_from_filename (TypeError when there is none), also for one that release 23
    has made on a stick or in a network folder: its commands had other names"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except (OSError, ValueError):
        text = ''
    now = paneless_oldname.shortcut(text)
    if now == text:
        return Gio.DesktopAppInfo.new_from_filename(path)
    k = GLib.KeyFile()
    try:
        k.load_from_data(now, -1, GLib.KeyFileFlags.NONE)
    except GLib.Error as e:
        raise TypeError(str(e)) from None
    return Gio.DesktopAppInfo.new_from_keyfile(k)


def command(path):
    k = GLib.KeyFile()
    try:
        k.load_from_file(path, GLib.KeyFileFlags.NONE)
        return paneless_oldname.command(' '.join(k.get_string('Desktop Entry', 'Exec').split()))
    except GLib.Error:
        return ''


def _command(path):
    """what a shortcut starts, or None when it has anything else that decides about it (a folder to start in)"""
    k = GLib.KeyFile()
    k.load_from_file(path, GLib.KeyFileFlags.NONE)
    keys = k.get_keys('Desktop Entry')[0]
    if 'Path' in keys and k.get_string('Desktop Entry', 'Path').strip() or 'Exec' not in keys:
        return None
    return paneless_oldname.command(' '.join(re.sub(r'%[a-zA-Z]', '', k.get_string('Desktop Entry', 'Exec')).split()))


def installed(path):
    """does it start exactly what a program installed for everybody starts from the Start menu?"""
    try:
        want = _command(path)
    except GLib.Error:
        return False
    if not want:
        return False
    for top in MENUS:
        for d, _, names in os.walk(top):
            for n in names:
                p = os.path.join(d, n)
                try:
                    if n.endswith('.desktop') and os.stat(os.path.realpath(p)).st_uid == 0 and _command(p) == want:
                        return True
                except (OSError, GLib.Error):
                    pass
    return False


def known(path):
    """a shortcut that belongs to the system, or that already starts without asking.  The owner alone says nothing: a stick may hold
    files of "root" """
    try:
        real = os.path.realpath(path)
        if real.startswith(SYSTEM) and os.stat(real).st_uid == 0 or real.startswith(OWN):
            return True
        with open(path, 'rb') as f:
            h = hashlib.sha256(f.read()).hexdigest()
        i = Gio.File.new_for_path(path).query_info('metadata::xfce-exe-checksum', 0, None)
        if i.get_attribute_string('metadata::xfce-exe-checksum') == h:
            return True
        if installed(path):                                              # the icons of a new user, or one whose text has changed since it was marked
            trust(path)
            return True
        return False
    except (OSError, GLib.Error):
        return False


def _taken(folder):
    """names in use, as the user sees them"""
    out = set()
    try:
        for e in os.listdir(folder):
            out.add(e.casefold())
            if e.endswith('.desktop'):
                out.add(e[:-8].casefold())
                out.add((ns.read_desktop(os.path.join(folder, e)).get('Name') or '').casefold())
    except OSError:
        pass
    return out


def free_name(folder, what):
    """shell32 4152: 'Shortcut () to %s.lnk', the number comes into the brackets from the second one on"""
    what = re.sub('[%s]' % re.escape(BAD), '', what).strip() or 'Item'
    used = _taken(folder)
    name, n = 'Shortcut to ' + what, 2
    while name.casefold() in used:
        name, n = 'Shortcut (%d) to %s' % (n, what), n + 1
    return name


def write(folder, name, keys):
    """a .desktop shortcut; keys: Type, Exec or URL, Icon, Path, Comment ..."""
    kf = GLib.KeyFile()
    for k, v in [('Version', '1.0'), ('Name', name)] + list(keys.items()):
        if v:
            kf.set_string('Desktop Entry', k, v)
    path = os.path.join(folder, name + '.desktop')
    kf.save_to_file(path)
    os.chmod(path, 0o755)
    trust(path)
    return Gio.File.new_for_path(path)


def make(folder, uri, title=None):
    """Create Shortcut for what lies at uri, in folder (a path).  Returns the new file; GLib.Error or OSError when it fails."""
    if re.match(r'(https?|ftp|mailto):', uri):
        name = re.sub('[%s]' % re.escape(BAD), ' ', title or re.sub(r'^[a-z]+:(//)?(www\.)?', '', uri).strip('/')).strip()[:120]
        used, base, n = _taken(folder), name or 'New Internet Shortcut', 2
        name = base
        while name.casefold() in used:
            name, n = '%s (%d)' % (base, n), n + 1
        return write(folder, name, {'Type': 'Link', 'URL': uri, 'Icon': 'text-html'})
    p = ns.path_of(uri)
    if p is None:                                          # My Computer, Control Panel, a printer folder ...
        name = free_name(folder, title or ns.display_name(uri))
        return write(folder, name, {'Type': 'Link', 'URL': uri, 'Icon': ns.location_icon(uri)})
    letter, root, dname = ns.DRIVES.for_path(p)
    if p == root:
        name = free_name(folder, title or dname)
        return write(folder, name, {'Type': 'Link', 'URL': Gio.File.new_for_path(p).get_uri(), 'Icon': ns.location_icon(uri)})
    if p.endswith('.desktop') and os.path.isfile(p):       # the shortcut of a shortcut is a copy of it
        name = free_name(folder, ns.read_desktop(p).get('Name') or os.path.basename(p)[:-8])
        kf = GLib.KeyFile()
        kf.load_from_file(p, GLib.KeyFileFlags.KEEP_COMMENTS)
        for k in kf.get_keys('Desktop Entry')[0]:
            if k.startswith('Name['):
                kf.remove_key('Desktop Entry', k)
        kf.set_string('Desktop Entry', 'Name', name)
        t = os.path.join(folder, name + '.desktop')
        kf.save_to_file(t)
        if known(p):                                       # a downloaded one stays as doubtful as it was: the desktop asks
            os.chmod(t, 0o755)
            trust(t)
        return Gio.File.new_for_path(t)
    t = Gio.File.new_for_path(os.path.join(folder, free_name(folder, ns.SPECIAL[p][0] if p in ns.SPECIAL else os.path.basename(p))))
    t.make_symbolic_link(os.path.realpath(p) if os.path.islink(p) else p, None)
    return t
