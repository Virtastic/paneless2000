"""Device Manager: the pages Power and Advanced of USB hubs and controllers (usbui.dll), Power Management (devmgr.dll),
and the report that View > Print puts on paper. The numbers come from sysfs."""
import datetime
import glob
import os
import re

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import devices  # noqa: E402
import privileged  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

WAKE_BUSES = ('usb', 'pci', 'serio')         # what paneless-admintools-helper device-wake takes


def rd(*p):
    try:
        with open(os.path.join(*p), errors='replace') as f:
            return f.read().strip()
    except OSError:
        return ''


def num(s, base=10):
    m = re.match(r'[0-9a-fA-F]+' if base == 16 else r'\d+', s.strip())
    return int(m.group(0), base) if m else 0


# ---------------------------------------------------------------- USB
def is_hub(path):
    return bool(rd(path, 'idVendor')) and rd(path, 'bDeviceClass') == '09'


def usb_children(hub):
    """The devices in the ports of a hub"""
    base = os.path.basename(hub)
    pat = '%s-*' % base[3:] if base.startswith('usb') else base + '.*'
    return [p for p in sorted(glob.glob(os.path.join(hub, pat))) if ':' not in os.path.basename(p) and rd(p, 'idVendor')]


def usb_name(path, devs):
    """The name Device Manager itself shows for a USB device"""
    mine = [d for d in devs if d.syspath and (d.syspath == path or d.syspath.startswith(path + '/') and
                                              os.path.dirname(d.syspath) == path)]
    best = [d for d in mine if d.syspath == path] or mine
    return (best[0].name, best[0].icon) if best else (rd(path, 'product') or 'Unknown USB Device', 'dev-usb')


def hub_power(hub):
    """(self powered, mA per port, ports, [(device, mA)])"""
    own = bool(num(rd(hub, 'bmAttributes'), 16) & 0x40)
    fast = float(rd(hub, 'speed') or 0) >= 5000
    unit = (900 if own else 150) if fast else (500 if own else 100)
    return own, unit, num(rd(hub, 'maxchild')), [(c, num(rd(c, 'bMaxPower'))) for c in usb_children(hub)]


def periodic(path):
    """Share of the bus time one device has reserved, in percent: its interrupt and isochronous endpoints of the settings in
    use, by the formulas of the USB specification (5.11.3)."""
    speed, share = float(rd(path, 'speed') or 12), 0.0
    for ep in glob.glob(os.path.join(path, '*:*', 'ep_*')):
        kind = rd(ep, 'type')
        if kind not in ('Interrupt', 'Isoc') or not os.path.exists(os.path.join(os.path.dirname(ep), 'driver')):
            continue
        raw = num(rd(ep, 'wMaxPacketSize'), 16)
        size, extra = raw & 0x7ff, 1 + (raw >> 11 & 3)
        m = re.match(r'(\d+)(us|ms)', rd(ep, 'interval'))
        us = int(m.group(1)) * (1000 if m.group(2) == 'ms' else 1) if m else 1000
        inside, iso = rd(ep, 'direction') == 'in', kind == 'Isoc'
        if speed >= 5000:
            t = size * extra * 8 / (speed * 0.8)
        elif speed >= 480:
            t = extra * ((38 if iso else 55) * 8 * 2.083 + 2.083 * int(3.167 + 7 * 8 * size / 6) + 5) / 1000
        elif speed >= 12:
            t = (((7268 if inside else 6265) if iso else 9107) + 83.54 * int(3.167 + 7 * 8 * size / 6) + 5) / 1000
        else:
            t = ((64060 if inside else 64107) + (676.67 if inside else 667) * int(3.167 + 7 * 8 * size / 6) + 5) / 1000
        share += 100.0 * t / max(us, 125 if speed >= 480 else 1000)
    return share


def controller_use(pci):
    """[(name, icon, percent)] of all devices behind a controller that reserve bus time; None if it is no USB controller"""
    hubs = sorted(glob.glob(os.path.join(pci, 'usb[0-9]*')))
    if not hubs:
        return None
    devs, out = devices.scan(), []

    def walk(hub):
        for c in usb_children(hub):
            p = periodic(c)
            if p > 0:
                out.append((*usb_name(c, devs), p))
            walk(c)
    for h in hubs:
        walk(h)
    # what the specification keeps for control transfers and nobody else can have
    kept = 20 if any(float(rd(h, 'speed') or 0) >= 480 for h in hubs) else 10
    return [('System reserved', 'dev-usb', kept)] + out


class Rows(Gtk.ListStore):
    """A list with pictures and columns in the frame of a template"""
    def __init__(self, tv, titles):
        super().__init__(object, *[str] * len(titles))
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_model(self)
        tv.set_headers_visible(True)
        for i, (t, w) in enumerate(titles):
            c, r = Gtk.TreeViewColumn(t), Gtk.CellRendererText()
            if i == 0:
                pb = Gtk.CellRendererPixbuf()
                c.pack_start(pb, False)
                w2kui.surface_attr(c, pb, 0)
            c.pack_start(r, True)
            c.add_attribute(r, 'text', i + 1)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            tv.append_column(c)


def add_usb_pages(sheet, d):
    """Power for a hub, Advanced for a controller"""
    import tpl
    if not d.syspath:
        return
    if is_hub(d.syspath):
        p = tpl.page(sheet, 'usbui', 131)
        sheet.nb.reorder_child(p, 1)                # behind General, as in Windows
        rows = Rows(p.w[1001], (('Device Description', 240), ('Power Required', 120)))

        def fill(*_):
            own, unit, ports, kids = hub_power(d.syspath)
            p.text(1009, 'The hub is self powered.' if own else 'The hub is bus powered.')
            p.text(1007, 'Total power available:  %d mA per port.' % unit)
            rows.clear()
            devs = devices.scan()
            for c, ma in kids:
                n, i = usb_name(c, devs)
                rows.append([w2kicons.surface(i), n, '%d mA' % ma])
            if ports > len(kids):
                rows.append([w2kicons.surface('dev-usb'), '%d port(s) available.' % (ports - len(kids)), ''])
        p.click(1004, fill)
        fill()
    elif glob.glob(os.path.join(d.syspath, 'usb[0-9]*')):
        bar = Gtk.DrawingArea()
        p = tpl.page(sheet, 'usbui', 130, custom={1000: lambda _c: bar})
        sheet.nb.reorder_child(p, 1)                # behind General, as in Windows
        p.text(1027, 'Each USB controller has a fixed amount of bandwidth, which all attached devices must share. This page displays the '
                     'bandwidth distribution among all bandwidth consuming devices attached to this controller.')
        p.text(1028, 'By selecting a device from the list, the corresponding section will be selected in the Bandwidth indicator bar, which '
                     'gives a visual representation of bandwidth consumption.')
        p.sensitive(1034, False)                    # there is no box about USB errors that could be turned off
        tv, use = p.w[1001], []
        rows = Rows(tv, (('Device Description', 215), ('Bandwidth consumed', 115)))

        def fill(*_):
            use[:] = controller_use(d.syspath) or []
            rows.clear()
            for n, i, pc in use:
                rows.append([w2kicons.surface(i), n, '%d%%' % max(1, round(pc))])
            bar.queue_draw()

        def draw(w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height()
            _m, it = tv.get_selection().get_selected()
            at = rows.get_path(it)[0] if it is not None else -1
            cr.set_antialias(1)
            for (x, y, ww, h), c in (((0, 0, W, H), (1, 1, 1)), ((0, 0, W - 1, H - 1), (.502, .502, .502)), ((1, 1, W - 2, H - 2), (1, 1, 1))):
                cr.set_source_rgb(*c)
                cr.rectangle(x, y, ww, h)
                cr.fill()
            x = 1
            for i, (_n, _i, pc) in enumerate(use):
                ww = max(2, round((W - 2) * min(pc, 100) / 100))
                Gdk.cairo_set_source_rgba(cr, Gdk.RGBA(0.039, 0.141, 0.416, 1) if i == at else Gdk.RGBA(0.502, 0.502, 0.502, 1))
                cr.rectangle(x, 1, min(ww, W - 2 - x), H - 2)
                cr.fill()
                x += ww
                cr.set_source_rgb(1, 1, 1)
                cr.rectangle(x - 1, 1, 1, H - 2)
                cr.fill()
            return True
        bar.connect('draw', draw)
        tv.get_selection().connect('changed', lambda *_: bar.queue_draw())
        p.click(1004, fill)
        fill()


# ---------------------------------------------------------------- Power Management
def wake_path(d):
    """The device in sysfs whose wake-up switch belongs to `d`: itself, or the USB device its function is part of"""
    p = d.syspath
    for _i in range(3):
        if not p or not p.startswith('/sys/devices/'):
            return None
        if os.path.exists(os.path.join(p, 'power/wakeup')):
            bus = os.path.basename(os.path.realpath(os.path.join(p, 'subsystem')))
            return p if rd(p, 'power/wakeup') and bus in WAKE_BUSES else None
        p = os.path.dirname(p)
    return None


def add_power_page(sheet, d):
    """Power Management, for devices that can wake the computer; returns what Apply has to do"""
    import tpl
    p0 = wake_path(d)
    if not p0:
        return None
    p = tpl.page(sheet, 'devmgr', 330)
    tpl.icon(p, 331, w2kicons.surface(d.icon, 32, d.overlay))
    p.text(332, d.name)
    p.check(333, rd(p0, 'power/wakeup') == 'enabled')
    # the kernel and the power settings decide this one; shown as it is
    p.check(338, rd(p0, 'power/control') == 'auto')
    p.sensitive(338, False)
    p.w[333].connect('toggled', sheet.changed)

    def apply():
        want = p.check(333)
        if want == (rd(p0, 'power/wakeup') == 'enabled'):
            return True
        ok, err = privileged.run('device-wake', p0, 'on' if want else 'off')
        if not ok:
            if err:
                w2kui.msgbox(sheet, err, d.name, 'error')
            p.check(333, rd(p0, 'power/wakeup') == 'enabled')
        return ok
    return apply


# ---------------------------------------------------------------- View > Print
STARS = '******************** %s ********************'
KINDS = (('IRQ', 'IRQ SUMMARY', 'IRQ Usage Summary:'), ('DMA', 'DMA USAGE SUMMARY', 'DMA Usage Summary:'),
         ('Memory Range', 'MEMORY SUMMARY', 'Memory Usage Summary:'), ('I/O Range', 'IO PORT SUMMARY', 'I/O Ports Usage Summary:'))


def _pad(kind, s):
    if kind in ('IRQ', 'DMA'):
        return '[%08d]' % num(s)
    a, _, b = s.partition('-')
    return '[%s - %s]' % (a.rjust(8, '0'), b.rjust(8, '0'))


def summary(devs):
    import snap_sysinfo
    info = dict(r[:2] for r in snap_sysinfo.summary())
    now = GLib.get_real_name()
    out = [STARS % 'SYSTEM SUMMARY', '', 'Windows Version: Windows 2000 (Build 2195)', 'Computer Name: ' + w2kui.computer_name(),
           'System BIOS Version: ' + info.get('BIOS Version', ''), 'Machine Type: ' + info.get('System Type', ''),
           'Processor Type: ' + info.get('Processor', ''), 'Number of Processors: %d' % (os.cpu_count() or 1),
           'Physical Memory: ' + info.get('Total Physical Memory', ''), 'Registered Owner: ' + (now if now != 'Unknown' else GLib.get_user_name()), '',
           STARS % 'DISK DRIVE INFO', '']
    import shutil
    import volumes
    for v in volumes.scan()[1]:
        mp = v.mount
        if not mp or not v.letter or not os.path.isdir(mp):
            continue
        u = shutil.disk_usage(mp)
        out += ['Drive %s:' % v.letter, '    Type: ' + ('CD-ROM drive' if v.rom else 'Removable disk drive' if v.removable else 'Fixed disk drive'), '    Total Space: %s bytes' % w2kui.fmt_int(u.total),
                '    Free Space: %s bytes' % w2kui.fmt_int(u.free), '']
    for kind, head, usage in KINDS:
        rows = sorted(((s, d.name) for d in devs for t, s in d.resources if t == kind), key=lambda r: num(r[0], 10 if kind in ('IRQ', 'DMA') else 16))
        out += [STARS % head, '', usage] + ['    %s  %s' % (_pad(kind, s), n) for s, n in rows] + ['']
    return out


def shown(path):
    """The path as Explorer shows it"""
    import sys
    if '/usr/lib/paneless-explorer' not in sys.path:
        sys.path.append('/usr/lib/paneless-explorer')
    try:
        import shellns
        return shellns.to_win(path) or path
    except Exception:
        return path


def device(d):
    out = [STARS % 'SYSTEM DEVICE', '', 'Class: ' + d.display_class, 'Device: ' + d.name]
    if d.status == 'disabled':
        out.append('*DISABLED DEVICE*')
    out.append('Resource:')
    out += ['    %s: %s' % ({'I/O Range': 'IO', 'Memory Range': 'MEM'}.get(t, t), _pad(t, s)) for t, s in d.resources] or ['    No resources used.']
    out.append('Device Drivers:')
    m = devices.modinfo(d.module or d.driver) if d.module or d.driver else None
    for f in m['files'] if m else ():
        out.append('    ' + shown(f))
        try:
            out.append('        File size: %d bytes' % os.path.getsize(f))
        except OSError:
            out.append('        Driver file may be missing')
        out += ['        File version: ' + m['version'], '        Manufacturer: ' + m['provider'], '        Copyright: ' + (m.get('license') or 'Not available')]
    if not m:
        out.append('    No drivers are installed for this device.')
    return out + ['']


def report(kind, devs, chosen):
    """'summary' = System summary, 'selected' = the class or device that is selected, 'all' = every device and the summary"""
    now = datetime.datetime.now().strftime('%m/%d/%Y %I:%M:%S %p')
    out = ['System Resource Report    ' + now, '']
    if kind != 'selected':
        out += summary(devs)
    if kind == 'selected':
        mine = [chosen] if isinstance(chosen, devices.Device) else [d for d in devs if chosen and d.display_class == chosen[1]]
        if not isinstance(chosen, devices.Device) and chosen:
            out += [STARS % 'SYSTEM DEVICE CLASS', '', 'Class: ' + chosen[1], '']
    else:
        mine = sorted(devs, key=lambda d: (d.display_class.lower(), d.name.lower())) if kind == 'all' else []
    for d in mine:
        out += device(d)
    return '\n'.join(out)


def print_report(win, devs, chosen):
    """Print. Windows asks for a "Report type" where the common dialog has its page range: All = "All devices and system summary",
    Selection = "Selected class or device", or "System summary" when the computer itself is selected."""
    import mmcprint
    mmcprint.print_text(win, 'Device Manager', lambda: report('all', devs, None), lambda: report('selected' if chosen else 'summary', devs, chosen))
