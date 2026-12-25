#!/usr/bin/python3 -I
"""wine-types - the file types of the Windows programs and those of this computer are one list, as in Windows 2000.

  wine-types.py sync            compare both sides (called when a Windows program ends)
  wine-types.py sync --files    only this computer's side, without starting Wine (called when Wine writes its registry)
  wine-types.py sync --again    the same after File Types > Restore: the registry is as before, the user's choice is not
  wine-types.py run PROGID VERB FILE     do what a type's action says (the hidden program entries made here)
  wine-types.py print FILE      print a document: the action "print" of its type, or the printer directly
  wine-types.py forget EXT      File Types > Delete for a type a Windows program registered
  wine-types.py assoc           the types Windows programs registered, for ASSOC and FTYPE: extension, ProgID, command

Windows programs -> this computer.  A type that a program registers in HKEY_CLASSES_ROOT gets its name, its icon, its actions and its
program in Explorer, on the desktop, in Open With and in Folder Options > File Types.  Everything made for it carries the name
ment2k-win-*, is hidden from the Start menu and goes away with the registration (uninstalled program).
 * A type nobody here opens: the program gets it.
 * A type one of our programs opens: writing HKCR\\.ext takes it over, as in Windows 2000, unless the user has chosen a program himself
   (Open With > Always use): then, and for the types in OFFERED and for entries in OpenWithProgids, the program is only offered in
   Open With.  Program files, shortcuts and http/ftp/mailto are never given away.
 * Way back: Open With > Always use, or File Types > Change.  A choice of the user is never undone here.  Restore takes it back.
This computer -> Windows programs.  Types our own programs open are registered in HKCR (names as Windows 2000 calls them), so that a
Windows program that opens a .doc or .txt or asks for a type's name or icon finds the same program, name and icon as Explorer.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import winreg_file as R  # noqa: E402

HOME = os.path.expanduser('~')
PFX = os.environ.get('MENT2K_WINEPREFIX') or os.environ.get('WINEPREFIX') or os.path.join(HOME, '.wine')
DATA = os.environ.get('XDG_DATA_HOME') or os.path.join(HOME, '.local/share')
CONF = os.environ.get('XDG_CONFIG_HOME') or os.path.join(HOME, '.config')
CACHE = os.environ.get('XDG_CACHE_HOME') or os.path.join(HOME, '.cache')
APPS = os.path.join(DATA, 'applications')
MIME = os.path.join(DATA, 'mime')
XML = os.path.join(MIME, 'packages', 'ment2k-win-programs.xml')
ICONS = os.path.join(DATA, 'icons', 'hicolor')
# GTK looks for every name of a type in our own theme before the fallback theme: what has a picture there (.zip) would never change
THEME = os.path.join(DATA, 'icons', 'Win2K')
SIZES = ((ICONS, '16x16', 16), (ICONS, '32x32', 32), (ICONS, '48x48', 48), (ICONS, '64x64', 64))
SIZES_TYPE = SIZES + ((THEME, '16x16', 16), (THEME, '32x32', 32), (THEME, '48x48', 48),
                      (THEME, '16x16@2', 32), (THEME, '32x32@2', 64), (THEME, '48x48@2', 96))
STATE = os.path.join(DATA, 'ment2k', 'wine-types.json')
NEW = os.path.join(DATA, 'ment2k', 'shellnew')                    # New > ... entries of Windows programs: one empty document each
DEFAULTS = os.path.join(CONF, 'mimeapps.list')
RUNNER = '/usr/lib/ment2k/wine/ment2k-wine'
HOST = '/usr/lib/ment2k/wine/host-open'
TABLE = '/usr/lib/ment2k/wine/host-types.tsv'
MARK = 'ment2k-win-'
OWN = 'application/x-win-'                                          # the content type of an extension this computer did not know
VERSION = 1                                                         # raise it when a new version must write everything again

NEVER = set('exe com bat cmd pif scr lnk desktop msi msp mst cpl dll ocx sys drv vxd msc reg inf cat job '.split())
OFFERED = set('htm html shtml xht xhtml mht mhtml url eml'.split())
PROTOCOLS = set('http https ftp ftps mailto news nntp file smb nfs sftp trash computer network shell res about javascript data blob '
                'help man info ghelp wine telnet'.split())
STANDARD = {'open': 'Open', 'print': 'Print', 'edit': 'Edit', 'play': 'Play', 'explore': 'Explore', 'find': 'Search...', 'preview': 'Preview',
            'opennew': 'Open in New Window', 'install': 'Install', 'config': 'Configure', 'view': 'View', 'new': 'New'}
SILENT = {'printto', 'runas'}


# ------------------------------------------------------------------------------------------------------------- small files
def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.' + os.path.basename(path))
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


class Ini:
    """mimeapps.list and openwith.list: changes single lines, leaves everything else (order, comments) alone"""

    def __init__(self, path):
        self.path = path
        try:
            with open(path, encoding='utf-8', errors='surrogateescape') as f:
                self.lines = f.read().split('\n')
        except OSError:
            self.lines = []
        while self.lines and not self.lines[-1]:
            self.lines.pop()
        self.changed = False

    def _find(self, group, key):
        inside, last = False, None
        for i, l in enumerate(self.lines):
            if l.startswith('['):
                if inside:
                    break
                inside = l.strip() == '[%s]' % group
                if inside:
                    last = i
            elif inside:
                if l.strip():
                    last = i
                if l.split('=', 1)[0].strip() == key and '=' in l:
                    return i, last
        return None, last

    def get(self, group, key):
        i, _ = self._find(group, key)
        return self.lines[i].split('=', 1)[1].strip() if i is not None else ''

    def list(self, group, key):
        return [x for x in self.get(group, key).split(';') if x]

    def put(self, group, key, value):
        """a text, a list, or nothing to take the line out"""
        if isinstance(value, (list, tuple)):
            value = ''.join(x + ';' for x in value)
        i, last = self._find(group, key)
        if i is not None:
            if not value:
                del self.lines[i]
            elif self.lines[i] == '%s=%s' % (key, value):
                return
            else:
                self.lines[i] = '%s=%s' % (key, value)
        elif value:
            if last is None:
                self.lines += ([''] if self.lines else []) + ['[%s]' % group]
                last = len(self.lines) - 1
            self.lines.insert(last + 1, '%s=%s' % (key, value))
        else:
            return
        self.changed = True

    def drop(self, wrong):
        keep = [l for l in self.lines if '=' not in l or l.lstrip().startswith('#') or not wrong(l.split('=', 1)[0].strip())]
        if len(keep) != len(self.lines):
            self.lines, self.changed = keep, True

    def save(self):
        if self.changed:
            write(self.path, '\n'.join(self.lines).encode('utf-8', 'surrogateescape').decode('utf-8', 'replace') + '\n')
            self.changed = False


def keyfile(s):
    return s.replace('\\', '\\\\').replace('\n', ' ').replace('\r', '').replace('\t', ' ').strip()


def exec_word(w):
    """one word of an Exec= line, quoted by the rules of the desktop entry format"""
    w = re.sub(r'(["`$\\])', r'\\\1', w).replace('%', '%%')
    return ('"%s"' % w).replace('\\', '\\\\')


# ------------------------------------------------------------------------------------------------------------- the registry
class Program:
    """what Windows calls the program of a type"""
    _seen = {}

    @classmethod
    def of(cls, path):
        if path not in cls._seen:
            cls._seen[path] = cls(path)
        return cls._seen[path]

    def __init__(self, path):
        import peinfo
        self.path, self.name = path, ''
        try:
            pe = peinfo.PE(path)
            self.name = pe.version_string('FileDescription', 'ProductName') if pe.ok else ''
        except Exception:                            # a damaged file must not stop the others
            pass
        self.name = re.sub(r'\s+', ' ', self.name).strip()[:80] or os.path.splitext(os.path.basename(path))[0]


class Registry(R.Classes):
    def __init__(self, prefix):
        super().__init__(prefix)
        self.paths = R.Paths(prefix)
        self.caps = {}
        for fn in ('user.reg', 'system.reg'):          # programs newer than Windows 2000 say here what they could open
            reg = R.read(os.path.join(prefix, fn), ['software\\registeredapplications', 'software\\wow6432node\\registeredapplications'])
            for k in reg.values():
                for _n, _t, where in k.values.values():
                    if isinstance(where, str) and where:
                        low = where.lower().strip('\\') + '\\fileassociations'
                        for kk in R.read(os.path.join(prefix, fn), [low]).values():
                            for ext, _t2, pid in kk.values.values():
                                if isinstance(pid, str) and ext.startswith('.'):
                                    self.caps.setdefault(ext.lower(), []).append(pid)

    def verb(self, pid, verb):
        """(program, its Windows name, words) of an action, if a program somebody installed does it"""
        line = self.text('%s\\shell\\%s\\command' % (pid, verb))
        got = R.command(self.paths, line) if line else None
        if not got:
            return None
        if R.is_builtin(got[0]):
            low = os.path.basename(got[0]).lower()
            dll = got[2][0].split(',')[0] if low in ('rundll32.exe', 'regsvr32.exe') and got[2] else ''
            u = self.paths.program(dll) if dll else None
            if not u or R.is_builtin(u):
                return None
            return u, got[1], got[2]
        return got

    def default_verb(self, pid):
        names = self.sub(pid + '\\shell')
        said = self.text(pid + '\\shell').split(',')[0].strip()
        for want in ([said] if said else []) + ['open']:
            for n in names:
                if n.lower() == want.lower():
                    return n
        return names[0] if names else ''

    def caption(self, pid, verb):
        t = self.text('%s\\shell\\%s' % (pid, verb), 'MUIVerb') or self.text('%s\\shell\\%s' % (pid, verb))
        if not t or t.startswith('@'):
            t = STANDARD.get(verb.lower(), verb)
        return re.sub(r'\s*\(&\w\)|&(?=\S)', '', t).strip()

    def type_name(self, pid):
        for v in ('', 'FriendlyTypeName'):
            t = self.text(pid, v)
            if t and not t.startswith('@'):
                return t.strip()
        return ''


class Claim:
    """one ProgID as this computer sees it"""

    def __init__(self, reg, pid):
        self.pid = pid
        first = reg.default_verb(pid)
        self.verbs = []                               # [(verb, caption, program)] the usual one first
        for v in sorted(reg.sub(pid + '\\shell'), key=lambda v: v != first):
            if v.lower() in SILENT or reg.get('%s\\shell\\%s' % (pid, v), 'LegacyDisable') is not None:
                continue
            got = reg.verb(pid, v)
            if got:
                self.verbs.append((v, reg.caption(pid, v), got))
        self.ok = bool(self.verbs)
        self.first = first
        self.name = reg.type_name(pid)
        self.icon = reg.text(pid + '\\DefaultIcon')

    def opener(self):
        return next((v for v in self.verbs if v[0].lower() == 'open'), self.verbs[0])


def claims(reg):
    """{extension: (Claim or None, [further Claims], ShellNew name)}"""
    cache, out = {}, {}

    def claim(pid):
        if not pid:
            return None
        if pid.lower() not in cache:
            cache[pid.lower()] = Claim(reg, pid)
        c = cache[pid.lower()]
        return c if c.ok else None
    for key in set(reg.sub()) | set(reg.caps):
        ext = key[1:].lower()
        if not key.startswith('.') or ext in NEVER or not re.fullmatch(r"[a-z0-9_+~!#$&'()@^{}-]{1,24}", ext):
            continue
        k = '.' + ext
        pid = reg.text(k)
        mine = claim(pid)
        if not mine and reg.sub(k + '\\shell'):                  # the actions stand under the extension itself
            mine = claim(k)
        more = []
        for p in reg.names(k + '\\OpenWithProgids') + reg.caps.get(k, []) + ['Applications\\' + a for a in reg.sub(k + '\\OpenWithList')]:
            c = claim(p)
            if c and c is not mine and c not in more:
                more.append(c)
        if mine or more:
            out[ext] = (mine, more, pid)
    return out


# ------------------------------------------------------------------------------------------------------------- icons
def icon_file(reg, spec):
    """'C:\\x\\x.exe,2' -> (file, index) or None"""
    m = re.match(r'^\s*"?([^"]*?)"?\s*(?:,\s*(-?\d+))?\s*$', reg.paths.expand(spec or ''))
    if not m or not m.group(1) or m.group(1).startswith('%'):
        return None
    u = reg.paths.unix(m.group(1)) or reg.paths.program(m.group(1))
    return (u, int(m.group(2) or 0)) if u else None


def pictures(path, index):
    """{size: picture} of an icon; Wine's own files are left out: their pictures are in our theme already"""
    import importlib.machinery
    import importlib.util
    import io
    import peinfo
    from PIL import Image
    ld = importlib.machinery.SourceFileLoader('exe_icon', os.path.join(HERE, 'exe-icon'))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader('exe_icon', ld))
    ld.exec_module(mod)
    if path.lower().endswith('.ico'):
        return mod.images(path), mod
    pe = peinfo.PE(path)
    if not pe.ok:
        return {}, mod
    if index < 0:                                       # a resource number instead of a position
        t = pe.types()
        ids = [i for i, _p in pe.entries(pe.subdir(t[14]))] if 14 in t else []
        index = ids.index(-index) if -index in ids else 0
    ents = pe.icon_group(index)
    if not ents:
        return {}, mod
    im = Image.open(io.BytesIO(mod.ico_from_entries(ents)))
    out = {}
    for s in sorted(set(im.ico.sizes())):
        if s[0] == s[1]:
            try:
                out[s[0]] = im.ico.getimage(s).convert('RGBA')
            except Exception:
                pass
    return out, mod


def page(mod, small):
    """Windows' picture for a type without an icon: the program's small icon on a sheet of paper"""
    from PIL import Image
    out = {}
    for px in (16, 32, 48, 64):
        sheet = None
        for theme in ('/usr/share/icons/Win2K/%dx%d/mimetypes/unknown.png', '/usr/share/icons/Win2K/%dx%d/mimetypes/application-octet-stream.png'):
            if os.path.exists(theme % (px, px)):
                sheet = Image.open(theme % (px, px)).convert('RGBA')
                break
        if sheet is None:
            return {}
        n = px // 2
        pic = mod.render(small, n)
        clear = Image.new('RGBA', (n + px // 16 * 2, n + px // 16 * 2), (255, 255, 255, 255))
        at = ((px - n) // 2, (px - n) // 2 + px // 16)
        sheet.paste(clear, (at[0] - px // 16, at[1] - px // 16))
        sheet.alpha_composite(pic, at)
        out[px] = sheet
    return out


def make_icon(reg, spec, program, sheet, where):
    """writes the pictures of an icon into the user's icon folder -> its name, '' if there is none"""
    src = icon_file(reg, spec) if spec else None
    if spec and spec.strip().strip('"') == '%1':
        src = None
    if src and R.is_builtin(src[0]):
        src = None
    plain = src is None
    if plain:
        src = (program, 0)
    try:
        st = os.stat(src[0])
    except OSError:
        return ''
    name = MARK + R.digest(src[0], str(src[1]), str(int(st.st_mtime)), str(st.st_size), str(plain and sheet))
    files = {os.path.join(d, size, where, name + '.png'): px for d, size, px in (SIZES_TYPE if where == 'mimetypes' else SIZES)}
    if all(map(os.path.exists, files)):
        return name
    try:
        imgs, mod = pictures(*src)
        if imgs and plain and sheet:
            imgs = page(mod, imgs)
        if not imgs:
            return ''
        for f, px in files.items():
            os.makedirs(os.path.dirname(f), exist_ok=True)
            mod.render(imgs, px).save(f + '.tmp', 'PNG')
            os.replace(f + '.tmp', f)
    except Exception as e:                              # a picture is no reason to do without the type
        print('no icon from', src[0], e)
        return ''
    return name


# ------------------------------------------------------------------------------------------------------------- the types here
def known_types():
    """{extension: content type} of this computer without what was made here"""
    best = {}
    dirs = [MIME] + [os.path.join(d, 'mime') for d in (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':')]
    for d in dirs:
        try:
            with open(os.path.join(d, 'globs2'), encoding='utf-8', errors='replace') as f:
                for l in f:
                    p = l.rstrip('\n').split(':')
                    m = re.fullmatch(r'\*\.([^*?\[\]]+)', p[2]) if len(p) >= 3 and p[0].isdigit() else None
                    if m and not p[1].startswith(OWN):
                        e = m.group(1).lower()
                        if e not in best or int(p[0]) > best[e][0]:
                            best[e] = (int(p[0]), p[1])
        except OSError:
            pass
    return {e: v[1] for e, v in best.items()}


class Openers:
    """which program opens a content type without the user's own choice, and what the user chose"""

    def __init__(self, user):
        self.user, self.files = user, []
        dirs = (os.environ.get('XDG_CONFIG_DIRS') or '/etc/xdg').split(':')
        if '/etc/xdg' not in dirs:
            dirs.append('/etc/xdg')
        share = (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':')
        for d in dirs + [os.path.join(s, 'applications') for s in share]:
            for n in ('xfce-mimeapps.list', 'mimeapps.list', 'defaults.list'):
                if os.path.exists(os.path.join(d, n)):
                    self.files.append(Ini(os.path.join(d, n)))
        self.apps = {}
        for s in share:
            try:
                with open(os.path.join(s, 'applications', 'mimeinfo.cache'), encoding='utf-8') as f:
                    for l in f:
                        k, eq, v = l.strip().partition('=')
                        if eq and v.strip(';'):
                            self.apps.setdefault(k, v.split(';')[0])
            except OSError:
                pass

    def system(self, ct):
        for f in self.files:
            got = f.list('Default Applications', ct)
            if got:
                return got[0]
        return self.apps.get(ct, '')

    def chosen(self, ct):
        got = self.user.list('Default Applications', ct)
        return got[0] if got else ''


def xml_text(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def load_state():
    try:
        with open(STATE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------------------------------------------------- Windows programs -> here
class ToHost:
    def __init__(self, reg, state):
        self.reg, self.old = reg, state
        self.user = Ini(DEFAULTS)
        self.open = Ini(os.path.join(CONF, 'ment2k', 'openwith.list'))
        self.hosts, self.known = Openers(self.user), known_types()
        self.entries, self.types, self.urls, self.news = {}, {}, {}, {}
        self.icons = set()

    def entry(self, pid, verb, got, name, doc=False):
        """the hidden program entry of an action -> its id"""
        line = ' '.join(exec_word(w) for w in (RUNNER, 'type', pid, verb)) + ' %f'
        did = MARK + R.digest(pid.lower(), verb.lower()) + '.desktop'
        icon = make_icon(self.reg, '', got[0], False, 'apps')
        if icon:
            self.icons.add(icon)
        self.entries[did] = ('[Desktop Entry]\nType=Application\nName=%s\nExec=%s\nIcon=%s\nNoDisplay=true\nX-MENT2K-WinProgram=%s\n'
                             'X-MENT2K-WinCommand=%s\n%s' % (
                                 keyfile(name), line, icon or 'application-x-executable', keyfile(got[0]),
                                 keyfile(self.reg.paths.expand(self.reg.text('%s\\shell\\%s\\command' % (pid, verb)))),
                                 'X-MENT2K-OpenWith=true\n' if doc else ''))
        return did

    def opener(self, c):
        v = c.opener()
        return self.entry(c.pid, v[0], v[2], Program.of(v[2][0]).name, True)

    def new_item(self, ext, pid, name):
        """HKCR\\.ext\\ShellNew: the entry in the menu New"""
        for k in ('.%s\\ShellNew' % ext, '.%s\\%s\\ShellNew' % (ext, pid)):
            data = None
            f = self.reg.text(k, 'FileName')
            if self.reg.get(k, 'NullFile') is not None:
                data = b''
            elif isinstance(self.reg.get(k, 'Data'), bytes):
                data = self.reg.get(k, 'Data')
            elif self.reg.text(k, 'Data'):
                data = self.reg.text(k, 'Data').encode('cp1252', 'replace')
            elif f:
                for d in ('', 'C:\\windows\\ShellNew\\', 'C:\\users\\%s\\Templates\\' % self.reg.paths.env['username'], 'C:\\ProgramData\\Templates\\'):
                    u = self.reg.paths.unix(self.reg.paths.expand(d + f))
                    if u and os.path.isfile(u) and os.path.getsize(u) < 8 << 20:
                        with open(u, 'rb') as fh:
                            data = fh.read()
                        break
            if data is not None:
                self.news['%s.%s' % (re.sub(r'[/\\:*?"<>|\0]', ' ', name).strip(), ext)] = data
                return

    def one(self, ext, mine, more, pid):
        ct = self.known.get(ext, '')
        ours = self.hosts.system(ct) if ct else ''
        old = self.old.get('types', {}).get(ext, {})
        choice = self.hosts.chosen(ct) if ct else ''
        if choice.startswith(MARK):
            choice = ''
        if not ct or not (ours or choice):
            ct, ours = OWN + re.sub(r'[^a-z0-9]', lambda m: '-%x' % ord(m.group(0)), ext), ''
            choice = self.hosts.chosen(ct)
            choice = '' if choice.startswith(MARK) else choice
        lead = mine or (more[0] if not ours and not choice else None)     # nobody else opens it: a program that offers itself does
        take = bool(lead) and not choice and not (ours and ext in OFFERED)
        t = {'type': ct, 'pid': (mine or more[0]).pid, 'taken': take, 'verbs': [], 'offer': [], 'name': '', 'icon': '', 'default': '', 'open': ''}
        known = OWN not in ct
        for c in [x for x in [mine] + more if x]:
            t['offer'].append(self.opener(c))
        if take or not known:
            c = lead or mine or more[0]
            usual = c.verbs[0]
            opener = c.opener()
            t['open'] = self.opener(c)
            for v, cap, got in c.verbs:
                if v == opener[0]:
                    continue
                t['verbs'].append(self.entry(c.pid, v, got, cap))
            t['default'] = t['open'] if usual is opener else t['verbs'][0]
            t['name'] = c.name or '%s File' % ext.upper()
            t['icon'] = make_icon(self.reg, c.icon, opener[2][0], True, 'mimetypes')
            if t['icon']:
                self.icons.add(t['icon'])
            t['ext'] = self.reg.get(c.pid, 'AlwaysShowExt') is not None
            self.new_item(ext, pid, t['name'])
        if old.get('taken') and known and choice and not take:
            t['kept'] = True                                            # the user chose another program after the takeover
        self.types[ext] = t

    def protocols(self):
        for n in self.reg.sub():
            low = n.lower()
            if n.startswith(('.', '*')) or low in PROTOCOLS or self.reg.get(n, 'URL Protocol') is None or not re.fullmatch(r'[a-z][a-z0-9+.-]*', low):
                continue
            c = Claim(self.reg, n)
            ct = 'x-scheme-handler/' + low
            if c.ok and not self.hosts.system(ct) and (not self.hosts.chosen(ct) or self.hosts.chosen(ct).startswith(MARK)):
                v = c.opener()
                self.urls[ct] = self.entry(n, v[0], v[2], Program.of(v[2][0]).name).strip()
                self.entries[self.urls[ct]] = self.entries[self.urls[ct]].replace(' %f\n', ' %u\n', 1) + 'MimeType=%s;\n' % ct

    def build(self):
        for ext, c in sorted(claims(self.reg).items()):
            self.one(ext, *c)
        self.protocols()

    # ---- what is written
    def apply(self):
        changed = False
        # program entries
        have = {n for n in (os.listdir(APPS) if os.path.isdir(APPS) else []) if n.startswith(MARK)}
        for did, text in self.entries.items():
            p = os.path.join(APPS, did)
            try:
                with open(p, encoding='utf-8') as f:
                    same = f.read() == text
            except OSError:
                same = False
            if not same:
                write(p, text)
                changed = True
        # content types
        rows, seen = [], {}
        for ext, t in self.types.items():
            seen.setdefault(t['type'], []).append((ext, t))
        for ct, some in sorted(seen.items()):
            t = next((t for _e, t in some if t['default']), some[0][1])
            body = ''
            if ct.startswith(OWN):
                body += '<comment>%s</comment>' % xml_text(t['name'] or some[0][0].upper() + ' File')
                body += ''.join('<glob pattern="*.%s" weight="80"/>' % xml_text(e) for e, _t in some)
            if t['icon']:
                body += '<icon name="%s"/>' % t['icon']
            if body:
                rows.append('<mime-type type="%s">%s</mime-type>' % (xml_text(ct), body))
        text = '<?xml version="1.0" encoding="UTF-8"?>\n<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n%s\n</mime-info>\n' \
            % '\n'.join(rows) if rows else ''
        try:
            with open(XML, encoding='utf-8') as f:
                was = f.read()
        except OSError:
            was = ''
        if text != was:
            if text:
                write(XML, text)
            else:
                os.unlink(XML)
            subprocess.run(['update-mime-database', MIME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            changed = True
        # which program a double click starts, the other actions, the names
        want = {t['type']: t for t in self.types.values() if t['default']}
        prev = {t['type']: t for t in self.old.get('types', {}).values()}
        for ct, t in want.items():
            t['verbs'] = [v for v in t['verbs'] if v not in self.open.list('Replaced', ct)]
            now = (self.user.list('Default Applications', ct) + [''])[0]
            if now in [t['open']] + t['verbs'] and now != prev.get(ct, {}).get('default', now) or t['default'] not in [t['open']] + t['verbs']:
                t['default'] = now if now in [t['open']] + t['verbs'] else t['open']      # File Types > Set Default was used
        for ct in {t['type'] for t in self.old.get('types', {}).values()} | set(self.old.get('urls', {})) | set(want) | set(self.urls):
            t, now = want.get(ct), self.user.list('Default Applications', ct)
            mine = t['default'] if t else self.urls.get(ct, '')
            if mine and (not now or now[0].startswith(MARK)):
                self.user.put('Default Applications', ct, [mine] + [x for x in now if not x.startswith(MARK)])
            elif not mine and any(x.startswith(MARK) for x in now):
                self.user.put('Default Applications', ct, [x for x in now if not x.startswith(MARK)])
        offers = {}
        for t in self.types.values():
            offers.setdefault(t['type'], []).extend(d for d in t['offer'] if d not in offers.get(t['type'], []))
        for ct in set(prev) | set(offers):
            t, o = want.get(ct, {}), self.open
            verbs = t.get('verbs', [])
            o.put('Actions', ct, [x for x in o.list('Actions', ct) if not x.startswith(MARK)] + verbs)
            if t.get('default') and t['default'] != t['open']:
                o.put('Open', ct, t['open'])
            elif o.get('Open', ct).startswith(MARK):
                o.put('Open', ct, '')
            theirs = [x for x in o.list('Open With', ct) if not x.startswith(MARK)]
            listed = [x for x in o.list('Open With', ct) if x.startswith(MARK) and x in self.entries]
            o.put('Open With', ct, listed + [x for x in offers.get(ct, []) if x not in listed] + theirs)
            for group, key, val in (('Names', 'name', keyfile(t.get('name', ''))), ('Always Show Extension', 'ext', 'true' if t.get('ext') else '')):
                was = keyfile(prev[ct].get(key, '')) if group == 'Names' and ct in prev else 'true' if ct in prev and prev[ct].get(key) else ''
                now = o.get(group, ct)
                if val != now and (not now or now == was):              # a name the user gave himself stays
                    o.put(group, ct, val)
        # what the user chose for a type that exists no longer (its program was removed)
        there = {t['type'] for t in self.types.values()}
        for ini in (self.user, self.open):
            ini.drop(lambda key: key.startswith(OWN) and key not in there)
        changed |= self.user.changed or self.open.changed
        self.user.save()
        self.open.save()
        # leftovers of programs that are gone
        for did in have - set(self.entries):
            os.unlink(os.path.join(APPS, did))
            changed = True
        for top in (ICONS, THEME):
            for root, _d, files in os.walk(top):
                for f in files:
                    if f.startswith(MARK) and f[:-4] not in self.icons:
                        os.unlink(os.path.join(root, f))
        old = set(os.listdir(NEW)) if os.path.isdir(NEW) else set()
        for n, data in self.news.items():
            p = os.path.join(NEW, n)
            if n not in old or open(p, 'rb').read() != data:
                os.makedirs(NEW, exist_ok=True)
                with open(p, 'wb') as f:
                    f.write(data)
        for n in old - set(self.news):
            os.unlink(os.path.join(NEW, n))
        if changed:
            for top in (ICONS, THEME):
                if os.path.isdir(top):
                    os.utime(top)                                       # icon themes look at this date
            subprocess.run(['update-desktop-database', '-q', APPS], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return changed


def tell_explorer():
    """open windows and the desktop look again (as Folder Options does after a change)"""
    p = os.path.join(CONF, 'ment2k', 'folder-options.ini')
    try:
        os.utime(p) if os.path.exists(p) else open(p, 'a').close()
    except OSError:
        pass
    if os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
        out = subprocess.run(['gdbus', 'call', '--session', '--timeout', '5', '--dest', 'org.freedesktop.DBus', '--object-path', '/', '--method',
                              'org.freedesktop.DBus.NameHasOwner', 'org.ment2k.Explorer'], capture_output=True, text=True).stdout
        if 'true' in out:
            subprocess.run(['gdbus', 'call', '--session', '--timeout', '5', '--dest', 'org.ment2k.Explorer', '--object-path', '/org/ment2k/Explorer',
                            '--method', 'org.gtk.Actions.Activate', 'reload-options', '[]', '{}'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tell_desktop(exts):
    """the desktop reads the type of an icon again only when the file changes: set the same dates once more, when GIO has seen the new types"""
    names = [os.path.join(d, n) for d in {os.path.realpath(os.path.join(HOME, 'Desktop'))} if os.path.isdir(d)
             for n in os.listdir(d) if n.rsplit('.', 1)[-1].lower() in exts]
    if not names or os.fork():
        return
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    os.closerange(3, 64)                                                # the lock
    time.sleep(6)                                                       # xdgmime looks at its files every 5 s
    for n in names:
        try:
            st = os.stat(n)
            os.utime(n, ns=(st.st_atime_ns, st.st_mtime_ns))
        except OSError:
            pass
    os._exit(0)


# ------------------------------------------------------------------------------------------------------------- here -> Windows programs
def host_rows():
    """[(extension, ProgID, type name, content type, icon of our theme)] from host-types.tsv"""
    rows = []
    try:
        with open(TABLE, encoding='utf-8') as f:
            for l in f:
                p = l.rstrip('\n').split('\t')
                if not l.startswith('#') and len(p) >= 5:
                    rows.append(p[:5])
    except OSError:
        pass
    return rows


def reg_quote(s):
    return '"%s"' % s.replace('\\', '\\\\').replace('"', '\\"')


ICO = 'C:\\windows\\Installer\\FileTypes\\'


def ico(name):
    """an icon of our theme as an .ico file in the Windows folder -> its Windows name, '' if there is no such icon"""
    f = os.path.join(PFX, 'drive_c', 'windows', 'Installer', 'FileTypes', name + '.ico')
    if not os.path.exists(f):
        try:
            from PIL import Image
            names = ['/usr/share/icons/Win2K/%s/mimetypes/%s.png' % (d, name) for d in ('16x16', '32x32', '48x48')]
            pics = [Image.open(n).convert('RGBA') for n in names if os.path.exists(n)]
            if not pics:
                raise OSError('not in the theme')
            os.makedirs(os.path.dirname(f), exist_ok=True)
            pics[-1].save(f, format='ICO', sizes=[p.size for p in pics], append_images=pics[:-1], bitmap_format='bmp')
        except (OSError, ImportError, ValueError) as e:
            print('no picture for Windows programs:', name, e)
            return ''
    return ICO + name + '.ico'


def to_wine(reg):
    """text of a .reg file with what is missing in HKCR, '' if nothing is"""
    BROWSER = '"C:\\windows\\system32\\winebrowser.exe" "%1"'
    PRINT = '"\\\\?\\unix%s" --print "%%1"' % HOST.replace('/', '\\')
    out, done = [], set()
    w = R.read(os.path.join(PFX, 'user.reg'), ['software\\wine\\winebrowser']).get('software\\wine\\winebrowser')
    if not w or w.values.get('browsers', ('', '', ''))[2] != HOST:       # documents and addresses go to our own shell
        out += ['[HKEY_CURRENT_USER\\Software\\Wine\\WineBrowser]', '"Browsers"="%s"' % HOST, '"Mailers"="%s"' % HOST, '']

    def key(path, *values):
        """only what differs; values: (name, data)"""
        need = [(n, d) for n, d in values if reg.get(path, n) != d]
        if need:
            out.append('[HKEY_LOCAL_MACHINE\\Software\\Classes\\%s]' % path)
            out.extend('%s=%s' % (reg_quote(n) if n else '@', reg_quote(d)) for n, d in need)
            out.append('')
    for ext, pid, name, ct, icon in host_rows():
        k = '.' + ext
        now = reg.text(k)
        if now and now.lower() != pid.lower():
            c = Claim(reg, now)
            if c.ok:
                continue                                                # a Windows program has it
            line = reg.text('%s\\shell\\%s\\command' % (now, reg.default_verb(now) or 'open'))
            got = R.command(reg.paths, line) if line else None
            if got and not R.is_builtin(got[0]):
                continue
        if pid.lower() not in done:
            done.add(pid.lower())
            if Claim(reg, pid).ok:
                continue                                                # a real Word brings Word.Document.8 itself
            key(pid, ('', name))
            if icon and ico(icon):
                key(pid + '\\DefaultIcon', ('', ico(icon)))
            key(pid + '\\shell\\open\\command', ('', BROWSER))
            if ct.startswith(('text/', 'image/')) or pid.startswith(('Word.', 'Excel.', 'PowerPoint.')):
                key(pid + '\\shell\\print\\command', ('', PRINT))
        elif Claim(reg, pid).ok:
            continue
        key(k, ('', pid), *([('Content Type', ct)] if ct and '/' in ct and not reg.text(k, 'Content Type') else []))
    return 'REGEDIT4\n\n' + '\n'.join(out) if out else ''


def import_reg(text):
    d = os.path.join(PFX, 'drive_c', 'windows', 'temp')
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, 'types.reg')
    with open(f, 'w', encoding='cp1252', errors='replace') as fh:
        fh.write(text.replace('\n', '\r\n'))
    env = {k: v for k, v in os.environ.items() if k not in ('DISPLAY', 'WAYLAND_DISPLAY')}
    env.setdefault('WINEPREFIX', PFX)
    env.setdefault('WINEDEBUG', '-all')
    subprocess.run(['wine', 'regedit', '/S', 'C:\\windows\\temp\\types.reg'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    os.unlink(f)


# ------------------------------------------------------------------------------------------------------------- commands
def stamp():
    """changes when a registration, a program or a choice may have changed; cheap, it is asked after every program"""
    import hashlib
    h = hashlib.sha1(str(VERSION).encode())
    for fn, words in (('system.reg', (b'[Software\\\\Classes\\\\', b'[Software\\\\RegisteredApplications')),
                      ('user.reg', (b'[Software\\\\Classes\\\\', b'[Software\\\\RegisteredApplications'))):
        try:
            with open(os.path.join(PFX, fn), 'rb') as f:
                data = f.read()
        except OSError:
            continue
        for w in words:
            a, b = data.find(b'\n' + w), data.rfind(b'\n' + w)
            if a >= 0:
                e = data.find(b'\n[', b + 1)
                h.update(data[a:e if e > 0 else len(data)])
    for p in (DEFAULTS, TABLE, os.path.realpath(__file__)):
        try:
            st = os.stat(p)
            h.update(b'%d %d' % (st.st_mtime_ns, st.st_size))
        except OSError:
            h.update(b'-')
    return h.hexdigest()


def gone(state):
    """a program folder may be deleted by hand, without Add/Remove Programs"""
    return any(not os.path.exists(p) for p in state.get('programs', []))


def sync(wine=True, again=False):
    if not os.path.isfile(os.path.join(PFX, 'system.reg')) or os.path.exists(os.path.join(PFX, '.ment2k-creating')):
        return 0
    import fcntl
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    lock = open(STATE + '.lock', 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)
    state, now = load_state(), stamp()
    here = again or state.get('stamp') != now or gone(state)
    there = wine and state.get('wine') != now
    if not here and not there:
        return 0
    reg = Registry(PFX)
    if here:
        h = ToHost(reg, state)
        h.build()
        changed = h.apply()
        state.update(types=h.types, urls=h.urls,
                     programs=sorted({v[2][0] for c in (Claim(reg, t['pid']) for t in h.types.values()) for v in c.verbs}))
        if changed:
            tell_explorer()
            tell_desktop(set(h.types) | set(h.old.get('types', {})))
            print('file types of Windows programs: %s' % ' '.join(sorted(h.types)))
    if there:
        missing = to_wine(reg)
        if missing and state.get('missing') != R.digest(missing):       # never the same twice: a program may refuse to give a key back
            import_reg(missing)
        state['missing'] = R.digest(missing) if missing else ''
        state['wine'] = now
    state['stamp'] = stamp()
    write(STATE, json.dumps(state, indent=1))
    return 0


def logical(path):
    """/home/x -> the way through drive C, so that the program is told C:\\Documents and Settings\\x"""
    c = os.path.join(PFX, 'drive_c')
    real = os.path.realpath(path)
    if real.startswith('/home/') and os.path.islink(os.path.join(c, 'Documents and Settings')):
        return os.path.join(c, 'Documents and Settings') + real[5:]
    top = os.path.realpath(c)
    return c + real[len(top):] if real.startswith(top + '/') else real


def dos(path):
    p, c = logical(path), os.path.join(PFX, 'drive_c')
    if p.startswith(c + '/'):
        return 'C:\\' + p[len(c) + 1:].replace('/', '\\')
    out = subprocess.run(['wine', 'winepath', '-w', p], capture_output=True, text=True, timeout=60).stdout.strip()
    return out or p


def run(pid, verb, what):
    """called by ment2k-wine with its environment set; replaces itself by Wine"""
    reg = Registry(PFX)
    url = re.match(r'^[A-Za-z][A-Za-z0-9+.-]+:', what) and not os.path.exists(what)
    base = '%s\\shell\\%s' % (pid, verb)
    if reg.has(base + '\\ddeexec') and not url and verb.lower() == (reg.default_verb(pid) or 'open').lower():
        os.execvp('wine', ['wine', 'start', '/progIDOpen', pid, logical(what)])       # the only way that speaks DDE with the program
    line = reg.text(base + '\\command')
    got = R.command(reg.paths, line)
    if not got:
        return 1
    name = what if url else dos(what)
    words, used = [], False
    for w in got[2]:
        if re.fullmatch(r'%\*', w):
            continue
        if re.search(r'%[1lLdDvV]', w):
            used = True
            w = re.sub(r'%[1lLdDvV]', lambda m: name, w)
        words.append(re.sub(r'%[wW]', lambda m: name.rsplit('\\', 1)[0], w))
    if not used:
        words.append(name)
    if not url:
        try:
            os.chdir(os.path.dirname(logical(what)))
        except OSError:
            pass
    head = got[1] if re.search(r'\.\w{2,3}$', got[1]) else got[1] + '.exe'
    os.execvp('wine', ['wine', head] + words)


def print_file(path):
    ext = os.path.splitext(path)[1][1:].lower()
    t = load_state().get('types', {}).get(ext)
    if t and t['taken']:
        reg = Registry(PFX)
        if reg.verb(t['pid'], 'print'):
            os.execv(RUNNER, [RUNNER, 'type', t['pid'], 'print', path])
    ct = known_types().get(ext, '')
    if re.search(r'word|excel|powerpoint|opendocument|rtf|spreadsheet|presentation|document|csv', ct) and ct != 'application/pdf':
        os.execvp('soffice', ['soffice', '--headless', '-p', path])
    os.execvp('lp', ['lp', '--', path])


def forget(ext):
    """HKCR\\.ext goes; the program itself keeps its ProgID, as in Windows"""
    for root in ('HKCU\\Software\\Classes\\.', 'HKLM\\Software\\Classes\\.'):
        subprocess.run([RUNNER, 'run', 'reg', 'delete', root + ext.lower(), '/f'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


def assoc():
    reg = Registry(PFX)
    for ext, (mine, _more, pid) in sorted(claims(reg).items()):
        if mine and mine.pid == pid:                                      # '%SystemRoot%' and the like stay as they are, as in Windows
            print('.%s\t%s\t%s' % (ext, pid, reg.text('%s\\shell\\%s\\command' % (pid, mine.opener()[0]))))
    return 0


def registry_stamp():
    out = []
    for n in ('system.reg', 'user.reg'):
        try:
            st = os.stat(os.path.join(PFX, n))
            out.append((st.st_mtime_ns, st.st_size))
        except OSError:
            out.append(None)
    return out


def main(a):
    if a == ['sync', '--files']:                                          # systemd does not see what is written while we run
        for _n in range(30):
            before = registry_stamp()
            sync(False)
            if registry_stamp() == before:
                break
            time.sleep(2)
        return 0
    if a == ['sync', '--again']:
        return sync(False, True)
    if a[:1] == ['sync']:
        return sync(True)
    if a == ['assoc']:
        return assoc()
    if a[:1] == ['run'] and len(a) == 4:
        return run(*a[1:])
    if a[:1] == ['print'] and len(a) == 2:
        return print_file(a[1])
    if a[:1] == ['forget'] and len(a) == 2:
        return forget(a[1].lstrip('.'))
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
