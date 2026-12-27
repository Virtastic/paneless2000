"""Hibernation as the windows see it: can this computer do it (and why not), is it turned on, how large is C:\\hiberfil.sys.
Asks the kernel and the file system only, changes nothing, needs no rights. The root part is /usr/local/libexec/ment2k-hibernate."""
import os
import subprocess

FILE = "/hiberfil.sys"
ON = "/etc/systemd/sleep.conf.d/90-ment2k-hibernate.conf"       # there = the check box is ticked
KEEP_FREE = 500                                                   # MB that stay free, as for the paging file
FAILED = "/run/ment2k-hibernate/failed"                           # why the last try was given up, one line


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def memory():
    """Bytes of memory that are plugged in (Windows makes its file as large as that)"""
    top = "/sys/devices/system/memory"
    try:
        block = int(read(top + "/block_size_bytes") or "0", 16)
        n = sum(read("%s/%s/online" % (top, d)).strip() == "1" for d in os.listdir(top) if d[6:].isdigit() and d.startswith("memory"))
    except (OSError, ValueError):
        block = n = 0
    total = int((read("/proc/meminfo").split() or ["", "0"])[1]) * 1024
    size = max(block * n, total)
    return -(-size // (1 << 20)) << 20


def root():
    """(device path, kind of file system) of drive C"""
    out = ("", "")
    for line in read("/proc/self/mountinfo").splitlines():
        f = line.split()
        if f[4] == "/":
            kind, dev = line.split(" - ")[1].split()[:2]
            out = (os.path.realpath(dev), kind)
    return out


def disk_id():
    """The number (UUID) by which the start finds drive C, or None: then this disk is not used directly (encrypted, a set of disks ...)"""
    dev, kind = root()
    name = os.path.basename(dev)
    if kind != "ext4" or not os.path.exists("/sys/class/block/%s/partition" % name):
        return None
    try:
        for u in os.listdir("/dev/disk/by-uuid"):
            if os.path.realpath("/dev/disk/by-uuid/" + u) == dev:
                return u
    except OSError:
        pass
    return None


def why_not():
    """None if this computer can hibernate, else the reason as a sentence"""
    lock = read("/sys/kernel/security/lockdown")
    if lock and "[none]" not in lock:
        return "Secure Boot is turned on in this computer. It does not allow the memory to be stored on the hard disk."
    if "disk" not in read("/sys/power/state").split() or "[disabled]" in read("/sys/power/disk"):
        return "This computer does not support hibernation."
    if disk_id() is None or not os.path.isfile("/boot/grub/grub.cfg"):
        return "Windows is not installed on a hard disk of this computer that can be used for hibernation."
    if not os.path.isdir("/sys/firmware/efi/efivars"):
        return "The firmware of this computer does not support hibernation."
    return None


def enabled():
    return os.path.exists(ON) and os.path.exists(FILE)


def alone():
    """May the session of this user hibernate the computer with nobody there to type a password (the lid, an empty battery, no key pressed)?
    Ubuntu forbids it to everyone but root, and we leave that as it is: then those go to standby, and Shut Down > Hibernate asks for the password."""
    if not enabled():
        return False
    try:
        p = subprocess.run(["busctl", "--system", "call", "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                            "CanHibernate"], capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    return p.stdout.split() == ["s", '"yes"']


def free():
    """Bytes free on drive C"""
    s = os.statvfs("/")
    return s.f_bavail * s.f_frsize


def enough():
    """Is there room for the file (which may be there already)?"""
    try:
        have = os.stat(FILE).st_blocks * 512
    except OSError:
        have = 0
    return free() + have - memory() >= KEEP_FREE << 20
