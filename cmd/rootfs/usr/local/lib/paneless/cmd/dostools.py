"""MEM, EXE2BIN and FORCEDOS of the Command Prompt (wintools loads this). MS-DOS programs run in wine/dosrun.py; the texts are those
of the programs on the Windows 2000 CD, EXE2BIN is made anew from the layout of .EXE files."""
import os
import struct
import subprocess
import sys

DOSRUN = "/usr/lib/paneless/wine/dosrun.py"
MEM = "/usr/lib/paneless/ntvdm/MEM.COM"
USAGE = {
    "mem": """Displays the amount of used and free memory in your system.

MEM [/PROGRAM | /DEBUG | /CLASSIFY]

  /PROGRAM or /P   Displays status of programs currently loaded in memory.
  /DEBUG or /D     Displays status of programs, internal drivers, and other
                   information.
  /CLASSIFY or /C  Classifies programs by memory usage. Lists the size of
                   programs, provides a summary of memory in use, and lists
                   largest memory block available.
""",
    "exe2bin": """Converts .EXE (executable) files to binary format.

EXE2BIN [drive1:][path1]input-file [[drive2:][path2]output-file]

  input-file   Specifies the .EXE file to be converted.
  output-file  Specifies the binary file to be created.
"""}


def dos(prog, args):
    sys.stdout.flush()
    return subprocess.run([DOSRUN, "run", "cmd", prog] + args, check=False).returncode


def there():
    return os.access(DOSRUN, os.X_OK) and os.path.exists(MEM) and os.access("/usr/bin/dosbox-x", os.X_OK)


def mem(args, _w, out, err):
    if any(a in ("/?", "-?") for a in args):
        out(USAGE["mem"])
        return 0
    if not there():
        err("The system cannot execute the specified program.")
        return 1
    return dos(MEM, [])


def forcedos(args, w, out, err):
    folder = None
    if args and args[0].upper() == "/D" and len(args) > 1:
        folder, args = args[1], args[2:]
    elif args and args[0].upper().startswith("/D") and len(args[0]) > 2:
        folder, args = args[0][2:].lstrip(":"), args[1:]
    if not args or not there():
        err("The system cannot execute the specified program.")
        return 1
    if folder:
        d = w.userpath(folder)
        if not d or not os.path.isdir(d):
            err("The system cannot find the path specified.")
            return 1
        os.chdir(d)
    names = [args[0]] if os.path.splitext(args[0])[1] else [args[0] + e for e in (".com", ".exe", ".bat")] + [args[0]]
    for n in names:
        p = w.userpath(n)
        if p and os.path.isfile(p):
            with open(p, "rb") as f:
                if f.read(2) not in (b"MZ", b"ZM") and not p.lower().endswith(".com"):
                    break
            return dos(os.path.realpath(p), args[1:])
    err("The system cannot execute the specified program." if any(os.path.isfile(w.userpath(n) or "") for n in names) else "The system cannot find the file specified.")
    return 1


def convert(b, base):
    """the bytes of an .EXE file -> of the binary file; None: it cannot be one. base(): asks for the segment"""
    if len(b) < 28 or b[:2] not in (b"MZ", b"ZM"):
        return None
    last, pages, relocs, head, _lo, _hi, _ss, sp, _sum, ip, cs, table = struct.unpack_from("<12H", b, 2)
    size = pages * 512 - (512 - last if last else 0)
    body = bytearray(b[head * 16:size])
    if not body or cs or _ss or sp or ip not in (0, 0x100) or len(body) > 65536 or size > len(b) or (ip and relocs):
        return None
    if ip:
        return bytes(body[0x100:])
    if relocs:
        seg = base()
        for i in range(relocs):
            if table + 4 * i + 4 > len(b):
                return None
            o, s = struct.unpack_from("<HH", b, table + 4 * i)
            at = s * 16 + o
            if at + 2 > len(body):
                return None
            struct.pack_into("<H", body, at, (struct.unpack_from("<H", body, at)[0] + seg) & 0xffff)
    return bytes(body)


def exe2bin(args, w, out, err):
    if any(a in ("/?", "-?") for a in args):
        out(USAGE["exe2bin"])
        return 0
    if not args:
        err("File name must be specified")
        return 1
    if len(args) > 2 or any(a.startswith("/") for a in args):
        err("Invalid parameter")
        return 1
    src = args[0] if os.path.splitext(args[0])[1] else args[0] + ".EXE"
    p = w.userpath(src)
    dst = args[1] if len(args) > 1 else os.path.splitext(args[0])[0]
    d = w.userpath(dst)
    if d and os.path.isdir(d):
        d = os.path.join(d, os.path.splitext(os.path.basename(p or src))[0] + ".BIN")
    elif d and not os.path.splitext(dst)[1]:
        d = w.userpath(dst + ".BIN")

    def base():
        while True:
            sys.stdout.write("Fix-ups needed - base segment (hex): ")
            sys.stdout.flush()
            line = sys.stdin.readline()
            try:
                return int(line.strip() or "0", 16) & 0xffff
            except ValueError:
                pass
    try:
        with open(p, "rb") as f:
            b = f.read(1 << 20)
    except (OSError, TypeError) as e:
        err("Access denied" if isinstance(e, PermissionError) else "File not found")
        return 1
    b = convert(b, base)
    if b is None:
        err("File cannot be converted")
        return 1
    try:
        with open(d, "wb") as f:
            f.write(b)
    except (OSError, TypeError) as e:
        err("Insufficient disk space" if getattr(e, "errno", 0) == 28 else "File creation error")
        return 1
    return 0
