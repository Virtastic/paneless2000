"""Scheduled Task Wizard and the property sheet of a task (Task, Schedule, Settings), over schedtasks.py.
Page geometry as on Windows 2000 (refs/technet-taskwiz-*.gif); the picture beside the pages is drawn here.
A task always runs as the user who made it. With the password of that user it also runs when nobody is logged on: the password is
checked, and not kept."""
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
import paneless_policy
from hdwwiz import text, _area
from timedate import Calendar
from wizard97 import enter
from w2kdlg import mx, my, DlgPage, Etched, GroupBox, UpDown, add_page, dialog, fill, edge

sys.path.append('/usr/lib/paneless')
import schedtasks as st  # noqa: E402
from w2kdlg import list_only  # noqa: E402

KINDS = [('daily', 'Daily'), ('weekly', 'Weekly'), ('monthly', 'Monthly'), ('once', 'Once'), ('startup', 'At System Startup'),
         ('logon', 'At Logon')]


def save(spec, unit=None):
    if DRY:
        log('would save task', unit, spec)
        return unit or 'paneless-task-test', ''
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
        v = st.region.parse_time(self.e.get_text())
        if v:
            self.v = list(v[:2])
        return '%02d:%02d' % tuple(self.v)

    def show(self):
        self.get()
        if self.e.get_text() != self.fmt():
            self.e.set_text(self.fmt())

    def step(self, d):
        self.get()
        pos, t = self.e.get_position(), self.e.get_text()
        if pos <= len(re.match(r'\d*', t).group()):
            self.v[0] = (self.v[0] + d) % 24
        elif pos <= t.find(' ') or t.find(' ') < 0:
            self.v[1] = (self.v[1] + d) % 60
        else:
            self.v[0] = (self.v[0] + 12) % 24
        self.e.set_text(self.fmt())
        self.e.set_position(pos)


class DateField(Gtk.Fixed):
    """The short date with a drop-down month"""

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
        v = st.region.parse_date(self.e.get_text())
        self.d = dt.date(*v) if v else self.d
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
    list_only(c); c.get_child().set_width_chars(1)
    for i in items:
        c.append_text(i)
    c.set_active(active)
    c.set_size_request(w, 21)
    return c


# ------------------------------------------------------------------------------------------ programs
def startmenu():
    """[(name, command or .desktop)] of Start > Programs: Windows lists these, not every program file there is"""
    try:
        t = subprocess.run(['paneless-startmenu', '--dump'], capture_output=True, text=True, timeout=15).stdout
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
        with open('/usr/share/paneless/startmenu/programs.txt', encoding='utf-8') as f:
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
        ['paneless-wine' if p.lower().endswith(('.exe', '.bat', '.msi')) else 'xdg-open', p])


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


def account_name():
    import socket
    return '%s\\%s' % (socket.gethostname().split('.')[0].upper(), pwd.getpwuid(os.getuid()).pw_name)


def check_password(parent, first, again):
    """True: right; False: left empty although the account has one (the task only runs while the user is logged on); None: to be typed again"""
    pw = first.get_text()
    if pw != again.get_text():
        message(parent, 'The passwords do not match. Please try again', Gtk.MessageType.ERROR)
    elif st.password_ok(pw):
        return True
    elif not pw:
        return False
    else:
        message(parent, 'Logon failure: unknown user name or bad password.', Gtk.MessageType.ERROR)
    first.set_text(''); again.set_text(''); first.grab_focus()
    return None


class Missed:
    """Advanced > Notify Me of Missed Tasks"""

    def __init__(self, *_):
        message(None, 'Some tasks did not execute at their scheduled times because the Task Scheduler Service was not running.  You can view the list of '
                'missed tasks, and attempt to run them again, from within the Scheduled Tasks folder.', Gtk.MessageType.WARNING, title='Task Scheduler')
        sys.exit(0)


class TaskWizard(Gtk.Window):
    W, H = 435, 292

    def __init__(self, *_):
        super().__init__(title='Scheduled Task Wizard')
        self.set_icon_name('paneless-schedtasks')
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.connect('destroy', Gtk.main_quit)
        self.connect('key-press-event', lambda w, ev: ev.keyval == Gdk.KEY_Escape and (self.destroy() or True) or enter(w, ev))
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
        b = button(t, cb); b.get_style_context().add_class('paneless-cpl2-sized'); b.set_size_request(75, 23)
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
        b = self._b('B_rowse...', self.browse); p.at(b, 135, 114); b.set_sensitive(not paneless_policy.on('TaskBrowse'))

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

        p = self._add('account')                    # mstask.dll 308
        p.at(text('Enter the name and password of a user.  The task will run as if it were started by that user.'), 0, 0, 172)
        self.a_name, self.a_pw, self.a_again = Gtk.Entry(), Gtk.Entry(), Gtk.Entry()
        for e, l, y in ((self.a_name, 'Enter the user n_ame:', 34), (self.a_pw, 'Enter the _password:', 53), (self.a_again, '_Confirm password:', 72)):
            l = Gtk.Label.new_with_mnemonic(l); l.set_xalign(0); l.set_mnemonic_widget(e)
            p.at(l, 0, y)
            e.set_width_chars(1); e.set_activates_default(True); e.set_visibility(e is self.a_name)
            p.at(e, 79, y - 2, 93, 12)
        self.a_name.set_text(account_name()); self.a_name.set_sensitive(False)       # a task runs as the user who made it

        p = self._add('finish')
        p.at(text('You have successfully scheduled the following task:'), 0, 0, 178)
        p.at(icon('paneless-task', 32), 0, 10)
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
        {'program': self.app, 'name': self.name, 'account': self.a_pw}.get(n, when.e if when else self.next).grab_focus()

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
            self.goto(s['kind']) if s['kind'] in ('daily', 'weekly', 'monthly', 'once') else self.goto('account')
        elif p == 'account':
            ok = check_password(self, self.a_pw, self.a_again)
            if ok is not None:
                s['away'] = ok
                self.finish()
        elif p == 'finish':
            spec = {k: v for k, v in s.items() if not k.startswith('_')}
            unit, err = save(spec, self.old.unit if self.old else None)
            if err:
                message(self, 'The new task could not be created\n\n' + err, Gtk.MessageType.ERROR)
                return
            if not s['away']:
                message(self, 'The new task has been created, but may not run because the account information could not be set.\n\n'
                        'It will run only while you are logged on.', Gtk.MessageType.WARNING)
            if self.f_adv.get_active():
                dry_spawn(['paneless-cpl2', 'taskprops', 'user', unit])
            self.destroy()
        else:
            self.collect(p)
            if p == 'monthly' and not s['nth'] and st.next_run(s) is None:
                message(self, 'The day of the month to run is set to %d. This day is not valid for the month(s) selected, so the '
                        'task will not run.' % s['day'], Gtk.MessageType.WARNING)
                return
            self.goto('account')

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


# ------------------------------------------------------------------------------------------ the property sheet (mstask.dll 401-403)
GROUPS = {'daily': (0, range(1701, 1706)), 'weekly': (250, range(1711, 1723)), 'monthly': (500, range(1731, 1741)),
          'once': (750, range(1761, 1764)), 'idle': (1000, range(1764, 1769)), 'startup': (0, ()), 'logon': (0, ())}
MONTH_IDS = 1742
REPEAT_UNITS = ('minutes', 'hours')


def rules(p):
    """The lines of these templates (a sunken frame, one unit high) are etched"""
    for w in p.get_children():
        if isinstance(w, Etched) and w.kind == 'blackframe':
            w.kind = 'horz'
            x, y, cx, _cy = w._w2k_rect
            w._w2k_rect = (x, y, cx, 2)
    return p


class TaskSheet(Sheet):
    def __init__(self, scope='user', unit='', *_):
        t = self.t = st.find(scope == 'user', unit)
        if t is None:
            message(None, 'The properties for this item are not available.', Gtk.MessageType.ERROR, title='Scheduled Tasks')
            sys.exit(1)
        super().__init__(t.name, 'paneless-task', apply_cb=self.store)
        own = t.spec is not None
        s = self.s = dict(t.spec or st.DEFAULTS)
        self.quiet = True
        # ---- Task
        p = self.p = add_page(self, rules(DlgPage('mstask', 401, custom={500: lambda c: icon('paneless-task', 32), 1000: self._set_password})))
        p.text(1650, 'C:\\WINNT\\Tasks\\%s.job' % t.name if own else t.path)
        p.text(1654, as_windows(s['run']))
        p.text(1667, s['dir'])
        p.w[1652].get_buffer().set_text(s['comments'])
        p.outer[1652].set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)       # a scroll bar would not fit in this height
        p.text(1659, (s['creator'] or t.creator) if own else 'SYSTEM')
        p.sensitive(1659, False)
        p.check(1664, s['enabled'] if own else True)
        for i in (1654, 1667):
            p.w[i].set_activates_default(True)
        if not own:
            for i in (1654, 1667, 1652, 1664):
                p.sensitive(i, False)
            q = Page(); self.page('Schedule', q); q.set_border_width(0)
            q.at(icon('paneless-task', 32), 7, 7); q.at(text(t.schedule), 37, 11, 205)
            self.show_all()
            return
        p.click(1655, self.browse)
        if paneless_policy.on('TaskBrowse'):                       # gpedit.msc: neither another program nor another folder
            for i in (1655, 1654, 1667):
                p.sensitive(i, False)
        self.ts, self.cur = st.triggers(s), 0
        for x in self.ts:
            if x['kind'] == 'daily' and x['weekdays']:      # the wizard's "Weekdays" is a weekly schedule here, as in Windows 2000
                x.update(kind='weekly', weekdays=False, every=1, days=[0, 1, 2, 3, 4])
        self._schedule()
        self._settings()
        self.quiet = False
        self.show_all()
        self._multiple()
        p.watch(self._edit)
        p.w[1652].get_buffer().connect('changed', lambda *_: self.changed())
        self.load()

    def _set_password(self, _c):
        b = Gtk.Button.new_with_mnemonic('_Set password...')
        b.get_style_context().add_class('paneless-button')
        b.set_sensitive(self.t.spec is not None)
        b.connect('clicked', lambda *_: self.set_password())
        return b

    def set_password(self):
        """Set Account Information: with the right password the task also runs when the user is not logged on. It is checked, and not kept."""
        d = dialog(self, 'mstask', 103)
        p = d.page
        p.text(1008, account_name()); p.sensitive(1008, False)
        for i in (1011, 1012):
            p.w[i].set_visibility(False); p.w[i].set_activates_default(True)
        d.show_all(); p.w[1011].grab_focus()
        while d.run() == Gtk.ResponseType.OK:
            ok = check_password(d, p.w[1011], p.w[1012])
            if ok is not None:
                if self.s['away'] != ok:
                    self.s['away'] = ok
                    self.changed()
                if not ok:
                    message(d, 'The account information could not be set.\n\nThe task will run only while you are logged on.', Gtk.MessageType.WARNING)
                break
        d.destroy()

    def _edit(self):
        if not self.quiet:
            self.changed()

    # ---- Schedule
    def _schedule(self):
        def picker(c):
            w = c.px()[2]
            return TimeField(w, '09:00') if c.id == 1691 else DateField(w, None)
        q = self.q = DlgPage('mstask', 402, custom={500: lambda c: icon('paneless-task', 32), 1691: picker, 1763: picker})
        rules(q)
        q.dw = 253                    # the groups of the other kinds lie beside the page in the template
        q.set_size_request(mx(253), my(218))
        for k, (dx, ids) in GROUPS.items():
            for i in ids:
                r = q.outer[i]._w2k_rect
                q.move_ctrl(i, x=r[0] - mx(dx))
        add_page(self, q)
        self.kinds = KINDS + [('idle', 'When idle')]
        q.combo(1690, [n for _k, n in self.kinds])
        q.combo(1737, st.NTH)
        q.combo(1738, st.DAYS)
        for ud, e, lo, hi in ((1704, 1703, 1, 365), (1714, 1713, 1, 52), (1734, 1733, 1, 31), (1767, 1766, 1, 999)):
            q.updown(ud, e, lo, hi)
        q.click(1694, self.new)
        q.click(1695, self.remove)
        q.click(1696, self.advanced)
        q.click(1740, self.pick_months)
        q.check(1676, len(self.ts) > 1)
        q.w[1676].connect('toggled', lambda *_: self._multiple())
        q.w[1692].connect('changed', self._chosen)
        q.w[1690].connect('changed', lambda *_: (self._kind(), self.take()))
        q.watch(self.take, [i for _d, ids in GROUPS.values() for i in ids])
        q.w[1691].cb = q.w[1763].cb = self.take

    def number(self, page, cid, lo, hi):
        try:
            return min(hi, max(lo, int(page.text(cid))))
        except ValueError:
            return lo

    def load(self):
        """show schedule number `cur`"""
        t, q = self.ts[self.cur], self.q
        self.quiet = True
        q.w[1690].set_active([k for k, _n in self.kinds].index(t['kind']))
        q.w[1691].e.set_text(st.ftime(st.hm(t)))
        q.w[1763].pick(st.day(t['start']) or dt.date.today())
        q.text(1703, str(t['every'] if t['kind'] == 'daily' else 1))
        q.text(1713, str(t['every'] if t['kind'] == 'weekly' else 1))
        for i in range(7):
            q.check(1716 + i, i in t['days'] if t['kind'] == 'weekly' else i == dt.date.today().weekday())
        q.check(1736 if t['nth'] else 1732, True)
        q.text(1733, str(t['day']))
        q.w[1737].set_active(st.NTH.index(t['nth']) if t['nth'] else 0)
        q.w[1738].set_active(t['days'][0] if t['days'] and t['nth'] else 0)
        q.text(1766, str(t['idle']))
        self.months = list(t['months'])
        self.quiet = False
        self._kind()
        self._words()

    def take(self):
        """the controls -> schedule number `cur`"""
        if self.quiet:
            return
        q, t = self.q, self.ts[self.cur]
        k = self.kinds[q.w[1690].get_active()][0]
        was = dict(t)
        t.update(kind=k, time=q.w[1691].get(), nth='', days=[], months=self.months)
        t['every'] = self.number(q, 1713, 1, 52) if k == 'weekly' else self.number(q, 1703, 1, 365) if k == 'daily' else 1
        if k != 'daily' or t['every'] != was['every']:
            t['weekdays'] = False
        if k == 'weekly':
            t['days'] = [i for i in range(7) if q.check(1716 + i)]
        elif k == 'monthly':
            t['day'] = self.number(q, 1733, 1, 31)
            if q.check(1736):
                t['nth'], t['days'] = st.NTH[q.w[1737].get_active()], [q.w[1738].get_active()]
        elif k == 'once':
            t['start'] = q.w[1763].get().isoformat()
        elif k == 'idle':
            t['idle'] = self.number(q, 1766, 1, 999)
        if k in st.EVENTS or k == 'once':
            t['end'] = ''
        if k in st.EVENTS:
            t['repeat'] = 0
        t['start'] = t['start'] or dt.date.today().isoformat()
        by_day = q.check(1732)
        for i, on in ((1733, by_day), (1734, by_day), (1737, not by_day), (1738, not by_day)):
            q.sensitive(i, on)
        self._words()
        if t != was:
            self.changed()

    def _kind(self):
        q = self.q
        k = self.kinds[q.w[1690].get_active()][0]
        for i in (1691, 1696):
            q.sensitive(i, k not in st.EVENTS)
        for g, (_dx, ids) in GROUPS.items():
            for i in ids:
                q.outer[i].set_visible(g == k)

    def _words(self):
        words = st.text(self.ts[self.cur]) if self.ts else '<Task not scheduled>'
        self.q.text(1693, words)
        self.quiet = True
        self.q.combo(1692, ['%d. %s' % (i + 1, st.text(t)) for i, t in enumerate(self.ts)])
        self.q.w[1692].set_active(self.cur)
        self.quiet = False
        self.q.sensitive(1695, len(self.ts) > 1)

    def _chosen(self, w):
        if not self.quiet and w.get_active() >= 0 and w.get_active() != self.cur:
            self.cur = w.get_active()
            self.load()

    def _multiple(self):
        """Show multiple schedules: the list with New and Delete, or the words. It cannot be switched off while there are several."""
        on = self.q.check(1676) or len(self.ts) > 1
        for i in (1692, 1694, 1695):
            self.q.outer[i].set_visible(on)
        for i in (500, 1693):
            self.q.outer[i].set_visible(not on)
        self.q.sensitive(1676, len(self.ts) < 2)

    def new(self):
        self.ts.append(dict({k: st.DEFAULTS[k] for k in st.TRIGGER}, start=dt.date.today().isoformat()))
        self.cur = len(self.ts) - 1
        self.load(); self._multiple(); self.changed()

    def remove(self):
        if len(self.ts) > 1:
            del self.ts[self.cur]
            self.cur = max(0, self.cur - 1)
            self.load(); self._multiple(); self.changed()

    def pick_months(self):
        d = dialog(self, 'mstask', 105)
        p = d.page
        for i in range(12):
            p.check(MONTH_IDS + i, i + 1 in self.months)
        p.watch(lambda: p.sensitive(1, any(p.check(MONTH_IDS + i) for i in range(12))))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.months = [i + 1 for i in range(12) if p.check(MONTH_IDS + i)]
            self.take()
        d.destroy()

    def advanced(self):
        """Advanced Schedule Options: end date and repetition"""
        t = self.ts[self.cur]
        begin = dt.datetime.combine(st.day(t['start']) or dt.date.today(), st.hm(t))
        until = begin + dt.timedelta(minutes=t['span'] or 60)

        def picker(c):
            w = c.px()[2]
            if c.id == 1782:
                return TimeField(w, '%02d:%02d' % (until.hour, until.minute))
            return DateField(w, begin.date() if c.id == 1773 else st.day(t['end']) or dt.date.today())
        d = dialog(self, 'mstask', 1771, custom={1773: picker, 1778: picker, 1782: picker})
        p = d.page
        hours = t['repeat'] and t['repeat'] % 60 == 0
        p.combo(1777, list(REPEAT_UNITS), REPEAT_UNITS[1 if hours else 0])
        for ud, e, lo, hi in ((1776, 1775, 1, 999), (1784, 1783, 0, 999), (1786, 1785, 0, 59)):
            p.updown(ud, e, lo, hi)
        p.text(1775, str((t['repeat'] // 60 if hours else t['repeat']) or 10))
        span = t['span'] or 60
        p.text(1783, str(span // 60)); p.text(1785, str(span % 60))
        p.check(1790, bool(t['end'])); p.check(1774, bool(t['repeat'])); p.check(1779, t['cut'])
        p.check(1781, True)
        p.sensitive(1790, t['kind'] != 'once')

        def state(*_):
            p.sensitive(1778, p.check(1790))
            on = p.check(1774)
            for i in (1791, 1775, 1776, 1777, 1792, 1780, 1781, 1779):
                p.sensitive(i, on)
            p.sensitive(1782, on and p.check(1780))
            for i in (1788, 1783, 1784, 1789, 1785, 1786):
                p.sensitive(i, on and p.check(1781))
        for i in (1790, 1774, 1780):
            p.w[i].connect('toggled', state)
        d.show_all()
        state()
        while d.run() == Gtk.ResponseType.OK:
            new = {'start': p.w[1773].get().isoformat(), 'end': p.w[1778].get().isoformat() if p.check(1790) else '', 'repeat': 0, 'span': 0, 'cut': False}
            if new['end'] and new['end'] < new['start']:
                message(self, 'The end date must be later than the start date', Gtk.MessageType.ERROR)
                continue
            if p.check(1774):
                every = self.number(p, 1775, 1, 999) * (60 if p.w[1777].get_active() == 1 else 1)
                if p.check(1780):
                    h, m = (int(x) for x in p.w[1782].get().split(':'))
                    span = (h * 60 + m - begin.hour * 60 - begin.minute) % 1440 or 1440
                else:
                    span = self.number(p, 1783, 0, 999) * 60 + self.number(p, 1785, 0, 59)
                if span <= every:
                    message(self, 'The duration must be greater than the repetition interval', Gtk.MessageType.ERROR)
                    continue
                new.update(repeat=every, span=span, cut=p.check(1779))
            t.update(new)
            self.changed()
            self.load()
            break
        d.destroy()

    # ---- Settings
    def _settings(self):
        s = self.s
        p = self.r = add_page(self, DlgPage('mstask', 403))
        x, y, cx, cy = p.outer[1678]._w2k_rect        # our letters are a little wider: the words before it end 6 px later
        p.move_ctrl(1678, x=x + 7, w=cx - 7)
        lim = s['limit'] or 72 * 60
        for ud, e, lo, hi, v in ((1679, 1678, 0, 999, lim // 60), (1681, 1680, 0, 59, lim % 60), (1684, 1683, 1, 999, s['idle_for']),
                                 (1698, 1689, 0, 999, s['idle_retry'])):
            p.updown(ud, e, lo, hi)
            p.text(e, str(v))
        for i, on in ((1675, s['delete']), (1677, bool(s['limit'])), (1671, s['idle_only']), (1672, s['idle_stop']), (1673, s['ac_only']),
                      (1674, s['ac_stop'])):
            p.check(i, on)
        p.check(1700, s['wake'])

        def state(*_):
            for i in (1788, 1678, 1679, 1789, 1680, 1681):
                p.sensitive(i, p.check(1677))
            for i in (1686, 1683, 1684, 1682, 1699, 1689, 1698):
                p.sensitive(i, p.check(1671))
        for i in (1677, 1671):
            p.w[i].connect('toggled', state)
        state()
        p.watch(self._edit)

    def browse(self):
        r = browse(self)
        if r:
            self.p.text(1654, as_windows(r[1]))

    def spec(self):
        s, p, r = dict(self.s), self.p, self.r
        b = p.w[1652].get_buffer()
        s.update(self.ts[0], more=self.ts[1:])
        s.update(run=as_command(p.text(1654).strip(), self.s['run']), dir=p.text(1667).strip(), enabled=p.check(1664),
                 comments=b.get_text(b.get_start_iter(), b.get_end_iter(), False), delete=r.check(1675), ac_only=r.check(1673), ac_stop=r.check(1674),
                 idle_only=r.check(1671), idle_for=self.number(r, 1683, 1, 999), idle_retry=self.number(r, 1689, 0, 999), idle_stop=r.check(1672), wake=r.check(1700),
                 limit=self.number(r, 1678, 0, 999) * 60 + self.number(r, 1680, 0, 59) if r.check(1677) else 0)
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
        for t in st.triggers(s):
            if t['kind'] == 'weekly' and not t['days']:
                return 'Invalid weekly task. Ensure one or more days are checked'
            if t['kind'] == 'monthly' and not t['nth'] and st.next_of(dict(t, end='', repeat=0), dt.datetime.now()) is None:
                return 'The day of the month specified does not occur in any of the months specified'
        if self.r.check(1677) and not s['limit']:
            return "The time in 'Stop the task if it runs for _' should be greater than zero"
        return ''

    def store(self):
        self.take()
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
