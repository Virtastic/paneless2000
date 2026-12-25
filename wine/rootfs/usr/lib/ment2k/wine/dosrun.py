#!/usr/bin/python3 -I
"""dosrun.py - for ment2k-wine: what kind of program a file is, and programs from before Windows 95.

  dosrun.py kind FILE                 pe (Windows 95 and later) | win16 (Windows 3.x) | dos | pif | bad (damaged, or for OS/2)
                                      | machine (for another processor)
  dosrun.py run open|cmd FILE ARGS    an MS-DOS program or a .pif: in DOSBox if it is installed, otherwise Windows 2000's box
                                      (exit code 1); a .pif of a Windows program starts that program

Windows 2000 runs MS-DOS programs in NTVDM, which needs the processor's virtual 8086 mode: a 64-bit system does not have it.
DOSBox (Ubuntu's packages dosbox-x and dosbox) emulates a whole PC instead. It is not part of the system.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

LAUNCHER = '/usr/lib/ment2k/wine/ment2k-wine'
BOXES = '/usr/lib/ment2k/wine/wine-wait'
TITLE = '16 bit MS-DOS Subsystem'                                                  # ntvdm.exe, string 335
MISSING = 'An installation file required by NTVDM is missing, execution must terminate.'      # string 9
BAD_PIF = 'PIF file not found or bad file format.'                                 # string 18
HINT = 'MS-DOS programs need DOSBox. To install it, type install-games dosbox in the Command Prompt.'


def kind(path):
    try:
        with open(path, 'rb') as f:
            head = f.read(4096)
            size = os.fstat(f.fileno()).st_size
            ext = os.path.splitext(path)[1].lower()
            if head[:2] not in (b'MZ', b'ZM'):
                if ext == '.pif':
                    return 'pif'
                return 'dos' if ext == '.com' and 0 < size < 65280 else 'bad'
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
        return 'dos'                                                                # with DOS/4GW
    if re.search(rb'cannot be run in DOS|must be run under (Win32|Win64)|requires Microsoft Windows', head[:1024]):
        return 'bad'                                                                # a Windows program that was cut off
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


def shown(path):
    """the path as Explorer shows it"""
    c = os.path.realpath(os.path.join(os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine'), 'drive_c'))
    p = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    if p.startswith(c + '/'):
        p = p[len(c):]
    elif p.startswith('/home/'):
        p = '/Documents and Settings' + p[5:]
    return 'C:' + p.replace('/', '\\')


def ci(folder, name):
    """name in folder, whatever its case"""
    p = os.path.join(folder, name)
    if os.path.lexists(p):
        return p
    try:
        return next((os.path.join(folder, n) for n in os.listdir(folder) if n.lower() == name.lower()), None)
    except OSError:
        return None


def unix(path, folder):
    """a path written in a .pif -> the file; relative ones and bare names are looked for beside the .pif"""
    c = os.path.join(os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine'), 'drive_c')
    m = re.match(r'(?i)([a-z]):[\\/]?(.*)', path)
    if m and m.group(1).lower() != 'c':
        folder, path = os.path.join(os.path.dirname(c), 'dosdevices', m.group(1).lower() + ':'), m.group(2)
    elif m or path[:1] in ('\\', '/'):
        folder, path = c, m.group(2) if m else path
    for part in re.split(r'[\\/]+', path):
        if part:
            folder = ci(folder, part)
            if not folder:
                return None
    return folder


def pif(path):
    """(program, title, start folder, parameters) or None"""
    try:
        with open(path, 'rb') as f:
            d = f.read(0x171)
    except OSError:
        return None
    if len(d) < 0x171:
        return None

    def text(at, n):
        return d[at:at + n].split(b'\0')[0].decode('cp850').strip()
    prog = text(0x24, 63)
    return (prog, text(0x02, 30), text(0x65, 64), text(0xA5, 64)) if prog else None


def short(folder, name):
    """the name MS-DOS sees: DOSBox makes NAME~1 in the order the folder lists its files"""
    base, ext = os.path.splitext(name)
    if re.fullmatch(r"[A-Za-z0-9_^$~!#%&{}@'()-]{1,8}", base) and re.fullmatch(r"(\.[A-Za-z0-9_^$~!#%&{}@'()-]{1,3})?", ext):
        return name.upper()

    def stem(n):
        b = os.path.splitext(n)[0].upper().replace(' ', '')
        return re.sub(r'[^A-Z0-9_^$~!#%&{}@\'()-]', '_', b)
    want, n = stem(name)[:6], 0
    try:
        for other in os.listdir(folder):
            b, e = os.path.splitext(other)
            if (len(b) > 8 or len(e) > 4 or ' ' in other) and stem(other)[:6] == want:
                n += 1
            if other == name:
                break
    except OSError:
        pass
    return ('%s~%d%s' % (want, max(n, 1), ext[:4])).upper()


def discs():
    """mounted CDs"""
    try:
        with open('/proc/self/mounts', encoding='utf-8') as f:
            rows = [r.split() for r in f]
    except OSError:
        return []
    return [re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), r[1]) for r in rows if r[2] in ('iso9660', 'udf')][:4]


def scale():
    try:
        with open('/etc/ment2k/scale', encoding='ascii') as f:
            return 2 if f.read().strip() == '2' else 1
    except (OSError, ValueError):
        return 1


def run_dos(how, prog, args, title, start):
    emulator = shutil.which('dosbox-x') or shutil.which('dosbox')
    if not emulator:
        box(TITLE, '%s\n%s\n\n%s' % (shown(prog), MISSING, HINT))
        return 1
    newer = emulator.endswith('-x')
    folder, name = os.path.split(prog)
    c = os.path.realpath(os.path.join(os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine'), 'drive_c'))
    lines, letter, where = [], 'C', '\\'
    cds = discs()
    rel = os.path.relpath(folder, c)
    lines.append('mount c "%s"' % c)
    for i, cd in enumerate(cds):
        lines.append('mount %s "%s" -t cdrom' % ('defg'[i], cd))
    if not rel.startswith('..'):                                                    # a program on drive C sees the drive C it expects
        at = c
        for part in ([] if rel == '.' else rel.split('/')):
            where += short(at, part) + '\\'
            at = os.path.join(at, part)
    else:                                                                           # elsewhere (Desktop, My Documents, a stick): its folder is a drive
        letter = 'defgh'[len(cds)].upper()
        lines.append('mount %s "%s"' % (letter, folder))
    lines += ['%s:' % letter, 'cd %s' % (where.rstrip('\\') or '\\')]
    if start:
        lines.append('cd %s' % start)
    lines = ['@' + x + ' >nul' for x in lines]
    lines.append('@echo off')
    lines.append('cls')
    command = ('%s:%s' % (letter, where) if start else '') + short(folder, name)
    if name.lower().endswith('.bat'):
        command = 'call ' + command
    lines.append(' '.join([command] + args))
    if how == 'cmd' and sys.stdout.isatty():
        lines.append('pause')                                                       # what it wrote would be gone with its window
    lines.append('exit')
    s = scale()
    title = title or 'MS-DOS Prompt - %s' % os.path.splitext(name)[0].upper()
    conf = ['[sdl]', 'fullscreen=false', 'fullresolution=desktop', 'windowresolution=%dx%d' % (640 * s, 480 * s), 'output=opengl', 'autolock=true']
    if newer:
        conf += ['showmenu=false', 'showdetails=false']
        lang = ['[dosbox]', 'title=%s' % title, 'quit warning=false', 'startbanner=false', 'fastbioslogo=true']
    else:
        lang = ['[dosbox]']
    conf += lang + ['[render]', 'aspect=true', 'scaler=none', '[autoexec]'] + lines
    fd, path = tempfile.mkstemp('.conf', 'dos-', os.environ.get('XDG_RUNTIME_DIR') or None)
    with os.fdopen(fd, 'w', encoding='utf-8' if newer else 'cp850', errors='replace') as f:
        # a title or folder name with a line break in it must not add settings of its own
        f.write(''.join(re.sub(r'[\x00-\x1f\x7f]', ' ', x) + '\n' for x in conf))
    env = dict(os.environ)
    if not newer:
        env['SDL_VIDEO_X11_WMCLASS'] = 'dosbox'
    try:
        cmd = [emulator, '-conf', path] + (['-fastlaunch', '-nopromptfolder'] if newer else ['-noconsole'])
        return subprocess.run(cmd, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, check=False).returncode
    finally:
        os.unlink(path)


def run(how, path, args):
    title = start = ''
    if kind(path) == 'pif':
        p = pif(path)
        prog = p and unix(p[0], os.path.dirname(path))
        if not prog or not os.path.isfile(prog):
            box(TITLE, '%s\n%s' % (shown(path), BAD_PIF))
            return 1
        title, start = p[1], p[2]
        args = args or p[3].split()
        folder = unix(start, os.path.dirname(path)) if start else None
        if folder and os.path.realpath(folder) == os.path.realpath(os.path.dirname(prog)) or re.search(r'[:\\/]', start) and not folder:
            start = ''
        path = os.path.realpath(prog)
        if not path.lower().endswith('.bat') and kind(path) != 'dos' or path.lower().endswith('.bat') and not shutil.which('dosbox-x') and not shutil.which('dosbox'):
            os.execv(LAUNCHER, [LAUNCHER, how, path] + args)
    return run_dos(how, path, args, title, start)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'kind':
        print(kind(sys.argv[2]))
    elif len(sys.argv) > 3 and sys.argv[1] == 'run':
        sys.exit(run(sys.argv[2], os.path.realpath(sys.argv[3]), sys.argv[4:]))
    else:
        sys.exit(__doc__)
