"""Format, Delete Partition, Create Partition, Mark Active, volume label and Check Now for Disk Management.

UDisks does the work, with its own password prompts (org.freedesktop.udisks2.*). Nothing here touches the disk that the
running system is on, not even another partition of it: system_disks() is read again right before every change, and a
device that is not the one the user clicked any more (other size, other table, unplugged) is refused.
"""
import glob
import os

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

import w2kui  # noqa: E402

TITLE = 'Disk Management'
UD, P = 'org.freedesktop.UDisks2', '/org/freedesktop/UDisks2'
FORMATS = [('NTFS', 'ntfs'), ('FAT32', 'vfat'), ('EXT4 (Linux)', 'ext4')]
LABEL_MAX = {'ntfs': 32, 'vfat': 11, 'ext4': 16}
MEDIA = ('/media/', '/run/media/', '/mnt/')
MIB = 1024 * 1024


# ---------------------------------------------------------------- what must never be touched
def _sys(path):
    """/sys folder of a block device."""
    return os.path.realpath('/sys/class/block/' + os.path.basename(os.path.realpath(path)))


def disk_of(path):
    """Name of the whole disk that a partition is on."""
    s = _sys(path)
    return os.path.basename(os.path.dirname(s) if os.path.exists(s + '/partition') else s)


def system_disks():
    """Names of the disks that hold a mounted file system of the system or swap, also below LVM, RAID and encryption."""
    todo = []
    with open('/proc/self/mountinfo') as f:
        for line in f:
            a = line.split()
            kind, src = a[a.index('-') + 1:a.index('-') + 3]
            if a[4] == '/' and kind != 'overlay' and not src.startswith('/dev/') and not os.path.isdir('/sys/dev/block/' + a[2]):
                raise OSError('The disk that Windows is installed on cannot be told apart. Nothing was done.')      # ZFS, network
            if not (a[4] + '/').startswith(MEDIA):
                todo.append(os.path.realpath('/sys/dev/block/' + a[2]))
                if src.startswith('/dev/'):
                    todo.append(_sys(src))
    with open('/proc/swaps') as f:
        todo += [_sys(line.split()[0]) for line in f if line.startswith('/dev/')]
    out, seen = set(), set()
    while todo:
        s = todo.pop()
        if s in seen or not os.path.isdir(s):
            continue
        seen.add(s)
        out.add(os.path.basename(os.path.dirname(s) if os.path.exists(s + '/partition') else s))
        low = s + '/slaves'
        if os.path.isdir(low):
            todo += [_sys(x) for x in os.listdir(low)]
        back = s + '/loop/backing_file'          # a loop device: the disk its file is on
        if os.path.exists(back):
            with open(back) as f:
                p = f.read().strip()
            if os.path.exists(p):
                d = os.stat(p).st_dev
                todo.append(os.path.realpath('/sys/dev/block/%d:%d' % (os.major(d), os.minor(d))))
        for fs in glob.glob('/sys/fs/btrfs/*/devices/' + os.path.basename(s)):       # btrfs over several disks: all of them
            todo += [_sys(x) for x in os.listdir(os.path.dirname(fs))]
    return out


def allowed(v):
    """Can this volume or free space be changed? (a disk without the system on it, not a CD, not write-protected)"""
    if v is None or getattr(v, 'rom', False):
        return False
    try:
        with open(_sys(v.path) + '/ro') as f:
            if f.read().strip() != '0':
                return False
        return disk_of(v.path) not in system_disks()
    except OSError:
        return False


def size_of(path):
    with open(_sys(path) + '/size') as f:
        return int(f.read()) * 512


def guard(v):
    """The last look before a change; raises OSError."""
    if not os.path.exists(v.path) or size_of(v.path) != v.size:
        raise OSError('The disk has changed or was removed. Nothing was done. Rescan the disks and try again.')
    if not allowed(v):
        raise OSError('Windows is installed on this disk or it is write-protected. Nothing was done.')


# ---------------------------------------------------------------- UDisks
def call(path, iface, method, sig, args, reply=None):
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    r = bus.call_sync(UD, path, '%s.%s' % (UD, iface), method, GLib.Variant(sig, args), GLib.VariantType(reply) if reply else None,
                      Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, GLib.MAXINT32, None)
    return r.unpack()


def prop(path, iface, name):
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    return bus.call_sync(UD, path, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', ('%s.%s' % (UD, iface), name)), None, 0, 10000,
                         None).unpack()[0]


def obj(dev):
    r = call(P + '/Manager', 'Manager', 'ResolveDevice', '(a{sv}a{sv})', ({'path': GLib.Variant('s', os.path.realpath(dev))}, {}), '(ao)')[0]
    if not r:
        raise OSError('The disk %s was not found.' % dev)
    return r[0]


def error(e):
    """Text for the user; '' when the password prompt was cancelled."""
    if isinstance(e, GLib.Error):
        n = Gio.dbus_error_get_remote_error(e) or ''
        if 'NotAuthorizedDismissed' in n:
            return ''
        if 'NotAuthorized' in n:
            return 'You do not have the right to do this.'
        if 'DeviceBusy' in n:
            return 'A program is still using this volume. Close all windows and programs that use it and try again.'
        Gio.dbus_error_strip_remote_error(e)
        return e.message
    return str(e)


def unmount(v):
    o = obj(v.path)
    try:
        mounted = prop(o, 'Filesystem', 'MountPoints')
    except GLib.Error:
        return False                             # no file system on it
    if mounted:
        call(o, 'Filesystem', 'Unmount', '(a{sv})', ({},))
    return bool(mounted)


def fs_options(fs, label, quick, size=0, bits=32):
    o = {'label': GLib.Variant('s', label), 'update-partition-type': GLib.Variant('b', True)}
    if fs == 'ext4':
        o['take-ownership'] = GLib.Variant('b', True)
    if fs == 'vfat' and (size >= 33 << 20 or bits == 16):         # by itself mkfs makes FAT16 of a small disk, whatever was chosen
        o['mkfs-args'] = GLib.Variant('as', ['-F', str(bits)])
    if not quick:
        o['erase'] = GLib.Variant('s', 'zero')
    return o


def do_format(v, fs, label, quick, bits=32):
    guard(v)
    unmount(v)
    guard(v)
    call(obj(v.path), 'Block', 'Format', '(sa{sv})', (fs, fs_options(fs, label, quick, v.size, bits)))


def do_delete(v):
    guard(v)
    unmount(v)
    guard(v)
    call(obj(v.path), 'Partition', 'Delete', '(a{sv})', ({},))


def do_create(v, size, fs, label, quick):
    guard(v)
    o = obj(v.path)
    if v.blank:                                  # a new disk: it gets a partition table first
        call(o, 'Block', 'Format', '(sa{sv})', ('gpt' if v.size > 2 << 40 else 'dos', {}))
    if fs:
        call(o, 'PartitionTable', 'CreatePartitionAndFormat', '(ttssa{sv}sa{sv})', (v.offset, size, '', '', {}, fs, fs_options(fs, label, quick, size)))
    else:
        call(o, 'PartitionTable', 'CreatePartition', '(ttssa{sv})', (v.offset, size, '', '', {}))


def do_active(v):
    guard(v)
    o = obj(v.path)
    table = prop(o, 'Partition', 'Table')
    if prop(table, 'PartitionTable', 'Type') != 'dos':
        raise OSError('Only partitions of a disk with a master boot record can be active.')
    for p in prop(table, 'PartitionTable', 'Partitions'):
        flags = prop(p, 'Partition', 'Flags')
        want = flags | 0x80 if p == o else flags & ~0x80
        if want != flags:
            call(p, 'Partition', 'SetFlags', '(ta{sv})', (want, {}))


def do_label(v, label):
    guard(v)
    back = v.fs != 'ext4' and unmount(v)         # FAT and NTFS can be renamed only while nobody uses them
    try:
        call(obj(v.path), 'Filesystem', 'SetLabel', '(sa{sv})', (label, {}))
    finally:
        if back:
            call(obj(v.path), 'Filesystem', 'Mount', '(a{sv})', ({},))


def do_check(v, repair):
    guard(v)
    o = obj(v.path)
    back = unmount(v)
    try:
        ok = call(o, 'Filesystem', 'Check', '(a{sv})', ({},), '(b)')[0]
        fixed = call(o, 'Filesystem', 'Repair', '(a{sv})', ({},), '(b)')[0] if repair and not ok else False
    finally:
        if back:
            call(o, 'Filesystem', 'Mount', '(a{sv})', ({},))
    return ok, fixed


# ---------------------------------------------------------------- windows
def box(parent, title, rows, extra=(), ok='OK', no='Cancel'):
    """A small Win2K dialog; (dialog, run) where run() is True for OK."""
    d = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    d.set_resizable(False)
    d.get_action_area().set_no_show_all(True)
    d.get_action_area().hide()
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    b = d.get_content_area()
    b.set_spacing(8)
    for m in ('start', 'end', 'top', 'bottom'):
        getattr(b, 'set_margin_' + m)(11)
    if rows:
        b.pack_start(w2kui.grid_rows(rows, col0=105), False, False, 0)
    for w in extra:
        b.pack_start(w, False, False, 0)
    row = Gtk.Box(spacing=6, halign=Gtk.Align.END, margin_top=6)
    b1 = w2kui.button(ok, lambda: d.response(1))
    row.pack_start(b1, False, False, 0)
    row.pack_start(w2kui.button(no, lambda: d.response(0)), False, False, 0)
    b.pack_start(row, False, False, 0)
    b1.set_can_default(True)
    d.set_default(b1)
    d.show_all()
    return d, lambda: d.run() == 1


class FormatRows:
    """Volume label, File system, Allocation unit size, quick format: shared by Format and Create Partition."""

    def __init__(self, label='', none=False):
        self.label = Gtk.Entry(activates_default=True)
        self.label.set_text(label)
        self.fs = w2kui.combo()
        for t, _k in FORMATS + ([('(do not format)', '')] if none else []):
            self.fs.append_text(t)
        self.unit = w2kui.combo()
        self.unit.append_text('Default')
        self.unit.set_active(0)
        self.unit.set_sensitive(False)
        self.quick = Gtk.CheckButton.new_with_mnemonic('_Perform a quick format')
        self.quick.set_active(True)
        self.comp = Gtk.CheckButton.new_with_mnemonic('_Enable file and folder compression')
        self.comp.set_sensitive(False)
        self.fs.connect('changed', self._fs)
        self.fs.set_active(1)
        self.rows = [('_Volume label:', self.label), ('_File system:', self.fs), ('_Allocation unit size:', self.unit)]

    def kind(self):
        return dict(FORMATS).get(self.fs.get_active_text(), '')

    def _fs(self, *_):
        k = self.kind()
        self.label.set_max_length(LABEL_MAX.get(k, 0))
        self.label.set_sensitive(bool(k))
        self.quick.set_sensitive(bool(k))

    def text(self):
        t = self.label.get_text().strip()
        return t.upper() if self.kind() == 'vfat' else t


def name(v):
    return v.volname or '%s %s' % (w2kui.fmt_size(v.size), v.fs_display)


def work(view, v, status, fn, *args):
    """Run fn in the background; the status column says what goes on."""
    v.status = status
    v.busy = True
    view.show_status(v)

    def done(r):
        if isinstance(r, Exception):
            t = error(r)
            if t:
                w2kui.msgbox(view.win, t, TITLE, 'error')
        view.refresh()
    w2kui.bg(fn, done, v, *args)


def format_volume(view, v):
    f = FormatRows(v.label)
    d, run = box(view.win, 'Format %s' % (v.letter + ':' if v.letter else name(v)), f.rows, (f.quick, f.comp))
    ok, k, label, quick = run(), f.kind(), f.text(), f.quick.get_active()
    d.destroy()
    if ok and w2kui.msgbox(view.win, 'Formatting will erase all data on this volume (%s, %s). Back up any data you want to keep before '
                           'formatting. Do you want to continue?' % (name(v), v.path), 'Format', 'warning', ('OK', 'Cancel'), 1) == 0:
        work(view, v, 'Formatting', do_format, k, label, quick)


def delete_partition(view, v):
    if w2kui.msgbox(view.win, 'All data on this partition will be lost (%s, %s). Are you sure you want to delete this partition?'
                    % (name(v), v.path), 'Delete primary partition', 'warning', ('_Yes', '_No'), 1) == 0:
        work(view, v, 'Deleting', do_delete)


def create_partition(view, v):
    most = (v.free_size - MIB) // MIB
    e = Gtk.Entry(activates_default=True)
    e.set_text(str(most))
    f = FormatRows('New Volume', none=True)
    d, run = box(view.win, 'Create Partition', [('Maximum disk space:', '%d MB' % most), ('Minimum disk space:', '8 MB'),
                                                ('_Amount of disk space:', e)] + f.rows, (f.quick,))
    while run():
        t = e.get_text().strip()
        if not t.isdigit() or not 8 <= int(t) <= most:
            w2kui.msgbox(d, 'Type a size between 8 MB and %d MB.' % most, TITLE, 'warning')
            continue
        k, label, quick = f.kind(), f.text(), f.quick.get_active()
        d.destroy()
        if v.blank and w2kui.msgbox(view.win, 'Disk %s has no partition table that Windows knows. A new one is written; whatever is on the disk '
                                    'cannot be read any more. Do you want to continue?' % v.path, TITLE, 'warning', ('OK', 'Cancel'), 1) != 0:
            return
        work(view, v, 'Creating', do_create, int(t) * MIB, k, label, quick)
        return
    d.destroy()


def mark_active(view, v):
    if w2kui.msgbox(view.win, 'The computer starts from the active partition if you start it from this disk. Do you want to make %s the active '
                    'partition?' % name(v), TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
        work(view, v, v.status, do_active)


def check_now(parent, v):
    fix = Gtk.CheckButton.new_with_mnemonic('_Automatically fix file system errors')
    scan = Gtk.CheckButton.new_with_mnemonic('Sca_n for and attempt recovery of bad sectors')
    scan.set_sensitive(False)
    d, run = box(parent, 'Check Disk %s' % (v.letter + ':' if v.letter else name(v)), [], (w2kui.label('Check disk options'), fix, scan), '_Start')
    ok, repair = run(), fix.get_active()
    d.destroy()
    if not ok:
        return
    if not allowed(v):
        w2kui.msgbox(parent, 'The disk check could not be performed because Windows is using this disk. The system volume is checked '
                     'automatically when the computer starts, if that is necessary.', 'Checking Disk', 'info')
        return

    def done(r):
        if isinstance(r, Exception):
            t = error(r)
            if t:
                w2kui.msgbox(parent, t, 'Checking Disk', 'error')
            return
        good, fixed = r
        w2kui.msgbox(parent, 'Disk Check Complete' if good else 'Disk Check Complete\n\nErrors were found and corrected.' if fixed else
                     'Errors were found on this volume.%s' % ('' if repair else '\nStart the check again with "Automatically fix file system errors".'),
                     'Checking Disk', 'info' if good or fixed else 'warning')
    w2kui.bg(do_check, done, v, repair)
