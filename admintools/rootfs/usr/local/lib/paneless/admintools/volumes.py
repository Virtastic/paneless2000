"""Disks, volumes and (display-only) drive letters, plus the Win2K drive Properties sheet."""
import glob
import json
import math
import os
import shutil
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import w2kicons  # noqa: E402
import w2kui  # noqa: E402

FS_NAMES = {'vfat': 'FAT32', 'msdos': 'FAT', 'fat': 'FAT', 'ntfs': 'NTFS', 'ntfs3': 'NTFS',
            'iso9660': 'CDFS', 'udf': 'UDF', 'exfat': 'exFAT'}

EXTENDED = ('0x5', '0xf', '0x85')


class Volume:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def _lsblk():
    out = subprocess.run(['lsblk', '-J', '-b', '-o',
                          'NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,MOUNTPOINTS,FSAVAIL,FSUSED,PARTN,'
                          'PTTYPE,PARTTYPE,RM,TRAN,MODEL,PARTTYPENAME,RO'],
                         capture_output=True, text=True, timeout=20).stdout
    return json.loads(out or '{"blockdevices": []}')['blockdevices']


def _start(name):
    try:
        return int(open('/sys/class/block/%s/start' % name).read()) * 512
    except (OSError, ValueError):
        return 0


def _mount(b):
    mps = [m for m in (b.get('mountpoints') or []) if m]
    if '/' in mps:
        return '/'
    mps = [m for m in mps if not m.startswith('[')]
    return sorted(mps, key=len)[0] if mps else ''


def _has_disc(b):
    """An empty CD drive still reports 1 GB, so ask udev, which asked the drive."""
    if b.get('fstype'):
        return True
    try:
        with open('/sys/class/block/%s/dev' % b['name']) as f, open('/run/udev/data/b' + f.read().strip()) as u:
            return 'E:ID_CDROM_MEDIA=1\n' in u.read()
    except OSError:
        return False


def fs_display(fs, size):
    if not fs:
        return ''
    if fs == 'vfat' and size and size < 512 * 1024 * 1024:
        return 'FAT'
    return FS_NAMES.get(fs, fs.upper())


def scan():
    """Returns (disks for the graphical view, volumes for the list)."""
    devs = [b for b in _lsblk() if b['type'] in ('disk', 'rom')
            and not b['name'].startswith(('zram', 'ram', 'loop'))]
    # Disk 0 is the internal disk: fixed disks first, then removable ones, then CD-ROMs
    devs.sort(key=lambda b: (b['type'] == 'rom', bool(b.get('rm')), b['name']))
    # system / boot partitions
    efi = None
    for b in devs:
        for c in b.get('children') or []:
            m = _mount(c)
            if m in ('/boot/efi', '/efi', '/boot') and c.get('fstype') == 'vfat':
                efi = c['path']
    # drive letters
    letters = {}
    run = {}                                     # the letters that My Computer shows (branding/ keeps them)
    for f in glob.glob('/run/paneless-drives/?'):
        try:
            with open(f) as h:
                run['/dev/' + h.read().strip()] = os.path.basename(f)
        except OSError:
            pass
    nxt = (x for x in 'DEFGHIJKLMNOPQRSTUVWXYZ' if x not in run.values())
    flat = []
    for b in devs:
        if b['type'] == 'disk':
            flat += (b.get('children') or [b])
    for c in flat:
        m = _mount(c)
        if m == '/':
            letters[c['path']] = 'C'
    for c in flat:
        m = _mount(c)
        if m and m != '/' and not m.startswith('/boot') and c['path'] not in letters:
            letters[c['path']] = run.get(c['path']) or next(nxt)
        elif not m and c['path'] in run:             # not opened yet; My Computer shows its letter already
            letters[c['path']] = run[c['path']]
    for b in devs:
        if b['type'] == 'rom':
            letters[b['path']] = run.get(b['path']) or next(nxt)

    disks, vols = [], []
    dn = cn = 0
    for b in devs:
        if b['type'] == 'rom':
            letter = letters.get(b['path'])
            media = _has_disc(b)
            v = None
            parts = []
            if media and b.get('size'):
                v = _vol(b, letter, efi)
                vols.append(v)
                parts.append({'size': b['size'], 'kind': 'primary', 'vol': v, 'bold': True,
                              'lines': [v.volname or '(%s:)' % letter,
                                        '%s %s' % (w2kui.fmt_size(b['size']), v.fs_display),
                                        v.status]})
            disks.append({'title': 'CD-ROM %d' % cn, 'cdrom': True, 'parts': parts,
                          'lines': ['CD-ROM (%s:)' % letter if letter else 'CD-ROM',
                                    w2kui.fmt_size(b['size']) if media and b.get('size') else '',
                                    'Online' if media else 'No Media']})
            cn += 1
            continue
        size = b.get('size') or 0
        children = sorted(b.get('children') or [], key=lambda c: _start(c['name']))
        ext = next((c for c in children if b.get('pttype') == 'dos' and c.get('parttype') in EXTENDED), None)
        if ext:                                  # the extended partition is only the frame around its logical drives
            children.remove(ext)
            e0 = _start(ext['name'])
            e1 = e0 + _sectors(ext['name'])
        parts = []
        pos = 1024 * 1024 if children else 0
        for c in children or [b]:
            st = _start(c['name']) if children else 0
            if children and st - pos > 8 * 1024 * 1024:
                parts += _gap(b, pos, st, (e0, e1) if ext else None)
            if not children and not c.get('fstype') and not _mount(c):
                if size:                         # nothing on this disk yet, or an empty partition table
                    parts.append(_unalloc(size, b, 1024 * 1024, not c.get('pttype')))
                continue
            v = _vol(c, letters.get(c['path']), efi)
            vols.append(v)
            first = v.volname if v.volname else '%s %s' % (w2kui.fmt_size(v.size), v.fs_display)
            lines = [first]
            if v.volname:
                lines.append('%s %s' % (w2kui.fmt_size(v.size), v.fs_display))
            lines.append(v.status)
            inside = bool(ext) and e0 <= st < e1
            parts.append({'size': v.size, 'kind': 'logical' if inside else 'primary', 'ext': inside, 'vol': v,
                          'bold': bool(v.volname), 'lines': lines})
            pos = (st or 0) + (c.get('size') or 0)
        if (children or ext) and size - pos > 8 * 1024 * 1024:
            parts += _gap(b, pos, size, (e0, e1) if ext else None)
        disks.append({'title': 'Disk %d' % dn, 'cdrom': False, 'parts': parts,
                      'lines': ['Removable' if b.get('rm') else 'Basic', w2kui.fmt_size(size) if size else '',
                                'Online' if size else 'No Media']})
        dn += 1
    vols.sort(key=lambda v: (v.letter or '~', v.path))
    return disks, vols


def _sectors(name):
    """Bytes of an extended partition: the kernel shows 1 KB for it, udev has read the real size"""
    try:
        with open('/sys/class/block/%s/dev' % name) as f, open('/run/udev/data/b' + f.read().strip()) as u:
            return next(int(x.split('=')[1]) for x in u if x.startswith('E:ID_PART_ENTRY_SIZE=')) * 512
    except (OSError, ValueError, StopIteration):
        return 0


def _gap(disk, a, b, ext):
    """The room between a and b: Unallocated, and Free Space where it lies inside the extended partition (nothing can be made there from here)"""
    cuts = [(a, b, False)] if not ext else [(a, min(b, ext[0]), False), (max(a, ext[0]), min(b, ext[1]), True), (max(a, ext[1]), b, False)]
    out = []
    for x, y, inside in cuts:
        if y - x > 8 * 1024 * 1024:
            out.append({'size': y - x, 'kind': 'free', 'ext': True, 'vol': None, 'bold': False, 'lines': [w2kui.fmt_size(y - x), 'Free Space']}
                       if inside else _unalloc(y - x, disk, x))
    return out


def _unalloc(n, disk, offset, blank=False):
    """Free space; 'free' is what Create Partition needs."""
    return {'size': n, 'kind': 'unalloc', 'vol': None, 'bold': False,
            'free': Volume(path=disk['path'], size=disk.get('size') or 0, offset=offset, free_size=n, blank=blank, rom=False,
                           volname='', fs_display='', status='Unallocated'),
            'lines': [w2kui.fmt_size(n), 'Unallocated']}


def _vol(c, letter, efi):
    size = c.get('size') or 0
    mount = _mount(c)
    label = c.get('label') or ''
    if letter:
        volname = ('%s  (%s:)' % (label, letter)) if label else '(%s:)' % letter
    else:
        volname = label
    if efi and c['path'] == efi:
        status = 'Healthy (System)'
    elif mount == '/':
        status = 'Healthy (Boot)' if efi else 'Healthy (System)'
    elif c.get('type') == 'rom' and not c.get('fstype'):
        status = 'Online'
    else:
        status = 'Healthy'
    free = c.get('fsavail')
    used = c.get('fsused')
    return Volume(path=c['path'], name=c['name'], letter=letter, label=label, volname=volname,
                  fs=c.get('fstype') or '', fs_display=fs_display(c.get('fstype'), size),
                  size=size, free=int(free) if free is not None and mount else None,
                  used=int(used) if used is not None and mount else None, mount=mount,
                  status=status, removable=bool(c.get('rm')), rom=c.get('type') == 'rom',
                  parttype=c.get('parttypename') or '', pttype=c.get('pttype') or '')


def drive_letters():
    """{mountpoint: letter} for other tools."""
    _d, vols = scan()
    return {v.mount: v.letter for v in vols if v.mount and v.letter}


def open_mount(v):
    if v and v.mount:
        subprocess.Popen(['xdg-open', v.mount], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


class Pie(Gtk.DrawingArea):
    """The Win2K 3-D capacity pie: used = blue, free = magenta."""

    def __init__(self, used_frac):
        super().__init__()
        self.f = max(0.0, min(1.0, used_frac))
        self.set_size_request(120, 72)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cx, rx, ry, depth = W / 2, 54, 26, 10
        cy = 4 + ry
        a1 = -math.pi / 2
        a2 = a1 + 2 * math.pi * self.f
        # sides (lower half only)
        for y in range(depth, 0, -1):
            for (s, e, col) in ((a1, a2, (0, 0, 0.5)), (a2, a1 + 2 * math.pi, (0.5, 0, 0.5))):
                cr.save()
                cr.translate(cx, cy + y)
                cr.scale(rx, ry)
                cr.move_to(0, 0)
                cr.arc(0, 0, 1, s, e)
                cr.close_path()
                cr.restore()
                cr.set_source_rgb(*col)
                cr.fill()
        for (s, e, col) in ((a1, a2, (0, 0, 1)), (a2, a1 + 2 * math.pi, (1, 0, 1))):
            cr.save()
            cr.translate(cx, cy)
            cr.scale(rx, ry)
            cr.move_to(0, 0)
            cr.arc(0, 0, 1, s, e)
            cr.close_path()
            cr.restore()
            cr.set_source_rgb(*col)
            cr.fill_preserve()
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(0.6)
            cr.stroke()
        return False


def _swatch(color):
    d = Gtk.DrawingArea()
    d.set_size_request(14, 14)
    d.set_valign(Gtk.Align.CENTER)

    def draw(w, cr):
        cr.set_source_rgb(0, 0, 0)
        cr.rectangle(0, 0, 14, 14)
        cr.fill()
        cr.set_source_rgb(*color)
        cr.rectangle(1, 1, 12, 12)
        cr.fill()
    d.connect('draw', draw)
    return d


def properties(win, v):
    """The shell's own Properties of the drive, as both consoles open it in Windows; a stick that is not in use yet is put to use first,
    as Explorer does. What cannot be opened as a drive gets the short sheet below."""
    if not v.mount and v.removable and v.fs:
        import diskops
        try:
            v.mount = diskops.call(diskops.obj(v.path), 'Filesystem', 'Mount', '(a{sv})', ({},), '(s)')[0]
        except (OSError, diskops.GLib.Error) as e:
            print('mount:', e, file=sys.stderr)
    if v.mount:
        subprocess.Popen(['paneless-cpl2', 'driveprops', v.mount])
    else:
        VolumeProperties(win, v)


class VolumeProperties(w2kui.PropertySheet):
    def __init__(self, parent, v):
        kind = 'CD Drive' if v.rom else ('Removable Disk' if v.removable else 'Local Disk')
        name = '%s (%s:)' % (v.label or kind, v.letter) if v.letter else (v.label or kind)
        super().__init__(parent, '%s Properties' % name, width=360, height=430)
        p = self.page('General')
        row = Gtk.Box(spacing=12)
        row.pack_start(w2kicons.image('drive-cd' if v.rom else
                                      ('drive-removable' if v.removable else 'drive-hd'), 32),
                       False, False, 0)
        e = Gtk.Entry()
        e.set_text(v.label)
        import diskops
        can = v.fs in diskops.LABEL_MAX and diskops.allowed(v)
        e.set_editable(can)
        if can:
            e.set_max_length(diskops.LABEL_MAX[v.fs])
            e.connect('changed', self.changed)

            def rename():
                try:
                    diskops.do_label(v, e.get_text().strip())
                except (OSError, diskops.GLib.Error) as x:
                    if diskops.error(x):
                        w2kui.msgbox(self, diskops.error(x), 'Disk Management', 'error')
                    return False
            self.on_apply = rename
        row.pack_start(e, True, True, 0)
        p.pack_start(row, False, False, 0)
        p.pack_start(w2kui.hsep(), False, False, 0)
        p.pack_start(w2kui.grid_rows([('Type:', kind), ('File system:', v.fs_display or 'RAW')], col0=90),
                     False, False, 0)
        p.pack_start(w2kui.hsep(), False, False, 0)
        used = v.used if v.used is not None else (v.size - v.free if v.free is not None else 0)
        free = v.free if v.free is not None else 0
        g = Gtk.Grid()
        g.set_column_spacing(10)
        g.set_row_spacing(4)
        for i, (sw, lab, n) in enumerate((((0, 0, 1), 'Used space:', used),
                                          ((1, 0, 1), 'Free space:', free))):
            g.attach(_swatch(sw), 0, i, 1, 1)
            g.attach(Gtk.Label(label=lab, xalign=0), 1, i, 1, 1)
            l = Gtk.Label(label='%s bytes' % w2kui.fmt_int(n), xalign=1)
            l.set_hexpand(True)
            g.attach(l, 2, i, 1, 1)
            g.attach(Gtk.Label(label=w2kui.fmt_size(n), xalign=1), 3, i, 1, 1)
        p.pack_start(g, False, False, 0)
        p.pack_start(w2kui.hsep(), False, False, 0)
        g2 = Gtk.Grid()
        g2.set_column_spacing(10)
        g2.attach(Gtk.Box(), 0, 0, 1, 1)
        g2.attach(Gtk.Label(label='Capacity:', xalign=0), 1, 0, 1, 1)
        l = Gtk.Label(label='%s bytes' % w2kui.fmt_int(v.size), xalign=1)
        l.set_hexpand(True)
        g2.attach(l, 2, 0, 1, 1)
        g2.attach(Gtk.Label(label=w2kui.fmt_size(v.size), xalign=1), 3, 0, 1, 1)
        p.pack_start(g2, False, False, 0)
        row = Gtk.Box(spacing=8)
        row.pack_start(Gtk.Box(), True, True, 0)
        pie_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        pie_box.pack_start(Pie(used / v.size if v.size and (used or free) else 0), False, False, 0)
        pie_box.pack_start(Gtk.Label(label='Drive %s' % v.letter if v.letter else v.name),
                           False, False, 0)
        row.pack_start(pie_box, False, False, 0)
        b = w2kui.button('Disk _Cleanup', width=90)
        b.set_valign(Gtk.Align.CENTER)
        b.set_sensitive(bool(shutil.which('paneless-cleanmgr')) and bool(v.letter))
        b.connect('clicked', lambda *_: subprocess.Popen(['paneless-cleanmgr', '/d', '%s:' % v.letter]))
        row.pack_start(b, True, False, 0)
        p.pack_start(row, False, False, 4)
        for t in ('Compress drive to save disk space',
                  'Allow Indexing Service to index this disk for fast file searching'):
            c = Gtk.CheckButton.new_with_label(t)
            c.set_sensitive(False)
            p.pack_start(c, False, False, 0)
        t = self.page('Tools')
        for title, text, btn, cmd in (
                ('Error-checking', 'This option will check the volume for errors.',
                 '_Check Now...', lambda: diskops.check_now(self, v)),
                ('Backup', 'This option will back up files on the volume.', '_Backup Now...',
                 ['paneless-ntbackup', '--tab', 'backup']),
                ('Defragmentation', 'This option will defragment files on the volume.',
                 '_Defragment Now...', ['paneless-dfrg'])):
            bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            bx.pack_start(w2kui.label(text), False, False, 0)
            b = w2kui.button(btn, width=100)
            b.set_halign(Gtk.Align.END)
            b.set_sensitive(callable(cmd) or bool(cmd and shutil.which(cmd[0])))
            if callable(cmd):
                b.set_sensitive(v.fs in diskops.LABEL_MAX)
                b.connect('clicked', lambda _b, cmd=cmd: cmd())
            elif cmd:
                b.connect('clicked', lambda _b, cmd=cmd: subprocess.Popen(cmd))
            bx.pack_start(b, False, False, 0)
            t.pack_start(w2kui.groupbox(title, bx), False, False, 2)
        self.show_all()
