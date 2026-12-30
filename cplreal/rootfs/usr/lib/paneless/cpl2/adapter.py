"""Display Properties > Settings > Advanced: the Adapter (deskadp.dll), Monitor (deskmon.dll), Troubleshooting (accel.py) and Color
Management (colourprof.py) pages with this computer's real hardware, List All Modes and the refresh frequency (xrandr). Also keeps a changed screen mode:
xrandr alone lasts until the log off, so it goes to xfconf's display settings, which xfsettingsd applies at logon."""
import glob
import os
import re

from cplbase import Gtk, GLib, Sheet, act, run, read, xset, spawn, cpl
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S


def modes(output):
    """([(width, height, [rates])], current (w, h, rate)) of an xrandr output."""
    out, cur, on = [], None, False
    for line in run(['xrandr', '--query'], 5).splitlines():
        if re.match(r'\S', line):
            on = line.startswith(output + ' connected')
            continue
        m = re.match(r'\s+(\d+)x(\d+)\s+(.*)', line)
        if not on or not m:
            continue
        w, h = int(m.group(1)), int(m.group(2))
        rates = []
        for r, star in re.findall(r'(\d+\.\d+)(\*?)', m.group(3)):
            rates.append(float(r))
            if star:
                cur = (w, h, float(r))
        old = next((x for x in out if x[:2] == (w, h)), None)
        if old:
            old[2].extend(r for r in rates if r not in old[2])
        else:
            out.append((w, h, rates))
    return out, cur


def set_mode(output, w, h, rate=None):
    return act(['xrandr', '--output', output, '--mode', '%dx%d' % (w, h)] + (['--rate', '%.2f' % rate] if rate else []))[0] == 0


def keep_mode(output):
    """Store the mode the output has now for the next logons."""
    m, cur = modes(output)
    if not cur:
        return
    for line in run(['xrandr', '--query'], 5).splitlines():
        g = re.match(r'(\S+) connected (primary )?(\d+)x(\d+)\+(\d+)\+(\d+) (?:(left|right|inverted) )?\(', line)
        if not g:
            continue
        name = g.group(1)
        c = cur if name == output else modes(name)[1]
        if not c:
            continue
        p = '/Default/' + name
        for prop, typ, v in (('', 'string', name), ('/Active', 'bool', True), ('/Resolution', 'string', '%dx%d' % c[:2]),
                             ('/RefreshRate', 'double', '%.6f' % c[2]),
                             ('/Rotation', 'int', {'left': 90, 'inverted': 180, 'right': 270}.get(g.group(7), 0)),
                             ('/Reflection', 'string', '0'), ('/Primary', 'bool', bool(g.group(2))), ('/Scale', 'double', '1.0'),
                             ('/Position/X', 'int', g.group(5)), ('/Position/Y', 'int', g.group(6))):
            xset('displays', p + prop, typ, v)
    xset('displays', '/ActiveProfile', 'string', 'Default')


def confirm(parent):
    """"Your desktop has been reconfigured. Do you want to keep these settings?": No after 15 seconds."""
    d = w2kdlg.dialog(parent, 'desk', '158')
    p, left = d.page, [15]
    p.w[1002].set_from_icon_name('dialog-question', Gtk.IconSize.DND)
    p.w[1002].set_pixel_size(32)
    p.move_ctrl(1002, w=32, h=32)

    def tick():
        p.text(1217, S('desk', 3056, 'Reverting in %d seconds') % left[0])
        if not left[0]:
            d.response(Gtk.ResponseType.CANCEL)
        left[0] -= 1
        return left[0] >= 0
    tick()
    timer = GLib.timeout_add_seconds(1, tick)
    for cid, r in ((6, Gtk.ResponseType.OK), (7, Gtk.ResponseType.CANCEL)):
        p.on(cid, 'clicked', lambda b, r=r: d.response(r))
    p.w[7].set_can_default(True)                             # No, as in the original: nothing readable on the screen, Enter brings it back
    p.w[7].grab_default()
    p.w[7].grab_focus()
    d.show_all()
    ok = d.run() == Gtk.ResponseType.OK
    if GLib.MainContext.default().find_source_by_id(timer):
        GLib.source_remove(timer)
    d.destroy()
    return ok


def adapter_info():
    """(adapter name, chip, DAC, memory, driver, BIOS) of the first display controller, from sysfs and the X server."""
    chip = drv = mem = ''
    for dev in sorted(glob.glob('/sys/bus/pci/devices/*')):
        if not read(dev + '/class').startswith('0x03'):
            continue
        drv = os.path.basename(os.path.realpath(dev + '/driver')) if os.path.exists(dev + '/driver') else ''
        chip = '%s:%s' % (read(dev + '/vendor')[2:].upper(), read(dev + '/device')[2:].upper())
        total = read('/sys/class/drm/card0/device/mem_info_vram_total')
        if total.isdigit():
            mem = '%d MB' % (int(total) >> 20)
        else:                                       # the largest prefetchable window: the memory the screen uses
            sizes = [int(e, 16) - int(s, 16) + 1 for s, e, f in (x.split() for x in read(dev + '/resource').splitlines()[:6])
                     if int(f, 16) & 0x2000]
            mem = '%d MB' % (max(sizes) >> 20) if sizes else ''
        break
    bios = ' '.join(x for x in (read('/sys/class/dmi/id/bios_vendor'), read('/sys/class/dmi/id/bios_version')) if x)
    return cpl.gpu_name() or 'Standard VGA Graphics Adapter', chip, mem, drv, bios


class Advanced(Sheet):
    def __init__(self, parent, output, changed):
        self.monitor = (cpl.edid_name_for(output) if output else '') or S('deskmon', 306, 'Default Monitor')
        self.info = adapter_info()
        super().__init__('%s and %s Properties' % (self.monitor, self.info[0]), 'preferences-desktop-display',
                         apply_cb=self.save, parent=parent)
        self.output, self.told = output, changed
        self.modes, self.cur = modes(output) if output else ([], None)
        self.want = self.cur
        self.build_adapter()
        self.build_monitor()
        import accel
        import colourprof
        self.accel, self.colour = accel.Page(self), colourprof.Page(self, output, self.monitor)
        add_page(self, self.accel.page, S('deskperf', 1, 'Troubleshooting'))
        add_page(self, self.colour.page)
        self.build_turn()
        fit_sheet(self)
        self.show_all()

    def build_adapter(self):
        p = DlgPage('deskadp', '200')
        p.dh = 218                                               # the template leaves out the room its last button needs
        self.adp = add_page(self, p)
        name, chip, mem, drv, bios = self.info
        p.w[100].set_from_icon_name('video-display', Gtk.IconSize.DND)
        p.w[100].set_pixel_size(32)
        p.move_ctrl(100, w=32, h=32)
        p.text(202, name)
        for cid, v in ((204, chip), (205, 'Internal'), (206, mem or 'Not available'), (207, drv and drv + ' (kernel driver)' or name),
                       (208, bios or 'Not available')):
            p.text(cid, v)
        p.click(216, lambda: spawn(['paneless-cpl', 'devmgr']))
        p.click(215, self.list_modes)
        p.sensitive(215, bool(self.modes))

    def rate_name(self, r):
        return S('deskadp', 48, '%d Hertz').replace('%d', '%d' % round(r))

    def list_modes(self):
        d = w2kdlg.dialog(self, 'deskadp', '800')
        tv = d.page.w[802]
        st = tv.get_model()
        for w, h, rates in sorted(self.modes):
            for r in sorted(set(round(x) for x in rates)):
                rate = next(x for x in rates if round(x) == r)
                it = st.append(['', S('deskadp', 45, '%d by %d, True Color (32 bit), %s') % (w, h, self.rate_name(r)),
                                (w, h, rate)])
                if self.want and (w, h, r) == self.want[:2] + (round(self.want[2]),):
                    tv.get_selection().select_iter(it)
        d.show_all()
        m, it = tv.get_selection().get_selected()
        if it:
            tv.scroll_to_cell(m.get_path(it))
        if d.run() == Gtk.ResponseType.OK:
            m, it = tv.get_selection().get_selected()
            if it and m[it][2] != self.want:
                self.want = m[it][2]
                self.fill_rates()
                self.changed()
        d.destroy()

    def build_monitor(self):
        p = self.mon = add_page(self, DlgPage('deskmon', '200'))
        p.w[100].set_from_icon_name('video-display', Gtk.IconSize.DND)
        p.w[100].set_pixel_size(32)
        p.move_ctrl(100, w=32, h=32)
        p.hide(210)                                              # the list is for two monitors on one adapter
        p.text(202, self.monitor)
        p.click(207, lambda: spawn(['paneless-cpl', 'devmgr']))
        p.check(208, True)
        p.sensitive(208, False)                                  # the X server only offers what the monitor can show
        self.loading = False
        self.fill_rates()
        p.w[205].connect('changed', self.on_rate)

    def fill_rates(self):
        self.loading = True
        rates = next((x[2] for x in self.modes if self.want and x[:2] == self.want[:2]), [])
        seen = {}
        for r in rates:
            seen.setdefault(round(r), r)
        self.mon.combo(205, [('%.2f' % r, self.rate_name(k)) for k, r in sorted(seen.items())])
        if self.want:
            k = round(self.want[2])
            self.mon.w[205].set_active_id('%.2f' % seen.get(k, self.want[2]))
        self.mon.sensitive(205, len(seen) > 0)
        self.loading = False

    def on_rate(self, cb):
        if not self.loading and cb.get_active_id() and self.want:
            self.want = self.want[:2] + (float(cb.get_active_id()),)
            self.changed()

    # Rotation: with other adapters its driver adds such a page
    def build_turn(self):
        import monitors
        self.mons = monitors
        p = self.turn = add_page(self, DlgPage('deskturn', '200'))
        outs = monitors.query()
        me = next((o for o in outs if o.name == self.output and o.on), None)
        self.turn0 = me.turn if me else 'normal'
        self.same0 = monitors.same_picture(outs)
        p.check({'normal': 301, 'left': 302, 'inverted': 303, 'right': 304}[self.turn0], True)
        p.check(310, self.same0)
        for cid in (301, 302, 303, 304):
            p.sensitive(cid, me is not None)
        for cid in (310, 311):
            p.sensitive(cid, len(outs) > 1 and (self.same0 or bool(monitors.common(outs))))
        p.watch(self.changed, (301, 302, 303, 304, 310))

    def turned(self):
        """The picture is turned, or the same on all monitors: at once, taken back without a Yes."""
        p = self.turn
        turn = next((t for cid, t in ((302, 'left'), (303, 'inverted'), (304, 'right')) if p.check(cid)), 'normal')
        same = p.check(310)
        if (turn, same) == (self.turn0, self.same0):
            return
        m = self.mons
        old, outs = m.query(), m.query()
        next(o for o in outs if o.name == self.output).turn = turn
        if same:
            wh = m.common(outs) if not self.same0 else None
            for o in outs:
                o.on, o.x, o.y, o.mode, o.turn = True, 0, 0, wh or o.mode, turn
        else:
            x = 0
            for o in sorted(outs, key=lambda o: not o.primary) if self.same0 else ():       # side by side again, the primary one left
                o.mode, o.x = o.best, x
                x += o.size[0]
            m.tidy(outs)
        m.same_wallpaper(outs)
        if act(m.command(outs))[0] == 0 and confirm(self):
            m.keep(outs)
            self.turn0, self.same0 = turn, same
        else:
            act(m.command(old))
            p.check({'normal': 301, 'left': 302, 'inverted': 303, 'right': 304}[self.turn0], True)
            p.check(310, self.same0)
        self.modes, self.cur = modes(self.output)
        self.want = self.cur
        self.fill_rates()
        if self.cur:
            self.told(self.cur[:2])

    def on_ok(self):                                             # no default colour profile chosen: the window stays
        if self.apply.get_sensitive():
            self.on_apply()
        if not self.apply.get_sensitive():
            self.destroy()

    def on_apply(self):
        self.apply.set_sensitive(not self.save())

    def save(self):
        self.save_mode()
        self.turned()
        if not self.colour.save():
            self.notebook.set_current_page(self.notebook.page_num(self.colour.page))
            return False
        self.accel.save()
        return True

    def save_mode(self):
        if not self.cur or self.want == self.cur:
            return
        ok = set_mode(self.output, *self.want)
        if ok and confirm(self):
            self.cur = self.want
            keep_mode(self.output)
        else:
            set_mode(self.output, *self.cur)
            self.want = self.cur
            self.fill_rates()
        self.told(self.cur[:2])
