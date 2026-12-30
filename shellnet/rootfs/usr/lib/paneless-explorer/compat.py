# The Compatibility tab in the Properties of a Windows program and of a shortcut to one: slayerui.dll of Windows 2000 SP2 and later,
# dialog 101 and its texts. The layers say an older Windows version to the program, as Windows 2000's did (Win95VersionLie ...), through
# HKEY_CURRENT_USER\Software\Wine\AppDefaults\<program.exe>, "Version": it counts for every program file of that name.
# Windows 2000 shows the tab on shortcuts, and only after "regsvr32 slayerui.dll"; here it is always there, and on the program as well.
import json
import os
import re
import shlex
import struct
import subprocess
import threading
from gi.repository import GLib
from w2kdlg import DlgPage, S

RUN = '/usr/lib/paneless/wine/paneless-wine'
KIND = '/usr/lib/paneless/wine/dosrun.py'
TICK, LAYER = 1004, 1005
LAYERS = ('win95', 'win98', 'nt40')                         # strings 102, 103, 104
SAME = {'winme': 'win98', 'nt351': 'nt40', 'nt4': 'nt40'}
NOTE = os.path.join(GLib.get_user_state_dir(), 'paneless', 'compatibility.json')


def prefix():
    return os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine')


def inside(folder, rel):
    """rel (with \\ or /) below folder, whatever its case, or None"""
    for part in re.split(r'[\\/]+', rel):
        if not part:
            continue
        nxt = os.path.join(folder, part)
        if not os.path.lexists(nxt):
            try:
                nxt = next((os.path.join(folder, n) for n in os.listdir(folder) if n.lower() == part.lower()), None)
            except OSError:
                nxt = None
            if nxt is None:
                return None
        folder = nxt
    return folder


def unix(path):
    m = re.match(r'([A-Za-z]):[\\/](.*)', path, re.S)
    if m:
        return inside(os.path.join(prefix(), 'dosdevices', m.group(1).lower() + ':'), m.group(2))
    return path if path.startswith('/') else None


def lnk_target(path):
    """the file a Windows shortcut (.lnk) stands for"""
    try:
        with open(path, 'rb') as f:
            d = f.read(65536)
        size, flags = struct.unpack_from('<I16xI', d)
        if size != 0x4C:
            return None
        at = size
        if flags & 1:                                        # item id list
            at += 2 + struct.unpack_from('<H', d, at)[0]
        if flags & 2:                                        # link info: volume and path
            total, head, what, _vol, base, _net, rest = struct.unpack_from('<7I', d, at)
            if what & 1:
                if head >= 0x24:
                    base, rest = struct.unpack_from('<II', d, at + 28)
                    text = [d[at + o:at + total].decode('utf-16-le', 'replace').split('\0')[0] for o in (base, rest)]
                else:
                    text = [d[at + o:at + total].split(b'\0')[0].decode('cp1252', 'replace') for o in (base, rest)]
                hit = unix(''.join(text))
                if hit:
                    return hit
        m = re.search(rb'(?:[A-Za-z]\0:\0\\\0)(?:[^\0]\0|[\0-\x1f][\x01-\xff]){1,250}', d)
        return unix(m.group(0).decode('utf-16-le', 'replace')) if m else None
    except (OSError, struct.error, ValueError):
        return None


def program(it, kinds=('pe', 'win16')):
    """the Windows program behind an item of Explorer, or None; kinds: what wine/dosrun.py calls it"""
    path = it.path
    if not path or it.is_dir:
        return None
    if it.kind == 'launcher':
        try:
            words = shlex.split((it.extra.get('exec') or '').replace('\\\\', '\\').replace('%%', '%'))
        except ValueError:
            return None
        words = [w for w in words if re.search(r'(?i)\.(exe|com|pif|scr|lnk)$', w)]
        path = unix(words[0]) if words else None
    if path:
        path = os.path.realpath(path)
    if path and path.lower().endswith('.lnk'):
        path = lnk_target(path)
        path = os.path.realpath(path) if path else None
    if not path or not re.search(r'(?i)\.(exe|com|pif|scr)$', path) or not os.path.isfile(path):
        return None
    try:
        kind = subprocess.run([KIND, 'kind', path], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return path if kind in kinds else None


def noted():
    try:
        with open(NOTE, encoding='utf-8') as f:
            return {k: v for k, v in json.load(f).items() if isinstance(v, str)}
    except (OSError, ValueError, AttributeError):
        return {}


def layer(exe):
    """'win95', 'win98', 'nt40', another version somebody set, or ''"""
    reg = os.path.join(prefix(), 'user.reg')
    try:                                                     # the registry is written to its file only now and then
        if os.stat(NOTE).st_mtime > os.stat(reg).st_mtime and exe.lower() in noted():
            return noted()[exe.lower()]
    except OSError:
        pass
    want = ('[software\\\\wine\\\\appdefaults\\\\%s]' % exe).lower()
    here = False
    try:
        with open(reg, encoding='utf-8', errors='replace') as f:
            for line in f:
                if line[0] == '[':
                    if here:
                        break
                    here = line.rsplit('] ', 1)[0].lower() + ']' == want
                elif here and line.lower().startswith('"version"="'):
                    return line.split('"')[3].lower()
    except OSError:
        pass
    return ''


def set_layer(exe, version):
    now = noted()
    now[exe.lower()] = version
    os.makedirs(os.path.dirname(NOTE), exist_ok=True)
    with open(NOTE + '.new', 'w', encoding='utf-8') as f:
        json.dump(now, f)
    os.replace(NOTE + '.new', NOTE)
    key = 'HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\' + exe
    args = ['reg', 'add', key, '/v', 'Version', '/d', version, '/f'] if version else ['reg', 'delete', key, '/v', 'Version', '/f']

    def work():
        subprocess.run([RUN, 'run'] + args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    threading.Thread(target=work, daemon=False).start()      # the first start of Windows programs takes a while


class CompatibilityPage(DlgPage):
    def __init__(self, exe, changed):
        super().__init__('slayerui', '101')
        self.title, self.exe = S('slayerui', 1007, 'Compatibility'), os.path.basename(exe)
        self.other = ''
        now = layer(self.exe)
        now = SAME.get(now, now)
        if now not in LAYERS:
            self.other, now = now, ''                        # a version of another kind: kept until the box is ticked
        self.combo(LAYER, [S('slayerui', n) for n in (102, 103, 104)])
        self.w[LAYER].set_active(LAYERS.index(now) if now else 0)
        self.check(TICK, bool(now))
        self.sensitive(LAYER, bool(now))
        self.w[TICK].connect('toggled', lambda b: self.sensitive(LAYER, b.get_active()))
        self.orig = self.value()
        self.watch(changed, (TICK, LAYER))

    def value(self):
        return LAYERS[self.w[LAYER].get_active()] if self.check(TICK) else ''

    def apply(self):
        new = self.value()
        if new != self.orig:
            set_layer(self.exe, new)
            self.orig = new
        return True


def page(it, changed):
    exe = program(it)
    return CompatibilityPage(exe, changed) if exe else None
