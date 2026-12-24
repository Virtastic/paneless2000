"""Scheduled Task Wizard and the property sheet of a task (Task, Schedule, Settings), over schedtasks.py.
Page geometry as on Windows 2000 (refs/technet-taskwiz-*.gif); the picture beside the pages is drawn here.
A task always runs as the user who made it, so nothing here asks for a password."""
import calendar
import datetime as dt
import math
import os
import pwd
import re
import shlex
import subprocess
import sys

from cplbase import Gtk, Gdk, GLib, Sheet, button, cpl, dry_spawn, icon, message, sunken, DRY, log
from gi.repository import Gio
from hdwwiz import text, _area
from timedate import Calendar
from w2kdlg import mx, my, Etched, GroupBox, UpDown, fill, edge

sys.path.append('/usr/lib/ment2k')
import schedtasks as st  # noqa: E402

KINDS = [('daily', 'Daily'), ('weekly', 'Weekly'), ('monthly', 'Monthly'), ('once', 'Once'), ('startup', 'At System Startup'),
         ('logon', 'At Logon')]


def save(spec, unit=None):
    if DRY:
        log('would save task', unit, spec)
        return unit or 'ment2k-task-test', ''
    return st.save(spec, unit)


# ------------------------------------------------------------------------------------------ fields
class Field(Gtk.Fixed):
    """entry with an up-down inside its right edge"""

    def __init__(self, w, h, right=False):
        super().__init__()
        self.e = Gtk.Entry(); self.e.set_width_chars(1); self.e.set_size_request(w, h)
        self.e.set_alignment(0.0)
        self.put(self.e, 0, 0)
        ud = UpDown(self.step); ud.set_size_request(16, h - 4)
        self.put(ud, w - 18, 2)
        self.cb = None
        self.e.connect('focus-out-event', lambda *_: self.show() or False)
        self.e.connect('changed', lambda *_: self.cb and self.cb())


class Spin(Field):
    def __init__(self, w, value, lo, hi):
        super().__init__(w, 21)
        self.v, self.lo, self.hi = value, lo, hi
        self.e.set_input_purpose(Gtk.InputPurpose.DIGITS)
        self.show()

    def get(self):
        m = re.match(r'\s*(\d+)\s*$', self.e.get_text())
        if m:
            self.v = max(self.lo, min(self.hi, int(m.group(1))))
        return self.v

    def show(self):
        t = str(self.get())
        if self.e.get_text() != t:
            self.e.set_text(t)

    def step(self, d):
        v = self.get() + d
        self.v = self.hi if v < self.lo else self.lo if v > self.hi else v
        self.e.set_text(str(self.v))


class TimeField(Field):
    """h:mm AM; the up-down changes the part under the caret"""

    def __init__(self, w, hhmm):
        super().__init__(w, 21)
        self.v = [int(x) for x in hhmm.split(':')]
        self.e.set_text(self.fmt())

    def fmt(self):
        return st.ftime(dt.time(*self.v))

    def get(self):
        m = re.match(r'\s*(\d{1,2})\s*:\s*(\d{1,2})\s*([AaPp])?', self.e.get_text())
        if m:
            h, mi = int(m.group(1)), int(m.group(2))
            if m.group(3):
                h = h % 12 + (12 if m.group(3) in 'Pp' else 0)
            if h < 24 and mi < 60:
                self.v = [h, mi]
        return '%02d:%02d' % tuple(self.v)

    def show(self):
        self.get()
        if self.e.get_text() != self.fmt():
            self.e.set_text(self.fmt())

    def step(self, d):
        self.get()
        pos, t = self.e.get_position(), self.e.get_text()
        if pos <= t.find(':'):
            self.v[0] = (self.v[0] + d) % 24
        elif pos <= t.find(' ') or t.find(' ') < 0:
            self.v[1] = (self.v[1] + d) % 60
        else:
            self.v[0] = (self.v[0] + 12) % 24
        self.e.set_text(self.fmt())
        self.e.set_position(pos)


class DateField(Gtk.Fixed):
    """m/d/yyyy with a drop-down month"""

    def __init__(self, w, d):
        super().__init__()
        self.d = d or dt.date.today()
        self.cb = self.pop = None
        self.e = Gtk.Entry(); self.e.set_width_chars(1); self.e.set_size_request(w, 21)
        self.put(self.e, 0, 0)
        b = Gtk.DrawingArea(); b.set_size_request(16, 17)
        b.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        b.connect('draw', self._arrow)
        b.connect('button-press-event', lambda *_: self.drop() or True)
        self.put(b, w - 18, 2)
        self.e.set_text(st.fdate(self.d))
        self.e.connect('focus-out-event', lambda *_: self.show() or False)
        self.e.connect('changed', lambda *_: self.cb and self.cb())
        self.e.connect('key-press-event', self._key)

    @staticmethod
    def _arrow(w, cr):
        fill(cr, 0, 0, 16, 17, (212, 208, 200)); edge(cr, 0, 0, 16, 17, 'raised')
        for i in range(4):
            fill(cr, 4 + i, 7 + i, 7 - 2 * i, 1, (0, 0, 0))
        return True

    def _key(self, w, ev):
        step = {Gdk.KEY_Up: 1, Gdk.KEY_Down: -1}.get(ev.keyval)
        if ev.keyval == Gdk.KEY_F4 or (ev.keyval == Gdk.KEY_Down and ev.state & Gdk.ModifierType.MOD1_MASK):
            self.drop()
        elif step:
            self.pick(self.get() + dt.timedelta(step))
        else:
            return False
        return True

    def get(self):
        m = re.match(r'\s*(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{2,4})\s*$', self.e.get_text())
        if m:
            y = int(m.group(3))
            try:
                self.d = dt.date(y + 2000 if y < 100 else y, int(m.group(1)), int(m.group(2)))
            except ValueError:
                pass
        return self.d

    def show(self):
        t = st.fdate(self.get())
        if self.e.get_text() != t:
            self.e.set_text(t)

    def pick(self, d):
        self.d = d
        self.e.set_text(st.fdate(d))

    def drop(self):
        if self.pop:
            self.pop.destroy()
            return
        top = self.get_toplevel()
        self.pop = w = Gtk.Window(type=Gtk.WindowType.POPUP, transient_for=top)
        w.connect('destroy', lambda *_: setattr(self, 'pop', None))
        f = Gtk.Fixed(); w.add(f)
        cal = Calendar(lambda: (self.pick(dt.date(cal.y, cal.m, cal.d)), w.destroy()))
        d = self.get()
        cal.set(d.year, d.month, d.day)

        def head(a, cr):
            fill(cr, 0, 0, 176, 22, (10, 36, 106))
            lay = a.create_pango_layout('%s, %d' % (calendar.month_name[cal.m], cal.y))
            tw, th = lay.get_pixel_size()
            cr.set_source_rgb(1, 1, 1); cr.move_to((176 - tw) // 2, (22 - th) // 2)
            from gi.repository import PangoCairo
            PangoCairo.show_layout(cr, lay)
            for x, s in ((4, -1), (156, 1)):
                fill(cr, x, 3, 16, 16, (212, 208, 200)); edge(cr, x, 3, 16, 16, 'raised')
                for i in range(4):
                    fill(cr, x + (9 - i if s < 0 else 6 + i) - (1 if s < 0 else 0), 4 + 3 + i, 1, 7 - 2 * i, (0, 0, 0)) if s > 0 else \
                        fill(cr, x + 5 + i, 7 + 3 - i, 1, 1 + 2 * i, (0, 0, 0))
            return True
        h = _area(176, 22, head)
        h.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

        def month(_w, ev):
            s = -1 if ev.x < 24 else 1 if ev.x > 152 else 0
            if s:
                n = cal.y * 12 + cal.m - 1 + s
                cal.set(n // 12, n % 12 + 1, cal.d); h.queue_draw()
            return True
        h.connect('button-press-event', month)
        cal.set_size_request(176, 126)
        f.put(h, 0, 0); f.put(cal, 0, 22)
        _, ox, oy = self.e.get_window().get_origin()
        a = self.e.get_allocation()
        w.move(ox + a.x, oy + a.y + a.height)
        w.show_all()
        w.get_window().raise_()
        seat = w.get_display().get_default_seat()
        seat.grab(w.get_window(), Gdk.SeatCapabilities.ALL_POINTING, True, None, None, None)

        def outside(_w, ev):
            aa = w.get_allocation()
            if ev.window is w.get_window() and not (0 <= ev.x < aa.width and 0 <= ev.y < aa.height):
                w.destroy()
            return False
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        w.connect('button-press-event', outside)


def combo(items, active, w):
    c = Gtk.ComboBoxText.new_with_entry()
    c.get_child().set_editable(False); c.get_child().set_can_focus(False); c.get_child().set_width_chars(1)
    for i in items:
        c.append_text(i)
    c.set_active(active)
    c.set_size_request(w, 21)
    return c


# ------------------------------------------------------------------------------------------ programs
def startmenu():
    """[(name, command or .desktop)] of Start > Programs: Windows lists these, not every program file there is"""
    try:
        t = subprocess.run(['ment2k-startmenu', '--dump'], capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    out, inside = [], False
    for l in t.splitlines():
        if not l.startswith(' '):
            inside = l.startswith('Programs  >')
        m = re.match(r'\s+(.+?)    \[(.+)\]$', l)
        if inside and m and m.group(2) != '(internal)' and '://' not in m.group(2):
            out.append((m.group(1), m.group(2)))
    return out


def programs():
    known = {}
    for a in Gio.AppInfo.get_all():
        if isinstance(a, Gio.DesktopAppInfo) and a.get_commandline() and _ok(a):
            args = [x for x in shlex.split(a.get_commandline()) if not re.fullmatch(r'%[a-zA-Z]', x)]
            if args:
                known[a.get_id()] = known[shlex.join(args)] = (a.get_name(), a.get_icon(), shlex.join(args), a.should_show())
    out = {}
    for name, what in startmenu():
        k = known.get(what) or next((v for v in known.values() if v[2].split()[0].rsplit('/', 1)[-1] == what), None)
        if what.endswith('.desktop') and not k:
            continue
        out.setdefault(name, (name, k[1] if k else Gio.ThemedIcon.new('application-x-executable'), k[2] if what.endswith('.desktop') else what))
    rows = list(out.values()) or list({v[2]: v[:3] for v in known.values() if v[3]}.values())
    return sorted(rows, key=lambda r: r[0].casefold())


# The Run field shows a program as Windows names it (the names and commands of Start > Run) and takes it back that way
SYSTEM32 = 'C:\\WINNT\\system32\\'
ELSEWHERE = {'iexplore': 'C:\\Program Files\\Internet Explorer\\', 'msimn': 'C:\\Program Files\\Outlook Express\\', 'winword': 'C:\\Program Files\\Microsoft Office\\Office\\',
             'excel': 'C:\\Program Files\\Microsoft Office\\Office\\', 'powerpnt': 'C:\\Program Files\\Microsoft Office\\Office\\', 'explorer': 'C:\\WINNT\\'}


def table():
    out = []
    try:
        with open('/usr/share/ment2k/startmenu/programs.txt', encoding='utf-8') as f:
            for l in f:
                c = l.rstrip('\n').split('\t')
                if len(c) > 1 and not l.startswith('#') and ' ' not in c[0] and c[1].strip():
                    out.append((c[0], c[1].strip()))
    except OSError:
        pass
    return out


def as_windows(run):
    base = lambda c: ' '.join([os.path.basename(c.split()[0])] + c.split()[1:])        # noqa: E731
    if not run.strip():
        return run
    n = next((n for n, c in table() if base(c) == base(run)), None)
    if n is None:
        return run
    stem = n[:-4] if n.endswith('.exe') else n
    return ELSEWHERE.get(stem, SYSTEM32) + (n if '.' in n else n + '.exe')


def as_command(shown, was):
    if shown == as_windows(was):
        return was
    m = re.match(r'^"?(?:[A-Za-z]:\\(?:[^"\\]+\\)*)?([^"\\\s]+?)(?:\.exe)?"?(\s.*)?$', shown, re.I)
    if m:
        cmd = dict((n.lower(), c) for n, c in reversed(table()))
        c = cmd.get(m.group(1).lower()) or cmd.get(m.group(1).lower() + '.exe')
        if c:
            return c + (m.group(2) or '')
    return shown


def _ok(a):
    try:
        return bool(shlex.split(a.get_commandline())) and not a.get_boolean('Terminal')
    except ValueError:
        return False


def browse(parent):
    d = Gtk.FileChooserDialog(title='Select Program to Schedule', transient_for=parent, action=Gtk.FileChooserAction.OPEN)
    d.add_button('_Open', Gtk.ResponseType.OK); d.add_button('Cancel', Gtk.ResponseType.CANCEL)
    d.set_default_response(Gtk.ResponseType.OK)
    for n, pats in (('Programs', None), ('All Files', ['*'])):
        f = Gtk.FileFilter(); f.set_name(n)
        if pats:
            f.add_pattern('*')
        else:
            for t in ('application/x-executable', 'application/x-pie-executable', 'application/x-shellscript', 'text/x-python',
                      'application/x-desktop', 'application/x-ms-dos-executable', 'application/vnd.microsoft.portable-executable'):
                f.add_mime_type(t)
        d.add_filter(f)
    p = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    if not p:
        return None
    if p.endswith('.desktop'):
        try:
            a = Gio.DesktopAppInfo.new_from_filename(p)
            return a.get_name(), shlex.join(x for x in shlex.split(a.get_commandline()) if not re.fullmatch(r'%[a-zA-Z]', x))
        except (TypeError, ValueError):
            return None
    name = os.path.splitext(os.path.basename(p))[0]
    return name, shlex.quote(p) if os.access(p, os.X_OK) and not p.lower().endswith(('.exe', '.bat', '.msi')) else shlex.join(
        ['ment2k-wine' if p.lower().endswith(('.exe', '.bat', '.msi')) else 'xdg-open', p])


def picture(w, cr):
    """a clock face and a pen, black and white"""
    import cairo
    W, H = 125, 205
    g = cairo.LinearGradient(0, 0, W, H)
    g.add_color_stop_rgb(0, .16, .16, .16); g.add_color_stop_rgb(.5, .55, .55, .55); g.add_color_stop_rgb(1, .12, .12, .12)
    cr.set_source(g); cr.rectangle(0, 0, W, H); cr.fill()
    cr.save(); cr.rectangle(0, 0, W, H); cr.clip()
    cx, cy, R = 40, 96, 92
    g = cairo.RadialGradient(cx - 10, cy - 30, 10, cx, cy, R)
    g.add_color_stop_rgb(0, .93, .93, .93); g.add_color_stop_rgb(.8, .62, .62, .62); g.add_color_stop_rgb(1, .3, .3, .3)
    cr.set_source(g); cr.arc(cx, cy, R, 0, 7); cr.fill()
    cr.set_source_rgb(.1, .1, .1); cr.select_font_face('Times New Roman', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(30)
    for n in range(1, 13):
        a = n * math.pi / 6
        s = str(n); e = cr.text_extents(s)
        cr.move_to(cx + 68 * math.sin(a) - e.width / 2 - e.x_bearing, cy - 68 * math.cos(a) - e.height / 2 - e.y_bearing)
        cr.show_text(s)
    for k in range(60):
        a = k * math.pi / 30
        cr.set_line_width(2 if k % 5 == 0 else .8)
        cr.move_to(cx + 86 * math.sin(a), cy - 86 * math.cos(a)); cr.line_to(cx + 90 * math.sin(a), cy - 90 * math.cos(a)); cr.stroke()
    for a, l, t in ((math.radians(62), 44, 5), (math.radians(20), 64, 3)):
        cr.set_line_width(t); cr.move_to(cx - 12 * math.sin(a), cy + 12 * math.cos(a))
        cr.line_to(cx + l * math.sin(a), cy - l * math.cos(a)); cr.stroke()
    cr.arc(cx, cy, 5, 0, 7); cr.fill()
    cr.translate(118, 205); cr.rotate(math.radians(-38))            # the pen
    g = cairo.LinearGradient(-9, 0, 9, 0)
    g.add_color_stop_rgb(0, .02, .02, .02); g.add_color_stop_rgb(.35, .5, .5, .5); g.add_color_stop_rgb(1, 0, 0, 0)
    cr.set_source(g); cr.move_to(-9, 20); cr.line_to(-9, -62); cr.line_to(-6, -76); cr.line_to(6, -76); cr.line_to(9, -62)
    cr.line_to(9, 20); cr.close_path(); cr.fill()
    cr.set_source_rgb(.88, .88, .88); cr.rectangle(-9, -62, 18, 3); cr.fill()
    cr.move_to(-5, -76); cr.curve_to(-6, -90, -2, -98, 0, -108); cr.curve_to(2, -98, 6, -90, 5, -76); cr.close_path(); cr.fill()
    cr.set_source_rgb(.1, .1, .1); cr.set_line_width(1); cr.move_to(0, -107); cr.line_to(0, -88); cr.stroke()
    cr.restore()
    return True


# ------------------------------------------------------------------------------------------ the wizard
class Page(Gtk.Fixed):
    def at(self, w, x, y, cx=None, cy=None):
        self.put(w, mx(x), my(y))
        if cx:
            w.set_size_request(mx(cx), my(cy) if cy else -1)
            if isinstance(w, Gtk.Label):
                w.set_line_wrap(True); w.set_max_width_chars(1)
        return w


def radios(page, rows, cb):
    first, out = None, {}
    for key, label, x, y in rows:
        r = Gtk.RadioButton.new_with_mnemonic_from_widget(first, label)
        first = first or r
        page.at(r, x, y)
        r.connect('toggled', lambda *_: cb())
        out[key] = r
    return out


class TaskWizard(Gtk.Window):
    W, H = 435, 292

    def __init__(self, *_):
        super().__init__(title='Scheduled Task Wizard')
        self.set_icon_name('ment2k-schedtasks')
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.connect('destroy', Gtk.main_quit)
        self.connect('key-press-event', lambda w, ev: ev.keyval == Gdk.KEY_Escape and (self.destroy() or True))
        self.s = dict(st.DEFAULTS, creator=pwd.getpwuid(os.getuid()).pw_name)
        self.trail = []
        self.ready = False
        root = Gtk.Fixed(); self.add(root)
        root.put(_area(125, 205, picture), 11, 11)
        self.stack = Gtk.Stack(); self.stack.set_size_request(mx(185), 236)
        root.put(self.stack, 11 + mx(90), 11)
        e = Etched('horz'); e.set_size_request(self.W - 22, 2); root.put(e, 11, self.H - 45)
        self.back = self._b('< _Back', self.go_back); self.next = self._b('_Next >', self.go_next)
        self.cancel = self._b('Cancel', self.destroy)
        for b, x in ((self.back, 188), (self.next, 263), (self.cancel, 349)):
            root.put(b, x, self.H - 34)
        pad = Gtk.Box(); pad.set_size_request(self.W, 1); root.put(pad, 0, self.H - 1)
        self.next.set_can_default(True)
        self._pages()
        self.ready = True
        self.show_all(); self.set_default(self.next)
        self.show_page('welcome')

    @staticmethod
    def _b(t, cb):
        b = button(t, cb); b.get_style_context().add_class('ment2k-cpl2-sized'); b.set_size_request(75, 23)
        return b

    def _add(self, name):
        p = Page(); self.stack.add_named(p, name)
        return p

    def _when(self, p, y, date=None):
        """Start time (and Start date)"""
        p.at(text('Select the time and day you want this task to start.'), 0, 0, 176)
        p.at(text('Start time:'), 0, y)
        t = p.at(TimeField(96, self.s['time']), 0, y + 10); t.cb = self.update
        if not date:
            return t, None
        p.at(text('Start date:'), 0, date)
        d = p.at(DateField(96, None), 0, date + 10); d.cb = self.update
        return t, d

    def _pages(self):
        s = self.s
        p = self._add('welcome')
        p.at(text('This wizard helps you schedule a task for Windows to perform.'), 0, 0, 161)
        p.at(text('You select the program you want Windows to run, and then schedule it for a convenient time.'), 0, 23, 161)
        p.at(text('Click Next to continue.'), 0, 56)

        p = self._add('program')
        p.at(text('Click the program you want Windows to run.'), 0, 0)
        p.at(text('To see more programs, click Browse.'), 0, 8)
        self.apps = Gtk.ListStore(Gio.Icon, str, str, str)
        for n, ic, run in programs():
            self.apps.append([ic or Gio.ThemedIcon.new('application-x-executable'), n, '', run])
        tv = self.app = Gtk.TreeView(model=self.apps); tv.set_search_column(1)
        c = Gtk.TreeViewColumn('Application'); pr = Gtk.CellRendererPixbuf(); tr = Gtk.CellRendererText()
        c.pack_start(pr, False); c.pack_start(tr, True); c.add_attribute(pr, 'gicon', 0); c.add_attribute(tr, 'text', 1)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(170); tv.append_column(c)
        tv.append_column(Gtk.TreeViewColumn('Version', Gtk.CellRendererText(), text=2))
        tv.get_selection().connect('changed', lambda *_: self.update())
        tv.connect('row-activated', lambda *_: self.go_next())
        p.at(sunken(tv), 0, 25, 185, 81)
        b = self._b('B_rowse...', self.browse); p.at(b, 135, 114)

        p = self._add('name')
        p.at(text('Type a name for this task.  The task name can be the same name as the program name.'), 0, 0, 176)
        self.name = Gtk.Entry(); self.name.set_width_chars(1); p.at(self.name, 0, 19, 172, 13)
        self.name.connect('changed', lambda *_: self.update())
        self.name.set_activates_default(True)
        p.at(text('Perform this task:'), 0, 42)
        self.kind = radios(p, [('daily', '_Daily', 0, 54), ('weekly', '_Weekly', 0, 66), ('monthly', '_Monthly', 0, 78),
                               ('once', '_One time only', 0, 90), ('startup', 'When my computer _starts', 0, 102),
                               ('logon', 'When I _log on', 0, 114)], self.update)

        p = self._add('daily')
        self.d_time, self.d_date = self._when(p, 13, 103)
        p.at(text('Perform this task:'), 0, 45)
        self.d_how = radios(p, [('day', 'Every D_ay', 0, 57), ('week', '_Weekdays', 0, 69), ('n', '_Every', 0, 82)], self.update)
        self.d_n = p.at(Spin(44, 1, 1, 365), 46, 81); self.d_n.cb = self.update
        p.at(text('days'), 85, 83)

        p = self._add('weekly')
        self.w_time, _ = self._when(p, 12)
        p.at(text('Every'), 0, 46); self.w_n = p.at(Spin(44, 1, 1, 52), 28, 44); p.at(text('weeks'), 65, 46)
        p.at(text('Select the day(s) of the week below:'), 0, 65)
        self.w_days = []
        for i, l in enumerate(('_Monday', 'Tuesda_y', '_Wednesday', 'T_hursday', '_Friday', '_Saturday', 'S_unday')):
            c = Gtk.CheckButton.new_with_mnemonic(l)
            c.connect('toggled', lambda *_: self.update())
            p.at(c, 0 if i < 3 else 66, 77 + 14 * (i if i < 3 else i - 3))
            self.w_days.append(c)

        p = self._add('monthly')
        self.m_time, _ = self._when(p, 13)
        self.m_how = radios(p, [('day', '_Day', 0, 45), ('the', 'T_he', 0, 61)], self.update)
        self.m_day = p.at(Spin(44, 1, 1, 31), 35, 44)
        self.m_nth = p.at(combo(st.NTH, 0, 90), 35, 60)
        self.m_wd = p.at(combo(st.DAYS, 0, 90), 101, 60)
        p.at(text('Of the month(s):'), 0, 82)
        self.m_mon = []
        for i, l in enumerate(('_Jan', '_Feb', '_Mar', '_Apr', 'Ma_y', 'J_un', 'Ju_l', 'Au_g', '_Sep', '_Oct', 'No_v', 'D_ec')):
            c = Gtk.CheckButton.new_with_mnemonic(l); c.set_active(True)
            c.connect('toggled', lambda *_: self.update())
            p.at(c, 44 * (i // 3), 95 + 14 * (i % 3))
            self.m_mon.append(c)

        p = self._add('once')
        self.o_time, self.o_date = self._when(p, 15, 50)

        p = self._add('finish')
        p.at(text('You have successfully scheduled the following task:'), 0, 0, 178)
        p.at(icon('ment2k-task', 32), 0, 10)
        self.f_name = p.at(text(''), 26, 15, 150)
        p.at(text('Windows will perform this task:'), 0, 36)
        self.f_when = p.at(text(''), 0, 47, 173)
        self.f_adv = Gtk.CheckButton.new_with_mnemonic('Open _advanced properties for this task when I click Finish.')
        l = self.f_adv.get_child(); l.set_line_wrap(True); l.set_max_width_chars(1); l.set_xalign(0)
        p.at(self.f_adv, 0, 82, 176, 19)
        p.at(text('Click Finish to add this task to your Windows schedule.'), 0, 108, 175)

    # ---- navigation
    @property
    def page(self):
        return self.stack.get_visible_child_name()

    def picked(self, group):
        return next(k for k, r in group.items() if r.get_active())

    def update(self):
        if not self.ready:
            return
        p = self.page
        self.m_day.set_sensitive(self.m_how['day'].get_active())
        self.d_n.set_sensitive(self.d_how['n'].get_active())
        for c in (self.m_nth, self.m_wd):
            c.set_sensitive(self.m_how['the'].get_active())
        ok = {'program': lambda: self.app.get_selection().get_selected()[1] is not None or bool(self.s['run'] and self.s.get('_file')),
              'name': lambda: bool(self.name.get_text().strip()),
              'weekly': lambda: any(c.get_active() for c in self.w_days),
              'monthly': lambda: any(c.get_active() for c in self.m_mon)}.get(p, lambda: True)()
        self.next.set_sensitive(ok)
        self.back.set_sensitive(bool(self.trail))
        self.next.set_label('Finish' if p == 'finish' else '_Next >')

    def show_page(self, n):
        self.stack.set_visible_child_name(n)
        self.update()
        when = getattr(self, {'daily': 'd', 'weekly': 'w', 'monthly': 'm', 'once': 'o'}.get(n, '-') + '_time', None)
        {'program': self.app, 'name': self.name}.get(n, when.e if when else self.next).grab_focus()

    @staticmethod
    def clean(name):
        """a program name as a task name: Add/Remove Programs -> Add-Remove Programs"""
        return ''.join('-' if c in st.BAD_NAME else c for c in name).strip()

    def go_back(self):
        if self.trail:
            self.show_page(self.trail.pop())

    def goto(self, n):
        self.trail.append(self.page)
        self.show_page(n)

    def browse(self):
        r = browse(self)
        if r:
            self.app.get_selection().unselect_all()
            self.s.update(run=r[1], _file=True)
            self.name.set_text(self.clean(r[0]))
            self.goto('name')

    def go_next(self):
        p, s = self.page, self.s
        if not self.next.get_sensitive():
            return
        if p == 'welcome':
            self.goto('program')
        elif p == 'program':
            m, it = self.app.get_selection().get_selected()
            if it:
                if s['run'] != m[it][3]:
                    self.name.set_text(self.clean(m[it][1]))
                s.update(run=m[it][3], _file=False)
            self.goto('name')
        elif p == 'name':
            n = self.name.get_text().strip()
            if any(c in st.BAD_NAME for c in n):
                message(self, 'The task name may not contain the characters <, >, :, /, \\, or |.', Gtk.MessageType.ERROR)
                return
            old = next((t for t in st.own_tasks() if t.name.casefold() == n.casefold()), None)
            if old and not self.ask('A task with the name %s already exists.  Do you want to replace it?' % n):
                return
            s.update(name=n, kind=self.picked(self.kind)); self.old = old
            self.goto(s['kind']) if s['kind'] in ('daily', 'weekly', 'monthly', 'once') else self.finish()
        elif p == 'finish':
            spec = {k: v for k, v in s.items() if not k.startswith('_')}
            unit, err = save(spec, self.old.unit if self.old else None)
            if err:
                message(self, 'The new task could not be created\n\n' + err, Gtk.MessageType.ERROR)
                return
            if self.f_adv.get_active():
                dry_spawn(['ment2k-cpl2', 'taskprops', 'user', unit])
            self.destroy()
        else:
            self.collect(p)
            if p == 'monthly' and not s['nth'] and st.next_run(s) is None:
                message(self, 'The day of the month to run is set to %d. This day is not valid for the month(s) selected, so the '
                        'task will not run.' % s['day'], Gtk.MessageType.WARNING)
                return
            self.finish()

    def collect(self, p):
        s, today = self.s, dt.date.today().isoformat()
        if p == 'daily':
            how = self.picked(self.d_how)
            s.update(time=self.d_time.get(), start=self.d_date.get().isoformat(), weekdays=how == 'week',
                     every=self.d_n.get() if how == 'n' else 1)
        elif p == 'weekly':
            s.update(time=self.w_time.get(), start=today, every=self.w_n.get(),
                     days=[i for i, c in enumerate(self.w_days) if c.get_active()])
        elif p == 'monthly':
            the = self.m_how['the'].get_active()
            s.update(time=self.m_time.get(), start=today, day=self.m_day.get(), nth=st.NTH[self.m_nth.get_active()] if the else '',
                     days=[self.m_wd.get_active()] if the else [], months=[i + 1 for i, c in enumerate(self.m_mon) if c.get_active()])
        else:
            s.update(time=self.o_time.get(), start=self.o_date.get().isoformat())

    def finish(self):
        self.f_name.set_text(self.s['name'])
        self.f_when.set_text(st.text(self.s))
        self.goto('finish')

    def ask(self, q):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=q)
        d.set_title(self.get_title())
        r = d.run() == Gtk.ResponseType.YES
        d.destroy()
        return r


# ------------------------------------------------------------------------------------------ the property sheet
class TaskSheet(Sheet):
    def __init__(self, scope='user', unit='', *_):
        t = self.t = st.find(scope == 'user', unit)
        if t is None:
            message(None, 'The properties for this item are not available.', Gtk.MessageType.ERROR, title='Scheduled Tasks')
            sys.exit(1)
        super().__init__(t.name, 'ment2k-task', apply_cb=self.store)
        own = t.spec is not None
        s = self.s = dict(t.spec or st.DEFAULTS)
        ch = lambda *_: self.changed()
        # ---- Task
        p = Page(); p.set_size_request(mx(253), my(218))
        self.page('Task', p); p.set_border_width(0)
        p.at(icon('ment2k-task', 32), 7, 7)
        p.at(text('C:\\WINNT\\Tasks\\%s.job' % t.name if own else t.path), 37, 11, 209)
        e = Etched('horz'); p.at(e, 7, 34, 239); e.set_size_request(mx(239), 2)
        self.f = {}

        def entry(key, label, y, ly, val, cx=186):
            p.at(text(label), 7, ly)
            w = self.f[key] = Gtk.Entry(text=val); w.set_width_chars(1); w.connect('changed', ch); w.set_activates_default(True)
            return p.at(w, 61, y, cx, 14)
        entry('run', 'Run:', 42, 45, as_windows(s['run']))
        b = p.at(self._b('Browse...', self.browse), 193, 60)
        entry('dir', 'Start in:', 82, 85, s['dir'])
        p.at(text('Comments:'), 7, 102)
        tv = self.comments = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD); tv.get_buffer().set_text(s['comments'])
        tv.get_buffer().connect('changed', ch); sw = p.at(sunken(tv), 61, 100, 186, 32)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)   # a scroll bar would not fit in this height
        e = Etched('horz'); p.at(e, 7, 139); e.set_size_request(mx(239), 2)
        entry('as', 'Run as:', 147, 150, (s['creator'] or t.creator) if own else 'SYSTEM', 93).set_sensitive(False)
        p.at(self._b('Set password...', None), 163, 147, 83, 14)
        self.enabled = Gtk.CheckButton.new_with_mnemonic('_Enabled (scheduled task runs at specified time)')
        self.enabled.set_active(s['enabled'] if own else True); self.enabled.connect('toggled', ch); p.at(self.enabled, 7, 203)
        if not own:
            for w in list(self.f.values()) + [tv, b, self.enabled]:
                w.set_sensitive(False)
            q = Page(); self.page('Schedule', q); q.set_border_width(0)
            q.at(icon('ment2k-task', 32), 7, 7); q.at(text(t.schedule), 37, 11, 205)
            self.show_all()
            return
        self._schedule(ch)
        self._settings(ch)
        self.show_all()
        self._kind()

    @staticmethod
    def _b(t, cb):
        b = button(t, cb); b.get_style_context().add_class('ment2k-cpl2-sized'); b.set_size_request(80, 23)
        return b

    def _schedule(self, ch):
        s = self.s
        p = Page(); self.page('Schedule', p); p.set_border_width(0)
        p.at(icon('ment2k-task', 32), 7, 7)
        self.words = p.at(text(''), 37, 11, 205)
        e = Etched('horz'); p.at(e, 7, 49); e.set_size_request(mx(239), 2)
        p.at(text('Schedule Task:'), 7, 58); p.at(text('Start time:'), 100, 58)
        self.kind = p.at(combo([l for _, l in KINDS], [k for k, _ in KINDS].index(s['kind']), 130), 7, 69)
        self.time = p.at(TimeField(102, s['time']), 100, 69)
        upd = lambda *_: (self.changed(), self._words())
        self.kind.connect('changed', lambda *_: (self._kind(), upd())); self.time.cb = upd
        self.box = p.at(GroupBox(''), 7, 89, 239, 84)
        self.sub = Gtk.Stack(); self.sub.set_size_request(mx(229), my(70)); p.at(self.sub, 12, 100)
        self.g = {}
        start = st.day(s['start'])
        q = self.g['daily'] = Page()
        q.at(text('Every'), 5, 6); self.dn = q.at(Spin(66, s['every'], 1, 365), 30, 4); self.dn.cb = upd; q.at(text('day(s)'), 80, 6)
        self.wd = Gtk.CheckButton.new_with_mnemonic('_Weekdays only'); self.wd.set_active(s['weekdays'])
        self.wd.connect('toggled', upd); q.at(self.wd, 5, 24)
        q = self.g['weekly'] = Page()
        q.at(text('Every'), 5, 6); self.wn = q.at(Spin(63, s['every'], 1, 52), 30, 4); self.wn.cb = upd; q.at(text('week(s) on:'), 78, 6)
        self.days = []
        for i, d in enumerate(st.DAYS):
            c = Gtk.CheckButton(label=d[:3]); c.set_active(i in s['days'] if s['kind'] == 'weekly' else i == dt.date.today().weekday())
            c.connect('toggled', upd); q.at(c, 124 if i < 5 else 178, 4 + 12 * (i if i < 5 else i - 5)); self.days.append(c)
        q = self.g['monthly'] = Page()
        self.how = radios(q, [('day', 'Da_y', 0, 6), ('the', 'Th_e', 0, 24)], upd)
        self.md = q.at(Spin(45, s['day'], 1, 31), 34, 4); self.md.cb = upd; q.at(text('of the month(s)'), 68, 7)
        self.nth = q.at(combo(st.NTH, st.NTH.index(s['nth']) if s['nth'] else 0, 78), 34, 23)
        self.mw = q.at(combo(st.DAYS, s['days'][0] if s['days'] else 0, 96), 91, 23); q.at(text('of the month(s)'), 160, 25)
        self.nth.connect('changed', upd); self.mw.connect('changed', upd)
        self.how['the' if s['nth'] else 'day'].set_active(True)
        self.months = list(s['months'])
        q.at(self._b('Select _Months', self.pick_months), 0, 47).set_size_request(mx(60), 23)
        q = self.g['once'] = Page()
        q.at(text('Run on:'), 5, 6); self.on = q.at(DateField(120, start), 40, 4); self.on.cb = upd
        self.g['startup'] = self.g['logon'] = None
        for k, q in self.g.items():
            if q:
                self.sub.add_named(q, k)
        self.sub.add_named(Page(), 'none')

    def _settings(self, ch):
        s = self.s
        p = Page(); self.page('Settings', p); p.set_border_width(0)

        def check(label, y, on, live=True, x=16):
            c = Gtk.CheckButton.new_with_mnemonic(label); c.set_active(on); c.set_sensitive(live); c.connect('toggled', ch)
            return p.at(c, x, y)
        p.at(GroupBox('Scheduled Task Completed'), 8, 6, 238, 44)
        self.delete = check('_Delete the task if it is not scheduled to run again.', 16, s['delete'])
        self.stop = check('S_top the task if it runs for:', 32, bool(s['limit']))
        lim = s['limit'] or 72 * 60
        self.hh = p.at(Spin(50, lim // 60, 0, 999), 118, 31); p.at(text('hour(s)'), 154, 33)
        self.mm = p.at(Spin(42, lim % 60, 0, 59), 181, 31); p.at(text('minute(s).'), 211, 33)
        self.hh.cb = self.mm.cb = ch
        p.at(GroupBox('Idle Time'), 8, 56, 238, 88)                     # systemd timers know no idle time: all grey
        check('_Only start the task if the computer has been idle for at least:', 66, False, False)
        for y, words in ((79, ''), (107, 'If the computer has not been idle that long, retry for up to:')):
            if words:
                p.at(text(words), 32, y - 11).set_sensitive(False)
            n = p.at(Spin(55, 0, 0, 999), 32, y); n.e.set_text(''); n.set_sensitive(False)
            p.at(text('minute(s)'), 73, y + 2).set_sensitive(False)
        check('Stop the task if the comp_uter ceases to be idle.', 126, False, False)
        p.at(GroupBox('Power Management'), 8, 150, 238, 62)
        self.ac = check("Don't start the task if the computer is running on _batteries.", 160, s['ac_only'])
        check('Stop the task if batter_y mode begins.', 176, False, False)
        check('_Wake the computer to run this task.', 192, False, False)

    def _kind(self):
        k = KINDS[self.kind.get_active()][0]
        self.time.set_sensitive(k not in ('startup', 'logon'))
        self.sub.set_visible_child_name(k if self.g[k] else 'none')
        self.box.set_visible(bool(self.g[k]))
        self.box.set_text({'daily': 'Schedule Task Daily', 'weekly': 'Schedule Task Weekly', 'monthly': 'Schedule Task Monthly ',
                           'once': 'Schedule Task Once'}.get(k, ''))
        self.box.queue_draw()
        self._words()

    def _words(self):
        self.words.set_text(st.text(self.spec()))

    def pick_months(self):
        d = Gtk.Dialog(title='Select Months', transient_for=self, modal=True); d.set_resizable(False)
        p = Page(); p.set_size_request(mx(251), my(153)); d.get_content_area().add(p)
        p.at(text('Please select the months you would like the task to run.'), 7, 8)
        cs = []
        for i, l in enumerate(('_January', '_February', '_March', '_April', 'Ma_y', 'J_une', 'Ju_ly', 'Au_gust', '_September', '_October',
                               '_November', '_December')):
            c = Gtk.CheckButton.new_with_mnemonic(l); c.set_active(i + 1 in self.months); p.at(c, 21 if i < 6 else 149, 26 + 17 * (i % 6))
            cs.append(c)
        ok = self._b('OK', lambda: d.response(1)); p.at(ok, 57, 132); p.at(self._b('Cancel', lambda: d.response(2)), 129, 132)
        for c in cs:
            c.connect('toggled', lambda *_: ok.set_sensitive(any(x.get_active() for x in cs)))
        d.show_all()
        if d.run() == 1:
            self.months = [i + 1 for i, c in enumerate(cs) if c.get_active()]
            self.changed(); self._words()
        d.destroy()

    def browse(self):
        r = browse(self)
        if r:
            self.f['run'].set_text(as_windows(r[1]))

    def spec(self):
        s = dict(self.s)
        b = self.comments.get_buffer()
        k = KINDS[self.kind.get_active()][0]
        s.update(run=as_command(self.f['run'].get_text().strip(), self.s['run']), dir=self.f['dir'].get_text().strip(), enabled=self.enabled.get_active(),
                 comments=b.get_text(b.get_start_iter(), b.get_end_iter(), False), kind=k, time=self.time.get(),
                 weekdays=k == 'daily' and self.wd.get_active(), every={'daily': self.dn, 'weekly': self.wn}.get(k, self.dn).get(),
                 nth='', days=[], months=self.months, delete=self.delete.get_active(), ac_only=self.ac.get_active(),
                 limit=max(1, self.hh.get() * 60 + self.mm.get()) if self.stop.get_active() else 0)
        if k == 'weekly':
            s['days'] = [i for i, c in enumerate(self.days) if c.get_active()]
        elif k == 'monthly':
            s['day'] = self.md.get()
            if self.how['the'].get_active():
                s['nth'], s['days'] = st.NTH[self.nth.get_active()], [self.mw.get_active()]
        elif k == 'once':
            s['start'] = self.on.get().isoformat()
        s['start'] = s['start'] or dt.date.today().isoformat()
        return s

    def problem(self, s):
        try:
            argv = shlex.split(s['run'])
        except ValueError:
            argv = []
        if not argv or not GLib.find_program_in_path(argv[0]):
            return "The name '%s' specified in the Run box is not valid. Make sure the path and filename are correct." % as_windows(s['run'])
        if s['dir'] and not os.path.isdir(s['dir']):
            return "The folder '%s' specified in the Start In box is not valid. Make sure that the folder exists and that the path " \
                   "is correct." % s['dir']
        if s['kind'] == 'weekly' and not s['days']:
            return 'Trigger has not been set to valid values'
        return ''

    def store(self):
        s = self.spec()
        err = self.problem(s)
        if not err:
            err = save(s, self.t.unit)[1]
            err = 'Unable to update the task\n\n' + err if err else ''
        if err:
            message(self, err, Gtk.MessageType.ERROR)
            return False
        self.s = s
        return True

    def on_apply(self):
        if self.store():
            self.apply.set_sensitive(False)

    def on_ok(self):
        if not self.apply.get_sensitive() or self.store():
            self.destroy()
