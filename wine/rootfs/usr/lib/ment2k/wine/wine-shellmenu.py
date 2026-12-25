#!/usr/bin/python3 -I
"""wine-shellmenu - right-click entries of installed Windows programs (7-Zip >, Edit with Notepad++ ...) for Explorer and the desktop.

  wine-shellmenu.py scan     write down which programs have such entries (called when the registry of the Windows programs is written)
  wine-shellmenu.py free     let go of the programs' files, so that an installer can replace or remove them
  wine-shellmenu.py serve    answer menus on the socket $XDG_RUNTIME_DIR/ment2k-shellmenu; started by the first menu that needs it, ends
                             when nobody asked for a while

The entries come from COM objects (HKCR\\...\\shellex\\ContextMenuHandlers, or a verb with an ExplorerCommandHandler), so shellmenu64.exe and shellmenu32.exe load them and tell what
they say.  Without such a program there is no list, nobody connects and nothing is started.
Question, lines of UTF-8:   MENU<tab>1 if Shift is held, then F<tab>path (each selected file) or B<tab>folder (its background), empty line
                            RUN<tab>number, empty line
                            WARM, empty line           be ready for the next menu
                            FREE, empty line           end the Windows side; the next menu starts it again
Answer:                     depth<tab>I|M|S<tab>number<tab>flags<tab>picture<tab>text ... and "." at the end; flags d(isabled) c(hecked) b(old)
"""
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time

HOME = os.path.expanduser('~')
PFX = os.path.realpath(os.environ.get('MENT2K_WINEPREFIX') or os.environ.get('WINEPREFIX') or os.path.join(HOME, '.wine'))
LIST = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(HOME, '.local/share'), 'ment2k', 'shellmenu.list')
PICS = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.join(HOME, '.cache'), 'ment2k', 'shellmenu')
SOCK = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/run/user/%d' % os.getuid(), 'ment2k-shellmenu')
LIB = '/usr/lib/ment2k/wine'
IDLE = 240                 # s without a question
ANSWER = 8                 # s a program may take for its entries


# ------------------------------------------------------------------ which programs have entries
ROOT = r'software\\(?:wow6432node\\)?classes\\(?:wow6432node\\)?'


def sections(want):
    """(hive, key path, {value name lower: string}) for the keys whose lower case path matches WANT"""
    for hive in ('user.reg', 'system.reg'):
        name, vals = None, {}
        try:
            f = open(os.path.join(PFX, hive), encoding='utf-8', errors='replace')
        except OSError:
            continue
        with f:
            for line in f:
                if line.startswith('['):
                    if name:
                        yield hive, name, vals
                    m = re.match(r'\[(.*)\]', line)
                    name = m.group(1).replace('\\\\', '\\') if m else ''
                    name, vals = (name if want.match(name.lower()) else None), {}
                elif name:
                    m = re.match(r'(@|"(?:[^"\\]|\\.)*")=(?:str\(\d\):)?"(.*)"$', line.rstrip('\r\n'))
                    if m:
                        vals['' if m.group(1) == '@' else m.group(1)[1:-1].lower()] = re.sub(r'\\(.)', r'\1', m.group(2))
        if name:
            yield hive, name, vals


def win_to_unix(w):
    w = re.sub(r'%(systemroot|windir)%', r'C:\\windows', w.strip('"'), flags=re.I)
    w = re.sub(r'%programfiles%', r'C:\\Program Files', w, flags=re.I)
    if not re.match(r'[A-Za-z]:', w):
        w = 'C:\\windows\\system32\\' + w
    cur = os.path.join(PFX, 'dosdevices', w[0].lower() + ':')
    for part in [p for p in re.split(r'[\\/]+', w[2:]) if p]:
        nxt = os.path.join(cur, part)
        if not os.path.exists(nxt):
            try:
                nxt = next(os.path.join(cur, n) for n in os.listdir(cur) if n.lower() == part.lower())
            except (OSError, StopIteration):
                return None
        cur = nxt
    return cur


def scan():
    found = {}                                 # (base, clsid) -> name, or V:name for a verb
    for _h, key, vals in sections(re.compile(ROOT + r'.+\\shellex\\contextmenuhandlers\\[^\\]+$')):
        m = re.match('(?i)' + ROOT + r'(.+)\\shellex\\contextmenuhandlers\\([^\\]+)$', key)
        name = m.group(2)
        clsid = next((x.strip().lower() for x in (vals.get('', ''), name) if re.match(r'^\s*\{[0-9a-fA-F-]{36}\}\s*$', x)), None)
        if clsid:
            found.setdefault((m.group(1), clsid), name)
    for _h, key, vals in sections(re.compile(ROOT + r'.+\\shell\\[^\\]+$')):
        m = re.match('(?i)' + ROOT + r'(.+)\\shell\\([^\\]+)$', key)
        clsid = vals.get('explorercommandhandler', '').strip().lower()
        if re.match(r'^\{[0-9a-f-]{36}\}$', clsid):
            found.setdefault((m.group(1), clsid), 'V:' + m.group(2))
    ids = {c for _b, c in found}
    dll = {}                                   # clsid -> {bits: path}
    if ids:
        for _h, key, vals in sections(re.compile(ROOT + r'clsid\\\{[0-9a-f-]{36}\}\\inprocserver32$')):
            c = re.search(r'\{[0-9a-f-]{36}\}', key.lower()).group(0)
            if c in ids and vals.get(''):
                dll.setdefault(c, {}).setdefault(32 if 'wow6432node' in key.lower() else 64, vals[''])
    usable = {}
    for c, d in dll.items():
        for bits in (64, 32):
            p = win_to_unix(d.get(bits, '')) if d.get(bits) else None
            if not p or not os.path.isfile(p):
                continue
            with open(p, 'rb') as f:
                head = f.read(4096)
            if b'Wine builtin DLL' in head[:128] or head[:2] != b'MZ':       # New >, shortcuts: Explorer has these itself
                continue
            pe = struct.unpack_from('<I', head, 0x3c)[0]
            if pe + 6 <= len(head):
                usable[c] = 64 if struct.unpack_from('<H', head, pe + 4)[0] == 0x8664 else 32
                break
    rows = sorted((b, name, c, usable[c]) for (b, c), name in found.items() if c in usable)
    lines = ['H\t%s\t%s\t%s\t%d' % (b, c, name, bits) for b, name, c, bits in rows]
    types = {b.lower() for b, *_ in rows} - {'*', 'allfilesystemobjects', 'directory', 'folder', 'drive', 'directory\\background'}
    if types:
        ext = {}
        for _h, key, vals in sections(re.compile(ROOT + r'\.[^\\]+$')):
            e = key.rsplit('\\', 1)[1].lower()
            if vals.get('', '').lower() in types:
                ext.setdefault(e, vals[''])
        lines += ['E\t%s\t%s' % x for x in sorted(ext.items())]
    text = '\n'.join(lines) + '\n' if lines else ''
    try:
        old = open(LIST, encoding='utf-8').read()
    except OSError:
        old = ''
    if text == old:
        return
    if not text:
        os.unlink(LIST)
        return
    os.makedirs(os.path.dirname(LIST), exist_ok=True)
    with open(LIST + '.new', 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(LIST + '.new', LIST)


def handlers(path, background):
    """[(H, clsid, key, bits) or (V, clsid, verb, bits)] for a file, a folder or the background of a folder, in the order of the menu"""
    rows, ext = [], {}
    try:
        with open(LIST, encoding='utf-8') as f:
            for line in f:
                p = line.rstrip('\n').split('\t')
                if p[0] == 'H':
                    rows.append(p[1:])
                elif p[0] == 'E':
                    ext[p[1]] = p[2]
    except OSError:
        return []
    if background:
        bases = ['directory\\background']
    elif os.path.isdir(path):
        bases = ['drive', 'folder'] if path == '/' or path == os.path.join(PFX, 'drive_c') else ['directory', 'folder', 'allfilesystemobjects']
    else:
        e = os.path.splitext(path)[1].lower()
        bases = [ext.get(e, e).lower(), 'systemfileassociations\\' + e, '*', 'allfilesystemobjects']
    out, seen = [], set()
    for b in bases:
        for base, clsid, name, bits in rows:
            if base.lower() == b and clsid not in seen:
                seen.add(clsid)
                out.append(('V', clsid, name[2:], int(bits)) if name.startswith('V:') else ('H', clsid, base, int(bits)))
    return sorted(out, key=lambda x: x[0] != 'V')          # verbs stand above


# ------------------------------------------------------------------ the Windows side
def win_path(p):
    """as ment2k-wine's winpath_of: what Explorer shows"""
    c = os.path.join(PFX, 'drive_c')
    if p == c or p.startswith(c + '/'):
        return 'C:\\' + p[len(c) + 1:].replace('/', '\\')
    if p.startswith('/home/') and os.path.islink(os.path.join(c, 'Documents and Settings')):
        return 'C:\\Documents and Settings\\' + p[6:].replace('/', '\\')
    return 'Z:' + p.replace('/', '\\')


class Host:
    def __init__(self, bits):
        self.bits, self.p, self.buf = bits, None, b''

    def start(self):
        if self.p is None or self.p.poll() is not None:
            self.buf = b''
            self.p = subprocess.Popen([LIB + '/ment2k-wine', 'shellmenu', str(self.bits)], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True, cwd=HOME)

    def close(self, kill=False):
        """it ends by itself, after the last window of an entry that was run"""
        if self.p is not None:
            try:
                self.p.stdin.close()
            except OSError:
                pass
            if kill and self.p.poll() is None:
                os.killpg(self.p.pid, signal.SIGKILL)
            self.p = None

    def ask(self, lines):
        """the answer's lines; None: no answer"""
        for _try in (1, 2):
            self.start()
            try:
                self.p.stdin.write(('\n'.join(lines) + '\n').encode('utf-8', 'surrogateescape'))
                self.p.stdin.flush()
            except OSError:
                self.close()
                continue
            got, end = [], time.monotonic() + ANSWER + (6 if _try == 1 else 0)
            while True:
                while b'\n' in self.buf:
                    line, self.buf = self.buf.split(b'\n', 1)
                    line = line.rstrip(b'\r').decode('utf-8', 'replace')
                    if line == '.':
                        if got == ['B']:           # a dialog of the last entry is open: that process stays with it
                            self.close()
                            break
                        return got
                    got.append(line)
                else:
                    left = end - time.monotonic()
                    if left <= 0 or not select.select([self.p.stdout], [], [], left)[0]:
                        self.close(kill=True)
                        return None
                    more = os.read(self.p.stdout.fileno(), 65536)
                    if not more:                   # the program's object brought it down
                        self.close()
                        return None
                    self.buf += more
                    continue
                break
        return None


def png(name):
    """a picture written by shellmenu.exe -> PNG file"""
    src = os.path.join(PICS, name)
    try:
        from PIL import Image
        with open(src, 'rb') as f:
            d = f.read()
        magic, w, h = struct.unpack_from('<III', d)
        if magic != 0x42554e4d or not 0 < w <= 64 or not 0 < h <= 64:
            return ''
        im = Image.frombytes('RGBA', (w, h), d[12:12 + w * h * 4], 'raw', 'BGRA')
        im.save(src + '.png')
        return src + '.png'
    except Exception:
        return ''


HOSTS = {64: Host(64), 32: Host(32)}


def menu(paths, folder, shift):
    first = folder if folder else paths[0]
    want = handlers(first, bool(folder))
    out = []
    os.makedirs(PICS, mode=0o700, exist_ok=True)
    for bits in (64, 32):
        mine = [x[:3] for x in want if x[3] == bits]
        if not mine:
            continue
        q = ['%s\t%s\t%s' % x for x in mine] + ['D\t' + win_path(folder or os.path.dirname(first))]
        q += ['P\t' + win_path(p) for p in ([] if folder else paths)] + ['M\t%s\t%d' % (win_path(PICS), shift)]
        for line in HOSTS[bits].ask(q) or []:
            f = line.split('\t', 5)
            if len(f) == 6:
                f[2] = '%d:%s' % (bits, f[2])
                f[4] = png(f[4]) if f[4] else ''
                out.append(f)
    tidy = []
    for f in out:                                  # separators only between entries
        if f[1] == 'S' and (not tidy or tidy[-1][1] in 'SM' and int(tidy[-1][0]) < int(f[0]) or tidy[-1][1] == 'S'):
            continue
        while tidy and tidy[-1][1] == 'S' and int(tidy[-1][0]) > int(f[0]):
            tidy.pop()
        tidy.append(f)
    while tidy and tidy[-1][1] == 'S':
        tidy.pop()
    return ['\t'.join(f) for f in tidy]


def answer(c):
    c.settimeout(3)
    data = b''
    while not data.endswith(b'\n\n'):
        more = c.recv(65536)
        if not more or len(data) > 4 << 20:
            return
        data += more
    lines = data.decode('utf-8', 'surrogateescape').split('\n')
    head = lines[0].split('\t')
    out = []
    if head[0] == 'MENU':
        files = [x[2:] for x in lines[1:] if x.startswith('F\t/')]
        back = next((x[2:] for x in lines[1:] if x.startswith('B\t/')), None)
        if files or back:
            out = menu(files[:1000], back, head[1:] == ['1'])
    elif head[0] == 'RUN' and re.match(r'^(64|32):\d+$', head[1] if len(head) > 1 else ''):
        bits, n = head[1].split(':')
        HOSTS[int(bits)].ask(['R\t' + n])
    elif head[0] == 'FREE':
        old = [h.p for h in HOSTS.values() if h.p is not None]
        for h in HOSTS.values():
            h.close()
        end = time.monotonic() + 2.5               # one with an open dialog stays, as Explorer would
        while time.monotonic() < end and any(p.poll() is None for p in old):
            time.sleep(0.02)
    elif head[0] == 'WARM':
        c.sendall(b'.\n')
        try:
            text = open(LIST, encoding='utf-8').read()
        except OSError:
            return
        for bits in (64, 32):
            if re.search(r'^H\t.*\t%d$' % bits, text, re.M):
                HOSTS[bits].start()
        return
    c.sendall(('\n'.join(out + ['.']) + '\n').encode('utf-8', 'surrogateescape'))


def free():
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(3)
    try:
        s.connect(SOCK)
        s.sendall(b'FREE\n\n')
        s.recv(16)
    except OSError:
        pass


def serve():
    import fcntl
    lock = open(SOCK + '.lock', 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    try:
        os.unlink(SOCK)
    except OSError:
        pass
    s = socket.socket(socket.AF_UNIX)
    os.umask(0o077)
    s.bind(SOCK)
    s.listen(8)
    while select.select([s], [], [], IDLE)[0]:
        c, _a = s.accept()
        with c:
            try:
                answer(c)
            except OSError:
                pass
    os.unlink(SOCK)
    for h in HOSTS.values():
        h.close()


if __name__ == '__main__':
    if sys.argv[1:] == ['scan']:
        scan()
    elif sys.argv[1:] == ['free']:
        free()
    elif sys.argv[1:] == ['serve']:
        serve()
    else:
        print(__doc__)
        sys.exit(2)
