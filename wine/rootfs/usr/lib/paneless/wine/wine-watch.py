#!/usr/bin/python3
"""wine-watch - shortcuts of Windows programs appear and disappear at once, as on Windows 2000.

  wine-watch.py PREFIX WINESERVER [LOG POSITION]

Without it the Start menu and the desktop were brought up to date only when a program had ended, so an installer that stood
on its last page ("Finish") had no entry yet and a removed program was still listed. Started by paneless-wine with a Windows
program; one per user. It sleeps in the kernel (inotify) until a shortcut is written or deleted, then runs "paneless-wine sync".
It ends with the last Windows program. In LOG, from byte POSITION on, it sees programs that could not start because a library is missing and
.NET programs that ended by an error of their own: Wine ends both without a word, Windows 2000 shows a box, whoever started them. When the registry is written it also has the list of right-click entries brought up to date.
"""
import ctypes, fcntl, os, re, select, struct, subprocess, sys, time

PFX, SERVER = os.path.realpath(sys.argv[1]), sys.argv[2]
C = os.path.join(PFX, 'drive_c')
USER = (os.environ.get('USER') or os.path.basename(os.path.expanduser('~'))).rpartition('\\')[2]          # KESTREL\ann is ann for Wine
MENU = 'Microsoft/Windows/Start Menu/Programs'
ROOTS = [os.path.join(C, 'ProgramData', MENU), os.path.join(C, 'users', USER, 'AppData/Roaming', MENU),
         os.path.join(C, 'users', USER, 'Desktop'), os.path.join(C, 'users/Public/Desktop')]
CLOSE_WRITE, MOVED_FROM, MOVED_TO, CREATE, DELETE, ONLYDIR, ISDIR = 0x8, 0x40, 0x80, 0x100, 0x200, 0x1000000, 0x40000000
MODIFY = 0x2
QUIET, LONGEST = 0.6, 8.0       # wait for a pause in a burst of shortcuts, but not forever

lock = open(os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', 'paneless-wine-watch-%d' % os.getuid()), 'w')
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(0)                 # one is watching already

libc = ctypes.CDLL(None, use_errno=True)
fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
dirs = {}
registry = False                # system.reg or user.reg was written


def watch(path, depth=6):
    wd = libc.inotify_add_watch(fd, os.fsencode(os.path.realpath(path)), CLOSE_WRITE | MOVED_FROM | MOVED_TO | CREATE | DELETE | ONLYDIR)
    if wd < 0:
        return
    dirs[wd] = path
    if depth and 'Start Menu' in path:          # menu folders; on the desktop only the desktop itself
        try:
            for e in os.scandir(path):
                if e.is_dir(follow_symlinks=False):
                    watch(e.path, depth - 1)
        except OSError:
            pass


def events():
    """True when something about a shortcut changed."""
    global registry
    hit = False
    while True:
        try:
            buf = os.read(fd, 65536)
        except BlockingIOError:
            return hit
        o = 0
        while o < len(buf):
            wd, mask, _, n = struct.unpack_from('iIII', buf, o)
            name = buf[o + 16:o + 16 + n].rstrip(b'\0').decode('utf-8', 'surrogateescape')
            o += 16 + n
            base = dirs.get(wd)
            if base is None:
                continue
            if base == PFX:
                registry = registry or name in ('system.reg', 'user.reg')
                continue
            if mask & ISDIR:
                if 'Start Menu' in base:
                    if mask & (CREATE | MOVED_TO):
                        watch(os.path.join(base, name))
                    hit = True
            elif name.lower().endswith('.lnk') and not mask & CREATE:       # a new one counts when it is written
                hit = True


LOG = sys.argv[3] if len(sys.argv) > 4 else ''
at = int(sys.argv[4]) if LOG else 0
logfd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
if LOG:
    libc.inotify_add_watch(logfd, os.fsencode(LOG), MODIFY)
NEEDS = re.compile(r'^(?:[0-9a-f]+:)*([0-9a-f]{4,}):err:module:import_dll Library (.+?) \(which is needed by L"')
FAILED = re.compile(r'^(?:[0-9a-f]+:)*([0-9a-f]{4,}):err:module:loader_init Importing dlls for L"(.+)" failed, status c0000135')
NET, NET_END = 'Unhandled Exception:', '[ERROR] FATAL UNHANDLED EXCEPTION:'
OPENED = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d (?:open|cmd) (.+?\.(?:exe|lnk))(?: |$)', re.I)
library, dotnet, rest, opened = {}, None, b'', ''


def net_programs():
    """{process id: name} of the .NET programs that run."""
    found = {}
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                if os.stat('/proc/' + p).st_uid != os.getuid():
                    continue
                name = open('/proc/%s/cmdline' % p, 'rb').read().split(b'\0')[0].decode('utf-8', 'replace')
                if re.match('[A-Za-z]:', name) and 'libmono-2.0' in open('/proc/%s/maps' % p, errors='replace').read():
                    found[p] = name.replace('/', '\\').rsplit('\\', 1)[-1]
            except OSError:
                pass
    return found


def target(link):
    """The name of the program a Windows shortcut starts."""
    try:
        d = open(link, 'rb').read(65536)
        flags, o = struct.unpack_from('<I', d, 20)[0], 76
        if flags & 1:                                   # the item list stands before the path
            o += 2 + struct.unpack_from('<H', d, o)[0]
        if not flags & 2:
            return ''
        o += struct.unpack_from('<I', d, o + 16)[0]
        return d[o:d.index(b'\0', o)].decode('cp1252', 'replace').rsplit('\\', 1)[-1]
    except (OSError, struct.error, ValueError):
        return ''


def who(running):
    """Which .NET program wrote the error? The one that is gone a moment later. One that ended at once was not among them any more:
    then it is the one opened last, unless that still runs. Never a guess: '' when neither fits."""
    for _i in range(20):
        for p, name in running.items():
            if not os.path.exists('/proc/%s/maps' % p) or not os.access('/proc/%s/exe' % p, os.F_OK):
                return name
        time.sleep(0.05)
    name = target(opened) if opened.lower().endswith('.lnk') else os.path.basename(opened)
    return '' if name.lower() in [n.lower() for n in running.values()] else name


def show(*args):
    subprocess.Popen(['/usr/lib/paneless/wine/paneless-wine', *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def news():
    """What Wine and the programs wrote since the last look."""
    global at, dotnet, rest, opened
    try:
        while os.read(logfd, 65536):
            pass
    except BlockingIOError:
        pass
    try:
        with open(LOG, 'rb') as f:
            if os.fstat(f.fileno()).st_size < at:       # emptied
                at, rest = 0, b''
            f.seek(at)
            new = f.read()
    except OSError:
        return
    at += len(new)
    *lines, rest = (rest + new).split(b'\n')
    rest = rest[-4096:]
    for line in lines:
        line = line.decode('utf-8', 'replace').rstrip('\r')
        m = NEEDS.match(line)
        if m:
            library.setdefault(m[1], m[2])              # the first one is the missing one, the others only need it
            continue
        m = FAILED.match(line)
        if m:
            dll = library.pop(m[1], '')
            if dll:
                show('nodll', m[2].replace('\\\\', '\\'), dll)
            continue
        m = OPENED.match(line)
        if m:
            opened = m[1]
            continue
        if line == NET:
            dotnet = [net_programs()]
        elif dotnet is not None:
            if line.startswith(NET_END):
                name = who(dotnet[0]) or 'The program'
                show('crashed', name)
                folder = os.path.join(C, 'ProgramData/Documents/DrWatson')
                try:                                    # the log the box speaks of
                    os.makedirs(folder, exist_ok=True)
                    with open(os.path.join(folder, 'drwtsn32.log'), 'a') as f:
                        f.write('\r\n'.join(['', 'Application exception occurred:', '        App: ' + name,
                                             '        When: ' + time.strftime('%m/%d/%Y @ %H:%M:%S'), *dotnet[1:], '']))
                except OSError:
                    pass
                dotnet = None
            elif len(dotnet) < 200:
                dotnet.append(line)


def entries():
    global registry
    registry = False
    subprocess.run(['/usr/lib/paneless/wine/wine-shellmenu.py', 'scan'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def busy():     # Wine still turns shortcuts into menu entries
    return subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', 'winemenubuilder'], stdout=subprocess.DEVNULL).returncode == 0


for r in ROOTS + [PFX]:
    watch(r)
t0 = time.monotonic()           # the program that starts us also starts the Wine server
while time.monotonic() - t0 < 2:
    if select.select([logfd], [], [], 2 - min(2, time.monotonic() - t0))[0]:
        news()
end = subprocess.Popen([SERVER, '-w'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, close_fds=True)
while True:
    ready = select.select([fd, logfd, end.stdout], [], [])[0]
    if LOG:
        news()
    if end.stdout in ready:
        lock.close()            # a program started from now on gets a watcher of its own
        entries()
        break                   # no Windows program left: paneless-wine tidies up after the last one itself
    if fd not in ready:
        continue
    hit = events()
    if registry:
        time.sleep(0.5)         # both files are written one after the other
        hit = events() or hit
        entries()
    if not hit:
        continue
    t0 = time.monotonic()
    while time.monotonic() - t0 < LONGEST:
        if select.select([fd], [], [], QUIET)[0]:
            events()
        elif not busy():
            break
    subprocess.run(['/usr/lib/paneless/wine/paneless-wine', 'sync'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=())
