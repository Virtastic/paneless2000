"""Standby behind "Computer Locked".

While the screen is locked this logon screen is the session in front. The power manager of the locked session may not put the computer on
standby then, so an open laptop that somebody had locked and left ran until its battery was empty. lidwatch.py (paneless-tray) writes the
minutes its user chose in Power Options to /run/paneless-standby/<uid>.<any> ("battery outlet"; 0 = never); after that time without a key or a
movement of the mouse this screen asks for standby, with the rights every session in front has. Nothing is asked while a program holds the
computer awake: the system refuses it then, and it is tried again later."""
import ctypes
import os
import stat
import sys
import time

from gi.repository import Gio, GLib

DIR = '/run/paneless-standby'
LOOK = 30                                       # seconds between two looks
LOGIN = ('org.freedesktop.login1', '/org/freedesktop/login1', 'org.freedesktop.login1.Manager')


def minutes(uid):
    """-> (on battery, on outlet) as this user chose; (0, 0) if unknown"""
    try:
        mine = [(e.stat(follow_symlinks=False), e.path) for e in os.scandir(DIR) if e.name.startswith('%d.' % uid)]
        path = max((st.st_mtime_ns, p) for st, p in mine if st.st_uid == uid)[1]        # the newest; what others put there does not count
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != uid:
                return 0, 0
            a, b = (int(x) for x in os.read(fd, 40).split())
        finally:
            os.close(fd)
        return (a, b) if 0 <= a <= 1440 and 0 <= b <= 1440 else (0, 0)
    except (OSError, ValueError):
        return 0, 0


class Info(ctypes.Structure):
    _fields_ = [('window', ctypes.c_ulong), ('state', ctypes.c_int), ('kind', ctypes.c_int), ('til', ctypes.c_ulong),
                ('idle', ctypes.c_ulong), ('mask', ctypes.c_ulong)]


class Idle:
    """seconds without input on this screen"""
    def __init__(self):
        self.x, self.ss = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXss.so.1')
        self.x.XOpenDisplay.restype = ctypes.c_void_p
        self.x.XDefaultRootWindow.restype = ctypes.c_ulong
        self.x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self.ss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
        self.dpy = self.x.XOpenDisplay(None)
        if not self.dpy:
            raise OSError('no display')

    def seconds(self):
        i = Info()
        return i.idle / 1000 if self.ss.XScreenSaverQueryInfo(self.dpy, self.x.XDefaultRootWindow(self.dpy), ctypes.byref(i)) else 0


class Standby:
    def __init__(self, uid):
        self.uid, self.idle, self.since = uid, Idle(), time.monotonic()
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.bus.signal_subscribe(LOGIN[0], LOGIN[2], 'PrepareForSleep', LOGIN[1], None, Gio.DBusSignalFlags.NONE, self.again)
        self.src = GLib.timeout_add_seconds(LOOK, self.look)

    def again(self, *_):
        """the time counts from here: after a standby, and after one that was refused"""
        self.since = time.monotonic()

    def stop(self):
        if self.src:
            GLib.source_remove(self.src)
            self.src = 0

    def on_battery(self):
        v = self.bus.call_sync('org.freedesktop.UPower', '/org/freedesktop/UPower', 'org.freedesktop.DBus.Properties', 'Get',
                               GLib.Variant('(ss)', ('org.freedesktop.UPower', 'OnBattery')), None, Gio.DBusCallFlags.NONE, 2000, None)
        return v.unpack()[0]

    def look(self):
        try:
            battery, outlet = minutes(self.uid)
            quiet = min(self.idle.seconds(), time.monotonic() - self.since)
            shortest = min((m for m in (battery, outlet) if m), default=0)
            if shortest and quiet >= 60 * shortest:
                m = battery if self.on_battery() else outlet
                if m and quiet >= 60 * m:
                    self.again()
                    self.bus.call(*LOGIN, 'Suspend', GLib.Variant('(b)', (False,)), None, Gio.DBusCallFlags.NONE, 60000, None, self.done)
        except (GLib.Error, OSError) as e:
            print('lockstandby: %s' % e, file=sys.stderr)
        return True

    @staticmethod
    def done(c, res):
        try:
            c.call_finish(res)
        except GLib.Error as e:
            print('lockstandby: %s' % e.message, file=sys.stderr)
