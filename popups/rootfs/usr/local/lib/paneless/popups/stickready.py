"""A stick, memory card or disc is ready for every program as soon as it is in, as in Windows 2000.

Nothing did this: the drive had its letter in My Computer, but until somebody opened it there, E:\\ did not exist for the Open box, the Command Prompt,
Internet Explorer or a Windows program ("Path does not exist"). It is the desktop's part (xfce's thunar-volman) that this computer does not run.
Only a file system the drive really has, only drives meant to be used this way (udisks HintAuto: not the disks inside the computer), with the rights of the user
who sits here and never a password box. Nothing on it is opened or started. A drive that was taken out of use on purpose stays so: this looks only when a disk comes.
The stick a user leaves in the computer is released when he has logged off (systemd/user/paneless-sticks.service), a few seconds later: whoever logs on next waits
for that, it cannot be opened with another user's rights.
"""
import os
import time

from gi.repository import Gio, GLib

FS = 'org.freedesktop.UDisks2.Filesystem'
_last = {}                       # block device -> when it was asked for: one stick is announced in several steps


def _others(points):
    """in use for a user who has just logged off"""
    mine = '/run/media/%s/' % GLib.get_user_name()
    return bool(points) and all(os.fsdecode(bytes(p).rstrip(b'\0')).startswith('/run/media/') and not os.fsdecode(bytes(p)).startswith(mine) for p in points)


def look(drives, o, tries=20):
    """drives: traywatch.Drives; o: an object of UDisks2 that has just come, or was there when the user logged on"""
    get, path = drives.prop, o.get_object_path()
    mounted = get(o, 'Filesystem', 'MountPoints')
    if _others(mounted) and tries:
        GLib.timeout_add_seconds(2, lambda: look(drives, o, tries - 1) and False)
        return
    if mounted is None or mounted or get(o, 'Block', 'HintIgnore') or get(o, 'Block', 'HintSystem') or not get(o, 'Block', 'HintAuto') or '/block_devices/fd' in path:
        return
    if get(o, 'Block', 'IdUsage') != 'filesystem' or time.monotonic() - _last.get(path, -99) < 2:
        return
    _last[path] = time.monotonic()

    def done(conn, res):
        try:
            conn.call_finish(res)
        except GLib.Error:
            pass                 # opening it in My Computer says what is wrong
    drives.man.get_connection().call('org.freedesktop.UDisks2', path, FS, 'Mount', GLib.Variant('(a{sv})', ({'auth.no_user_interaction': GLib.Variant('b', True)},)),
                                     GLib.VariantType('(s)'), Gio.DBusCallFlags.NONE, 60000, None, done)
