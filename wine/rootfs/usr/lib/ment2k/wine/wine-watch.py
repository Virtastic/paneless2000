#!/usr/bin/python3
"""wine-watch - shortcuts of Windows programs appear and disappear at once, as on Windows 2000.

  wine-watch.py PREFIX WINESERVER

Without it the Start menu and the desktop were brought up to date only when a program had ended, so an installer that stood
on its last page ("Finish") had no entry yet and a removed program was still listed. Started by ment2k-wine with a Windows
program; one per user. It sleeps in the kernel (inotify) until a shortcut is written or deleted, then runs "ment2k-wine sync".
It ends with the last Windows program. When the registry is written it also has the list of right-click entries brought up to date.
"""
import ctypes, fcntl, os, select, struct, subprocess, sys, time

PFX, SERVER = os.path.realpath(sys.argv[1]), sys.argv[2]
C = os.path.join(PFX, 'drive_c')
USER = os.environ.get('USER') or os.path.basename(os.path.expanduser('~'))
MENU = 'Microsoft/Windows/Start Menu/Programs'
ROOTS = [os.path.join(C, 'ProgramData', MENU), os.path.join(C, 'users', USER, 'AppData/Roaming', MENU),
         os.path.join(C, 'users', USER, 'Desktop'), os.path.join(C, 'users/Public/Desktop')]
CLOSE_WRITE, MOVED_FROM, MOVED_TO, CREATE, DELETE, ONLYDIR, ISDIR = 0x8, 0x40, 0x80, 0x100, 0x200, 0x1000000, 0x40000000
QUIET, LONGEST = 0.6, 8.0       # wait for a pause in a burst of shortcuts, but not forever

lock = open(os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', 'ment2k-wine-watch-%d' % os.getuid()), 'w')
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


def entries():
    global registry
    registry = False
    subprocess.run(['/usr/lib/ment2k/wine/wine-shellmenu.py', 'scan'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def busy():     # Wine still turns shortcuts into menu entries
    return subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', 'winemenubuilder'], stdout=subprocess.DEVNULL).returncode == 0


for r in ROOTS + [PFX]:
    watch(r)
time.sleep(2)                   # the program that starts us also starts the Wine server
end = subprocess.Popen([SERVER, '-w'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, close_fds=True)
while True:
    ready = select.select([fd, end.stdout], [], [])[0]
    if end.stdout in ready:
        entries()
        break                   # no Windows program left: ment2k-wine tidies up after the last one itself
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
    subprocess.run(['/usr/lib/ment2k/wine/ment2k-wine', 'sync'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=())
