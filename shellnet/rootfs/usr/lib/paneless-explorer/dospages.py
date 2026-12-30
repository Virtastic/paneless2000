# The tabs Program, Font, Memory, Screen and Misc in the Properties of an MS-DOS program and of a .pif: shell32.dll dialogs 14368 and
# 14370-14374 and their texts. What they set is kept in a .pif: of a program in the one beside it with the same name, as Windows 2000
# does it. wine/dosrun.py starts the program with it. A control is grey when nothing in the MS-DOS machine follows it.
import os
import re
import sys
from gi.repository import Gtk, Gdk, Pango, PangoCairo
import shellns as ns
from cplbase import FACE, edge, fill
from w2kdlg import DlgPage, S

WINE = '/usr/lib/paneless/wine'
SIZES = ('4x6', '5x12', '6x8', '7x12', '8x8', '8x12', '10x18', '12x16', '16x8', '16x12')      # the console's Raster Fonts
RUN = ('normal', 'min', 'max')
LINES = (0, 25, 43, 50)


def modules():
    if WINE not in sys.path:
        sys.path.append(WINE)
    import dosrun
    import pif
    return dosrun, pif


class Settings:
    """one .pif for the five tabs: written once, by the first tab that Apply reaches"""

    def __init__(self, path):
        self.dosrun, self.pif = modules()
        self.is_pif = path.lower().endswith('.pif')
        self.path, self.file, self.tabs = path, path if self.is_pif else self.pif.beside(path), []
        p = self.pif.load(self.file) if os.path.isfile(self.file) else None
        if self.is_pif and not p:
            raise ValueError('not a .pif')
        name = os.path.basename(path)
        if p and not self.is_pif and re.split(r'[\\/]', p['program'])[-1].lower() != name.lower():
            p = None                                         # the .pif of another program: a new one takes its place
        if not p:
            p = {**self.pif.DEFAULTS, 'program': self.windows(path), 'title': os.path.splitext(name)[0]}
        self.p = p

    @staticmethod
    def windows(path):
        from gi.repository import Gio
        return ns.win_path(Gio.File.new_for_path(path).get_uri(), full=True)

    def save(self, sheet):
        new = dict(self.p)
        for t in self.tabs:
            bad = t.wrong()
            if bad:
                sheet.notebook.set_current_page(sheet.notebook.page_num(t.get_parent() if sheet.notebook.page_num(t) < 0 else t))
                self.say(sheet, bad)
                return False
            new.update(t.value())
        if new == self.p:
            return True
        try:
            self.pif.save(self.file, new)
        except OSError:
            self.say(sheet, S('pifpages', 9815))
            return False
        self.p = new
        return True

    def say(self, sheet, text):
        from fileops import msgbox, OK
        msgbox(sheet, os.path.basename(self.path), text.replace('\r', '\n'), 'dialog-warning', (OK,))


class Tab(DlgPage):
    dialog, watched, grey, own = '', (), (), {}

    def __init__(self, s, changed):
        super().__init__('pifpages', self.dialog, custom=self.own)
        self.s = s
        s.tabs.append(self)
        self.hide(14560)                                     # "configured to run in MS-DOS mode": Windows 95 only
        for n in self.grey:
            self.sensitive(n, False)
        self.fill_in(s.p)
        self.watch(changed, self.watched)

    def wrong(self):
        return ''

    def apply(self):
        return self.s.save(self.get_toplevel())


def hotkey(_c):
    e = Gtk.Entry(text=S('pifpages', 9808))
    e.set_width_chars(1)
    return e


class ProgramTab(Tab):
    own = {14510: hotkey}
    dialog, watched = '14368', (14516, 14517, 14520, 14512, 14530)
    grey = (14521, 14522, 14509, 14510, 14523, 14528)        # batch file, shortcut key, Advanced, Change Icon

    def fill_in(self, p):
        image = self.w[14508]
        if isinstance(image, Gtk.Image):
            image.set_from_icon_name('paneless-msdos', Gtk.IconSize.DND)
            image.set_pixel_size(32)
            image.set_halign(Gtk.Align.START)
            image.set_valign(Gtk.Align.START)
        self.text(14516, p['title'])
        prog = '"%s"' % p['program'] if ' ' in p['program'] else p['program']
        self.text(14517, prog + (' ' + p['params'] if p['params'] else ''))
        self.text(14520, p['folder'])
        self.combo(14512, [S('pifpages', n) for n in (4148, 4149, 4150)])
        self.w[14512].set_active(RUN.index(p['run']))
        self.check(14530, p['close'])
        for n in (14516, 14517, 14520):
            self.w[n].set_position(0)
        self.w[14516].set_max_length(127)

    def line(self):
        """-> program, parameters"""
        t = self.text(14517).strip()
        m = re.match(r'"([^"]*)"\s*(.*)', t, re.S)
        if m:
            return m.group(1), m.group(2)
        old = self.s.p['program']
        if t.lower().startswith(old.lower()) and t[len(old):len(old) + 1] in ('', ' '):
            return t[:len(old)], t[len(old):].strip()
        a, _x, b = t.partition(' ')
        return a, b.strip()

    def wrong(self):
        prog, _args = self.line()
        d = self.s.dosrun
        w, near = d.cmdtools(), os.path.dirname(self.s.path)
        f = d.unix(prog, near, w) if prog else None
        if not f or not os.path.isfile(f):
            return d.BAD_NAME
        if not self.s.is_pif and os.path.basename(f).lower() != os.path.basename(self.s.path).lower():
            return d.BAD_NAME                                # the .pif beside a program is for that program
        folder = self.text(14520).strip()
        at = d.unix(folder, near, w) if folder else near
        return '' if at and os.path.isdir(at) else d.BAD_FOLDER

    def value(self):
        prog, args = self.line()
        return {'title': self.text(14516).strip(), 'program': prog, 'params': args, 'folder': self.text(14520).strip(),
                'run': RUN[max(0, self.w[14512].get_active())], 'close': self.check(14530)}


class FontTab(Tab):
    dialog, watched = '14372', ()
    grey = (14476, 14477, 14478)                             # the console has these sizes in its bitmap font only

    def __init__(self, s, changed):
        self.changed = changed
        super().__init__(s, changed)

    def fill_in(self, p):
        self.check(14476, True)
        lst = self.w[14474]
        m = lst.get_model()
        for key, name in [('auto', S('pifpages', 9810))] + [(k, k.replace('x', ' x ')) for k in SIZES]:
            m.append([None, name, key])
        self.now = p['font'] if p['font'] in SIZES else 'auto'
        rows = ('auto',) + SIZES
        lst.get_selection().select_path(Gtk.TreePath.new_from_indices([rows.index(self.now)]))
        lst.get_selection().connect('changed', self.chosen)
        self.previews = []
        for n, how in ((14479, self.draw_window), (14480, self.draw_font)):
            x, y, w, h = self.outer[n]._w2k_rect
            a = Gtk.DrawingArea()
            width = 103 * 3 // 2
            a.set_size_request(width, 142)
            a.connect('draw', how)
            self.put(a, x, y + h + 3)
            self.previews.append(a)

    def chosen(self, sel):
        m, it = sel.get_selected()
        if it and m[it][2] != self.now:
            self.now = m[it][2]
            for a in self.previews:
                a.queue_draw()
            self.changed()

    def cell(self):
        return tuple(int(x) for x in ('8x12' if self.now == 'auto' else self.now).split('x'))

    def draw_window(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        edge(cr, 0, 0, W, H, 'sunken')
        fill(cr, 2, 2, W - 4, H - 4, (0x3a, 0x6e, 0xa5))
        g = w.get_toplevel().get_window()
        area = Gdk.Display.get_default().get_monitor_at_window(g).get_geometry() if g else None
        sw, sh = (area.width, area.height) if area else (1280, 800)
        k = min((W - 4) / sw, (H - 4) / sh)
        cw, ch = self.cell()
        cr.rectangle(2, 2, W - 4, H - 4)
        cr.clip()
        pw, ph = round((80 * cw + 24) * k), round((25 * ch + 28) * k)
        fill(cr, 8, 8, pw, ph, FACE)
        fill(cr, 9, 9, pw - 2, 4, (0x0a, 0x24, 0x6a))
        fill(cr, 9, 14, pw - 2, ph - 7, (0, 0, 0))
        return True

    def draw_font(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        edge(cr, 0, 0, W, H, 'sunken')
        fill(cr, 2, 2, W - 4, H - 4, (0, 0, 0))
        cr.rectangle(2, 2, W - 4, H - 4)
        cr.clip()
        cw, ch = self.cell()
        lay = w.create_pango_layout(S('pifpages', 9812))
        fd = Pango.FontDescription.from_string('TerminalVector,BigBlue TerminalPlus')
        fd.set_absolute_size(ch * Pango.SCALE)
        lay.set_font_description(fd)
        one = w.create_pango_layout('M' * 10)
        one.set_font_description(fd)
        cr.translate(3, 3)
        cr.scale(cw / max(1, one.get_pixel_size()[0] / 10), 1)
        cr.set_source_rgb(0.75, 0.75, 0.75)
        PangoCairo.show_layout(cr, lay)
        return True

    def value(self):
        return {'font': self.now}


class MemoryTab(Tab):
    dialog, watched = '14370', (14436, 14442, 14446, 14448)
    grey = (14433, 14434, 14439, 14506, 14507)               # Initial environment, Protected, DPMI
    fields = ((14436, 'conventional', 9819, 40, 640, 40), (14442, 'ems', 9820, 1024, 16384, 1024), (14446, 'xms', 9821, 1024, 16384, 1024))

    def fill_in(self, p):
        none, auto = S('pifpages', 9808), S('pifpages', 9810)
        for n, k, _bad, lo, hi, step in self.fields:
            v = p[k]
            self.combo(n, ([] if k == 'conventional' else [none]) + [auto] + [str(x) for x in range(lo, hi + 1, step)])
            self.w[n].get_child().set_text({'auto': auto, 'none': none}.get(v, v))
        for n in (14434, 14507):
            self.combo(n, [auto], auto)
        self.check(14448, p['hma'])

    def read(self, n, k, lo, hi):
        t = self.w[n].get_child().get_text().strip()
        if t.lower() == S('pifpages', 9810).lower():
            return 'auto'
        if k != 'conventional' and t.lower() == S('pifpages', 9808).lower() or t == '0' and k != 'conventional':
            return 'none'
        return str(int(t)) if re.fullmatch('[0-9]{1,6}', t) and lo <= int(t) <= hi else None

    def wrong(self):
        for n, k, bad, lo, hi, _step in self.fields:
            if self.read(n, k, lo, hi) is None:
                self.w[n].get_child().grab_focus()
                return S('pifpages', bad).replace('%u', str(lo), 1).replace('%u', str(hi), 1)
        return ''

    def value(self):
        return {**{k: self.read(n, k, lo, hi) for n, k, _bad, lo, hi, _step in self.fields}, 'hma': self.check(14448)}


class ScreenTab(Tab):
    dialog, watched = '14371', (14463, 14462, 14466)
    grey = (14469, 14471, 14472)                             # Restore settings, Fast ROM emulation, Dynamic memory allocation

    def fill_in(self, p):
        self.check(14463 if p['full'] else 14462, True)
        self.combo(14466, [S('pifpages', n) for n in (9829, 9830, 9831, 9832)])
        self.w[14466].set_active(LINES.index(p['lines']))

    def value(self):
        return {'full': self.check(14463), 'lines': LINES[max(0, self.w[14466].get_active())]}


class MiscTab(Tab):
    dialog, watched = '14374', (14453, 14457, 14498, 14459, 14500, 14495)
    grey = (14451, 14490, 14491, 14493, 14494, 14489, 14492)  # screen saver; the keys the desktop itself takes
    boxes = ((14453, 'suspend'), (14498, 'exclusive'), (14459, 'warn'), (14500, 'paste'), (14495, 'altenter'))

    def fill_in(self, p):
        for n, k in self.boxes:
            self.check(n, p[k])
        for n in (14451, 14490, 14491, 14493, 14494, 14489, 14492):
            self.check(n, True)
        bar = self.w[14457]
        bar.set_range(0, 100)
        bar.set_increments(1, 10)
        bar.tick_freq = 10
        bar.set_value(p['idle'])
        bar.connect('value-changed', lambda *_: self.touched())
        self.touched = lambda: None

    def __init__(self, s, changed):
        super().__init__(s, changed)
        self.touched = changed

    def value(self):
        return {**{k: self.check(n) for n, k in self.boxes}, 'idle': int(self.w[14457].get_value())}


def tabs(path, changed):
    """the five tabs, or [] when the .pif cannot be read"""
    try:
        s = Settings(path)
    except ValueError:
        return []
    return [t(s, changed) for t in (ProgramTab, FontTab, MemoryTab, ScreenTab, MiscTab)]
