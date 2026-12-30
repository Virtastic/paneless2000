"""Hardware notices that Windows 2000 shows from its taskbar process (popups/), hosted in paneless-tray.

  * "Unplug or Eject Hardware" tray icon while a USB/removable drive is connected: its menu, the hotplug.dll dialogs
    (Unplug or Eject Hardware, Stop a Hardware device, Safe To Remove Hardware, Problem Stopping, Unsafe Removal of Device)
  * AutoPlay: a music CD that is put in starts CD Player (hold Shift to skip it, as in Windows 2000). Nothing else on a disc is
    ever started by itself: running a disc's own autorun.inf program would let any disc run code
  * a hard disk that reports it is about to fail (SMART), disk full / disk low, Critical Battery, a standby that failed
Everything waits for D-Bus signals (UDisks2, UPower, logind). Only free disk space has no signal: one statvfs() of the system
drive every ten minutes, in this process.
The dialogs (popdlg) are imported when the first one is needed.
"""
import os
import re
import subprocess
import sys
import time

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
import paneless_policy  # noqa: E402

UD = 'org.freedesktop.UDisks2'
ROOT = '/org/freedesktop/UDisks2'
OFF = os.path.join(GLib.get_user_config_dir(), 'paneless', 'hotplug-icon-off')
STAMPS = os.path.join(GLib.get_user_runtime_dir(), 'paneless-popups')
TIP = 'Unplug or Eject Hardware'
MIB = 1 << 20
UNSAFE = ('You have unplugged or ejected a device without stopping it. Unplugging or ejecting devices without first stopping '
          'them can often cause your computer to crash and lose valuable data.')
UNSAFE2 = ('To safely unplug or eject any of the following devices, first use the Hardware wizard in the Control Panel to stop '
           'the device.')
OFFER = ('If you frequently need to unplug this device, Windows can give you an icon on the taskbar to quickly unplug or eject '
         'your device. If you would like to use this option, check the following:')
CRITICAL = 'You should change your battery or switch to outlet power immediately to keep from losing your work.'


def once(key):
    """True the first time in this logon session (a crash or restart of the tray must not repeat a warning)."""
    f = os.path.join(STAMPS, re.sub(r'\W', '_', key))
    if os.path.exists(f):
        return False
    try:
        os.makedirs(STAMPS, exist_ok=True)
        open(f, 'w').close()
    except OSError:
        pass
    return True


def forget(key):
    try:
        os.unlink(os.path.join(STAMPS, re.sub(r'\W', '_', key)))
    except OSError:
        pass


def paths(v):
    return [bytes(p).rstrip(b'\0').decode('utf-8', 'replace') for p in (v or [])]


def spawn(argv):
    try:
        subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def live():
    """Started from the installation disc or stick (casper)?"""
    try:
        return 'boot=casper' in open('/proc/cmdline').read().split()
    except OSError:
        return False


class Drives:
    """What UDisks2 knows about drives that can be unplugged."""

    def __init__(self, changed, removed, failing):
        self.changed, self.removed, self.failing = changed, removed, failing
        self.man = None
        self.info, self.mounted, self.clean, self.freed, self.music = {}, {}, {}, {}, {}
        Gio.DBusObjectManagerClient.new_for_bus(Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.NONE, UD, ROOT,
                                                None, None, None, self._ready)

    def _ready(self, _src, res):
        try:
            self.man = Gio.DBusObjectManagerClient.new_for_bus_finish(res)
        except GLib.Error:
            return
        self.man.connect('object-added', self._added)
        self.man.connect('object-removed', self._gone)
        self.man.connect('interface-added', lambda _m, o, _i: self._use(o))      # a disc is put into a drive that was there before
        self.man.connect('interface-proxy-properties-changed', self._props)
        for o in self.man.get_objects():
            self._look(o)
            self._disc(o, False)                     # a disc that was in before the logon stays silent
            self._use(o)
        self.changed()

    @staticmethod
    def prop(obj, iface, name):
        i = obj.get_interface(UD + '.' + iface) if obj else None
        v = i.get_cached_property(name) if i else None
        return v.unpack() if v is not None else None

    def _look(self, o):
        for iface, prop in (('Drive.Ata', 'SmartFailing'), ('NVMe.Controller', 'SmartCriticalWarning')):
            if self.prop(o, iface, prop):
                self.failing(o.get_object_path(), self.name(o))
        mp = self.prop(o, 'Filesystem', 'MountPoints')
        if mp is not None:
            self.mounted[o.get_object_path()] = paths(mp)

    def _use(self, o):
        try:
            import stickready
            stickready.look(self, o)
        except Exception as e:                       # noqa: BLE001 - the icon and the notices must stay
            print('traywatch: stickready: %r' % e, file=sys.stderr)

    def _disc(self, o, play=True):
        """AutoPlay: the drive has just got a disc with music on it."""
        n = self.prop(o, 'Drive', 'OpticalNumAudioTracks')
        if n is None:
            return
        play = play and paneless_policy.autoplay('cdrom')
        path = o.get_object_path()
        before, self.music[path] = self.music.get(path, 0), n
        if play and n and not before:
            GLib.timeout_add(500, self._play, path)  # its block device may be announced after the drive

    def _play(self, path):
        km = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
        if km.get_modifier_state() & Gdk.ModifierType.SHIFT_MASK or not self.music.get(path):
            return False
        for o in self.man.get_objects():
            if self.prop(o, 'Block', 'Drive') == path:
                dev = bytes(self.prop(o, 'Block', 'Device')).rstrip(b'\0').decode()
                # an open CD Player notices the disc by itself
                if subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', '/usr/local/bin/cdplayer'], stdout=subprocess.DEVNULL).returncode:
                    spawn(['/usr/local/bin/cdplayer', '/play', dev])
                break
        return False

    def _added(self, _m, o):
        self._look(o)
        self._disc(o)
        self._use(o)
        op = self.prop(o, 'Job', 'Operation')
        if op in ('filesystem-unmount', 'drive-eject', 'drive-power-off'):      # someone is stopping it properly
            for p in self.prop(o, 'Job', 'Objects') or []:
                self.clean[p] = time.monotonic()
        elif op is None:
            GLib.idle_add(lambda: self.changed() and False)

    def _props(self, _m, o, proxy, props, _inv):
        iface = proxy.get_interface_name().rsplit('UDisks2.', 1)[-1]
        if iface == 'Filesystem' and props.lookup_value('MountPoints', None) is not None:
            path, now = o.get_object_path(), paths(self.prop(o, 'Filesystem', 'MountPoints'))
            if self.mounted.get(path) and not now:
                self.freed[path] = time.monotonic()
            self.mounted[path] = now
        elif iface in ('Drive.Ata', 'NVMe.Controller'):
            self._look(o)
        elif iface == 'Drive':
            self._disc(o)
            self.changed()

    def _gone(self, _m, o):
        path = o.get_object_path()
        if self.prop(o, 'Job', 'Operation') is not None:
            return
        drive = self.prop(o, 'Block', 'Drive')
        t = time.monotonic()
        if drive and drive in self.info:
            # still mounted when it vanished, or udisks cleaned the mount up in the same breath without an unmount job
            lost = bool(self.mounted.get(path)) or t - self.freed.get(path, -99) < 3
            stopped = t - max(self.clean.get(path, -99), self.clean.get(drive, -99)) < 60
            if lost and not stopped:
                self.removed(self.info[drive])
        for d in (self.mounted, self.freed, self.music):
            d.pop(path, None)
        GLib.idle_add(lambda: self.changed() and False)

    def name(self, o):
        v, m = (self.prop(o, 'Drive', 'Vendor') or '').strip(), (self.prop(o, 'Drive', 'Model') or '').strip()
        return (v + ' ' + m).strip() or 'Disk drive'

    def list(self):
        """[{path, kind, name, volumes: [(object path, label, letter)]}] of the drives Win2K would let you stop."""
        if not self.man:
            return []
        out, blocks = [], {}
        for o in self.man.get_objects():
            d = self.prop(o, 'Block', 'Drive')
            if d and d != '/':
                blocks.setdefault(d, []).append(o)
        for o in self.man.get_objects():
            if not o.get_interface(UD + '.Drive'):
                continue
            path = o.get_object_path()
            bus = self.prop(o, 'Drive', 'ConnectionBus') or ''
            if self.prop(o, 'Drive', 'Optical') or not self.prop(o, 'Drive', 'MediaAvailable'):
                continue
            if not (bus == 'usb' or self.prop(o, 'Drive', 'CanPowerOff') or self.prop(o, 'Drive', 'MediaRemovable')):
                continue
            vols, system = [], False
            for b in sorted(blocks.get(path, []), key=lambda x: x.get_object_path()):
                mp = self.prop(b, 'Filesystem', 'MountPoints')
                # the disk the running system lives on (installed on USB, or the live USB stick) can't be stopped
                system |= any(p in ('/', '/cdrom', '/boot', '/boot/efi', '/usr', '/home') or p.startswith(('/run/live', '/rofs'))
                              for p in paths(mp))
                if mp is None:
                    continue
                hint = self.prop(b, 'Block', 'HintName') or ''
                m = re.search(r'\((\w):\)$', hint)
                vols.append((b.get_object_path(), hint or self.prop(b, 'Block', 'IdLabel') or 'Generic volume', m[1] if m else ''))
            if system:
                continue
            kind = 'USB Mass Storage Device' if bus == 'usb' else 'Removable Disk'
            self.info[path] = {'path': path, 'kind': kind, 'name': self.name(o), 'volumes': vols,
                               'poweroff': bool(self.prop(o, 'Drive', 'CanPowerOff')), 'eject': bool(self.prop(o, 'Drive', 'Ejectable'))}
            out.append(self.info[path])
        return out

    def stop(self, drv, done):
        """Unmount every volume, then switch the drive off. done(None) or done(error text)."""
        conn = self.man.get_connection()
        jobs = [(p, UD + '.Filesystem', 'Unmount') for p, _l, _d in drv['volumes'] if self.mounted.get(p)]
        self.clean[drv['path']] = time.monotonic()

        def step():
            if jobs:
                p, iface, meth = jobs.pop(0)
            elif drv.get('_off') or not (drv['poweroff'] or drv['eject']):
                done(None)
                return
            else:
                drv['_off'] = True
                p, iface, meth = drv['path'], UD + '.Drive', 'PowerOff' if drv['poweroff'] else 'Eject'
            conn.call(UD, p, iface, meth, GLib.Variant('(a{sv})', ({},)), None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION,
                      120000, None, result, None)

        def result(c, res, _d):
            try:
                c.call_finish(res)
            except GLib.Error as e:
                self.clean.pop(drv['path'], None)
                drv.pop('_off', None)
                done(e.message)
                return
            step()
        drv.pop('_off', None)
        step()


class Watch:
    def __init__(self, tray):
        self.tray, self.icon, self.dlg, self.click, self.level, self.bus = tray, None, None, None, 0, None
        self.drives = Drives(self.refresh, self.unsafe, self.disk_failing)
        self.boxes = {}
        if '/usr/local/lib/paneless/tray' not in sys.path:
            sys.path.append('/usr/local/lib/paneless/tray')
        import alarms
        self.alarms = alarms.Alarms(self.show_alarm, self.hide_alarm)
        self.hibernation()
        tray.power.watch(self.battery)
        self.battery()
        GLib.timeout_add_seconds(600, lambda: self.tick() or True)
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self.bus.signal_subscribe('org.freedesktop.login1', 'org.freedesktop.login1.Manager', 'PrepareForSleep',
                                      '/org/freedesktop/login1', None, Gio.DBusSignalFlags.NONE, self.slept)
        except GLib.Error:
            self.bus = None
        GLib.timeout_add_seconds(20, lambda: self.tick() and False)

    # ---- tray icon --------------------------------------------------------------------
    def refresh(self):
        show = bool(self.drives.list()) and not os.path.exists(OFF)
        if show and not self.icon:
            import trayconf                                  # docks under its Windows name: the panel sorts by it (tray/)
            self.icon = trayconf.status_icon(TIP)
            self.icon.set_from_icon_name('org.xfce.volman')
            self.icon.set_tooltip_text(TIP)
            self.icon.connect('button-press-event', self.press)
        if self.icon:
            self.icon.set_visible(show)
        if self.dlg:
            self.dlg.reload()

    def press(self, icon, ev):
        """Left: the menu to stop a device, after the double-click time as in Windows 2000 (a menu that opens at once would
        swallow the second click).  Double-click: the dialog.  Right: the short menu."""
        if self.click:
            GLib.source_remove(self.click)
            self.click = None
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            self.open()
            return True
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button not in (1, 3):
            return False
        if ev.button == 3:
            self.menu(icon, 3, ev.time)
        else:
            wait = Gtk.Settings.get_default().get_property('gtk-double-click-time')
            t = ev.time

            def single():
                self.click = None
                self.menu(icon, 1, t + wait)
                return False
            self.click = GLib.timeout_add(wait, single)
        return True

    def menu(self, icon, button, when):
        m = Gtk.Menu()
        if button == 1:                                   # left: stop a device at once
            for d in self.drives.list():
                letters = ', '.join(v[2] + ':' for v in d['volumes'] if v[2])
                it = Gtk.MenuItem(label='Stop %s%s' % (d['kind'], ' - Drive(%s)' % letters if letters else ''))
                it.connect('activate', lambda _i, d=d: self.stop(d))
                m.append(it)
        else:
            it = Gtk.MenuItem.new_with_mnemonic('_Unplug or eject hardware')
            it.connect('activate', lambda *_: self.open())
            m.append(it)
        m.show_all()
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, when)

    # ---- hotplug.dll dialogs ----------------------------------------------------------
    def open(self):
        import hotplugdlg
        if self.dlg:
            self.dlg.present()
        else:
            self.dlg = hotplugdlg.Hotplug(self)
            self.dlg.connect('destroy', lambda *_: setattr(self, 'dlg', None))

    def stop(self, drv, parent=None):
        import popdlg

        def done(err):
            if err is None:
                popdlg.safe_to_remove("The '%s' device can now be safely removed from the system." % drv['kind'], parent=parent)
            else:
                busy = re.search(r'busy|in use', err, re.I)
                popdlg.message('Problem Stopping %s' % drv['kind'],
                               ("The device '%s' cannot be stopped because a program is still accessing it." if busy else
                                "The device '%s' cannot be stopped right now.  Try stopping the device again later.") % drv['kind'],
                               'warning', parent=parent)
        self.drives.stop(drv, done)

    def unsafe(self, drv):
        import hotplugdlg
        hotplugdlg.unsafe(drv, self)

    def set_icon_wanted(self, on):
        try:
            if on:
                if os.path.exists(OFF):
                    os.unlink(OFF)
            else:
                os.makedirs(os.path.dirname(OFF), exist_ok=True)
                open(OFF, 'w').close()
        except OSError:
            pass
        self.refresh()

    # ---- disks ------------------------------------------------------------------------
    def disk_failing(self, path, name):
        if once('smart-' + path):
            import popdlg
            popdlg.message('Windows - Hard Disk Failure',
                           'The hard disk "%s" has predicted that it will fail. Immediately back up your data and replace your '
                           'hard disk drive. A failure may be imminent.' % name, 'error', above=True)

    def tick(self):
        try:
            st = os.statvfs('/')
            free = st.f_bavail * st.f_frsize
        except OSError:
            return
        if free > 1200 * MIB:
            forget('disk-low')
            forget('disk-full')
        elif free < 50 * MIB:
            if once('disk-full'):
                self.disk_box('Disk Full', 'You have run out of disk space on drive C.')
        elif free < 1024 * MIB and not live() and once('disk-low'):      # the try-out session's drive C is memory: always small
            self.disk_box('Disk Low', 'You are running out of disk space on drive C.')

    def disk_box(self, title, text):
        import popdlg
        d = popdlg.Dialog(title, 275, 85, lambda w: spawn(['paneless-cleanmgr', '/d', 'C:']) if w == 'clean' else None, above=True)
        d.icon('warning', 10, 10)
        d.text(41, 10, 222, 14, text)
        d.text(41, 25, 222, 35, 'To free space on this drive by deleting old or unnecessary files, click Disk Cleanup.')
        d.button(148, 64, 62, 14, '_Disk Cleanup...', 'clean', default=True)
        d.button(215, 64, 53, 14, 'Cancel', 'close')
        d.popup()

    # ---- power ------------------------------------------------------------------------
    def battery(self):
        """The alarms of Power Options, and UPower's warning level 5: the computer is about to be switched off."""
        st = self.tray.power.state()
        self.alarms.check(st)
        if st.warning >= 5 > self.level:
            self.last_call()
        self.level = st.warning

    def show_alarm(self, kind):
        import popdlg
        self.hide_alarm(kind)
        title, text, icon = (('Critical Battery', CRITICAL, 'error') if kind == 'critical' else ('Low Battery', CRITICAL, 'warning'))
        self.boxes[kind] = popdlg.message(title, text, icon, above=True, on_answer=lambda _w: self.boxes.pop(kind, None))

    def hide_alarm(self, kind):
        d = self.boxes.pop(kind, None)
        if d:
            d.destroy()

    def last_call(self):
        """Level 5: UPower switches the computer off 20 s from now, whatever happens here. If that means losing the session (it
        cannot hibernate), shut down the normal way at once: every program gets to ask "Do you want to save the changes?"."""
        def answer(c, res, _d):
            try:
                if c.call_finish(res).unpack()[0] == 'PowerOff':
                    spawn(['paneless-shutdown', '--halt'])
            except GLib.Error:
                pass
        if self.bus:
            self.bus.call('org.freedesktop.UPower', '/org/freedesktop/UPower', 'org.freedesktop.UPower', 'GetCriticalAction',
                          None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, answer, None)

    def hibernation(self):
        """The power scheme's "System hibernates", now and whenever "Enable hibernate support" is ticked or cleared"""
        import powerschemes
        import powersrc
        if powerschemes.hiber is None:
            return

        def look(*_):
            self.hib_later = 0
            powerschemes.logged_on(bool(powersrc.kernel_batteries()))
            return False

        def later(*_):
            if not self.hib_later:
                self.hib_later = GLib.timeout_add_seconds(2, look)
        self.hib_later = GLib.timeout_add_seconds(3, look)
        self.hib_watch = Gio.File.new_for_path(powerschemes.hiber.ON).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.hib_watch.connect('changed', later)

    def slept(self, _c, _s, _p, _i, _sig, args):
        if args.unpack()[0]:
            self.began = time.time()
            return
        import powerschemes
        why = powerschemes.hiber.read(powerschemes.hiber.FAILED).strip() if powerschemes.hiber else ''
        if why and os.stat(powerschemes.hiber.FAILED).st_mtime < getattr(self, 'began', 0) - 1:
            why = ''                                          # of an earlier try, and shown then
        if why:                                               # paneless-hibernate looked first and gave it up: nothing was lost
            import popdlg
            popdlg.message('System Hibernate Failed', why, 'warning')
            return
        self.bus.call('org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/systemd_2dsuspend_2eservice',
                      'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', ('org.freedesktop.systemd1.Service', 'Result')),
                      None, Gio.DBusCallFlags.NO_AUTO_START, 5000, None, self._slept, None)

    def _slept(self, c, res, _d):
        try:
            result = c.call_finish(res).unpack()[0]
        except GLib.Error:
            return
        if result not in ('success', ''):
            import popdlg
            popdlg.message('System Standby Failed',
                           'A device driver is preventing the machine from entering standby. Please close all applications and '
                           'try again. If the problem persists, you may need to update this driver.', 'warning')


def controllers():
    """The calibration of game controllers (cplreal/ joycal.py): at logon, and whenever one is plugged in"""
    tool = ['python3', '-I', '/usr/lib/paneless/cpl2/joycal.py', 'apply']
    conf = os.path.expanduser('~/.config/paneless/controllers.json')
    m = Gio.File.new_for_path('/dev/input').monitor_directory(Gio.FileMonitorFlags.NONE, None)

    def seen(_m, f, _o, ev):
        if ev == Gio.FileMonitorEvent.CREATED and f.get_basename().startswith('js') and os.path.exists(conf):
            GLib.timeout_add(1500, lambda: spawn(tool) and False)       # not before the logon service has given it to this user
    m.connect('changed', seen)
    if os.path.exists(conf):
        spawn(tool)
    return m


def start(tray):
    try:
        import mountop                                    # password and question boxes for drives and network folders
        mountop.serve()
    except Exception as e:                                # noqa: BLE001 - GTK then shows its own
        print('traywatch: mountop: %r' % e, file=sys.stderr)
    w = Watch(tray)
    try:
        import crashwatch                                 # "Program Error" for a program that crashed
        w.crashes = crashwatch.Crashes()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: crashwatch: %r' % e, file=sys.stderr)
    try:
        import shellkeep                                  # taskbar and desktop come back by themselves
        w.keeper = shellkeep.Keeper()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: shellkeep: %r' % e, file=sys.stderr)
    try:
        import nearme                                     # Computers Near Me after a network card went away
        w.near = nearme.NearMe()
    except Exception as e:
        print('traywatch: nearme: %r' % e, file=sys.stderr)
    try:
        import monitorpaper                               # a monitor used for the first time gets the background of the others
        w.monitors = monitorpaper.Monitors()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: monitorpaper: %r' % e, file=sys.stderr)
    try:
        import upswatch                                   # power failures: messages, and the shutdown before the UPS is empty
        w.ups = upswatch.start(spawn)
    except Exception as e:                                # noqa: BLE001
        print('traywatch: upswatch: %r' % e, file=sys.stderr)
    try:
        import msgwatch                                   # messages from other computers, while the service Messenger runs
        w.messages = msgwatch.start()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: msgwatch: %r' % e, file=sys.stderr)
    try:
        import remoteshut                                 # an order from another computer to shut down
        w.remoteshut = remoteshut.start(spawn)
    except Exception as e:                                # noqa: BLE001
        print('traywatch: remoteshut: %r' % e, file=sys.stderr)
    try:
        w.controllers = controllers()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: controllers: %r' % e, file=sys.stderr)
    try:
        import lidwatch                                   # a closed laptop never stays on
        w.lid = lidwatch.Lid()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: lidwatch: %r' % e, file=sys.stderr)
    try:
        import policywatch                                # Group Policy: wallpaper, desktop icons and screen saver; the logon scripts
        w.policies = policywatch.start(spawn)
    except Exception as e:                                # noqa: BLE001
        print('traywatch: policywatch: %r' % e, file=sys.stderr)
    try:
        import clipkeep                                   # what was copied stays when its program is closed
        w.clipboard = clipkeep.Keep()
    except Exception as e:                                # noqa: BLE001
        print('traywatch: clipkeep: %r' % e, file=sys.stderr)
    return w
