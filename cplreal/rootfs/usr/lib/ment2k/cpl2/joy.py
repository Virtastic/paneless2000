"""Game Controllers (joy.cpl 101, 117) and a controller's Properties with the live Test page (gcdef.dll 4203), read
from the kernel's joystick device. Controllers come and go by themselves (USB, Bluetooth), so Add and Remove have
nothing to do. Calibrate and Reset to default: joywiz.py and joycal.py."""
import fcntl
import math
import os
import struct

from cplbase import Gtk, GLib, Sheet, cpl, fill, edge, rgb, pick_tab
import w2kdlg  # noqa: F401
from w2kdlg import DlgPage, add_page, fit_sheet, S

EVENT = struct.Struct('IhBB')                       # time, value, type (1 button, 2 axis; 0x80 = first state), number
JSIOCGAXES, JSIOCGBUTTONS, JSIOCGAXMAP = 0x80016A11, 0x80016A12, 0x80406A32
AXIS_NAMES = {2: 'Z Axis', 3: 'X Rot.', 4: 'Y Rot.', 5: 'Z Rot.', 6: 'Throttle', 7: 'Rudder', 8: 'Wheel', 9: 'Gas', 10: 'Brake'}
BARS = ((1038, 1071), (1039, 1072), (1040, 1073), (1041, 1074), (1042, 1075), (1043, 1076))
RED, BLACK, NAVY, WHITE = (255, 0, 0), (0, 0, 0), (0, 0, 128), (255, 255, 255)


class Canvas(Gtk.DrawingArea):
    def __init__(self, paint):
        super().__init__()
        self.connect('draw', lambda w, cr: paint(cr, w.get_allocated_width(), w.get_allocated_height()) or True)


class ControllerProperties(Sheet):
    def __init__(self, parent, name, dev):
        super().__init__(name + S('gcdef', 1, ' properties'), 'input-gaming', parent=parent)
        self.fd, self.watch, self.dev = None, 0, dev
        self.axes, self.kinds, self.buttons = [], [], []
        try:
            self.fd = os.open('/dev/input/' + dev, os.O_RDONLY | os.O_NONBLOCK)
            n = fcntl.ioctl(self.fd, JSIOCGAXES, b'\0')[0]
            self.kinds = list(fcntl.ioctl(self.fd, JSIOCGAXMAP, bytes(64)))[:n]
            self.axes = [0] * n
            self.buttons = [0] * fcntl.ioctl(self.fd, JSIOCGBUTTONS, b'\0')[0]
        except OSError:
            pass
        self.build_settings()
        self.build_test()
        fit_sheet(self)
        self.show_all()
        self.notebook.set_current_page(1)
        if self.fd is not None:
            self.watch = GLib.io_add_watch(self.fd, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP | GLib.IOCondition.ERR,
                                           self.read)
        else:
            GLib.idle_add(lambda: cpl.message(self, S('gcdef', 10053, 'Your game controller is not connected correctly.'),
                                              Gtk.MessageType.ERROR, S('gcdef', 10052, 'Game Controller Error')) and False)
        self.connect('destroy', self.close_device)

    def close_device(self, *_):
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = 0
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def build_settings(self):
        p = self.cal = add_page(self, DlgPage('gcdef', '4201'))
        for cid in (12291, 12350):
            p.sensitive(cid, self.fd is not None and any(not 16 <= k < 24 for k in self.kinds))
        p.click(12291, self.calibrate)
        p.click(12350, self.reset)

    def device(self):
        import joycal
        try:
            return joycal.Device(self.dev)
        except OSError:
            cpl.message(self, S('gcdef', 10053, 'Your game controller is not connected correctly.'), Gtk.MessageType.ERROR,
                        S('gcdef', 10052, 'Game Controller Error'))

    def calibrate(self):
        import joywiz
        dev = self.device()
        if dev:
            joywiz.Wizard(self, dev, {**{k: 'Slider' for k in range(2, 16)}, **AXIS_NAMES}, dev.close)

    def reset(self):
        dev = self.device()
        if dev:
            try:
                dev.reset()
            except OSError as e:
                cpl.message(self, str(e.strerror or e), Gtk.MessageType.ERROR, S('gcdef', 10052, 'Game Controller Error'))
            dev.close()

    def build_test(self):
        spare = [i for i, k in enumerate(self.kinds) if k in AXIS_NAMES or (k > 1 and k < 16)][:len(BARS)]
        self.hat = next(((i, self.kinds.index(k + 1)) for i, k in enumerate(self.kinds) if k in (16, 18, 20, 22) and k + 1 in self.kinds), None)
        self.xy = (self.kinds.index(0) if 0 in self.kinds else None, self.kinds.index(1) if 1 in self.kinds else None)
        custom = {1106: lambda c: Canvas(self.draw_hat)}
        if self.xy != (None, None):
            custom[1036] = lambda c: Canvas(self.draw_xy)
            custom[1037] = lambda c: self.caption('X Axis / Y Axis')
        for (bar, text), axis in zip(BARS, spare):
            custom[bar] = lambda c, a=axis: Canvas(lambda cr, w, h: self.draw_bar(cr, w, h, a))
            custom[text] = lambda c, a=axis: self.caption(AXIS_NAMES.get(self.kinds[a], 'Slider'))
        for i in range(32):
            custom[7001 + i] = (lambda c, n=i: Canvas(lambda cr, w, h: self.draw_button(cr, w, h, n))) if i < len(self.buttons) else \
                (lambda c: Gtk.Box())
        p = self.test = add_page(self, DlgPage('gcdef', '4203', custom=custom))
        for (bar, text), _axis in zip(BARS, spare):     # the captions need two lines of the original's width
            p.move_ctrl(text, x=p.outer[text]._w2k_rect[0] - 4, w=p.outer[text]._w2k_rect[2] + 10, h=26)
        p.sensitive(12349, self.hat is not None)

    @staticmethod
    def caption(text):
        lab = Gtk.Label(label=text)
        lab.set_justify(Gtk.Justification.CENTER)
        lab.set_line_wrap(True)
        lab.set_max_width_chars(1)
        lab.set_yalign(0)
        return lab

    # drawing ---------------------------------------------------------------
    def draw_xy(self, cr, w, h):
        fill(cr, 0, 0, w, h, WHITE)
        edge(cr, 0, 0, w, h, 'sunken')
        x, y = (0.5 if a is None else (self.axes[a] + 32767) / 65534.0 for a in self.xy)
        cx, cy = 5 + int(x * (w - 11)), 5 + int(y * (h - 11))
        fill(cr, cx - 3, cy, 7, 1, BLACK)
        fill(cr, cx, cy - 3, 1, 7, BLACK)

    def draw_bar(self, cr, w, h, axis):
        fill(cr, 0, 0, w, h, (212, 208, 200))
        edge(cr, 0, 0, w, h, 'sunken')
        full = int((self.axes[axis] + 32767) / 65534.0 * (h - 4))
        fill(cr, 2, h - 2 - full, w - 4, full, NAVY)

    def draw_button(self, cr, w, h, n):
        r = min(w, h) / 2.0 - 3
        cr.arc(w / 2.0, h / 2.0, r, 0, 2 * math.pi)
        rgb(cr, RED if self.buttons[n] else (128, 0, 0))
        cr.fill_preserve()
        rgb(cr, BLACK); cr.set_line_width(1); cr.stroke()
        lay = self.create_pango_layout(str(n + 1))
        tw, th = lay.get_pixel_size()
        rgb(cr, WHITE if not self.buttons[n] else BLACK)
        cr.move_to(int((w - tw) / 2), int((h - th) / 2))
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lay)

    def draw_hat(self, cr, w, h):
        cx, cy, r = w / 2.0, h / 2.0, min(w, h) / 2.0 - 2
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        rgb(cr, (128, 128, 128)); cr.set_line_width(1); cr.stroke()
        x, y = (self.axes[i] for i in self.hat) if self.hat else (0, 0)
        if x or y:
            cr.save()
            cr.translate(cx, cy)
            cr.rotate(math.atan2(y, x) + math.pi / 2)
            cr.move_to(0, -r + 3); cr.line_to(8, -r + 20); cr.line_to(-8, -r + 20); cr.close_path()
            rgb(cr, RED); cr.fill()
            cr.restore()

    def read(self, _fd, cond):
        try:
            data = os.read(self.fd, EVENT.size * 64)
        except BlockingIOError:
            return True
        except OSError:                             # unplugged
            data = b''
        if not data:
            self.watch = 0
            cpl.message(self, S('gcdef', 10053, 'Your game controller is not connected correctly.'), Gtk.MessageType.ERROR,
                        S('gcdef', 10052, 'Game Controller Error'))
            return False
        for _t, value, kind, num in EVENT.iter_unpack(data[:len(data) // EVENT.size * EVENT.size]):
            values = {1: self.buttons, 2: self.axes}.get(kind & 0x7F, [])
            if num < len(values):
                values[num] = value
        self.test.queue_draw()
        return True


class GameControllers2(Sheet):
    def __init__(self, tab=''):
        super().__init__(S('joy', 1076, 'Game Controllers'), 'input-gaming')
        p = self.p = add_page(self, DlgPage('joy', '101'))
        p.w[1166].set_from_icon_name('input-gaming', Gtk.IconSize.DND)
        p.w[1166].set_pixel_size(32)
        p.move_ctrl(1166, w=32, h=32)
        self.list = self.columns(p.w[1020], ((S('joy', 1151, 'Controller'), 240), (S('joy', 1152, 'Status'), 90)))
        p.w[1020].get_selection().connect('changed', lambda *_: self.buttons())
        p.w[1020].connect('row-activated', lambda *_: self.properties())
        p.click(1009, self.refresh)
        p.click(1002, self.properties)
        for cid in (1010, 1028, 1007):
            p.sensitive(cid, False)
        a = self.a = add_page(self, DlgPage('joy', '117'))
        self.ids = self.columns(a.w[8197], ((S('joy', 1042, 'ID'), 40), (S('joy', 1151, 'Controller'), 280)))
        for cid in (8198, 1000, 1100, 1077, 1101):
            a.sensitive(cid, False)
        self.refresh()
        fit_sheet(self)
        pick_tab(self, tab)
        self.show_all()

    @staticmethod
    def columns(tv, cols):
        for c in tv.get_columns():
            tv.remove_column(c)
        store = Gtk.ListStore(str, str, str)
        tv.set_model(store)
        tv.set_headers_visible(True)
        for i, (title, w) in enumerate(cols):
            c = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w); c.set_resizable(True)
            tv.append_column(c)
        return store

    def refresh(self):
        self.list.clear()
        self.ids.clear()
        for i, (name, dev) in enumerate(cpl.joysticks()):
            it = self.list.append([name, 'OK', dev])
            self.ids.append([str(i + 1), name, dev])
            if i == 0:
                self.p.w[1020].get_selection().select_iter(it)
        self.buttons()

    def buttons(self):
        self.p.sensitive(1002, self.p.w[1020].get_selection().get_selected()[1] is not None)

    def properties(self):
        m, it = self.p.w[1020].get_selection().get_selected()
        if it:
            ControllerProperties(self, m[it][0], m[it][2])
