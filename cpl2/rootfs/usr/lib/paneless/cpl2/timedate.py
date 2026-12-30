"""Date/Time Properties (timedate.cpl): Date & Time + Time Zone, from the original templates.
Backend: paneless-clock-helper (one password question for zone, date and time); paneless_clock.py says when to ask about Internet time."""
import calendar
import datetime
import math
import os
import time
import zoneinfo

import cairo

from cplbase import (Gtk, Gdk, GLib, Pango, Sheet, SHARE, act, run, read, message, paint, logical_size,
                     edge, fill, rgb, no_aa, pick_tab, FACE, SELBG, SHADOW, WINDOW, SELTEXT, WINTEXT, log)
import paneless_clock
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet

MONTHS = [calendar.month_name[i] for i in range(1, 13)]


def zones():
    rows = []
    try:
        with open(os.path.join(SHARE, 'timezones.tsv'), encoding='utf-8') as f:
            for line in f:
                if line.startswith('#') or not line.strip():
                    continue
                off, key, disp, std, mapid, iana, mapx = line.rstrip('\n').split('\t')
                rows.append({'off': int(off), 'key': key, 'disp': disp, 'std': std, 'iana': iana, 'mapx': float(mapx),
                             'map': [int(v) for v in mapid.split(',')]})
    except OSError:
        pass
    return rows


def hours(iana):
    """The zone's difference from UTC in each month of this year."""
    try:
        z = zoneinfo.ZoneInfo(iana)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        return ()
    y = datetime.date.today().year
    return tuple(datetime.datetime(y, m, 1, tzinfo=z).utcoffset() for m in range(1, 13))


def has_dst(iana):
    return len(set(hours(iana))) > 1


def current_tz():
    tz = run(['timedatectl', 'show', '-p', 'Timezone', '--value'], 5).strip()
    if not tz:
        tz = read('/etc/timezone').strip()
    if not tz:
        try:
            tz = os.path.realpath('/etc/localtime').split('/zoneinfo/', 1)[1]
        except (IndexError, OSError):
            tz = 'Etc/UTC'
    return tz


class Calendar(Gtk.DrawingArea):
    """CalWndMain: white month grid, grey weekday band, navy selected day."""

    def __init__(self, on_pick):
        super().__init__()
        a11y.items(self, self.names, None, 'calendar', 'Date')
        self.on_pick = on_pick
        self.y, self.m, self.d = 2000, 1, 1
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)

    def set(self, y, m, d):
        self.y, self.m = y, m
        self.d = min(d, calendar.monthrange(y, m)[1])
        self.queue_draw()

    def names(self):
        W, H, cw, hh, rh = self.geom()
        first, n = self.cells()
        return [a11y.item(d, 'table cell', datetime.date(self.y, self.m, d).strftime('%B ') + str(d), 2 + (first + d - 1) % 7 * cw, 3 + hh + (first + d - 1) // 7 * rh, cw, rh,
                          'sf' + ('S' if d == self.d else '') + ('F' if d == self.d and self.has_focus() else '')) for d in range(1, n + 1)]

    def geom(self):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        cw = (W - 4) / 7.0
        hh = 18
        rh = (H - 4 - hh) / 6.0
        return W, H, cw, hh, rh

    def cells(self):
        first = (datetime.date(self.y, self.m, 1).weekday() + 1) % 7      # Sunday first
        return first, calendar.monthrange(self.y, self.m)[1]

    def draw(self, w, cr):
        no_aa(cr)
        W, H, cw, hh, rh = self.geom()
        fill(cr, 0, 0, W, H, WINDOW)
        fill(cr, 2, 2, W - 4, hh, SHADOW)
        layout = self.create_pango_layout('')
        for i, dn in enumerate('SMTWTFS'):
            layout.set_text(dn, -1)
            tw, th = layout.get_pixel_size()
            rgb(cr, FACE)                                  # measured: the letters start where a two-digit day starts
            cr.move_to(7 + int(i * 22.5) - layout.get_pixel_extents()[0].x, 3 + (hh - th) // 2)
            PangoCairo.show_layout(cr, layout)
        first, n = self.cells()
        for day in range(1, n + 1):
            k = first + day - 1
            col, row = k % 7, k // 7
            x0, y0 = 2 + int(col * cw), 3 + hh + int(row * rh)
            layout.set_text(str(day), -1)
            tw, th = layout.get_pixel_size()
            tx, ty = x0 + int((cw - tw) / 2), y0 + int((rh - th) / 2)
            if day == self.d:
                fill(cr, tx, ty, tw, th, SELBG)
                rgb(cr, SELTEXT)
            else:
                rgb(cr, WINTEXT)
            cr.move_to(tx, ty)
            PangoCairo.show_layout(cr, layout)
        edge(cr, 0, 0, W, H, 'sunken')
        return True

    def press(self, w, ev):
        self.grab_focus()
        W, H, cw, hh, rh = self.geom()
        if ev.y < 2 + hh:
            return True
        col, row = int((ev.x - 2) // cw), int((ev.y - 2 - hh) // rh)
        first, n = self.cells()
        day = row * 7 + col - first + 1
        if 1 <= day <= n:
            self.d = day
            self.queue_draw()
            self.on_pick()
        return True

    def key(self, w, ev):
        step = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -7, Gdk.KEY_Down: 7}.get(ev.keyval)
        if step:
            n = calendar.monthrange(self.y, self.m)[1]
            self.d = max(1, min(n, self.d + step))
            self.queue_draw()
            self.on_pick()
            return True
        return False


from gi.repository import PangoCairo  # noqa: E402
import paneless_a11y as a11y  # noqa: E402


# timedate.cpl's table: sine and cosine of the 60 positions, times 8000
_Q = ((0, 7999), (836, 7956), (1663, 7825), (2472, 7608), (3253, 7308), (4000, 6928), (4702, 6472), (5353, 5945),
      (5945, 5353), (6472, 4702), (6928, 4000), (7308, 3253), (7608, 2472), (7825, 1663), (7956, 836))
CIRCLE = [(x, -y) for x, y in _Q] + [(y, x) for x, y in _Q] + [(-x, y) for x, y in _Q] + [(-y, -x) for x, y in _Q]
for _i, _v in ((5, (3999, -6928)), (25, (3999, 6928)), (40, (-6928, 3999)), (55, (-3999, -6928))):
    CIRCLE[_i] = _v


class Clock(Gtk.DrawingArea):
    """ClockWndMain, measured against a real screenshot: pixel-identical. The hands stand on whole
    positions of the table; the second hand turns the colours below it round."""

    TEAL, CYAN, DARK, WHITE, GREY = (0, 128, 128), (0, 255, 255), (0, 0, 0), (255, 255, 255), (128, 128, 128)

    def __init__(self, get_time):
        super().__init__()
        a11y.live(self, lambda: ('image', 'Clock', ''))
        self.get_time = get_time
        self.connect('draw', self.draw)

    def draw(self, w, cr):
        no_aa(cr)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        cx, cy = W // 2 - 1, H // 2 - 2
        R = min(W, H) // 2 - 6
        off = lambda v: (abs(v) * R * 2 + 8000) // 16000 * (1 if v >= 0 else -1)
        for i, (a, b) in enumerate(CIRCLE):
            x, y = cx + off(a), cy + off(b)
            if i % 5 == 0:
                fill(cr, x - 2, y - 2, 5, 5, self.DARK)
                fill(cr, x - 2, y - 2, 4, 1, self.CYAN)
                fill(cr, x - 2, y - 2, 1, 5, self.CYAN)
                fill(cr, x - 1, y - 1, 3, 3, self.TEAL)
            else:
                fill(cr, x - 1, y - 1, 2, 1, self.GREY)
                fill(cr, x - 1, y, 1, 1, self.GREY)
                fill(cr, x + 1, y, 1, 1, self.WHITE)
                fill(cr, x, y + 1, 2, 1, self.WHITE)
        t = self.get_time()
        self.hand(cr, cx, cy, R, t.minute, 5, 80, 20)
        self.hand(cr, cx, cy, R, t.hour % 12 * 5 + t.minute // 12, 7, 65, 15)
        a, b = self.at(t.second, R, 80)
        n, across = max(abs(a), abs(b)), abs(a) > abs(b)
        cr.save()
        cr.set_operator(cairo.OPERATOR_DIFFERENCE)
        rgb(cr, self.WHITE)
        for i in range(n):                              # the pen inverts what is below it and leaves the end out
            j = (2 * i * min(abs(a), abs(b)) + n - 1) // (2 * n)
            x, y = (i, j) if across else (j, i)
            cr.rectangle(cx + (x if a >= 0 else -x), cy + (y if b >= 0 else -y), 1, 1)
        cr.fill()
        cr.restore()
        return True

    @staticmethod
    def at(pos, R, percent):
        """MulDiv twice, as timedate.cpl works it out: a point of the circle at PERCENT of the radius"""
        r = (R * percent + 50) // 100
        return [(abs(v) * r + 4000) // 8000 * (1 if v >= 0 else -1) for v in CIRCLE[pos % 60]]

    def hand(self, cr, cx, cy, R, pos, side, tip, tail):
        """DrawFatHand of timedate.cpl: a four-cornered hand three times, its light 2 px up left, its shadow 2 px down right, then
        itself.  Without a pen, so each line of pixels goes from the left edge up to, not into, the right one."""
        (a, b), (c, d), (e, f) = self.at(pos + 15, R, side), self.at(pos, R, tip), self.at(pos + 30, R, tail)
        pts = ((a, b), (c, d), (-a, -b), (e, f))
        for o, colour in ((-2, self.WHITE), (2, self.GREY), (0, self.TEAL)):
            rgb(cr, colour)
            for y in range(min(p[1] for p in pts), max(p[1] for p in pts)):
                xs = []
                for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                    if min(y0, y1) <= y < max(y0, y1):
                        n, m = x0 * (y1 - y0) + (x1 - x0) * (y - y0), y1 - y0
                        xs.append(-(-n // m) if m > 0 else -(n // -m))
                xs.sort()
                for l, r in zip(xs[::2], xs[1::2]):
                    cr.rectangle(cx + l + o, cy + y + o, r - l, 1)
            cr.fill()


class WorldMap(Gtk.DrawingArea):
    """CplWorldMapClass: timedate.cpl rotates the map so the selected zone is in the middle."""

    def __init__(self):
        super().__init__()
        self.shift = 0
        self.connect('draw', self.draw)

    def center_on(self, mapx):
        if mapx >= 0:
            mw, _ = logical_size('worldmap')
            self.shift = int(round(mapx - (mw - 2) / 2.0)) % max(1, mw)
            self.queue_draw()

    def draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, (0, 0, 127))
        mw, mh = logical_size('worldmap')
        cr.save()
        cr.rectangle(2, 2, W - 4, H - 4); cr.clip()
        cr.translate((W - mw) // 2, (H - mh) // 2)       # native size, like timedate.cpl
        from cplbase import surface
        s = surface('worldmap')
        if s is not None:
            import cairo
            for dx in (-self.shift, mw - self.shift):
                cr.set_source_surface(s, dx, 0)
                cr.get_source().set_filter(cairo.FILTER_NEAREST)
                cr.paint()
        cr.restore()
        edge(cr, 0, 0, W, H, 'sunken')
        return True


class TimeEdit(Gtk.Entry):
    """The Win2K time picker edit ("2:59:05 PM"); the up-down changes the field under the caret."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.set_alignment(0.0)
        self.set_width_chars(1)
        self.connect('focus-out-event', lambda *_: self.parse() or False)
        self.connect('activate', lambda *_: self.parse())
        self.connect('changed', self.space)
        css = Gtk.CssProvider(); css.load_from_data(b'entry { padding-left: 3px; } entry.one { padding-left: 6px; }')
        self.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER)

    def space(self, *_):
        """Hour, minutes and seconds are fields of their own in the real control: the hour in the middle of two digits, 1 px more
        round the colons (measured)."""
        t = self.get_text(); c1 = t.find(':'); c2 = t.find(':', c1 + 1); at = Pango.AttrList()
        for i, px in (((c1 - 1, 5 if c1 == 1 else -1), (c1 + 1, 1), (c2, 2), (c2 + 3, -1)) if 1 <= c1 <= 2 and c2 == c1 + 3 else ()):
            a = Pango.attr_letter_spacing_new(px * Pango.SCALE); a.start_index, a.end_index = i, i + 1; at.insert(a)
        ctx = self.get_style_context(); (ctx.add_class if c1 == 1 else ctx.remove_class)('one')
        self.set_attributes(at)

    def show_time(self, t):
        if self.has_focus() and self.owner.editing:
            return
        h = t.hour % 12 or 12
        self.set_text('%d:%02d:%02d %s' % (h, t.minute, t.second, 'AM' if t.hour < 12 else 'PM'))

    def field(self):
        pos = self.get_position()
        txt = self.get_text()
        c1 = txt.find(':'); c2 = txt.find(':', c1 + 1); sp = txt.find(' ')
        if pos <= c1:
            return 'h'
        if pos <= c2:
            return 'm'
        if sp < 0 or pos <= sp:
            return 's'
        return 'ampm'

    def parse(self):
        import re
        m = re.match(r'\s*(\d{1,2})\s*:\s*(\d{1,2})(?:\s*:\s*(\d{1,2}))?\s*([AaPp][Mm])?', self.get_text())
        if not m:
            return
        h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
        if m.group(4):
            h = h % 12 + (12 if m.group(4).upper() == 'PM' else 0)
        if h < 24 and mi < 60 and s < 60:
            self.owner.set_clock(h, mi, s)


class DateTimeProperties(Sheet):
    def __init__(self, tab=None):
        super().__init__('Date/Time Properties', 'preferences-system-time', apply_cb=self.save)
        self.zones = zones()
        self.tz0 = current_tz()
        self.delta = datetime.timedelta(0)      # user offset from the system clock
        self.date_changed = self.time_changed = False
        self.editing = False

        self.p1 = DlgPage('timedate', '1', custom={
            711: lambda c: Calendar(self.on_day),
            712: lambda c: Clock(self.now),
            715: lambda c: TimeEdit(self),
        }, skip=(701, 702, 703, 707, 708, 710))
        add_page(self, self.p1)
        p = self.p1
        self.cal, self.clock, self.tedit = p.w[711], p.w[712], p.w[715]
        p.combo(713, [(i + 1, n) for i, n in enumerate(MONTHS)])
        p.updown(714, 706, 1980, 2099, cb=lambda v: self.on_date())
        css = Gtk.CssProvider(); css.load_from_data(b'entry { padding-left: 4px; }')      # measured: the year stands 2 px further right
        p.w[706].get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        p.w[713].connect('changed', lambda *_: self.on_date())
        p.w[706].connect('changed', lambda *_: self.on_date())
        p.w[709].cb, p.w[709].picker = self.spin_time, True
        self.tedit.connect('changed', lambda *_: self.editing and self.mark_time())
        self.tedit.connect('key-press-event', lambda *_: setattr(self, 'editing', True) or False)

        self.p2 = DlgPage('timedate', '2', custom={102: lambda c: WorldMap()})
        x, y, w, h = self.p2.outer[102]._w2k_rect
        self.p2.move_ctrl(102, x + 1, y - 2, w - 2, h + 4)            # measured: the frame lies outside the picture's place
        add_page(self, self.p2)
        q = self.p2
        cur = None
        for z in self.zones:
            if z['iana'] == self.tz0:
                cur = z
        if cur is None:                          # a zone Win2K didn't list: show it by offset
            off = int(round(-time.altzone / 60.0 if time.daylight and time.localtime().tm_isdst else -time.timezone / 60.0))
            mine = hours(self.tz0)
            cands = [z for z in self.zones if mine and hours(z['iana']) == mine] or \
                [z for z in self.zones if z['off'] == off] or self.zones[:1]
            cur = cands[0] if cands else None
        q.combo(101, [(z['key'], z['disp']) for z in self.zones], cur['key'] if cur else None)
        self.dst0 = not self.tz0.startswith('Etc/')
        q.check(100, self.dst0)
        q.w[101].connect('changed', lambda *_: self.on_zone())
        q.w[100].connect('toggled', lambda *_: (setattr(self, 'zone_changed', True), self.changed()))
        self.zone_changed = False

        self.load_date()
        self.on_zone(initial=True)
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)
        GLib.timeout_add(1000, self.tick)

    # -- time
    def now(self):
        return datetime.datetime.now() + self.delta

    def tick(self):
        if not self.get_visible():
            return False
        t = self.now()
        self.clock.queue_draw()
        self.tedit.show_time(t)
        return True

    def set_clock(self, h, m, s):
        t = self.now()
        target = t.replace(hour=h, minute=m, second=s)
        self.delta += target - t
        self.editing = False
        self.mark_time()
        self.tick()

    def spin_time(self, d):
        self.tedit.parse()
        f = self.tedit.field()
        sec = {'h': 3600, 'm': 60, 's': 1, 'ampm': 12 * 3600}[f]
        pos = self.tedit.get_position()
        self.delta += datetime.timedelta(seconds=d * sec)
        self.editing = False
        self.mark_time()
        self.tick()
        self.tedit.set_position(pos)

    def mark_time(self):
        self.time_changed = True
        self.changed()

    # -- date
    def load_date(self):
        t = self.now()
        self.loading = True
        self.p1.w[713].set_active_id(str(t.month))
        self.p1.w[706].set_text(str(t.year))
        self.cal.set(t.year, t.month, t.day)
        self.loading = False

    def on_date(self):
        if getattr(self, 'loading', False):
            return
        try:
            y = int(self.p1.w[706].get_text())
        except ValueError:
            return
        if not 1980 <= y <= 2099:
            return
        m = int(self.p1.w[713].get_active_id() or 1)
        self.cal.set(y, m, self.cal.d)
        self.on_day()

    def on_day(self):
        t = self.now()
        try:
            target = t.replace(year=self.cal.y, month=self.cal.m, day=self.cal.d)
        except ValueError:
            return
        self.delta += target - t
        self.date_changed = True
        self.changed()

    # -- zone
    def zone(self):
        k = self.p2.w[101].get_active_id()
        return next((z for z in self.zones if z['key'] == k), None)

    def on_zone(self, initial=False):
        z = self.zone()
        if z:
            self.p2.w[102].center_on(z['mapx'])
            self.p1.text(716, 'Current time zone:  %s' % z['std'])
            dst = has_dst(z['iana'])
            self.p2.sensitive(100, dst)
            if not initial:                         # as in Windows: on for a zone with summer time, off and grey without
                self.p2.check(100, dst)
        if not initial:
            self.zone_changed = True
            self.changed()

    def save(self):
        z = self.zone()
        tz = z['iana'] if z and self.zone_changed else self.tz0     # a zone of the same hours stays (Amsterdam, Berlin)
        if z and self.zone_changed and has_dst(tz) and not self.p2.check(100):
            off = z['off']
            if off % 60 == 0:                    # no DST adjustment: the fixed-offset zone
                tz = 'Etc/GMT%+d' % (-off // 60) if off else 'Etc/GMT'
        zone, when, mode = tz if tz != self.tz0 else None, None, 'same'
        if self.date_changed or self.time_changed:
            when = self.now()                                       # what the window shows is what the clock shall show, in the new zone too
            try:
                epoch = when.replace(tzinfo=zoneinfo.ZoneInfo(tz)).timestamp()
            except (zoneinfo.ZoneInfoNotFoundError, ValueError):
                epoch = when.timestamp()
            text, yes, no = paneless_clock.question(epoch)
            mode = yes
            if text:
                answer = self.ask(text)
                if answer is None:
                    return False
                mode = yes if answer else no
        if not zone and not when:
            self.zone_changed = False
            return True
        rc, out = act(paneless_clock.command(when, mode, zone), root=True)
        if rc:
            if rc != 126:                                           # 126: the password question was closed. The window stays as it is
                message(self, S_PRIV + ('\n\n' + out.strip() if out.strip() else ''), Gtk.MessageType.ERROR)
            return False
        self.tz0 = tz
        time.tzset()                                                # this window's clock too
        if when and not os.environ.get('PANELESS_CPL_DRYRUN'):
            self.delta = datetime.timedelta(0)
            self.load_date(); self.tick()
        self.zone_changed = self.date_changed = self.time_changed = False
        return True

    def ask(self, text):
        """Yes, No or Cancel (None)"""
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text=text, title='Date/Time Properties')
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_No', Gtk.ResponseType.NO, '_Yes', Gtk.ResponseType.YES)       # GTK begins at the right
        d.set_default_response(Gtk.ResponseType.NO)                 # both boxes: No leaves Internet time as it is
        r = d.run()
        d.destroy()
        while Gtk.events_pending():                                 # the window is painted before the password question stops it
            Gtk.main_iteration()
        return {Gtk.ResponseType.YES: True, Gtk.ResponseType.NO: False}.get(r)

    def on_apply(self):
        if self.save():
            self.apply.set_sensitive(False)

    def on_ok(self):                                                # a cancelled question keeps the window open
        if not self.apply.get_sensitive() or self.save():
            self.destroy()


S_PRIV = w2kdlg.S('timedate', 305, 'You do not have the proper privilege level to change the System Time.')
