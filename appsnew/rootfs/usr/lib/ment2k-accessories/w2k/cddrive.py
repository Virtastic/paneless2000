"""CD drives for CD Player: the kernel's own CD-ROM interface (linux/cdrom.h), nothing else.

Drives are found in /sys/block, the table of contents is read with CDROMREADTOC*, and changes (disc in or out, USB drive plugged or
pulled) arrive as udev events on a netlink socket: nothing is polled while the program waits."""
import fcntl
import glob
import os
import socket
import struct

CDROMREADTOCHDR, CDROMREADTOCENTRY, CDROMEJECT, CDROMCLOSETRAY = 0x5305, 0x5306, 0x5309, 0x5319
CDROM_DRIVE_STATUS, CDROM_DISC_STATUS, CDROM_LOCKDOOR = 0x5326, 0x5327, 0x5329
CDS_TRAY_OPEN, CDS_DRIVE_NOT_READY, CDS_DISC_OK, CDSL_CURRENT, LEADOUT = 2, 3, 4, 0x7fffffff, 0xAA
CDROM_DATA_TRACK, CDROM_LBA = 4, 1


class Disc:
    """audio: [(track number, first frame, frames)], 75 frames a second."""

    def __init__(self, tracks, leadout, data=False):
        self.tracks, self.leadout, self.data = tracks, leadout, data
        self.id = self.cddb() if tracks else ""

    @staticmethod
    def seconds(frames):
        return frames // 75

    def total(self):
        return sum(f for _n, _s, f in self.tracks)

    def cddb(self):
        """The customary disc number (freedb), from the track starts and the length."""
        st = [(s + 150) // 75 for _n, s, _f in self.tracks]
        n = sum(int(c) for s in st for c in str(s))
        return "%08x" % ((n % 255) << 24 | ((self.leadout + 150) // 75 - st[0]) << 8 | len(st))


class Drive:
    def __init__(self, dev):
        self.dev = dev

    def name(self):
        b = os.path.basename(self.dev)
        try:
            v, m = (open("/sys/block/%s/device/%s" % (b, k)).read().strip() for k in ("vendor", "model"))
            return ("%s %s" % (v, m)).strip()
        except OSError:
            return "CD-ROM"

    def _fd(self):
        return os.open(self.dev, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)

    def status(self):
        """'open', 'empty', 'wait' (spinning up), 'disc', or 'busy' when the drive cannot be opened."""
        try:
            fd = self._fd()
        except OSError:
            return "busy"
        try:
            s = fcntl.ioctl(fd, CDROM_DRIVE_STATUS, CDSL_CURRENT)
        except OSError:
            s = 0
        finally:
            os.close(fd)
        return {CDS_TRAY_OPEN: "open", CDS_DRIVE_NOT_READY: "wait", CDS_DISC_OK: "disc", 0: "disc"}.get(s, "empty")

    def read(self):
        """The disc in the drive, or None. Raises OSError when it cannot be read."""
        fd = self._fd()
        try:
            first, last = struct.unpack("BB", fcntl.ioctl(fd, CDROMREADTOCHDR, bytes(2)))
            ent = []
            for t in list(range(first, last + 1)) + [LEADOUT]:
                # struct cdrom_tocentry: track, adr:4 ctrl:4, format, (pad) union{msf, int lba}, datamode
                r = fcntl.ioctl(fd, CDROMREADTOCENTRY, struct.pack("=BBBxiB3x", t, 0, CDROM_LBA, 0, 0))
                _t, ac, _f, lba, _m = struct.unpack("=BBBxiB3x", r)
                ent.append((t, lba, bool((ac >> 4) & CDROM_DATA_TRACK)))
        finally:
            os.close(fd)
        tracks = []
        for (t, s, data), (nt, nx, ndata) in zip(ent, ent[1:]):
            if not data:
                # a data session after the music (Enhanced CD) starts 11400 frames after the last song ends
                end = nx - 11400 if ndata and nt != LEADOUT and nx - 11400 > s else nx
                tracks.append((t, s, end - s))
        return Disc(tracks, ent[-1][1], data=any(d for _t, _s, d in ent))

    def eject(self):
        """Opens the tray, or closes it when it is open."""
        fd = self._fd()
        try:
            try:
                if fcntl.ioctl(fd, CDROM_DRIVE_STATUS, CDSL_CURRENT) == CDS_TRAY_OPEN:
                    fcntl.ioctl(fd, CDROMCLOSETRAY)
                    return
            except OSError:
                pass
            try:
                fcntl.ioctl(fd, CDROM_LOCKDOOR, 0)
            except OSError:
                pass
            fcntl.ioctl(fd, CDROMEJECT)
        finally:
            os.close(fd)


def drives():
    return [Drive("/dev/" + os.path.basename(p)) for p in sorted(glob.glob("/sys/block/sr*")) if os.path.exists("/dev/" + os.path.basename(p))]


def watch(cb):
    """Call cb() after every udev event of a CD drive. Returns the socket (keep it), or None."""
    from gi.repository import GLib
    try:
        s = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW | socket.SOCK_CLOEXEC | socket.SOCK_NONBLOCK, 15)    # KOBJECT_UEVENT
        s.bind((0, 2))                                                                                          # group 2 = udev's own
    except OSError:
        return None

    def ready(_fd, _c):
        hit = False
        while True:
            try:
                d = s.recv(65536)
            except OSError:
                break
            hit = hit or b"DEVNAME=/dev/sr" in d or b"DEVNAME=sr" in d
        if hit:
            cb()
        return True
    GLib.io_add_watch(s.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN, ready)
    return s
