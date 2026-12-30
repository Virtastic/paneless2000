"""The desktop's Recycle Bin icon: empty or full, like Windows 2000.

A program that runs anyway (paneless-tray; Explorer while it is open) calls watch(). The kernel reports changes of
the trash folder, nothing is polled. Only Icon= of the user's own "Recycle Bin.desktop" changes, and only between
the two stock icons: a launcher with another icon, or a deleted one, is left alone.
"""
import hashlib
import os

from gi.repository import Gio, GLib

EMPTY, FULL = b'user-trash', b'user-trash-full'


def _any(path):
    try:
        with os.scandir(path) as it:
            return next(it, None) is not None
    except OSError:
        return False


def files_dir():
    return os.path.join(GLib.get_user_data_dir(), 'Trash', 'files')


def is_full():
    if _any(files_dir()):
        return True
    try:                                        # deleted files on removable drives stay on that drive
        with open('/proc/self/mounts', encoding='utf-8', errors='replace') as f:
            tops = [ln.split()[1].replace('\\040', ' ') for ln in f]
    except (OSError, IndexError):
        return False
    uid = os.getuid()
    return any(_any(os.path.join(t, d, 'files')) for t in tops if t.startswith(('/media/', '/run/media/', '/mnt/'))
               for d in ('.Trash-%d' % uid, '.Trash/%d' % uid))


def update(full=None):
    """set the icon; True when the launcher was changed"""
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    path = os.path.join(desk, 'Recycle Bin.desktop')
    want = FULL if (is_full() if full is None else full) else EMPTY
    try:
        with open(path, 'rb') as f:
            old = f.read()
        lines = old.split(b'\n')
        at = next((i for i, ln in enumerate(lines) if ln.startswith(b'Icon=')), -1)
        if at < 0 or lines[at][5:].strip() not in (EMPTY, FULL) or lines[at][5:].strip() == want:
            return False
        lines[at] = b'Icon=' + want
        new = b'\n'.join(lines)
        # xfdesktop starts a launcher without asking only while it carries its own checksum: set that first.
        # Written in place, so the icon keeps its position on the desktop.
        try:
            Gio.File.new_for_path(path).set_attribute_string('metadata::xfce-exe-checksum',
                                                             hashlib.sha256(new).hexdigest(), 0, None)
        except GLib.Error:
            pass
        with open(path, 'r+b') as f:
            f.write(new); f.truncate()
        return True
    except OSError:
        return False


_keep = []


def watch():
    """follow the trash folder from now on (needs a running GLib main loop)"""
    if _keep:
        return
    d = files_dir()
    try:
        os.makedirs(d, 0o700, exist_ok=True)
        mon = Gio.File.new_for_path(d).monitor_directory(Gio.FileMonitorFlags.NONE, None)
    except (OSError, GLib.Error):
        return
    timer = [0]

    def fire():
        timer[0] = 0
        update()
        return False

    def event(*_):
        if not timer[0]:                        # deleting many files gives many events
            timer[0] = GLib.timeout_add(300, fire)
    mon.connect('changed', event)
    _keep.append(mon)
    update()
