"""Properties of a drive (shell32.dll, dialogs 1080 and 1081, and the Hardware page of devmgr.dll): what the drive really is.

  paneless-cpl2 driveprops [FOLDER] [PAGE]          any folder on the drive; / is always C:

The label is written by UDisks, Check Now is Disk Management's check, Sharing and Security are those of a folder."""
import math
import os
import subprocess
import sys
import threading
from types import SimpleNamespace

from cplbase import Gtk, GLib, cpl, dry_spawn, message, pick_tab, sunken
import paneless_policy
import w2kdlg
from aclui import names_view
from w2kdlg import DlgPage, add_page, fit_sheet

sys.path.append('/usr/local/lib/paneless/admintools')
import diskops  # noqa: E402

BLUE, BLUE_D = (0, 0, 1), (0, 0, 0.5)
MAGENTA, MAGENTA_D = (1, 0, 1), (0.5, 0, 0.5)
# what the disk really is (user, 2026-12-29): a Linux file system keeps its own name in capitals, EXT4
FSNAMES = {"ntfs": "NTFS", "ntfs3": "NTFS", "fuseblk": "NTFS", "vfat": "FAT32", "exfat": "exFAT", "iso9660": "CDFS", "udf": "UDF",
           "overlay": "CDFS"}                                 # overlay: started from the disc, as VOL and CHKDSK say it
PLAIN = ("vfat", "exfat", "iso9660", "udf")                    # keep no owners, so no quota and no ticks for a whole drive
E, I, W = Gtk.MessageType.ERROR, Gtk.MessageType.INFO, Gtk.MessageType.WARNING
LIVE = ('ext2', 'ext3', 'ext4', 'btrfs')                      # their label can be changed while they are in use


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def drive_info(path):
    """-> dict(name, letter, type, fs, icon, mountpoint, device)"""
    mnt = run("findmnt", "-n", "-o", "TARGET", "--target", path) or "/"
    src = run("findmnt", "-n", "-o", "SOURCE", "--target", path)
    fstype = run("findmnt", "-n", "-o", "FSTYPE", "--target", path)
    props = {}
    if src.startswith("/dev/"):
        for line in run("udevadm", "info", "-q", "property", "-n", src).splitlines():
            k, _, v = line.partition("=")
            props[k] = v
    fstype = props.get("ID_FS_TYPE") or fstype                    # what is on the disk (NTFS is mounted as fuseblk or ntfs3)
    fat = fstype == "vfat" and props.get("ID_FS_VERSION") in ("FAT12", "FAT16")
    letter = "C" if mnt == "/" else props.get("PANELESS_DRIVE_LETTER", "")
    kind = props.get("PANELESS_DRIVE_KIND", "Local Disk")
    label = run("lsblk", "-dno", "LABEL", src) if src.startswith("/dev/") else ""
    icon = props.get("UDISKS_ICON_NAME") or ("drive-optical" if kind == "Compact Disc" else
                                             "drive-removable-media" if kind == "Removable Disk" else
                                             "drive-harddisk")
    name = (label if mnt != "/" else "") or kind
    return dict(name=name, letter=letter, kind=kind, label=label, fs="FAT" if fat else FSNAMES.get(fstype, fstype.upper()), fstype=fstype,
                icon=icon, mountpoint=mnt, device=src, model=props.get("ID_MODEL", "").replace("_", " "),
                bus=props.get("ID_BUS", ""))


class Pie(Gtk.DrawingArea):
    """Win2K's tilted disk: blue used slice, magenta free, darker rim."""

    def __init__(self, used_frac):
        super().__init__()
        self.f = max(0.0, min(1.0, used_frac))
        self.set_size_request(120, 64)
        self.connect("draw", self.draw)

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        rx, ry, depth = 54, 22, 10
        cx, cy = W / 2, (H - depth) / 2
        # Win2K starts the used slice at 3 o'clock and sweeps counter-clockwise (on screen)
        a_used = 2 * math.pi * self.f

        def ell(cr, t):
            return cx + rx * math.cos(t), cy - ry * math.sin(t)

        # rim (front half only is visible): dark magenta, with dark blue where the used slice wraps
        steps = 120
        for i in range(steps):
            t0 = math.pi + math.pi * i / steps
            t1 = math.pi + math.pi * (i + 1) / steps
            tm = (t0 + t1) / 2
            used = (tm % (2 * math.pi)) <= a_used
            cr.set_source_rgb(*(BLUE_D if used else MAGENTA_D))
            x0, y0 = ell(cr, t0)
            x1, y1 = ell(cr, t1)
            cr.move_to(x0, y0)
            cr.line_to(x1, y1)
            cr.line_to(x1, y1 + depth)
            cr.line_to(x0, y0 + depth)
            cr.close_path()
            cr.fill()
        # top face
        for (start, end, col) in ((0, a_used, BLUE), (a_used, 2 * math.pi, MAGENTA)):
            if end - start <= 1e-6:
                continue
            cr.save()
            cr.translate(cx, cy)
            cr.scale(rx, ry)
            cr.move_to(0, 0)
            cr.arc_negative(0, 0, 1, -start, -end)
            cr.close_path()
            cr.restore()
            cr.set_source_rgb(*col)
            cr.fill()
        # black outline like the GDI original
        cr.set_line_width(1)
        cr.set_source_rgb(0, 0, 0)
        cr.save(); cr.translate(cx, cy); cr.scale(rx, ry); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore(); cr.stroke()
        cr.move_to(cx - rx, cy); cr.line_to(cx - rx, cy + depth)
        cr.move_to(cx + rx, cy); cr.line_to(cx + rx, cy + depth)
        cr.stroke()
        cr.save(); cr.translate(cx, cy + depth); cr.scale(rx, ry); cr.arc(0, 0, 1, 0, math.pi); cr.restore(); cr.stroke()
        for t in (0, a_used):
            if 0 < self.f < 1:
                x, y = ell(cr, t)
                cr.move_to(cx, cy); cr.line_to(x, y); cr.stroke()
                if math.pi < (t % (2 * math.pi)) < 2 * math.pi:
                    cr.move_to(x, y); cr.line_to(x, y + depth); cr.stroke()
        return False


def size(n):
    for unit, name in ((1 << 40, 'TB'), (1 << 30, 'GB'), (1 << 20, 'MB'), (1 << 10, 'KB')):
        if n >= unit:
            return '%s %s' % (('%.3g' if n / unit < 1000 else '%.0f') % (n / unit), name)
    return '%d bytes' % n


def box(rgb):
    da = Gtk.DrawingArea()

    def draw(_w, cr):
        w, h = da.get_allocated_width(), da.get_allocated_height()
        cr.set_source_rgb(0, 0, 0); cr.rectangle(0, 0, w, h); cr.fill()
        cr.set_source_rgb(*rgb); cr.rectangle(1, 1, w - 2, h - 2); cr.fill()
    da.connect('draw', draw)
    return da


def disks():
    """[(name, type, manufacturer, location, status)] of the real drives, from the system itself"""
    out = []
    for line in run('lsblk', '-dnP', '-o', 'NAME,MODEL,VENDOR,TYPE,TRAN,SIZE').splitlines():
        d = dict(x.split('=', 1) for x in __import__('shlex').split(line))
        if d['TYPE'] not in ('disk', 'rom') or d['NAME'].startswith(('zram', 'loop', 'ram')):
            continue
        try:
            with open('/sys/block/%s/device/state' % d['NAME']) as f:
                state = f.read().strip()
        except OSError:
            state = ''
        good = state in ('', 'running', 'live')
        out.append((d['MODEL'].strip().replace('_', ' ') or 'Disk drive', 'Disk drives' if d['TYPE'] == 'disk' else 'DVD/CD-ROM drives',
                    d['VENDOR'].strip() if d['VENDOR'].strip() not in ('', 'ATA') else '(Standard disk drives)' if d['TYPE'] == 'disk' else
                    '(Standard CD-ROM drives)', {'usb': 'on USB Mass Storage Device', 'nvme': 'on PCI Express bus', 'mmc': 'on SD/MMC bus'}.get(
                        d['TRAN'], '%s bus' % d['TRAN'].upper() if d['TRAN'] else 'Unknown'),
                    'This device is working properly.' if good else 'This device is not present, is not working properly, or does not '
                    'have all its drivers installed. (Code 24)', d['NAME']))      # Device Manager's own sentence
    return out


class Hardware(Gtk.Fixed):
    """All disk drives (devmgr.dll's page, which has no template of its own)"""

    def __init__(self, sheet, info):
        super().__init__()
        self.rows = disks()
        store = Gtk.ListStore(str, object, str, str)
        for n, t, *_ in self.rows:
            store.append([n, Gtk.IconTheme.get_default().load_surface('drive-optical' if t.startswith('DVD') else 'drive-harddisk', 16, 1, None, 0), n, t])
        self.tv = names_view(store, [('Name', 190), ('Type', 120)])
        self.lab = [cpl.label('') for _ in range(3)]
        g = w2kdlg.GroupBox('Device Properties')
        find, props = cpl.button('_Troubleshoot...', lambda: dry_spawn(['paneless-cpl', 'devmgr'])), cpl.button('P_roperties', lambda: dry_spawn(['paneless-cpl', 'devmgr']))
        find.set_sensitive(False)
        for w, r in ((cpl.label('All disk drives:'), (7, 7, 100, 8)), (sunken(self.tv), (7, 18, 213, 76)), (g, (7, 100, 213, 78)),
                     (self.lab[0], (14, 113, 200, 8)), (self.lab[1], (14, 125, 200, 8)), (self.lab[2], (14, 137, 200, 17)),
                     (find, (89, 158, 62, 14)), (props, (155, 158, 60, 14))):
            x, y, ww, h = w2kdlg.rect(*r)
            w.set_size_request(ww, h)
            self.put(w, x, y)
        self.tv.get_selection().connect('changed', self.show_one)
        mine = info['device'] and diskops.disk_of(info['device']) if info['device'].startswith('/dev/') else ''
        at = next((n for n, r in enumerate(self.rows) if r[5] == mine), 0)
        if self.rows:
            self.tv.get_selection().select_path(at)

    def show_one(self, *_):
        m, it = self.tv.get_selection().get_selected()
        r = self.rows[m.get_path(it)[0]] if it else ('',) * 6
        for w, k, v in zip(self.lab, ('Manufacturer', 'Location', 'Device status'), r[2:5]):
            w.set_text('%s: %s' % (k, v))


def at_start(d, where):
    """One full check at the next start, with the administrator's password -> the helper's exit code"""
    got, loop = [], GLib.MainLoop()
    d.set_sensitive(False)
    threading.Thread(target=lambda: (got.append(subprocess.run(['pkexec', '/usr/local/libexec/paneless-admintools-helper', 'disk-check', where, 'on'],
                                                               capture_output=True).returncode), GLib.idle_add(loop.quit)), daemon=True).start()
    loop.run()
    d.set_sensitive(True)
    return got[0]


def check_disk(parent, info, v):
    """Check Disk (shell32 dialog 28800)"""
    d = w2kdlg.dialog(parent, 'shell32', '28800', title='Check Disk %s' % (info['letter'] + ':\\' if info['letter'] else info['name']))
    p = d.page
    p.sensitive(28802, False)                                    # no search for bad sectors: UDisks has none
    d.show_all()
    p.outer[28803].hide()
    while d.run() == Gtk.ResponseType.OK:
        if v is None or not diskops.allowed(v):
            q = Gtk.MessageDialog(transient_for=d, modal=True, message_type=W, buttons=Gtk.ButtonsType.YES_NO, title='Checking Disk',
                                  text='The disk check could not be performed because exclusive\naccess to the drive could not be obtained. Do you want\n'
                                       'to schedule this disk check to occur the next time you\nrestart the computer?')
            q.set_default_response(Gtk.ResponseType.YES)
            a = q.run()
            q.destroy()
            if a == Gtk.ResponseType.YES:
                rc = at_start(d, info['mountpoint'])
                if rc not in (0, 126, 127):
                    message(d, 'Windows was unable to complete the disk check.', E, 'Checking Disk')
            break
        got, loop, repair = [], GLib.MainLoop(), p.check(28801)
        p.text(28808, 'Checking...')
        p.outer[28803].show()
        for i in (1, 2, 28801):
            p.sensitive(i, False)
        pulse = GLib.timeout_add(120, lambda: p.w[28803].pulse() or True)

        def work():
            try:
                got.append(diskops.do_check(v, repair))
            except Exception as e:
                got.append(e)
            GLib.idle_add(loop.quit)
        threading.Thread(target=work, daemon=True).start()
        loop.run()
        GLib.source_remove(pulse)
        for i in (1, 2, 28801):
            p.sensitive(i, True)
        p.outer[28803].hide()
        p.text(28808, '')
        r = got[0]
        if isinstance(r, Exception):
            if diskops.error(r):
                message(d, diskops.error(r), E, 'Checking Disk')
            continue
        good, fixed = r
        message(d, 'Disk Check Complete' if good else 'Disk Check Complete\n\nErrors were found and corrected.' if fixed else
                'Errors were found on this volume.%s' % ('' if repair else '\nStart the check again with "Automatically fix file system errors".'),
                I if good or fixed else W, 'Checking Disk')
        break
    d.destroy()


def volume(i):
    if not i['device'].startswith('/dev/'):
        return None
    try:
        return SimpleNamespace(path=i['device'], size=diskops.size_of(i['device']), rom=os.path.basename(i['device']).startswith('sr'),
                               fs=i['fstype'], letter=i['letter'])
    except OSError:
        return None


def can_label(i, v):
    return v is not None and not v.rom and (i['fstype'] in LIVE or i['fstype'] in diskops.LABEL_MAX and diskops.allowed(v))


def set_label(i, v, new):
    if i['fstype'] not in LIVE:
        diskops.do_label(v, new)
        return
    with open('/etc/fstab') as f:                                # a drive that is found by its label at startup keeps it
        if i['label'] and any(x.startswith(('LABEL=' + i['label'], '/dev/disk/by-label/' + i['label'])) for x in f):
            raise OSError('Windows finds this drive by its label when it starts. The label was not changed.')
    diskops.call(diskops.obj(v.path), 'Filesystem', 'SetLabel', '(sa{sv})', (new, {}))


def rename(path, new):
    """Rename of a drive in My Computer: paneless-cpl2 drivelabel FOLDER LABEL"""
    i = drive_info(os.path.realpath(path))
    v = volume(i)
    most = diskops.LABEL_MAX.get(i['fstype'], 32)
    why = 'The label of this drive cannot be changed.' if not can_label(i, v) else \
        'The label is too long. It can have %d characters on this drive.' % most if len(new) > most else ''
    if not why:
        try:
            set_label(i, v, new)
        except (GLib.Error, OSError) as e:
            why = diskops.error(e)
    if why:
        message(None, why, E, 'Error Renaming File or Folder')
    sys.exit(0)


class DriveProperties(cpl.Sheet):
    def __init__(self, path='/', tab='', *_):
        if path.startswith('file://'):
            from urllib.parse import unquote, urlparse
            path = unquote(urlparse(path).path)
        self.info = i = drive_info(os.path.realpath(path))
        name = '%s (%s:)' % (i['name'], i['letter']) if i['letter'] else i['name']
        super().__init__('%s Properties' % name, i['icon'], apply_cb=self.save)
        self.v, self.extra = volume(i), []
        self.general()
        self.tools()
        if not paneless_policy.on('NoHardwareTab'):
            self.notebook.append_page(Hardware(self, i), Gtk.Label(label='Hardware'))
        self.folder_pages()
        fit_sheet(self, w2kdlg.mx(227))
        self.show_all()
        for p in self.extra:
            if hasattr(p, 'show_share'):
                p.show_share()
        pick_tab(self, tab)

    def general(self):
        i = self.info
        st = os.statvfs(i['mountpoint'])
        total, free = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize
        used = total - st.f_bfree * st.f_frsize
        if '/usr/lib/paneless' not in sys.path:
            sys.path.append('/usr/lib/paneless')
        import diskquota
        if diskquota.mine(i['mountpoint']):                  # with a quota limit a user sees his own share of the drive
            total, free = diskquota.space(i['mountpoint'], total, free)
            used = total - free
        pie = Pie(used / total if total else 0)
        p = self.gen = DlgPage('shell32', '1080', custom={14403: lambda _c: box(BLUE), 14404: lambda _c: box(MAGENTA), 14411: lambda _c: pie})
        img = p.w[14400]
        img.set_from_icon_name(i['icon'], Gtk.IconSize.DND)
        img.set_pixel_size(32)
        self.label = i['label']
        p.text(14401, self.label)
        p.w[14401].set_max_length(diskops.LABEL_MAX.get(i['fstype'], 32))
        p.sensitive(14401, can_label(i, self.v))
        p.w[14401].connect('changed', self.changed)
        p.text(14402, i['kind'])
        p.text(14427, i['fs'])
        for (a, b), n in (((14406, 14405), used), ((14407, 14408), free), ((14409, 14410), total)):
            p.text(a, '{:,} bytes'.format(n))
            p.text(b, size(n))
        p.text(14412, 'Drive %s' % i['letter'] if i['letter'] else i['name'])
        if self.v is not None and self.v.rom:
            p.hide(14428)
        else:
            p.click(14428, lambda: dry_spawn(['paneless-cleanmgr', i['letter'] or 'C']))
        for n in (13105, 13158):                             # neither can be switched for a whole drive here
            p.hide(n) if i['fstype'] in PLAIN else p.sensitive(n, False)
        p.check(13158, os.path.exists('/usr/bin/plocate') or os.path.exists('/usr/bin/locate'))
        add_page(self, p)

    def tools(self):
        p = DlgPage('shell32', '1081')
        if self.v is not None and self.v.rom:
            return
        p.click(14416, lambda: check_disk(self, self.info, self.v))
        p.click(14418, lambda: dry_spawn(['paneless-ntbackup']))
        p.click(14420, lambda: dry_spawn(['paneless-dfrg']))
        add_page(self, p)

    def folder_pages(self):
        import security
        import sharing
        i = self.info
        if sharing.installed():
            self.extra.append(add_page(self, sharing.SharingPage(i['mountpoint'], i['letter'] or i['name'], self.changed)))
        if security.possible(i['mountpoint']):
            self.extra.append(add_page(self, security.SecurityPage(i['mountpoint'], True, self.changed)))
        import quota
        if i['fstype'] not in PLAIN and quota.Q.administrator(os.getuid()):       # as in the original only administrators have this page
            self.extra.append(add_page(self, quota.QuotaPage(self, i, self.changed)))

    # ---- OK / Apply
    def on_apply(self):
        if self.save():
            self.apply.set_sensitive(False)
            return True

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()

    def save(self):
        new = self.gen.text(14401).strip()
        if new != self.label:
            try:
                set_label(dict(self.info, label=self.label), self.v, new)
            except (GLib.Error, OSError) as e:
                if diskops.error(e):
                    message(self, diskops.error(e), E)
                return False
            self.label = new
        return all(p.apply() for p in self.extra)
