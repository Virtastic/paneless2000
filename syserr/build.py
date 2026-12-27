#!/usr/bin/env python3
"""Windows 2000 wording for the system's own error texts ("Permission denied" -> "Access is denied.").

glibc and GLib look up their messages in /usr/share/locale/en_US/LC_MESSAGES/{libc,glib20}.mo; no package ships
these two for en_US, so one small file per library changes every program (Explorer, Notepad, Paint, the Command Prompt ...).
Programs and scripts that read such texts by machine run with LC_ALL=C and are not affected.
usage: build.py OUTPUT_ROOT       (writes the .po next to this file and OUTPUT_ROOT/usr/share/locale/en_US/LC_MESSAGES/*.mo)
Right side: the texts of FormatMessage / net helpmsg in Windows 2000 (number in the comment)."""
import os, subprocess, sys
LIBC = [
 ("Operation not permitted", "Access is denied.", 5),
 ("Permission denied", "Access is denied.", 5),
 ("Required key not available", "Access is denied.", 5),                    # an encrypted file whose key is closed
 ("No such file or directory", "The system cannot find the file specified.", 2),
 ("Input/output error", "The request could not be performed because of an I/O device error.", 1117),
 ("No such device or address", "The system cannot find the device specified.", 20),
 ("No such device", "The system cannot find the device specified.", 20),
 ("Exec format error", "An attempt was made to load a program with an incorrect format.", 11),
 ("Cannot allocate memory", "Not enough storage is available to process this command.", 8),
 ("Device or resource busy", "The requested resource is in use.", 170),
 ("Text file busy", "The process cannot access the file because it is being used by another process.", 32),
 ("File exists", "Cannot create a file when that file already exists.", 183),
 ("Invalid cross-device link", "The system cannot move the file to a different disk drive.", 17),
 ("Not a directory", "The directory name is invalid.", 267),
 ("Invalid argument", "The parameter is incorrect.", 87),
 ("Too many open files", "The system cannot open the file.", 4),
 ("No space left on device", "There is not enough space on the disk.", 112),
 ("Read-only file system", "The media is write protected.", 19),
 ("Broken pipe", "The pipe has been ended.", 109),
 ("File name too long", "The filename or extension is too long.", 206),
 ("Directory not empty", "The directory is not empty.", 145),
 ("Function not implemented", "This function is only valid in Win32 mode.", 120),
 ("Operation not supported", "The network request is not supported.", 50),
 ("Disk quota exceeded", "There is not enough space on the disk.", 112),   # what NTFS says to a program over its limit
 ("Network is unreachable", "A socket operation was attempted to an unreachable network.", 10051),
 ("No route to host", "A socket operation was attempted to an unreachable host.", 10065),
 ("Connection reset by peer", "An existing connection was forcibly closed by the remote host.", 10054),
 ("Connection timed out", "A connection attempt failed because the connected party did not properly respond after a period of time, or established connection failed because connected host has failed to respond.", 10060),
 ("Connection refused", "No connection could be made because the target machine actively refused it.", 10061),
 ("Name or service not known", "No such host is known.", 11001),
]
# 120 is worded for Win32s and 50 for the network: both would be untrue here, so they stay as they are
LIBC = [x for x in LIBC if x[2] not in (120, 50)]
Q = "\u201c%s\u201d"
GLIB = [("Error opening file %s: %%s" % Q, "Cannot open the file '%s'. %s"), ("Error opening file %s: %s", "Cannot open the file '%s'. %s"),
 ("Error opening directory %s: %%s" % Q, "Cannot open the folder '%s'. %s"), ("Error creating directory %s: %%s" % Q, "Cannot create the folder '%s'. %s"),
 ("Error creating directory %s: %s", "Cannot create the folder '%s'. %s"), ("Error reading file %s: %%s" % Q, "Cannot read the file '%s'. %s"),
 ("Error reading file %s: %s", "Cannot read the file '%s'. %s"), ("Error removing file %s: %s", "Cannot delete '%s'. %s"),
 ("Error moving file %s: %s", "Cannot move '%s'. %s"), ("Error renaming file %s: %s", "Cannot rename '%s'. %s"),
 ("Error trashing file %s: %s", "Cannot move '%s' to the Recycle Bin. %s"), ("Unable to trash file %s: %s", "Cannot move '%s' to the Recycle Bin. %s"),
 ("Failed to create file %s: %%s" % Q, "Cannot create the file '%s'. %s"), ("Failed to open file %s: %%s" % Q, "Cannot open the file '%s'. %s"),
 ("Failed to read from file %s: %%s" % Q, "Cannot read the file '%s'. %s"), ("Error writing to file: %s", "Cannot write to the file. %s"),
 ("Error reading from file: %s", "Cannot read the file. %s"),
 ("Trash not supported", "This drive has no Recycle Bin."), ("Trashing on system internal mounts is not supported", "This drive has no Recycle Bin."),
 ("Error resolving %s: %%s" % Q, "Windows cannot find '%s'. %s"), ("Temporarily unable to resolve " + Q, "Windows cannot find '%s' at the moment."),
 ("Failed to find default application for content type \u2018%s\u2019", "There is no program associated with files of type '%s'.")]
HERE = os.path.dirname(os.path.abspath(__file__)); out = os.path.join(sys.argv[1], "usr/share/locale/en_US/LC_MESSAGES")
os.makedirs(out, exist_ok=True)
esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
for dom, rows in (("libc", LIBC), ("glib20", GLIB)):
    po = os.path.join(HERE, dom + ".po")
    with open(po, "w", encoding="utf-8") as f:
        f.write('msgid ""\nmsgstr ""\n"Project-Id-Version: Windows 2000 texts\\n"\n"Language: en_US\\n"\n"MIME-Version: 1.0\\n"\n"Content-Type: text/plain; charset=UTF-8\\n"\n"Content-Transfer-Encoding: 8bit\\n"\n')
        for r in rows:
            f.write("\n%s%smsgid \"%s\"\nmsgstr \"%s\"\n" % ("# error %d\n" % r[2] if len(r) > 2 else "", "#, c-format\n" if "%s" in r[0] else "", esc(r[0]), esc(r[1])))
    subprocess.run(["msgfmt", "--check", "-o", os.path.join(out, dom + ".mo"), po], check=True)
