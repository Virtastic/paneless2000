#!/usr/bin/python3
# PANELESS: make the shortcuts Windows installers create behave like on Windows 2000.
#   wine-shortcuts.py PREFIX
# Wine's winemenubuilder turns every .lnk an installer writes into a .desktop file
# (~/.local/share/applications/wine/Programs/<folder>/<name>.desktop, and ~/Desktop/<name>.desktop).
# This pass, run after every Windows program ends:
#   * places each Start menu entry in Programs\<its folder> (X-PANELESS-StartMenu, read by
#     paneless-startmenu), not under a "Wine" folder;
#   * launches it through paneless-wine (same prefix/DLL settings as a double-click, no Mono/Gecko prompt);
#   * removes entries whose .lnk is gone (uninstalled program), with their menu files and folders;
#   * a shortcut in the StartUp folder goes to our Start > Programs > Startup (~/.config/autostart): it starts at log on, after the
#     desktop (wine-startup.py); deleting it there deletes the .lnk too;
#   * hides a desktop .lnk when its .desktop twin is shown (Wine's Desktop folder is the real Desktop).
import configparser, glob, hashlib, os, re, shlex, subprocess, sys, time

PFX = os.path.realpath(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/.wine'))
HOME = os.path.expanduser('~')
DATA = os.environ.get('XDG_DATA_HOME') or os.path.join(HOME, '.local/share')
CONF = os.environ.get('XDG_CONFIG_HOME') or os.path.join(HOME, '.config')
APPS = os.path.join(DATA, 'applications')
WINE_APPS = os.path.join(APPS, 'wine')
MENUS = os.path.join(CONF, 'menus', 'applications-merged')
RUNNER = '/usr/lib/paneless/wine/paneless-wine'


def trust(path):
    """made by a program that was installed here: Explorer opens it without its question about unknown shortcuts"""
    try:
        data = open(path, 'rb').read()
        if any(l.startswith(b'Exec=') and not l[5:].lstrip(b'"').startswith(RUNNER.encode()) for l in data.split(b'\n')):
            return
        subprocess.run(['gio', 'set', path, 'metadata::xfce-exe-checksum', hashlib.sha256(data).hexdigest()], timeout=10,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass


TYPE_ICONS = {'.url': 'text-html', '.htm': 'text-html', '.html': 'text-html', '.mht': 'text-html', '.txt': 'text-plain', '.log': 'text-plain',
              '.ini': 'text-plain', '.pdf': 'application-pdf', '.rtf': 'application-rtf', '.doc': 'application-msword',
              '.chm': 'x-office-document', '.hlp': 'application-winhlp', '.bat': 'text-x-script', '.cmd': 'text-x-script'}


def desktop_dir():
    try:
        with open(os.path.join(CONF, 'user-dirs.dirs')) as f:
            for line in f:
                m = re.match(r'XDG_DESKTOP_DIR="(.*)"', line.strip())
                if m:
                    return os.path.expandvars(m.group(1).replace('$HOME', HOME))
    except OSError:
        pass
    return os.path.join(HOME, 'Desktop')


def win_to_unix(w):
    """C:\\users\\Public\\Desktop\\x.lnk -> PREFIX/drive_c/users/Public/Desktop/x.lnk (case-insensitive)."""
    m = re.match(r'^([A-Za-z]):[\\/]*(.*)$', w)
    if not m:
        return w if w.startswith('/') else None
    dev = os.path.join(PFX, 'dosdevices', m.group(1).lower() + ':')
    cur = os.path.realpath(dev)
    for part in [p for p in re.split(r'[\\/]+', m.group(2)) if p]:
        nxt = os.path.join(cur, part)
        if not os.path.exists(nxt):
            try:
                hit = [n for n in os.listdir(cur) if n.lower() == part.lower()]
            except OSError:
                hit = []
            nxt = os.path.join(cur, hit[0]) if hit else nxt
        cur = nxt
    return cur


def lnk_of(exec_line):
    """The .lnk a winemenubuilder (or our rewritten) Exec= line starts, as a unix path."""
    try:
        argv = shlex.split(exec_line.replace('%%', '%'))
    except ValueError:
        return None
    for i, a in enumerate(argv):
        if a.lower().endswith('.lnk'):
            return win_to_unix(a) if not a.startswith('/') else a
    return None


def ci_join(base, rel):
    """base/rel resolved case-insensitively, or None."""
    cur = base
    for part in [x for x in rel.split('/') if x]:
        nxt = os.path.join(cur, part)
        if not os.path.exists(nxt):
            try:
                hit = [n for n in os.listdir(cur) if n.lower() == part.lower()]
            except OSError:
                return None
            if not hit:
                return None
            nxt = os.path.join(cur, hit[0])
        cur = nxt
    return cur


USER = (os.environ.get('USER') or os.path.basename(HOME)).rpartition('\\')[2]          # KESTREL\ann is ann for Wine
C = os.path.join(PFX, 'drive_c')
START_MENUS = ('ProgramData/Microsoft/Windows/Start Menu/Programs',
               'users/%s/AppData/Roaming/Microsoft/Windows/Start Menu/Programs' % USER)
DESKTOPS = ('users/%s/Desktop' % USER, 'users/Public/Desktop')


def lnk_for(rel_lnk, roots, exec_line):
    """The .lnk behind a .desktop Wine made (Wine 10 points Exec at the target .exe, so the
    shortcut is found by name in the Start Menu / Desktop folders it came from)."""
    l = lnk_of(exec_line)
    if l and os.path.exists(l):
        return l
    for r in roots:
        hit = ci_join(C, r + '/' + rel_lnk)
        if hit:
            return hit
    return None


def is_stale(cp):
    """No .lnk was found: may the .desktop go? Only when it stood for one. A shortcut the user made to
    a program (no .lnk in Exec=) and one whose program still exists are kept."""
    e = cp['Desktop Entry'].get('Exec', '')
    if e.startswith(RUNNER):
        return lnk_of(e) is not None
    try:
        argv = shlex.split(e.replace('\\\\', '\\'))
    except ValueError:
        return False
    for a in argv:
        if re.match(r'^[A-Za-z]:\\', a) and not a.lower().endswith('.lnk'):
            u = win_to_unix(a)
            return not (u and os.path.exists(u))
    return True


def read(path):
    cp = configparser.RawConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        cp.read(path, encoding='utf-8')
    except (configparser.Error, UnicodeDecodeError):
        return None
    return cp if cp.has_section('Desktop Entry') else None


def is_ours(cp):
    e = cp['Desktop Entry'].get('Exec', '')
    return ('WINEPREFIX=' in e and ' wine' in e) or e.startswith(RUNNER)


def prefix_of(cp):
    e = cp['Desktop Entry'].get('Exec', '')
    m = re.search(r'WINEPREFIX=(?:"([^"]+)"|(\S+))', e)       # .../dosdevices/c:/Documents and Settings/USER/.wine is ~/.wine as well
    return os.path.realpath(m.group(1) or m.group(2)) if m else PFX


def write(path, cp):
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        cp.write(f, space_around_delimiters=False)
    os.replace(path + '.tmp', path)


def no_picture(icon):
    """nothing, or a name Wine gave (1A2B_name.0) for a picture that was never written"""
    return not icon or bool(re.match(r'[0-9A-F]{4}_', icon)) and not glob.glob(os.path.join(DATA, 'icons', '*', '*', '*', glob.escape(icon) + '.*'))


def fix(path, cp, place, lnk):
    d = cp['Desktop Entry']
    changed = False
    if lnk:
        # "%" starts a field code in Exec= lines, so a literal one is doubled
        want = '%s open %s' % (RUNNER, shlex.quote(lnk).replace('\\', '\\\\').replace('%', '%%'))
        if d.get('Exec') != want:
            d['Exec'] = want
            changed = True
    if no_picture(d.get('Icon', '')):
        # Wine's menu builder finds no icon for a shortcut to a web address, to some documents or to a program that has none of
        # its own: the one of the file type, for a program the standard program window
        ext = os.path.splitext(d.get('StartupWMClass', ''))[1].lower()
        want = TYPE_ICONS.get(ext) or ('application-x-ms-dos-executable' if ext in ('', '.exe', '.com', '.scr', '.pif') else 'application-octet-stream')
        if d.get('Icon') != want:
            d['Icon'] = want
            changed = True
    if place is not None and d.get('X-PANELESS-StartMenu') != place:
        d['X-PANELESS-StartMenu'] = place
        changed = True
    if changed:
        write(path, cp)
    return lnk


def remove(path):
    try:
        os.remove(path)
    except OSError:
        return
    # its menu file: wine-Programs-Foo-Bar.desktop -> wine-Programs-Foo-Bar.menu
    rel = os.path.relpath(path, APPS)
    if not rel.startswith('..'):
        menu = os.path.join(MENUS, rel[:-len('.desktop')].replace('/', '-') + '.menu')
        try:
            os.remove(menu)
        except OSError:
            pass
    print('removed stale shortcut', path)


ASIDE = os.path.expanduser('~/.cache/paneless/lnk-aside')


def bring_back(desk):
    """a shortcut that was being announced when the session ended goes back to the desktop"""
    try:
        for n in os.listdir(ASIDE):
            if not os.path.lexists(os.path.join(desk, n)):
                os.rename(os.path.join(ASIDE, n), os.path.join(desk, n))
            else:
                os.remove(os.path.join(ASIDE, n))
    except OSError:
        pass


def reannounce(desk, names):
    # Out of the folder and back in. A rename inside the folder is not enough: xfdesktop follows it and keeps
    # the icon it has, so a .lnk it had drawn before .hidden named it stayed there as a second icon.
    try:
        os.makedirs(ASIDE, exist_ok=True)
    except OSError:
        return
    for h in names:
        f, away = os.path.join(desk, h), os.path.join(ASIDE, h)
        try:
            os.rename(f, away)
        except OSError:
            continue
        try:
            os.rename(away, f)
        except OSError:
            pass


STARTUP = os.path.join(CONF, 'autostart')
STARTER = '/usr/lib/paneless/wine/wine-startup.py'


def old_enough(path):
    try:
        return time.time() - os.lstat(path).st_ctime > 60
    except OSError:
        return False


def blank(name):
    cp = configparser.RawConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    cp['Desktop Entry'] = {'Type': 'Application', 'Name': name[:-len('.desktop')], 'Icon': 'application-x-ms-dos-executable'}
    return cp


def startup(files):
    """files: {name: (entry Wine made, .lnk)} of the StartUp folders.  The two sides are kept equal: gone here or there means gone."""
    note = os.path.join(DATA, 'paneless', 'wine-startup.list')              # what was put into Startup before
    try:
        with open(note, encoding='utf-8') as f:
            before = {l.split('\t')[0]: l.rstrip('\n').split('\t')[1] for l in f if '\t' in l}
    except OSError:
        before = {}
    now = {}
    for n, (src, lnk) in files.items():
        dst = os.path.join(STARTUP, n)
        cp = read(src) if src else None
        if cp is None and n not in before:
            if not old_enough(lnk):                                         # Wine is still about to make the entry
                continue
            cp = blank(n)                                                   # a shortcut that was copied there, not made by a program
        now[n] = lnk
        if cp:
            d = cp['Desktop Entry']
            for k in ('X-PANELESS-StartMenu', 'StartupNotify', 'Path'):
                d.pop(k, None)
            d['Exec'] = '%s item %s' % (STARTER, shlex.quote(lnk).replace('\\', '\\\\').replace('%', '%%'))
            os.makedirs(STARTUP, exist_ok=True)
            write(dst, cp)
            if src:
                os.remove(src)
        elif not os.path.exists(dst):                       # the user took it out of Startup
            os.remove(lnk)
            del now[n]
    for n, lnk in before.items():
        if n not in now and not os.path.exists(lnk):
            try:
                os.remove(os.path.join(STARTUP, n))                         # uninstalled
            except OSError:
                pass
    if now != before:
        os.makedirs(os.path.dirname(note), exist_ok=True)
        with open(note, 'w', encoding='utf-8') as f:
            f.writelines('%s\t%s\n' % x for x in sorted(now.items()))


def startup_links():
    """{name.desktop: .lnk} in the StartUp folders of all users and of this one"""
    out = {}
    for r in START_MENUS:
        d = ci_join(C, r + '/StartUp')
        for n in (sorted(os.listdir(d)) if d and os.path.isdir(d) else []):
            if n.lower().endswith('.lnk'):
                out[n[:-4] + '.desktop'] = os.path.join(d, n)
    return out


def main():
    links = startup_links()
    folder = ci_join(os.path.join(WINE_APPS, 'Programs'), 'StartUp')
    made = {n: os.path.join(folder, n) for n in os.listdir(folder)} if folder and os.path.isdir(folder) else {}
    startup({n: (made.get(n), lnk) for n, lnk in links.items()})
    # Start menu entries
    progs = os.path.join(WINE_APPS, 'Programs')
    for root, dirs, files in os.walk(progs, topdown=False):
        for n in files:
            if not n.endswith('.desktop'):
                continue
            p = os.path.join(root, n)
            cp = read(p)
            if cp is None or not is_ours(cp) or prefix_of(cp) != PFX:
                continue
            rel = os.path.relpath(root, progs)
            place = 'Programs' if rel == '.' else 'Programs/' + rel
            rel_lnk = (n[:-len('.desktop')] if rel == '.' else rel + '/' + n[:-len('.desktop')]) + '.lnk'
            lnk = lnk_for(rel_lnk, START_MENUS, cp['Desktop Entry'].get('Exec', ''))
            if not lnk and is_stale(cp):
                remove(p)                   # its shortcut is gone: the program was uninstalled
                continue
            fix(p, cp, place, lnk)
        if root != progs:
            try:
                os.rmdir(root)              # empty folder = program uninstalled
            except OSError:
                pass
    # Desktop shortcuts
    desk = desktop_dir()
    bring_back(desk)
    hidden_path = os.path.join(desk, '.hidden')
    try:
        hidden = set(open(hidden_path).read().split('\n')) - {''}
    except OSError:
        hidden = set()
    try:
        names = os.listdir(desk)
    except OSError:
        names = []
    # a hidden .lnk stays hidden while it exists: when the user deletes or renames the visible
    # shortcut, its .lnk twin must not pop up on the desktop
    want_hidden = set(h for h in hidden if not h.lower().endswith('.lnk') or h in names)
    for n in names:
        if not n.endswith('.desktop'):
            continue
        p = os.path.join(desk, n)
        cp = read(p)
        if cp is None or not is_ours(cp) or prefix_of(cp) != PFX:
            continue
        twin = n[:-len('.desktop')] + '.lnk'
        lnk = lnk_for(twin, DESKTOPS, cp['Desktop Entry'].get('Exec', ''))
        if not lnk:
            if is_stale(cp):
                remove(p)
            continue
        fix(p, cp, None, lnk)
        try:
            os.chmod(p, 0o755)              # xfdesktop/Explorer trust executable launchers
        except OSError:
            pass
        trust(p)
        if twin in names:
            want_hidden.add(twin)
    if want_hidden != hidden:
        if want_hidden:
            with open(hidden_path, 'w') as f:
                f.write('\n'.join(sorted(want_hidden)) + '\n')
        elif os.path.exists(hidden_path):
            os.remove(hidden_path)
        # xfdesktop/Explorer read .hidden when a file appears: re-announce the newly hidden ones.
        # GLib caches a folder's .hidden for 5 s, counted in whole seconds (so nearly 6), and the .lnk that
        # appeared just now may still be judged by the old list: announce again from a detached child after
        # 8 s (6 s was a race: every second time the .lnk stayed), and once more for a slow machine.
        newly = sorted(want_hidden - hidden)
        reannounce(desk, newly)
        if newly and os.fork() == 0:
            try:
                os.setsid()
                fd = os.open(os.devnull, os.O_RDWR)
                for i in (0, 1, 2):
                    os.dup2(fd, i)
                import time
                for i in range(2):
                    time.sleep(8)
                    reannounce(desk, newly)
            finally:
                os._exit(0)
    # file associations Wine may have registered (they are off in the prefix; belt and braces)
    try:
        for n in os.listdir(APPS):
            if n.startswith(('wine-extension-', 'wine-protocol-')) and n.endswith('.desktop'):
                os.remove(os.path.join(APPS, n))
    except OSError:
        pass


if __name__ == '__main__':
    main()
