#!/usr/bin/python3 -I
"""dosrun.py - for paneless-wine: what kind of program a file is, and programs for MS-DOS.

  dosrun.py kind FILE                 pe (Windows 95 and later) | win16 (Windows 3.x) | dos | pif | bad (damaged, or for OS/2)
                                      | machine (for another processor)
  dosrun.py run open|cmd FILE ARGS    an MS-DOS program or a .pif. cmd: in the console it was typed in, with its input and output;
                                      open: in a console window of its own. Exit code: the program's

Windows 2000 runs MS-DOS programs in NTVDM, which needs the processor's virtual 8086 mode: a 64-bit system does not have it.
Here Ubuntu's package dosbox-x is the processor and the PC around it. It never shows a window: VDM.COM (vdm.asm) starts the
program in it, and dosview.so (dosview.c) shows the text in the console and a graphics mode in a window of its own.
"""
import ctypes
import importlib.machinery
import importlib.util
import os
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import termios
import time

HERE = os.path.dirname(os.path.realpath(__file__))
LAUNCHER = '/usr/lib/paneless/wine/paneless-wine'
BOXES = '/usr/lib/paneless/wine/wine-wait'
CONSOLE = '/usr/local/bin/paneless-console'
VDM = '/usr/lib/paneless/ntvdm'                                                      # VDM.COM, dosview.so, the icon
EMULATOR = '/usr/bin/dosbox-x'
LOADER = '/lib64/ld-linux-x86-64.so.2'     # the package gives its file the right to send raw network packets: started like this it has no such right,
                                            # and dosview.so can be loaded
TITLE = '16 bit MS-DOS Subsystem'                                                  # ntvdm.exe, string 335
MISSING = 'An installation file required by NTVDM is missing, execution must terminate.'      # string 9
BAD_PIF = 'PIF file not found or bad file format.'                                 # string 18
BAD_FOLDER = 'Invalid startup directory, please check your pif file.'              # string 19
BAD_NAME = 'Invalid program file name, please check your pif file.'                # string 20
CRASHED = 'The NTVDM CPU has encountered an unhandled exception.'                  # string 27
NO_MEMORY = 'The memory resources needed by NTVDM could not be allocated.'         # string 7
NO_PORT = 'The system cannot open %s port requested by the application.'          # ntvdm.exe
INACTIVE = 'Inactive '                                                             # string 503


STOPPED = []


def kind(path):
    try:
        with open(path, 'rb') as f:
            head = f.read(4096)
            size = os.fstat(f.fileno()).st_size
            ext = os.path.splitext(path)[1].lower()
            if head[:2] not in (b'MZ', b'ZM'):
                if ext == '.pif':
                    return 'pif'
                return 'dos' if ext == '.com' and size else 'bad'
            new = struct.unpack_from('<I', head, 60)[0] if len(head) >= 64 else 0
            sig = b''
            if 64 <= new < size - 1:
                f.seek(new)
                sig = f.read(4096)
    except OSError:
        return 'bad'
    if sig[:4] == b'PE\0\0':
        return windows(sig, size)
    if sig[:2] == b'NE' and len(sig) >= 64:
        return 'win16' if sig[0x36] in (0, 2, 4) else 'bad'                         # 1: OS/2, 5: an extender
    if sig[:2] in (b'LE', b'LX'):
        return 'bad' if re.search(rb'(run|requires?|under|with) (in |under |on )?(Microsoft )?(OS/2|Windows)', head[:2048]) else 'dos'      # with DOS/4GW
    if sig[:2] in (b'W3', b'W4'):
        return 'bad'                                                                # a part of Windows 3.1 or 95
    if re.search(rb'cannot be run in DOS|must be run under (Win32|Win64)|requires Microsoft Windows', head[:1024]):
        return 'bad'                                                                # a Windows program that was cut off
    if len(head) < 28 or struct.unpack_from('<H', head, 8)[0] * 16 > size:
        return 'bad'                                                                # shorter than its own header
    return 'dos'


def windows(pe, size):
    machine, count = struct.unpack_from('<HH', pe, 4)
    if machine not in (0x14c, 0x8664):
        return 'machine' if machine in (0x1c0, 0x1c2, 0x1c4, 0xaa64, 0x200, 0x184, 0x284, 0x166, 0x1f0) else 'bad'
    at = 24 + struct.unpack_from('<H', pe, 20)[0]
    for i in range(count):
        if at + 40 * i + 40 > len(pe):
            break
        length, start = struct.unpack_from('<II', pe, at + 40 * i + 16)
        if length and start and (start >= size or start + length > size + 4096):
            return 'bad'                                                            # a download that broke off
    return 'pe'


def box(title, text):
    if os.path.exists(BOXES) and (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        subprocess.Popen([BOXES, 'error', title, text], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    else:
        sys.stderr.write(text + '\n')


def cmdtools():
    """the Command Prompt's own module: the same drives and the same C: everywhere"""
    f = '/usr/local/lib/paneless/cmd/wincmd'
    loader = importlib.machinery.SourceFileLoader('wincmd', f)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader('wincmd', loader))
    sys.dont_write_bytecode = True
    loader.exec_module(m)
    return m


def load_pif():
    sys.path.insert(1, HERE)
    import pif
    return pif


# ---- names ----
def ci(folder, name):
    """name in folder, whatever its case, long or short"""
    p = os.path.join(folder, name)
    if os.path.lexists(p):
        return p
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    hit = next((n for n in names if n.lower() == name.lower()), None)
    if not hit and '~' in name:
        hit = next((n for n in names if short(folder, n) == name.upper()), None)
    return hit and os.path.join(folder, hit)


class Statx(ctypes.Structure):
    _fields_ = [('a', ctypes.c_uint8 * 80), ('sec', ctypes.c_int64), ('nsec', ctypes.c_uint32), ('b', ctypes.c_uint8 * 164)]


LIBC = ctypes.CDLL(None)


def born(path):
    x = Statx()
    if LIBC.statx(-100, os.fsencode(path), 0x100, 0x800, ctypes.byref(x)) or not struct.unpack_from('<I', bytes(x.a))[0] & 0x800:
        return 0
    return x.sec * 1000000000 + x.nsec


PLAIN = re.compile(r"""[^\x00-\x20\x7f-\uffff"+=,;:<>\[\]|?*\\./]{1,8}(\.[^\x00-\x20\x7f-\uffff"+=,;:<>\[\]|?*\\./]{1,3})?""")
ORDERS = {}


def short(folder, name):
    """the name MS-DOS sees: NAME~1, counted in the order the files were made (dosview.c hands them to the emulator like that)"""
    if name in ('.', '..') or PLAIN.fullmatch(name):
        return name.upper()

    def parts(n):
        n = re.sub(r"[\x00-\x20\x7f\"+=,;:<>\[\]|?*\\]", '_', n.upper().replace(' ', ''))
        if n.startswith('.') or n.find('.') >= 0 and len(n) - n.find('.') > 4:
            n = n.lstrip('.')
        b, _dot, _r = n.partition('.')
        return b, '.' + n.rpartition('.')[2][:3] if '.' in n else ''
    if folder not in ORDERS:
        try:
            rows = sorted((0 if PLAIN.fullmatch(n) else born(os.path.join(folder, n)), os.fsencode(n), n) for n in os.listdir(folder))
        except OSError:
            rows = []
        ORDERS[folder] = [r[2] for r in rows if not PLAIN.fullmatch(r[2])]
    b, e = parts(name)
    n = 0
    for other in ORDERS[folder]:
        o = parts(other)[0]
        if o[:6] == b[:6] and (min(len(o), 7) == min(len(b), 7) or len(b) > 6 and len(o) > 6):
            n += 1
        if other == name:
            break
    num = '~%d' % max(n, 1)
    return b[:8 - len(num)] + num + e


def unix(path, folder, w):
    """a path written in a .pif -> the file; relative ones and bare names are looked for beside the .pif"""
    if re.match(r'(?i)[a-z]:', path) or path[:1] in ('\\', '/'):
        p = w.unixpath(path)
        if p and os.path.exists(p):
            return p
        folder = w.drive_root(path[0].upper()) if path[1:2] == ':' else '/'
        path = path[2:] if path[1:2] == ':' else path
        if not folder:
            return None
        if folder == '/':
            folder = os.path.join(os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine'), 'drive_c')
    for part in re.split(r'[\\/]+', path):
        if part:
            folder = ci(folder, part)
            if not folder:
                return None
    return folder


class Drives:
    """What the program finds under its drive letters: links in a folder of its own, so that no name of a file stands in the
    settings of the emulator. It runs as the user and reaches exactly what the user reaches."""

    def __init__(self, work, w):
        self.w, self.work, self.c, self.letters = w, work, os.path.join(work, 'c'), {}
        os.mkdir(self.c)
        wine = os.path.join(os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine'), 'drive_c')
        progs = os.path.join(wine, 'Program Files')
        self.real = {'home': '/home', 'Program Files': progs if os.path.isdir(progs) else '/opt', 'WINNT': '/WINNT'}
        self.map = w.drives()
        try:
            self.cds = {r.split()[1].encode().decode('unicode_escape') for r in open('/proc/self/mounts', encoding='latin-1') if r.split()[2] in ('iso9660', 'udf')}
        except (OSError, ValueError, IndexError):
            self.cds = set()

    def place(self, path):
        """the folder PATH -> (letter, long name behind it with \\, the same short). Folders without a place get a letter."""
        shown = self.w.winpath(path)
        if re.match(r'[A-Z]:', shown) and not re.search(r'[^\x20-\xff]', shown):
            letter, rest = shown[0], [x for x in shown[2:].split('\\') if x]
            if letter == 'C':
                if not rest:
                    return 'C', '\\', '\\'
                top = next((k for k in self.real if k.lower() == rest[0].lower()), None)
                if not top and os.path.isdir('/' + rest[0]):
                    top = rest[0]
                    self.real[top] = '/' + top                                      # C:\tmp, C:\srv: only when the program was started there
                at = self.real.get(top)
                shorts = [short('/', top)] if top else []
                rest = [top] + rest[1:]
            else:
                at, shorts = self.map.get(letter), []
            for part in rest[1:] if letter == 'C' else rest:
                if not at:
                    break
                shorts.append(short(at, part))
                at = ci(at, part)
            try:
                if at and os.path.samefile(at, path) and len(''.join(shorts)) < 60:
                    return letter, '\\' + '\\'.join(rest), '\\' + '\\'.join(shorts)
            except OSError:
                pass
        for l, p in self.letters.items():
            if p == path:
                return l, '\\', '\\'
        letter = next(l for l in 'GHIJKLMNOPQRSTUVWXYEFD' if l not in self.map and l not in self.letters)
        self.letters[letter] = path
        return letter, '\\', '\\'

    def finish(self):
        """-> the MOUNT lines"""
        for name, to in self.real.items():
            os.symlink(to, os.path.join(self.c, name))
        os.chmod(self.c, 0o555)
        rows = ['mount c "%s"' % self.c]
        for l, p in sorted({**{l: p for l, p in self.map.items() if l not in 'ABCZ'}, **self.letters}.items()):
            os.symlink(p, os.path.join(self.work, l.lower()))
            rows.append('mount %s "%s"%s' % (l.lower(), os.path.join(self.work, l.lower()), ' -t cdrom' if p in self.cds else ''))
        return rows


def scale():
    try:
        with open('/etc/paneless/scale', encoding='ascii') as f:
            return 2 if f.read().strip() == '2' else 1
    except (OSError, ValueError):
        return 1


def environment(w, temp, path):
    """The variables of the program: Windows' own, and those the user has set in this Command Prompt or in AUTOEXEC.BAT"""
    e = os.environ
    known = set((e.get('PANELESS_CMD_BASE') or '\n'.join(e)).split('\n')) | {'PANELESS_CMD_BASE', 'PANELESS_BATCH'}
    host = os.uname().nodename.split('.')[0].upper()
    v = {'COMSPEC': 'Z:\\COMMAND.COM', 'PATH': path, 'PROMPT': '$P$G', 'TEMP': temp, 'TMP': temp, 'OS': 'Windows_NT', 'WINDIR': 'C:\\WINNT',
         'SYSTEMROOT': 'C:\\WINNT', 'SYSTEMDRIVE': 'C:', 'COMPUTERNAME': host, 'USERNAME': w.USER, 'BLASTER': 'A220 I5 D1 P330 T3'}
    wine = {'WINEPREFIX', 'WINEDEBUG', 'WINEARCH', 'WINEDLLOVERRIDES', 'XMODIFIERS', 'LC_CTYPE', 'SHLVL', 'PWD', 'OLDPWD', '_'}
    for k, x in e.items():
        if k not in known and k not in wine and not k.startswith(('PANELESS_', 'DOS_')) and re.fullmatch(r'[!-<>-~]+', k):
            v[k.upper()] = re.sub(r'[\x00-\x1f]', ' ', x)
    return ''.join('%s=%s\n' % kv for kv in v.items())


def tail(args):
    return ''.join(' ' + ('"%s"' % a if re.search(r'\s', a) or not a else a) for a in args)


SETTINGS = """[sdl]
fullscreen=false
windowresolution=original
output=surface
autolock=%(lock)s
showmenu=false
showdetails=false
mapperfile=%(work)s/keys.map
usescancodes=true
raw_mouse_input=false
mouse_emulation=always
[dosbox]
language=%(work)s/words.lng
title=%(name)s
startbanner=false
fastbioslogo=true
disable graphical splash=true
quit warning=false
working directory option=noprompt
memsize=%(mem)d
machine=svga_s3
captures=%(work)s
[render]
aspect=false
scaler=none
[dos]
ver=5.0
lfn=true
xms=%(xms)s
ems=%(ems)s
hma=%(hma)s
umb=true
ansi.sys=true
keyboardlayout=us
startup verbose=false
[config]
country=%(country)s
[cpu]
core=auto
cputype=auto
cycles=auto 25000 80%% limit 100000
[mixer]
nosound=%(mute)s
rate=44100
blocksize=1024
prebuffer=25
[midi]
mpu401=none
mididevice=none
[sblaster]
sbtype=sb16
[speaker]
pcspeaker=true
tandy=off
[serial]
serial1=disabled
serial2=disabled
[parallel]
%(lpt)sprinter=false
[ne2000]
ne2000=false
[autoexec]
"""
# INT 21h's numbers -> COMMAND.COM's words
ERRORS = {2: 'File not found', 3: 'Path not found', 4: 'Too many open files', 5: 'Access denied', 8: 'Program too big to fit in memory', 11: 'Error in EXE file'}


def workplace():
    base = os.environ.get('XDG_RUNTIME_DIR')
    if not base or not os.path.isdir(base) or re.search(r'[^A-Za-z0-9/_.-]', base):
        return None
    base = os.path.join(base, 'paneless-ntvdm')
    os.makedirs(base, 0o700, exist_ok=True)
    for n in os.listdir(base):                                                      # what a power failure or a kill left
        if n.isdigit() and not os.path.exists('/proc/' + n):
            clear(os.path.join(base, n))
    work = os.path.join(base, str(os.getpid()))
    clear(work)
    os.mkdir(work, 0o700)
    return work


def clear(work):
    try:
        os.chmod(os.path.join(work, 'c'), 0o700)
    except OSError:
        pass
    shutil.rmtree(work, ignore_errors=True)                                         # links are removed, not followed


def temp_file(folder):
    for i in range(1000):
        p = os.path.join(folder, 'VDM%d.TMP' % ((os.getpid() * 7 + i) % 100000))
        try:
            os.close(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
            return p
        except FileExistsError:
            pass
    raise OSError(28, '')


def pump(src, dst):
    """what the program has written since the last time goes to where its output was sent"""
    while True:
        b = src.read(65536)
        if not b:
            return True
        while b:
            try:
                b = b[os.write(dst, b):]
            except BrokenPipeError:
                return False
            except OSError:
                return False


class Printers:
    """LPT1 to LPT3 of the program are what they are in the Command Prompt: the default printer, or the serial port of MODE LPT1=COM1.
    Without one there is no such device, and the program says so itself."""
    REST = 15                                                                       # seconds without a character: the document is over

    def __init__(self, w):
        self.w, self.files, self.seen = w, {}, {}
        try:
            r = subprocess.run(['lpstat', '-d'], capture_output=True, text=True, timeout=2, env=dict(os.environ, LC_ALL='C')).stdout
        except (OSError, subprocess.SubprocessError):
            r = ''
        self.default = ': ' in r

    def settings(self, work):
        rows = []
        for n in '123':
            if self.default or self.w.lpt_route('LPT' + n):
                self.files[n] = '%s/lpt%s' % (work, n)
                rows.append('parallel%s=file append:%s timeout:500\n' % (n, self.files[n]))
            else:
                rows.append('parallel%s=disabled\n' % n)
        return ''.join(rows)

    def look(self, all_of_it=False):
        for n, p in self.files.items():
            size = os.path.getsize(p) if os.path.exists(p) else 0
            sent, last, t = self.seen.get(n, (0, 0, 0))
            if size != last:
                t = time.monotonic()
            if size > sent and (all_of_it or time.monotonic() - t > self.REST):
                with open(p, 'rb') as f:
                    f.seek(sent)
                    self.send(n, f.read(size - sent))
                sent = size
            self.seen[n] = sent, size, t

    def send(self, n, data):
        com = self.w.lpt_route('LPT' + n)
        if not com and not re.search(rb'[\x00-\x08\x0b\x0e-\x19\x1b-\x1f]', data):    # text, no commands for a certain printer
            data = data.rstrip(b'\x1a').decode('cp' + country().split(',')[1], 'replace').rstrip('\f').encode()
        if not data:
            return
        with tempfile.TemporaryFile() as f:
            f.write(data)
            f.seek(0)
            try:
                ok = self.w.to_serial(com, f.fileno()) if com else not subprocess.run(['lp', '-s', '-t', 'Local Downlevel Document'], stdin=f, capture_output=True, timeout=60).returncode
            except (OSError, subprocess.SubprocessError):
                ok = False
        if not ok:
            box(TITLE, NO_PORT % ('LPT' + n))


def run_dos(how, prog, args, p, folder, own):
    """prog, folder: real paths; p: the settings of the .pif; own: this console window is for the program only"""
    if not os.access(EMULATOR, os.X_OK) or not os.path.exists(VDM + '/VDM.COM') or not os.path.exists(VDM + '/dosview.so'):
        box(TITLE, '%s\n%s' % (cmdtools().winpath(prog), MISSING))
        return 1
    w = cmdtools()
    with open(prog, 'rb') as f:
        if f.read(2) not in (b'MZ', b'ZM') and os.fstat(f.fileno()).st_size > 65280:
            if how == 'cmd' and os.isatty(1):
                print(ERRORS[8])
            else:
                box(TITLE, '%s\n%s' % (w.winpath(prog), ERRORS[8]))
            return 1
    work = workplace()
    if not work:
        box(TITLE, '%s\n%s' % (w.winpath(prog), NO_MEMORY))
        return 1
    temps, files, put = [], {}, {}
    tty = old = job = ports = None
    try:
        tty = os.open('/dev/tty', os.O_RDWR | os.O_NOCTTY)
        os.set_inheritable(tty, True)
        old = termios.tcgetattr(tty)
        new = termios.tcgetattr(tty)
        new[3] &= ~termios.ECHO                                                     # what is typed now belongs to the program, or to the next command
        termios.tcsetattr(tty, termios.TCSANOW, new)
    except (OSError, termios.error):
        tty = None
    for s in (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP):
        signal.signal(s, signal.SIG_IGN)

    def over(_n, _f):
        for s in (signal.SIGTERM, signal.SIGHUP):                                   # once: the tidying up below must not be broken off
            signal.signal(s, signal.SIG_IGN)
        raise SystemExit(1)
    for s in (signal.SIGTERM, signal.SIGHUP):                                       # the window was closed: nothing stays behind
        signal.signal(s, over)
    try:
        d = Drives(work, w)
        ports = Printers(w)
        letter, _long, at = d.place(os.path.dirname(prog))
        cletter, _long, cshort = d.place(folder)
        tempdir = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'Temp')
        os.makedirs(tempdir, exist_ok=True)
        tletter, _l, tshort = d.place(os.path.realpath(tempdir))
        inside = lambda name: '%s:%s\\%s' % (tletter, tshort.rstrip('\\'), name)
        # input and output that are not the console: files, as MS-DOS itself does it
        if not os.isatty(0):
            m = os.fstat(0).st_mode
            files['stdin'] = 'NUL'
            if stat.S_ISREG(m) or stat.S_ISFIFO(m):
                temps.append(temp_file(tempdir))
                with open(temps[-1], 'wb') as f, os.fdopen(os.dup(0), 'rb') as g:
                    if stat.S_ISFIFO(m):                                            # text of a Linux program or of our ECHO: lines end as MS-DOS has them
                        b = g.read()
                        f.write(b if b'\r' in b or b'\0' in b else b.replace(b'\n', b'\r\n'))
                    else:
                        shutil.copyfileobj(g, f)
                files['stdin'] = inside(os.path.basename(temps[-1]))
        outs = []
        for fd, name in ((1, 'stdout'), (2, 'stderr')):
            if os.isatty(fd):
                continue
            m = os.fstat(fd)
            if stat.S_ISCHR(m.st_mode):
                files[name] = 'NUL'
            elif fd == 2 and 'stdout' in files and os.path.samestat(m, os.fstat(1)):
                files[name] = '='
            else:
                temps.append(temp_file(tempdir))
                files[name] = inside(os.path.basename(temps[-1]))
                outs.append((open(temps[-1], 'rb'), fd))
        line = p['params'] if not args else ''
        words = []
        for a in args:                                                              # a file dropped on the program, Open With
            if a.startswith('/') and a.count('/') > 1 and os.path.exists(a):
                l, _x, s = d.place(os.path.dirname(os.path.realpath(a)))
                a = '%s:%s\\%s' % (l, s.rstrip('\\'), short(os.path.dirname(os.path.realpath(a)), os.path.basename(os.path.realpath(a))))
            words.append(a)
        rest = tail(words) or (' ' + line if line else '')
        if len(rest.encode('cp850', 'replace')) > 126:
            if tty is None or own:
                box(TITLE, '%s\nCommand line too long.' % w.winpath(prog))       # string 21
            else:
                os.write(tty, b'The command line is too long.\r\n')
            return 1
        path = ['C:\\WINNT', 'C:\\WINNT\\SYSTEM32']
        for x in os.environ.get('PATH', '').split(':'):
            if x.startswith(('/home/', '/opt/', '/media/', '/run/media/')) and os.path.isdir(x) and len(';'.join(path)) < 180:
                l, _x, s = d.place(os.path.realpath(x))
                path.append('%s:%s' % (l, s))
        env = environment(w, inside('').rstrip('\\'), ';'.join(path))
        mounts = d.finish()
        os.mkdir(work + '/drivez')
        shutil.copyfile(VDM + '/VDM.COM', work + '/drivez/VDM.COM')
        shutil.copyfile(VDM + '/words.lng', work + '/words.lng')
        shutil.copyfile(VDM + '/keys.map', work + '/keys.map')
        xms, ems = (int(p[k]) if str(p[k]).isdigit() else 0 for k in ('xms', 'ems'))   # 0: auto or none
        kb = xms + (ems or (1024 if p['ems'] == 'auto' else 0)) if xms else ems if p['xms'] == 'none' else 0
        silent = not os.environ.get('XDG_RUNTIME_DIR') or os.environ.get('PANELESS_NOSOUND')
        with open(work + '/dos.conf', 'w', encoding='ascii') as f:
            f.write(SETTINGS % {'lpt': ports.settings(work), 'lock': 'true' if p['exclusive'] else 'false', 'work': work, 'name': 'MS-DOS', 'mem': min(max((kb + 1023) // 1024 + 1, 2), 63) if kb else 32,
                                'xms': 'false' if p['xms'] == 'none' else 'true', 'ems': 'false' if p['ems'] == 'none' else 'true',
                                'hma': 'true' if p['hma'] and p['xms'] != 'none' else 'false', 'country': country(), 'mute': 'true' if silent else 'false'})
            f.write('@echo off\n' + ''.join(x + ' >nul\n' for x in mounts) + 'mixer master 60:60 /noshow >nul\nconfig -securemode >nul\nZ:\\VDM.COM\nexit\n')
        name = os.path.basename(prog)
        title = re.sub(r'[\x00-\x1f\x7f]', ' ', os.environ.get('DOS_TITLE') or '%s - %s' % (os.environ.get('PANELESS_CMD_TITLE') or 'Command Prompt', name))
        put = {'root': work + '/', 'dir': cshort, 'drive': cletter, 'prog': '%s:%s\\%s' % (letter, at.rstrip('\\'), short(os.path.dirname(prog), name)),
               'tail': rest, 'env': env, 'title': title, 'scale': scale(), 'icon': VDM + '/msdos.%d' % scale(), 'result': work + '/result',
               'home': os.path.expanduser('~'), 'idle': p['idle'], 'warn': int(p['warn']), 'full': int(p['full']), 'lines': p['lines'], 'xms': xms, 'ems': ems, 'conv': p['conventional'] if p['conventional'] != 'auto' else 0,
               'altenter': int(p['altenter']), 'suspend': int(p['suspend']), 'fast': int(p['paste']), 'display': os.environ.get('DISPLAY', ''),
               'asker': HERE + '/dosend', 'codepage': 'CP' + country().split(',')[1], **files}
        if tty is not None:
            put['tty'] = tty
            if not own:
                put['typed'] = os.path.join(os.environ['XDG_RUNTIME_DIR'], 'paneless-typed-%d' % os.tcgetpgrp(tty))
            put['mark'] = os.path.join(os.environ['XDG_RUNTIME_DIR'], 'paneless-dos-%d' % os.tcgetpgrp(tty))
            if own:
                put['ownconsole'] = 1
                put['consolepid'] = console_pid()
            else:
                put['consolepid'] = console_pid()
        with open(work + '/view', 'wb') as f:
            for k, v in put.items():
                f.write(('%s=%s' % (k, v)).encode('cp' + country().split(',')[1] if k in ('dir', 'prog', 'tail', 'env', 'stdin', 'stdout', 'stderr') else 'utf-8', 'replace').replace(b'\0', b'') + b'\0')
        vars_ = {k: v for k, v in os.environ.items() if not k.startswith('SDL_')}
        vars_.update(DOSVIEW=work + '/view', SDL_VIDEODRIVER='dummy', SDL_NO_SIGNAL_HANDLERS='1', HOME=work, XDG_CONFIG_HOME=work,
                     XDG_DATA_HOME=work, SDL_AUDIO_DEVICE_APP_NAME=title, SDL_APP_NAME=title, PULSE_PROP_application_name=title)
        if 'PULSE_COOKIE' not in vars_ and os.path.exists(os.path.expanduser('~/.config/pulse/cookie')):
            vars_['PULSE_COOKIE'] = os.path.expanduser('~/.config/pulse/cookie')
        log = open(work + '/log', 'wb')
        job = subprocess.Popen([LOADER, '--preload', VDM + '/dosview.so', EMULATOR, '-conf', work + '/dos.conf', '-fastlaunch', '-nopromptfolder', '-nolog', '-nomenu'], cwd=work, env=vars_,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log, preexec_fn=lambda: LIBC.prctl(38, 1, 0, 0, 0), pass_fds=() if tty is None else (tty,))
        while True:
            try:
                job.wait(0.05 if outs else 1 if ports.files else None)
            except subprocess.TimeoutExpired:
                pass
            ports.look()
            for f, fd in outs:
                if not pump(f, fd):                                                 # nobody reads any more (| more, Q)
                    job.kill()
                    job.wait()
            if job.returncode is not None:
                break
        try:
            with open(work + '/result', encoding='utf-8', errors='replace') as f:
                state, rc = (int(x) for x in f.readline().split())
                why = f.read().strip()
        except (OSError, ValueError):
            state, rc, why = 0, 0, ''
        if state == 4:
            STOPPED.extend([1] if rc >> 8 == 1 and how == 'cmd' and not own else [])
            return rc & 255
        if state == 5:
            text = ERRORS.get(rc, 'Cannot execute %s' % name)
            if tty is not None:
                os.write(tty, (text + '\r\n').encode())
                if own:
                    time.sleep(2)
            else:
                box(TITLE, '%s\n%s' % (w.winpath(prog), text))
            return 1
        if tty is not None:                                                         # it could not give the console back itself
            try:
                os.write(tty, b'\x1b[0m\x1b[?1049l\x1b[?1002l\x1b[?1006l\x1b[?25h')
            except OSError:
                pass
        if job.returncode in (1, -1, -9, -15) and state == 0 and not why:           # the window was closed, or Task Manager ended it
            return 1
        try:
            with open(os.environ.get('DOS_LOG') or '/dev/null', 'a', encoding='utf-8') as f:
                f.write('dosrun: %s: state %d, end %s, %s\n' % (name, state, job.returncode, why))
        except OSError:
            pass
        box(TITLE, '%s\n%s' % (w.winpath(prog), CRASHED))
        return 1
    finally:
        if job and job.poll() is None:
            job.kill()
            job.wait()
        if ports and job:
            ports.look(True)
        if tty is not None and old:
            try:
                termios.tcsetattr(tty, termios.TCSADRAIN, old)
            except termios.error:                                                   # its window is gone
                pass
        for t in temps + ([put['mark']] if put.get('mark') else []):
            try:
                os.unlink(t)
            except OSError:
                pass
        clear(work)


def country():
    """country and code page of MS-DOS for the user's formats"""
    loc = os.environ.get('LC_ALL') or os.environ.get('LC_TIME') or os.environ.get('LANG') or ''
    return {'US': '1,437', 'CA': '2,850', 'NL': '31,850', 'BE': '32,850', 'FR': '33,850', 'ES': '34,850', 'IT': '39,850', 'CH': '41,850', 'AT': '43,850', 'GB': '44,850',
            'DK': '45,850', 'SE': '46,850', 'NO': '47,850', 'PL': '48,852', 'DE': '49,850', 'PT': '351,850', 'FI': '358,850', 'CZ': '420,852', 'HU': '36,852',
            'GR': '30,437', 'IE': '353,850', 'AU': '61,850'}.get(loc[3:5] if loc[2:3] == '_' else '', '1,437')


def console_pid():
    """the program behind the terminal: an ancestor of this one"""
    pid = os.getsid(0)
    try:
        with open('/proc/%d/stat' % pid, encoding='latin-1') as f:
            return int(f.read().rpartition(')')[2].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def run(how, path, args):
    p, start = None, None
    m = load_pif()
    if kind(path) == 'pif':
        p = m.load(path)
        w = cmdtools()
        if not p:
            box(TITLE, '%s\n%s' % (w.winpath(path), BAD_PIF))
            return 1
        beside = os.path.dirname(path)
        prog = unix(p['program'], beside, w)
        if not prog or not os.path.isfile(prog):
            box(TITLE, '%s\n%s' % (w.winpath(path), BAD_NAME))
            return 1
        prog = os.path.realpath(prog)
        if p['folder']:
            start = unix(p['folder'], beside, w)
            if not start or not os.path.isdir(start):
                box(TITLE, '%s\n%s' % (w.winpath(path), BAD_FOLDER))
                return 1
        if prog.lower().endswith(('.bat', '.cmd')) or kind(prog) != 'dos':
            os.chdir(start or os.path.dirname(prog))
            more = args or __import__('shlex').split(p['params'].replace('\\', '\\\\')) if p['params'] or args else []
            os.execv(LAUNCHER, [LAUNCHER, how, prog] + more)
        path = prog
        if how == 'open' and not start:
            start = os.path.dirname(prog)
    else:
        side = m.beside(path)
        p = m.load(side) if os.path.isfile(side) else None
        if p and (os.path.basename(p['program'].replace('\\', '/')).lower() != os.path.basename(path).lower()):
            p = None                                                                # it is another program's
        elif p and p['folder']:
            start = unix(p['folder'], os.path.dirname(path), cmdtools())
    p = p or dict(m.DEFAULTS)
    own = os.environ.pop('DOS_OWN', '') == '1'
    if how == 'open' and not own:
        w = cmdtools()
        folder = start or os.path.dirname(path)
        title = p['title'] or w.winpath(path)
        if not os.path.exists(CONSOLE) or not os.environ.get('DISPLAY'):
            return 1
        argv = [CONSOLE, '--title', title, '--working-directory', folder, '--icon', 'paneless-msdos']
        argv += {'min': ['--min'], 'max': ['--max']}.get(p['run'], [])
        if p['font'] != 'auto' and re.fullmatch(r'\d+x\d+', p['font']):
            argv += ['--font', p['font']]
        if p['full']:
            argv += ['--fullscreen']
        argv += ['-x', '/usr/bin/env', 'DOS_OWN=1', 'DOS_TITLE=' + title, 'DOS_PIF=' + (os.path.realpath(sys.argv[3])), os.path.realpath(__file__), 'run', 'open', path] + args
        os.environ['DOS_RC'] = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/nonexistent', 'paneless-dos-rc-%d' % os.getpid())
        subprocess.run(argv, check=False)
        try:
            with open(os.environ['DOS_RC'], encoding='ascii') as f:
                rc = int(f.read())
            os.unlink(os.environ['DOS_RC'])
            return rc
        except (OSError, ValueError):
            return 1
    if own and os.environ.get('DOS_PIF'):
        q = os.environ.pop('DOS_PIF')
        if q.lower().endswith('.pif'):
            p = m.load(q) or p
    rc = run_dos(how, path, args, p, start or os.getcwd(), own)
    if own and os.environ.get('DOS_RC'):
        with open(os.environ['DOS_RC'], 'w', encoding='ascii') as f:
            f.write(str(rc))
    if own and not p['close'] and os.isatty(1):
        name = os.environ.get('DOS_TITLE') or os.path.basename(path)
        sys.stdout.write('\x1b]2;%s%s\x07\x1b[?25l' % (INACTIVE, re.sub(r'[\x00-\x1f\x7f]', ' ', name)))
        sys.stdout.flush()
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        while True:
            time.sleep(3600)
    return rc


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'kind':
        print(kind(sys.argv[2]))
    elif len(sys.argv) > 3 and sys.argv[1] == 'run':
        code = run(sys.argv[2], os.path.realpath(sys.argv[3]), sys.argv[4:])
        if STOPPED:                                                                 # Ctrl+C ended it: a batch file asks whether to go on
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            os.killpg(0, signal.SIGINT)                                             # as the console does it when no program reads the keys
        sys.exit(code)
    else:
        sys.exit(__doc__)
