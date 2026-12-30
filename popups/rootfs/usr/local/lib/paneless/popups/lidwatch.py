"""A closed laptop never stays on (hosted in paneless-tray).

The power manager carries out "When I close the lid of my portable computer", but it tries only once. The computer stayed on, closed, when
  * hibernation was refused: another user is logged on, too, or it was turned off meanwhile. Standby then, at once, as Shut Down >
    Hibernate and the battery alarm do
  * hibernation was given up in the last moment (paneless-hibernate prepare). Standby then
  * something held the computer awake just then: updates were being installed. Standby as soon as that is over
The system decides whether standby is allowed, as ever: nothing here has rights of its own. While the screen is locked or another user is in
front, logind handles the lid itself, and it does try again."""
import os
import secrets
import subprocess
import sys
import time

from gi.repository import Gio, GLib

UP, LOGIN = 'org.freedesktop.UPower', 'org.freedesktop.login1'
UPP, LOGINP = '/org/freedesktop/UPower', '/org/freedesktop/login1'
PROPS = 'org.freedesktop.DBus.Properties'
FAILED = '/run/paneless-hibernate/failed'                   # why paneless-hibernate gave up; empty or missing if it did not
STANDBY_DIR = '/run/paneless-standby'                     # security/lockstandby.py reads it behind "Computer Locked"
STANDBY, HIBERNATE = 1, 2                                 # xfce4-power-manager's numbers; 0 nothing, 3 lock
FIRST, NEXT, BROKEN = 20, 30, 60                          # seconds until the first look, the next one, and after a standby that failed
STAMP = os.path.join(GLib.get_user_runtime_dir(), 'paneless-popups', 'lid')       # there = balloon_rules keeps back "Failed to hibernate"


class Lid:
    def __init__(self):
        self.closed, self.asleep, self.wait, self.broken, self.began = None, False, 0, 0, 0
        self.stamp(False)
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.bus.signal_subscribe(UP, PROPS, 'PropertiesChanged', UPP, None, Gio.DBusSignalFlags.NONE, self.changed)
        self.bus.signal_subscribe(LOGIN, LOGIN + '.Manager', 'PrepareForSleep', LOGINP, None, Gio.DBusSignalFlags.NONE, self.sleep)
        self.bus.signal_subscribe(LOGIN, PROPS, 'PropertiesChanged', LOGINP + '/seat/seat0', None, Gio.DBusSignalFlags.NONE, self.tell)
        self.tell()

    def tell(self, *_):
        """Another session comes to the front, perhaps "Computer Locked": it learns after how many minutes this user wants standby"""
        def chosen(name):
            try:
                n = int(subprocess.run(['xfconf-query', '-c', 'xfce4-power-manager', '-p', '/xfce4-power-manager/inactivity-on-' + name],
                                       capture_output=True, text=True, timeout=5).stdout)
                return n if 0 < n <= 1440 and n != 14 else 0            # 14: the program's own word for never
            except (OSError, ValueError, subprocess.SubprocessError):
                return 0
        # a new name every time: anybody may write in this folder, and a name known beforehand could be taken by another user
        name = '%d.%s' % (os.getuid(), secrets.token_hex(8))
        try:
            text = b'%d %d\n' % (chosen('battery'), chosen('ac'))
            fd = os.open(STANDBY_DIR + '/' + name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644)
            try:
                os.write(fd, text)
            finally:
                os.close(fd)
            for e in list(os.scandir(STANDBY_DIR)):
                if e.name != name and e.stat(follow_symlinks=False).st_uid == os.getuid():
                    os.unlink(e.path)
        except OSError as e:
            print('lidwatch: %s' % e, file=sys.stderr)

    def ask(self, name, path, iface, method, args, then, ms=5000):
        """then(answer), or then(None) if it was refused"""
        def done(c, res):
            try:
                v = c.call_finish(res).unpack()
            except GLib.Error as e:
                print('lidwatch: %s: %s' % (method, e.message), file=sys.stderr)
                v = None
            then(v)
        self.bus.call(name, path, iface, method, args, None, Gio.DBusCallFlags.NONE, ms, None, done)

    @staticmethod
    def action():
        """What the user chose; the page Advanced writes the same value for battery and outlet"""
        try:
            return int(subprocess.run(['xfconf-query', '-c', 'xfce4-power-manager', '-p', '/xfce4-power-manager/lid-action-on-battery'],
                                      capture_output=True, text=True, timeout=5).stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            return STANDBY

    @staticmethod
    def stamp(on):
        try:
            if on:
                os.makedirs(os.path.dirname(STAMP), exist_ok=True)
                open(STAMP, 'w').close()
            else:
                os.unlink(STAMP)
        except OSError:
            pass
        return False

    def changed(self, _c, _s, _p, _i, _sig, args):
        lid = args.unpack()[1].get('LidIsClosed')
        if lid is None or lid == self.closed:
            return
        self.closed, self.broken = lid, 0
        self.later(0)
        what = self.action() if lid else None
        if what in (STANDBY, HIBERNATE):
            self.stamp(True)
            self.later(FIRST)                             # the power manager is at it: does the computer sleep by then?
            if what == HIBERNATE:
                self.ask(LOGIN, LOGINP, LOGIN + '.Manager', 'CanHibernate', None, self.can)
        elif not lid:
            GLib.timeout_add_seconds(10, self.open)

    def open(self):
        return self.stamp(False) if self.closed is False else False

    def can(self, v):
        if not v or v[0] != 'yes':
            self.standby()

    def later(self, seconds):
        """One look at a time; 0 = none any more"""
        if self.wait:
            GLib.source_remove(self.wait)
        self.wait = GLib.timeout_add_seconds(seconds, self.again) if seconds else 0

    def again(self):
        self.wait = 0
        self.standby()
        return False

    def standby(self):
        def session(v):
            if not self.closed or self.asleep:
                return
            self.later(NEXT)                              # refused, or somebody else is in front now: look again. PrepareForSleep ends it
            if v and v[0][0] == os.environ.get('XDG_SESSION_ID', v[0][0]):
                self.ask(LOGIN, LOGINP, LOGIN + '.Manager', 'Suspend', GLib.Variant('(b)', (False,)), lambda _v: None, 60000)
        if self.closed and not self.asleep:
            self.ask(LOGIN, LOGINP + '/seat/seat0', PROPS, 'Get', GLib.Variant('(ss)', (LOGIN + '.Seat', 'ActiveSession')), session)

    def sleep(self, _c, _s, _p, _i, _sig, args):
        self.asleep = args.unpack()[0]
        self.later(0)
        if self.asleep:
            self.began = time.time()
            return
        if not self.closed:
            GLib.timeout_add_seconds(10, self.open)
            return

        def result(v):
            """Woken while closed (a key of another keyboard): leave it on. Only what never slept is tried again, a few times"""
            if self.closed and not self.asleep and v and v[0] not in ('success', '') and self.broken < 5:
                self.broken += 1
                self.later(BROKEN)
        try:
            st = os.stat(FAILED)
            gave_up = st.st_size > 0 and st.st_mtime > self.began - 1        # of this very try: the file stays there until the next one
        except OSError:
            gave_up = False
        if gave_up:
            self.later(2)
        else:
            self.ask('org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/systemd_2dsuspend_2eservice', PROPS, 'Get',
                     GLib.Variant('(ss)', ('org.freedesktop.systemd1.Service', 'Result')), result)
