"""Power Options Properties (powercfg.cpl): Power Schemes, Alarms and Power Meter (with a battery), Advanced, Hibernate (greyed),
APM, UPS. Backend: xfce4-power-manager xfconf channel; schemes: tray/powerschemes.py, alarms: tray/alarms.py (ment2k-tray warns)."""
import json
import os
import shutil
import sys

from gi.repository import Gio
from cplbase import (Gtk, Gdk, GLib, GdkPixbuf, Sheet, DRY, xset, xint, xbool, xfq, message, log, pick_tab, dry_spawn, pixbuf, scale_factor, edge, fill,
                     FACE, SHADOW, DKSHADOW, HILIGHT, TEXT)
import w2kdlg
from w2kdlg import DlgPage, add_page, dialog, fit_sheet, S
sys.path.append('/usr/local/lib/ment2k/tray')
import alarms  # noqa: E402
import powerschemes  # noqa: E402
import powersrc  # noqa: E402
import trayconf  # noqa: E402
from powerschemes import CH, P, STOCK  # noqa: E402

MINUTES = [0, 1, 2, 3, 5, 10, 15, 20, 25, 30, 45, 60, 120, 180, 240, 300, 360]


def spindown_disks():
    """{drive object path: its settings} of the disks with a standby timer (ATA), from UDisks2. An SSD on NVMe
    or eMMC, like the Pixelbook's, has none: it saves power by itself."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        objs = bus.call_sync('org.freedesktop.UDisks2', '/org/freedesktop/UDisks2', 'org.freedesktop.DBus.ObjectManager',
                             'GetManagedObjects', None, None, Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
    except GLib.Error:
        return {}
    return {path: i['org.freedesktop.UDisks2.Drive'].get('Configuration', {}) for path, i in objs.items()
            if i.get('org.freedesktop.UDisks2.Drive.Ata', {}).get('PmSupported') and not i['org.freedesktop.UDisks2.Drive'].get('Removable')}


def standby_code(minutes):
    """Minutes as the ATA standby timer's value: 5 s steps up to 20 minutes, half hours up to 5.5 hours."""
    return minutes * 12 if minutes <= 20 else 240 + min(11, -(-minutes // 30))


def standby_minutes(code):
    return (0 if code <= 0 else max(1, code // 12) if code <= 240 else min(11, code - 240) * 30)


def set_spindown(disks, minutes):
    """Store the timer in UDisks2, which sets it now and at every start. Asks for the password (polkit)."""
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    for path in disks:
        drive = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE, None, 'org.freedesktop.UDisks2', path,
                                       'org.freedesktop.UDisks2.Drive', None)
        old = drive.get_cached_property('Configuration')
        conf = {k: old.lookup_value(k, None) for k in old.keys()} if old is not None else {}
        conf['ata-pm-standby'] = GLib.Variant('i', standby_code(minutes))
        drive.call_sync('SetConfiguration', GLib.Variant('(a{sv}a{sv})', (conf, {})), Gio.DBusCallFlags.NONE, 120000, None)


def has_battery():
    env = os.environ.get('MENT2K_POWER_LAPTOP')
    if env is not None:
        return env == '1'
    return bool(powersrc.kernel_batteries())          # not the battery of a mouse


def minutes_label(m):
    return S('powercfg', 160 + MINUTES.index(m), 'Never') if m in MINUTES else '%d mins' % m


def nearest(m):
    return min(MINUTES, key=lambda v: (abs(v - m), v)) if m else 0


class UpsPicture(Gtk.Button):
    """powercfg.cpl's picture of a UPS (icon 204) as a button of the picture's size, 32 x 36: with the focus it has the black frame of
    a default button.  It opens "Detailed UPS Information"."""
    __gtype_name__ = 'Ment2kUpsPicture'
    _w2k_focus = True                               # the page's first control: Sheet._first_control
    BACK = (0xd0, 0xd4, 0xcc)                       # what the original paints behind the picture (measured)

    def __init__(self):
        super().__init__()
        self.set_can_default(True)
        self.set_receives_default(True)
        self.pic = None

    def picture(self):
        """The icon with its light grey (192) in the colour of the buttons, as the original loads it"""
        sf = scale_factor()
        pb = pixbuf('powercfg-204-32', 'ico', sf)
        if pb is None:
            return None
        n, data = pb.get_n_channels(), bytearray(pb.get_pixels())
        for y in range(pb.get_height()):
            for i in range(y * pb.get_rowstride(), y * pb.get_rowstride() + pb.get_width() * n, n):
                if tuple(data[i:i + 3]) == (192, 192, 192):
                    data[i:i + 3] = bytes(int(v) for v in FACE)
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), pb.get_colorspace(), pb.get_has_alpha(), 8,
                                             pb.get_width(), pb.get_height(), pb.get_rowstride())
        return Gdk.cairo_surface_create_from_pixbuf(pb, sf, None)

    def do_size_allocate(self, a):
        Gtk.Button.do_size_allocate(self, a)
        self.set_clip(a)                            # the theme's margin would cut the lowest line off

    def do_draw(self, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        f = 1 if self.has_focus() else 0
        down = self.get_state_flags() & Gtk.StateFlags.ACTIVE and self.get_state_flags() & Gtk.StateFlags.PRELIGHT
        self.pic = self.pic or self.picture()
        fill(cr, 0, 0, W, H, TEXT if f else FACE)
        fill(cr, f, f, W - 2 * f, H - 2 * f, FACE)
        cr.save()
        cr.rectangle(2 + f, 2 + f, W - 4 - 2 * f, H - 4 - 2 * f)
        cr.clip()
        fill(cr, 0, 0, W, H, self.BACK)
        if self.pic is not None:
            cr.set_source_surface(self.pic, 1 if down else 0, 1 if down else 0)
            cr.paint()
        cr.restore()
        x, y, w, h = f, f, W - 2 * f, H - 2 * f
        if down:
            edge(cr, x, y, w, h, 'pressed')
        else:
            for i, (tl, br) in enumerate(((HILIGHT, DKSHADOW), (FACE, SHADOW))):
                fill(cr, x + i, y + i, w - 2 * i, 1, tl); fill(cr, x + i, y + i, 1, h - 2 * i, tl)
                fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, br); fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, br)
        return True


class PowerProperties(Sheet):
    def __init__(self, tab=None):
        super().__init__('Power Options Properties', 'preferences-system-power', apply_cb=self.save)
        self.laptop = has_battery()
        self.disks = spindown_disks()
        self.load_schemes()
        self.build_schemes()
        if self.laptop:
            self.build_alarms()
            self.build_meter()
        self.build_advanced()
        self.build_hibernate()
        self.build_apm()
        self.build_ups()
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)

    # ------------------------------------------------------------------ schemes
    def load_schemes(self):
        self.order, self.schemes, self.current = powerschemes.load(self.laptop)
        # the active scheme shows what the power manager really does now, whoever set it
        cur = self.schemes[self.current]
        cur['ac'][0] = nearest(xint(CH, P + 'dpms-on-ac-off', cur['ac'][0]))
        cur['dc'][0] = nearest(xint(CH, P + 'dpms-on-battery-off', cur['dc'][0]))
        cur['ac'][2] = nearest(xint(CH, P + 'inactivity-on-ac', cur['ac'][2]))
        cur['dc'][2] = nearest(xint(CH, P + 'inactivity-on-battery', cur['dc'][2]))
        self.spin0 = max([standby_minutes(int(c.get('ata-pm-standby', 0))) for c in self.disks.values()], default=0)
        if self.disks:                                      # what the disks do now
            self.schemes[self.current]['ac'][1] = self.schemes[self.current]['dc'][1] = nearest(self.spin0)

    def build_schemes(self):
        p = self.ps = DlgPage('powercfg', '100' if self.laptop else '101')
        add_page(self, p)
        p.icon(202, 'powercfg-202-32')
        if self.laptop:
            p.icon(200, 'powercfg-200-32'); p.icon(201, 'powercfg-201-32')
        times = [(str(m), minutes_label(m)) for m in MINUTES]
        self.fields = [(1007, 1008), (1016, 1017), (1005, 1006), (1019, 1020)]
        for ac, dc in self.fields:
            p.combo(ac, times, '0'); p.combo(dc, times, '0')
        for cid in (1019, 1020, 1021):                      # hibernate is not available (greyed, as Win2K
            p.sensitive(cid, False)                         # shows it while hibernate support is off)
        for cid in (1017,) if self.disks else (1016, 1017, 1018):       # one timer for both, on the disk itself
            p.sensitive(cid, False)
        self.fill_scheme_list()
        p.w[1000].connect('changed', lambda *_: self.on_scheme())
        for ac, dc in self.fields:
            for cid, side, i in ((ac, 'ac', self.fields.index((ac, dc))), (dc, 'dc', self.fields.index((ac, dc)))):
                if cid in p.w:
                    p.w[cid].connect('changed', lambda w, side=side, i=i: self.on_time(w, side, i))
        p.click(1001, self.save_as)
        p.click(1002, self.delete)
        self.on_scheme(initial=True)

    def fill_scheme_list(self):
        self.loading = True
        self.ps.combo(1000, [(n, n) for n in self.order], self.current)
        self.loading = False

    def scheme_name(self):
        return self.ps.w[1000].get_active_id() or self.order[0]

    def on_scheme(self, initial=False):
        name = self.scheme_name()
        sc = self.schemes[name]
        self.loading = True
        for i, (ac, dc) in enumerate(self.fields):
            side = ('ac', 'dc') if i != 1 else ('ac', 'ac')
            self.ps.w[ac].set_active_id(str(sc[side[0]][i]) if i != 1 or self.disks else '0')
            if dc in self.ps.w:
                self.ps.w[dc].set_active_id(str(sc[side[1]][i]) if i != 1 or self.disks else '0')
        self.loading = False
        self.ps.text(1004, S('powercfg', 104, 'Settings for %1 power scheme').replace('%1', name))
        self.ps.sensitive(1002, len(self.order) > 1)
        if not initial:
            self.changed()

    def on_time(self, w, side, i):
        if getattr(self, 'loading', False):
            return
        self.schemes[self.scheme_name()][side][i] = int(w.get_active_id() or 0)
        if i == 1 and self.fields[1][1] in self.ps.w:
            self.loading = True
            self.ps.w[self.fields[1][1]].set_active_id(w.get_active_id())
            self.loading = False
        self.changed()

    def save_as(self):
        d = Gtk.Dialog(title=S('powercfg', 109, 'Save Scheme'), transient_for=self, modal=True)
        d.add_buttons('OK', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        box = d.get_content_area(); box.set_border_width(10); box.set_spacing(6)
        box.add(Gtk.Label(label=S('powercfg', 106, 'Type a name for the scheme you want to save.'), xalign=0))
        e = Gtk.Entry(text=self.scheme_name()); e.set_activates_default(True); box.add(e)
        d.set_default_response(Gtk.ResponseType.OK)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK and e.get_text().strip():
            n = e.get_text().strip()
            self.schemes[n] = json.loads(json.dumps(self.schemes[self.scheme_name()]))
            if n not in self.order:
                self.order.append(n)
            self.current = n
            self.fill_scheme_list(); self.on_scheme()
        d.destroy()

    def delete(self):
        n = self.scheme_name()
        q = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, title=S('powercfg', 107, 'Delete Scheme'),
                              text=S('powercfg', 108, 'Are you sure you want to delete the power scheme: "%1"?').replace('%1', n))
        if q.run() == Gtk.ResponseType.YES and len(self.order) > 1:
            self.order.remove(n)
            self.current = self.order[0]
            self.fill_scheme_list(); self.on_scheme()
        q.destroy()

    # ------------------------------------------------------------------ alarms, power meter
    def build_alarms(self):
        """Dialog 103. The slider's steps are one percent; the texts below say what the alarm does."""
        self.alarm = alarms.load()
        p = self.alm = DlgPage('powercfg', '103')
        add_page(self, p)
        self.alarm_ids = {'low': (1106, 1104, 1102, 1101, (1120, 1121, 1122)), 'critical': (1107, 1105, 1103, 1100, (1123, 1124, 1125))}
        for kind, (chk, num, bar, btn, _texts) in self.alarm_ids.items():
            a = self.alarm[kind]
            p.move_ctrl(num, x=w2kdlg.mx(211))              # our Tahoma runs a little wider than the sentence's box
            p.check(chk, a['on'])
            w = p.w[bar]
            w.tick_freq = 10
            w.get_adjustment().configure(a['level'], 0, 100, 1, 10, 0)
            w.connect('value-changed', lambda w, k=kind: self.on_alarm(k, level=round(w.get_value())))
            p.w[chk].connect('toggled', lambda w, k=kind: self.on_alarm(k, on=w.get_active()))
            p.click(btn, lambda k=kind: self.alarm_action(k))
            self.show_alarm(kind)

    def on_alarm(self, kind, **new):
        self.alarm[kind].update(new)
        self.show_alarm(kind)
        self.changed()

    def show_alarm(self, kind):
        chk, num, bar, btn, texts = self.alarm_ids[kind]
        a, p = self.alarm[kind], self.alm
        p.text(num, '%d%%' % a['level'])
        for cid in (bar, btn):
            p.sensitive(cid, a['on'])
        none = S('powercfg', 151, 'None')
        note = [S('powercfg', 98, 'Sound')] * a['sound'] + [S('powercfg', 99, 'Text')] * a['text']
        p.text(texts[0], ', '.join(note) or none)
        p.text(texts[1], S('powercfg', {'suspend': 153, 'hibernate': 154, 'halt': 155}.get(a['action'], 151), 'Standby') if a['act'] else none)
        p.text(texts[2], os.path.basename(a['program'].split(' ')[0]) if a['run'] and a['program'] else none)

    def alarm_action(self, kind):
        """Dialog 106. Force is greyed: a program cannot hold up standby here, and a shutdown always asks to save first."""
        a = dict(self.alarm[kind])
        title = S('powercfg', 94 if kind == 'low' else 95, 'Low Battery Alarm')
        d = Gtk.Dialog(title=S('powercfg', 96, '%1 Alarm Actions').replace('%1', title.replace(' Alarm', '')), transient_for=self, modal=True)
        d.set_resizable(False)
        p = DlgPage('powercfg', '106')
        area = d.get_content_area()
        area.set_border_width(0)
        area.pack_start(p, False, False, 0)
        p.check(1603, a['sound']); p.check(1605, a['text']); p.check(1600, a['act']); p.check(1611, a['run'])
        p.combo(1601, [('suspend', S('powercfg', 153, 'Standby')), ('halt', S('powercfg', 155, 'Shutdown'))], a['action'])
        p.sensitive(1602, False)

        def grey(*_):
            p.sensitive(1601, p.w[1600].get_active())
            p.sensitive(1612, p.w[1611].get_active())
        for cid in (1600, 1611):
            p.w[cid].connect('toggled', grey)

        def program():
            f = Gtk.FileChooserDialog(title=S('powercfg', 114, 'Browsing for run program'), transient_for=d, modal=True,
                                      action=Gtk.FileChooserAction.OPEN)
            f.add_buttons('_Open', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
            if f.run() == Gtk.ResponseType.OK:
                a['program'] = GLib.shell_quote(f.get_filename())
            f.destroy()
        p.click(1612, program)
        grey()
        p.click(1, lambda: d.response(Gtk.ResponseType.OK))
        p.click(2, lambda: d.response(Gtk.ResponseType.CANCEL))
        d.connect('show', lambda w: w.get_action_area().hide())
        p.w[1].set_can_default(True)
        d.show_all()
        p.w[1].grab_default()
        if d.run() == Gtk.ResponseType.OK:
            self.on_alarm(kind, sound=p.w[1603].get_active(), text=p.w[1605].get_active(), act=p.w[1600].get_active(),
                          action=p.w[1601].get_active_id() or 'suspend', run=p.w[1611].get_active(), program=a['program'])
        d.destroy()

    def build_meter(self):
        import batmeter
        power = powersrc.Power()
        p = DlgPage('powercfg', '102', custom={1205: lambda _c: batmeter.BatMeter(power)})
        add_page(self, p)
        p.w[1204].connect('toggled', lambda w: p.w[1205].set_detailed(w.get_active()))

    # ------------------------------------------------------------------ advanced
    def build_advanced(self):
        p = self.adv = DlgPage('powercfg', '104')
        add_page(self, p)
        p.icon(202, 'powercfg-202-32')
        p.check(1306, trayconf.get('power'))        # our Power Meter icon, not xfce4-power-manager's own (stays off)
        p.check(1307, xbool(CH, P + 'lock-screen-suspend-hibernate', True))
        p.check(1312, xint(CH, P + 'brightness-on-battery', 9) > 9)
        # lid: 0 nothing, 1 suspend, 2 hibernate, 3 lock; buttons: 0 nothing, 1 suspend, 2 hibernate, 3 ask, 4 shutdown
        lid = [('0', S('powercfg', 113, 'No action')), ('1', S('powercfg', 153, 'Standby'))]
        btn = lid + [('4', S('powercfg', 156, 'Power Off')), ('3', 'Ask me what to do')]
        p.combo(1301, lid, str(xint(CH, P + 'lid-action-on-battery', 1)))
        p.combo(1303, btn, str(xint(CH, P + 'power-button-action', 3)))
        p.combo(1311, lid, str(xint(CH, P + 'sleep-button-action', 1)))
        if not self.laptop:
            for cid in (1312, 1300, 1301):
                p.hide(cid)
            dy = w2kdlg.my(138) - w2kdlg.my(107)            # close the lid row's gap
            for cid in (1302, 1303, 1310, 1311):
                x, y, w, h = p.outer[cid]._w2k_rect
                p.move_ctrl(cid, y=y - dy)
            x, y, w, h = p.outer[1304]._w2k_rect
            p.move_ctrl(1304, h=h - dy)
        p.watch(self.changed, ids=(1306, 1307, 1312, 1301, 1303, 1311))

    # ------------------------------------------------------------------ hibernate (greyed)
    def build_hibernate(self):
        p = self.hib = DlgPage('powercfg', '105')
        add_page(self, p)
        p.icon(203, 'powercfg-203-32')
        p.check(1400, False)
        p.sensitive(1400, False); p.sensitive(1407, False)
        try:
            st = os.statvfs(os.path.expanduser('~'))
            free = st.f_bavail * st.f_frsize // (1024 * 1024)
        except OSError:
            free = 0
        try:
            with open('/proc/meminfo') as f:
                mem = int(f.readline().split()[1]) // 1024
        except (OSError, ValueError, IndexError):
            mem = 0
        p.text(1401, S('powercfg', 111, '%1 MB').replace('%1', '{:,}'.format(free)))
        p.text(1402, S('powercfg', 111, '%1 MB').replace('%1', '{:,}'.format(mem)))
        p.hide(1403)

    # ------------------------------------------------------------------ APM / UPS (presentational)
    def build_apm(self):
        p = DlgPage('powercfg', '110')
        add_page(self, p)
        p.icon(202, 'powercfg-202-32')
        p.check(1500, False); p.sensitive(1500, False)

    def build_ups(self):
        def lbl(c):
            l = Gtk.Label(label='The UPS service is currently stopped.', xalign=0, yalign=0)
            l.set_line_wrap(True); l.set_max_width_chars(1)
            return l
        p = DlgPage('powercfg', '111', custom={1932: lbl, 1931: lambda c: Gtk.Image.new_from_icon_name('dialog-warning', Gtk.IconSize.DND),
                                                                                              1942: lambda c: UpsPicture()})
        add_page(self, p)
        p.icon(1901, 'powercfg-200-32')
        for cid in (1901, 1931):                                     # 1 px further right than the template says
            p.move_ctrl(cid, x=p.outer[cid]._w2k_rect[0] + 1)
        p.move_ctrl(1942, w=32, h=36)                                # powercfg.cpl gives the button the size of the picture
        p.click(1942, self.ups_details)
        for cid in (1902, 1904, 1906, 1908):
            p.sensitive(cid, False)
        p.text(1922, S('powercfg', 151, '(None)') if False else '(None)')
        p.sensitive(1944, False)
        p.sensitive(1943, False)
        p.click(1940, self.ups_about)

    def ups_details(self):
        """A click on the picture. Nothing here talks to a UPS, so this is what Windows 2000 shows for one it knows nothing about."""
        d = dialog(self, 'powercfg', '113')
        for cid in (1921, 1922, 1923, 1924, 1886, 1887, 1888, 1889):
            d.page.hide(cid)
        d.show_all()
        d.run()
        d.destroy()

    def ups_about(self):
        d = dialog(self, 'powercfg', '112')
        d.page.text(2000, S('powercfg', 300))
        d.show_all()
        d.run()
        d.destroy()

    # ------------------------------------------------------------------ apply
    def save(self):
        sc = self.schemes[self.scheme_name()]
        ac, dc = sc['ac'], sc['dc']
        for prop, typ, v in powerschemes.settings(sc):
            xset(CH, P + prop, typ, v)
        if self.laptop:
            if DRY:
                log('would write', alarms.CONF, json.dumps(self.alarm))
            else:
                alarms.store(self.alarm)
        if self.disks and nearest(self.spin0) != ac[1]:
            if DRY:
                log('would set the standby timer of', *self.disks, 'to', standby_code(ac[1]))
            else:
                try:
                    set_spindown(self.disks, ac[1])
                    self.spin0 = ac[1]
                except GLib.Error as e:
                    if 'NotAuthorized' not in e.message and 'dismissed' not in e.message:
                        message(self, 'The hard disk setting could not be changed.\n\n' + e.message.split(': ', 1)[-1])
        a = self.adv
        if DRY:
            log('would set tray.conf power =', a.check(1306))
        else:
            trayconf.put('power', a.check(1306))
        xset(CH, P + 'lock-screen-suspend-hibernate', 'bool', a.check(1307))
        if self.laptop:
            xset(CH, P + 'brightness-on-battery', 'uint', 120 if a.check(1312) else 9)
            lid = int(a.w[1301].get_active_id() or 1)
            xset(CH, P + 'lid-action-on-battery', 'uint', lid)
            xset(CH, P + 'lid-action-on-ac', 'uint', lid)
        xset(CH, P + 'power-button-action', 'uint', int(a.w[1303].get_active_id() or 3))
        xset(CH, P + 'sleep-button-action', 'uint', int(a.w[1311].get_active_id() or 1))
        if DRY:
            log('would write', powerschemes.CONF)
        else:
            powerschemes.store(self.order, self.schemes, self.scheme_name())
