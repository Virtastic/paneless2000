"""Media Player 5.1 (mplay32.exe) replica - GTK3 + GStreamer: the small window that Start > Run: mplay32 opens in Windows 2000.

A track bar with its scale (time or frames) and a selection, the nine buttons and the position; a film plays in a window of its own.
Menus, texts, tips and boxes come from mplay32.exe, the devices' names from the MCI drivers. MIDI and MPEG files take the same way as in
Windows Media Player (mplayer2.py), whose code does that part."""
import os
import subprocess
import sys

from .common import (Gtk, Gdk, GLib, MenuBuilder, W2KButton, about, app_window, help_topics, load_ini, message, save_ini, BLACK, FACE,
                     HILIGHT, SHADOW, fill, sunken, thin_sunken, draw_text)
import paneless_a11y as a11y
from .mplayer2 import Gst, MediaPlayer, to_uri
from .res import dialog, w2kdlg

MOD, ICON, DIRECT = "mplay32", "mplayer2", "mplay32"
FILES = "x-special/gnome-copied-files"
DEVICES = [("_1 Video for Windows...", "avi", ("*.avi",), 119), ("_2 CD Audio", "cd", (), 0),
           ("_3 MIDI Sequencer...", "mid", ("*.mid", "*.rmi", "*.midi"), 120), ("_4 Sound...", "wav", ("*.wav",), 118)]
STEPS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 15000, 30000, 60000, 120000, 300000, 600000, 900000, 1800000, 3600000]
FSTEPS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000]


def clock(ms, scale, unit=False):
    """The position as the original writes it: the unit follows the clip's length"""
    if scale == "frames":
        return "%d%s" % (ms, " (frame)" if unit else "")
    s, m = ms // 1000, ms % 1000
    if scale == "h":
        t, u = "%02d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60), "hrs:min:sec"
    elif scale == "m":
        t, u = "%02d:%02d" % (s // 60, s % 60), "min:sec"
    else:
        t, u = "%02d.%03d" % (s, m), "sec.msec"
    return t + (" (%s)" % u if unit else "")


def exact(ms, scale):
    """For the edit boxes of Set Selection: nothing is rounded away"""
    return str(ms) if scale == "frames" else "%02d:%02d:%02d.%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def value(text, scale):
    try:
        if scale == "frames":
            return int(text)
        v = 0.0
        for p in text.strip().split(":"):
            v = v * 60 + float(p)
        return round(v * 1000)
    except ValueError:
        return None


class Bar(Gtk.DrawingArea):
    """The track bar: thumb, selection, ticks and numbers"""

    def __init__(self, app):
        super().__init__()
        self.app, self.drag = app, False
        self.set_size_request(-1, 46)
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
                        Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("draw", self.paint)
        self.connect("button-press-event", self.press)
        self.connect("motion-notify-event", lambda _w, e: self.drag and self.app.seek(self.at(e.x)))
        self.connect("button-release-event", lambda *_: setattr(self, "drag", False))
        a11y.slider(self, "Position", lambda: (app.pos, 0, max(1, app.length)))

    def x(self, v):
        return 13 + round((self.get_allocated_width() - 27) * min(1, v / max(1, self.app.length)))

    def at(self, x):
        return int(min(1, max(0, (x - 13) / max(1, self.get_allocated_width() - 27))) * self.app.length)

    def press(self, _w, ev):
        self.grab_focus()
        if self.app.length and ev.button == 1:
            if abs(ev.x - self.x(self.app.pos)) > 6:                  # beside the thumb: one page on, as a track bar does
                self.app.seek(self.app.pos + (1 if ev.x > self.x(self.app.pos) else -1) * max(1, self.app.length // 16))
            else:
                self.drag = True
        return True

    def paint(self, _w, cr):
        a, W = self.app, self.get_allocated_width()
        sunken(cr, 6, 5, W - 12, 11, HILIGHT)
        if not a.length:
            return True
        lo, hi = a.sel
        if hi > lo:
            fill(cr, self.x(lo), 8, max(1, self.x(hi) - self.x(lo)), 5, (0, 0, .5))
        steps, room = (FSTEPS if a.scale == "frames" else STEPS), max(1, (W - 27) // 52)
        big = next((s for s in steps if a.length / s <= room), steps[-1])
        small = next((s for s in steps if big % s == 0 and (W - 27) * s / a.length >= 7), big)
        n = 0
        while n <= a.length:
            fill(cr, self.x(n), 25, 1, 5 if n % big == 0 else 3, BLACK)
            if n % big == 0 and (n == 0 or self.x(a.length) - self.x(n) > 40):
                self.number(cr, n, W)
            n += small
        self.number(cr, a.length, W)
        fill(cr, self.x(a.length), 25, 1, 5, BLACK)
        for v in {lo, hi} if hi > lo else ():                          # the marks of the selection
            for i in range(4):
                fill(cr, self.x(v) - (i if v == hi else 0), 20 + i, i + 1, 1, BLACK)
        x = self.x(a.pos) - 5
        fill(cr, x, 1, 11, 19, FACE)
        fill(cr, x, 1, 10, 1, HILIGHT)
        fill(cr, x, 1, 1, 18, HILIGHT)
        fill(cr, x + 10, 1, 1, 19, BLACK)
        fill(cr, x, 19, 11, 1, BLACK)
        fill(cr, x + 9, 2, 1, 17, SHADOW)
        fill(cr, x + 1, 18, 9, 1, SHADOW)
        if self.has_visible_focus():
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(1)
            cr.set_dash([1, 1])
            cr.rectangle(.5, .5, W - 1, 45)
            cr.stroke()
        return True

    def number(self, cr, n, W):
        t = clock(n, self.app.scale)
        lay = self.create_pango_layout(t)
        w = lay.get_pixel_size()[0]
        draw_text(cr, self, t, min(W - w - 1, max(1, self.x(n) - w // 2)), 31)


def tri(cr, x, y, h, right=True):
    """A triangle of h (odd) lines that points right or left; x is its left edge"""
    k = h // 2 + 1
    for i in range(h):
        n = k - abs(i - h // 2)
        cr.rectangle(x if right else x + k - n, y + i, n, 1)
    cr.fill()


def glyph(name):
    def draw(cr, x, y, w, h, b):
        def shape(dx, dy, col):
            cr.set_source_rgb(*col)
            cx, cy = x + w // 2 + dx, y + h // 2 + dy

            def box(X, Y, W, H):
                cr.rectangle(cx + X, cy + Y, W, H)
                cr.fill()
            if name == "play":
                tri(cr, cx - 2, cy - 4, 9)
            elif name == "pause":
                box(-3, -4, 2, 9), box(1, -4, 2, 9)
            elif name == "stop":
                box(-4, -4, 8, 8)
            elif name == "eject":
                for i in range(5):
                    box(-i, -5 + i, 2 * i + 1, 1)
                box(-4, 2, 9, 2)
            elif name in ("prev", "rew"):
                tri(cr, cx - 5, cy - 4, 9, False), tri(cr, cx, cy - 4, 9, False)
                name == "prev" and box(-7, -4, 1, 9)
            elif name in ("next", "ffwd"):
                tri(cr, cx - 5, cy - 4, 9), tri(cr, cx, cy - 4, 9)
                name == "next" and box(6, -4, 1, 9)
            elif name in ("from", "to"):
                for i in range(5):
                    box(-i if name == "to" else -4 + i, -5 + i if name == "to" else -5 + i, 2 * i + 1 if name == "to" else 9 - 2 * i, 1)
                box(-7, 1, 1, 5), box(7, 1, 1, 5), box(-6, 3, 13, 1)
            elif name in ("left", "right"):
                tri(cr, cx - 1, cy - 3, 7, name == "right")
        if not b.sensitive_:
            shape(1, 1, HILIGHT)
        shape(0, 0, BLACK if b.sensitive_ else SHADOW)
    return draw


class Spin(Gtk.Box):
    """The original's "aviframebox": an edit box with two small arrows"""

    def __init__(self, c, app):
        super().__init__()
        self.app, self.changed = app, lambda: None
        w, h = c.px()[2:]
        self.set_size_request(w, h)
        self.entry = Gtk.Entry(width_chars=1, activates_default=True)
        self.pack_start(self.entry, True, True, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for up, d in ((True, 1), (False, -1)):
            b = W2KButton("", on_click=lambda d=d: self.step(d), width=15, height=h // 2, painter=self.arrow(up), repeat=True)
            b.a11y_name = "Up" if up else "Down"
            col.pack_start(b, True, True, 0)
        self.pack_start(col, False, False, 0)

    @staticmethod
    def arrow(up):
        def draw(cr, x, y, w, h, _b):
            for i in range(3):
                n = i if up else 2 - i
                fill(cr, x + w // 2 - n, y + h // 2 - 1 + i, 2 * n + 1, 1, BLACK)
        return draw

    def step(self, d):
        v = value(self.entry.get_text(), self.app.scale)
        if v is not None:
            v = min(self.app.length, max(0, v + d * (1 if self.app.scale == "frames" else 100)))
            self.put(v)
            self.changed()

    def put(self, v):
        self.entry.set_text(exact(v, self.app.scale))


class Player:
    # these belong to Windows Media Player's program: MPEG and MIDI files that GStreamer cannot read are converted first
    job = copy = None
    convert, drop_copy = MediaPlayer.convert, MediaPlayer.drop_copy

    def __init__(self, name=None, play=False, close=False, kind=None):
        self.S = w2kdlg().strings(MOD)
        self.ini = load_ini(MOD)
        if not self.ini.has_section(MOD):
            self.ini.add_section(MOD)
        self.opt = self.ini[MOD]
        self.uri, self.state, self.length, self.pos, self.sel, self.until = None, "", 0, 0, (0, 0), None
        self.unit, self.fps, self.scale, self.ms, self.status = "time", 0, "m", 0, ""
        self.close_after, self.film, self.failed = close, None, False
        self.win = app_window(self.S.get(100, "Media Player"), ICON, True)
        self.win.set_wmclass("mplay32", "mplay32")
        self.win.connect("destroy", self.quit)
        mb = self.mb = MenuBuilder(self.win)
        dev = [(n, None, lambda k=k: self.device(k)) for n, k, _p, _e in DEVICES]
        bar = mb.build([
            ("_File", [("_Open...", "<Control>f", self.open), ("_Close", "<Control>u", self.shut), "-", ("E_xit", None, self.win.destroy)]),
            ("_Edit", [("_Copy Object", "<Control>c", self.copy_object), "-", ("_Options", "<Control>o", self.options),
                       ("_Selection...", "<Control>l", self.selection)]),
            ("_Device", dev + ["-", ("_Properties", "<Control>d", None), "-", ("_Volume Control", None, self.volume)]),
            ("_Scale", [("radio", "scale", "_Time", None, lambda *_: self.set_unit("time"), True),
                        ("radio", "scale", "_Frames", None, lambda *_: self.set_unit("frames"), False),
                        ("radio", "scale", "T_racks", None, None, False)]),
            ("_Help", [("_Help Topics", "F1", lambda: help_topics(self.win, "mplayer2")), "-",
                       ("_About Media Player", None, lambda: about(self.win, self.S.get(100, "Media Player"), ICON))])])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(box)
        box.pack_start(bar, False, False, 0)
        top = Gtk.Box(margin_start=4, margin_end=6, margin_top=6)
        self.bar = Bar(self)
        top.pack_start(self.bar, True, True, 0)
        self.buttons = {}
        for n, sid, d in (("left", 511, -1), ("right", 512, 1)):
            top.pack_start(self.button(n, sid, lambda d=d: self.seek(self.pos + d * self.one()), 14, 18, True), False, False, 0)
        box.pack_start(top, False, False, 0)
        row = Gtk.Box(margin_start=6, margin_end=6, margin_top=4, margin_bottom=6)
        for n, sid, cb, gap in (("play", 501, self.toggle, 0), ("stop", 503, self.stop, 0), ("eject", 504, None, 0),
                                ("prev", 505, lambda: self.mark(-1), 8), ("rew", 506, lambda: self.seek(self.pos - self.jump()), 0),
                                ("ffwd", 507, lambda: self.seek(self.pos + self.jump()), 0), ("next", 508, lambda: self.mark(1), 0),
                                ("from", 509, lambda: self.select(self.pos, max(self.pos, self.sel[1])), 8),
                                ("to", 510, lambda: self.select(min(self.pos, self.sel[0]), self.pos), 0)):
            row.pack_start(self.button(n, sid, cb, 24, 22, n in ("rew", "ffwd")), False, False, 0)
            self.buttons[n].set_margin_start(gap)
        self.field = Gtk.DrawingArea(margin_start=8)
        self.field.set_size_request(132, 22)
        self.field.connect("draw", self.show_pos)
        a11y.text(self.field, lambda: clock(self.pos, self.scale))
        row.pack_start(self.field, True, True, 0)
        box.pack_start(row, False, False, 0)
        self.win.connect("key-press-event", self.key)
        self.player = Gst.ElementFactory.make("playbin", "player") if Gst else None
        if self.player:
            sink = Gst.ElementFactory.make("gtksink", None)
            if sink is not None:
                self.player.set_property("video-sink", sink)
                self.film = Gtk.Window(transient_for=self.win)          # the film's own window; without one the sink would open its own
                self.film.set_icon_name(ICON)
                self.film.set_wmclass("mplay32", "mplay32")
                self.film.add(sink.props.widget)
                self.film.set_focus_on_map(False)
                self.film.connect("key-press-event", self.key)
                sink.props.widget.show()
                self.film.connect("delete-event", lambda *_: self.shut() or True)
            bus = self.player.get_bus()
            bus.add_signal_watch()
            bus.connect("message", self.on_message)
        self.win.set_default_size(420, -1)
        self.win.set_geometry_hints(None, Gdk.Geometry(), 0)
        self.redraw()
        self.win.show_all()
        self.bar.grab_focus()
        GLib.timeout_add(80, self.poll)
        if name is not None:
            GLib.idle_add(lambda: self.load(name, play, kind) and False)

    def button(self, name, sid, cb, w, h, repeat=False):
        b = self.buttons[name] = W2KButton("", on_click=cb, width=w, height=h, painter=glyph(name), repeat=repeat)
        b.set_valign(Gtk.Align.START)
        b.set_tooltip_text(self.S.get(sid, ""))
        return b

    # ------------------------------------------------------------ files
    def filters(self, d, kind=None):
        for label, k, pats, _e in DEVICES:
            if pats and kind in (None, k):
                f = Gtk.FileFilter()
                f.set_name("%s (%s)" % (label[1:].replace("_", "")[1:].strip(" ."), ";".join(pats)))
                for p in pats:
                    f.add_pattern("".join("[%s%s]" % (c, c.upper()) if c.isalpha() else c for c in p))
                d.add_filter(f)
        f = Gtk.FileFilter()
        f.set_name("%s (*.*)" % self.S.get(136, "All files"))
        f.add_pattern("*")
        d.add_filter(f)
        if kind is None:
            d.set_filter(f)

    def open(self, kind=None):
        d = Gtk.FileChooserDialog(title=self.S.get(101, "Open"), transient_for=self.win, action=Gtk.FileChooserAction.OPEN)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Open", Gtk.ResponseType.OK)
        self.filters(d, kind)
        f = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if f:
            self.load(f, False, kind)

    def device(self, kind):
        self.open(kind)

    def load(self, path, play=False, kind=None):
        """Opens a file and stops at its beginning; with play it starts at once"""
        pats, sid = next(((p, e) for _n, k, p, e in DEVICES if k == kind), ((), 0))
        if pats and not path.lower().endswith(tuple(p[1:] for p in pats)):
            message(self.win, self.S.get(100, ""), self.S.get(sid, "").replace("%s", os.path.basename(path)), "warning")
            return
        if not os.access(path, os.R_OK) or os.path.isdir(path):
            message(self.win, self.S.get(100, ""), self.S.get(250 if os.path.exists(path) else 105, ""), "warning")
            return
        self.shut()
        if self.player is None:
            message(self.win, self.S.get(100, ""), self.S.get(143, ""), "warning")
            return
        self.uri, self.name, self.starts, self.failed = to_uri(path), os.path.basename(path), play, False
        self.player.set_property("uri", self.uri)
        self.state = "stopped"
        self.player.set_state(Gst.State.PAUSED)
        self.redraw()

    def shut(self):
        if self.player:
            self.player.set_state(Gst.State.NULL)
        self.drop_copy()
        if self.film:
            self.film.hide()
        self.mb.items["Time"].set_active(True)                         # while the frame rate is still known
        self.uri, self.state, self.length, self.pos, self.ms, self.sel, self.until, self.fps = None, "", 0, 0, 0, (0, 0), None, 0
        self.redraw()

    def converted(self, job, out):
        if job is not self.job:                                        # closed meanwhile
            return False
        if job.poll() is None:
            return True
        self.job = None
        if os.path.exists(out) and os.path.getsize(out):
            self.player.set_property("uri", to_uri(out))
            self.player.set_state(Gst.State.PAUSED)
        else:
            self.shut()
            message(self.win, self.S.get(100, ""), self.S.get(105, ""), "warning")
        return False

    def show_film(self):
        """The film's own window, as large as its picture"""
        caps = self.player.emit("get-video-pad", 0).get_current_caps()
        if caps is None:
            return
        s = caps.get_structure(0)
        ok, n, d = s.get_fraction("framerate")
        self.fps = n / d if ok and d else 0
        w, h = s.get_int("width")[1], s.get_int("height")[1]
        self.film.set_title(self.name)
        g = Gdk.Screen.get_default().get_display().get_monitor(0).get_workarea()
        k = min(1, (g.width - 40) / w, (g.height - 160) / h)
        self.film.resize(int(w * k), int(h * k))
        x, y = self.win.get_position()
        self.film.move(x, y + self.win.get_size()[1] + 28 if y + h * k + 160 < g.height else 0)
        self.film.show()

    def on_message(self, _bus, msg):
        t = msg.type
        if t == Gst.MessageType.ASYNC_DONE and self.uri and not self.length:
            ok, dur = self.player.query_duration(Gst.Format.TIME)
            if not ok or dur <= 0:
                GLib.timeout_add(100, lambda: self.on_message(None, msg) and False)
                return
            self.ms = dur // 1000000
            if self.player.get_property("n-video") and self.film and not self.film.get_visible():
                self.show_film()
            self.measure()
            if self.starts:
                self.start()
            self.redraw()
        elif t == Gst.MessageType.EOS:
            self.ended()
        elif t == Gst.MessageType.ERROR and self.uri and not self.failed:
            self.player.set_state(Gst.State.NULL)
            if self.convert():
                return
            self.failed = True
            self.shut()
            message(self.win, self.S.get(100, ""), self.S.get(105, ""), "warning")

    # ------------------------------------------------------------ position
    def measure(self):
        if self.unit == "frames":
            self.length, self.scale = max(1, round(self.ms * self.fps / 1000)), "frames"
        else:
            self.length, self.scale = self.ms, "h" if self.ms >= 3600000 else "m" if self.ms >= 60000 else "s"

    def to_ns(self, v):
        return int((v / self.fps if self.unit == "frames" else v / 1000) * 1e9)

    def from_ns(self, ns):
        return min(self.length, round(ns / 1e9 * self.fps) if self.unit == "frames" else ns // 1000000)

    def set_unit(self, unit):
        if unit == self.unit or unit == "frames" and not self.fps:
            return
        old = [self.to_ns(v) for v in (self.pos, *self.sel)]
        self.unit = unit
        if self.length:
            self.measure()
            self.pos, a, b = (self.from_ns(v) for v in old)
            self.sel = (a, b)
        self.redraw()

    def one(self):
        return 1 if self.unit == "frames" else max(1, self.length // 200)

    def jump(self):
        return max(1, self.length // 16)

    def seek(self, v):
        if self.length:
            self.pos, self.until = min(self.length, max(0, int(v))), None
            self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, self.to_ns(self.pos))
            self.redraw()

    def mark(self, d):
        """The beginning, both ends of the selection, the end"""
        marks = sorted({0, self.length} | (set(self.sel) if self.sel[1] > self.sel[0] else set()))
        near = [m for m in marks if (m - self.pos) * d > (self.one() if self.state == "playing" and d < 0 else 0)]
        if near:
            self.seek(min(near) if d > 0 else max(near))

    def select(self, a, b):
        self.sel = (a, b)
        self.redraw()

    def start(self, until=None):
        if not self.length:
            return
        if self.pos >= self.length:
            self.seek(0)
        self.until = until
        self.player.set_state(Gst.State.PLAYING)
        self.state = "playing"
        self.redraw()

    def toggle(self):
        if self.state == "playing":
            self.player.set_state(Gst.State.PAUSED)
            self.state = "paused"
            self.redraw()
        else:
            self.start()

    def play_selection(self):
        if self.sel[1] > self.sel[0]:
            self.seek(self.sel[0])
            self.start(self.sel[1])

    def stop(self):
        if self.length:
            self.player.set_state(Gst.State.PAUSED)
            self.state = "stopped"
            self.redraw()

    def ended(self):
        first, last = (self.sel[0], self.until) if self.until is not None else (0, self.length)
        if self.opt.get("repeat") == "1":
            again = self.until
            self.seek(first)
            self.start(again)
            return
        self.stop()
        self.seek(first if self.opt.get("rewind") == "1" else last)
        if self.close_after:
            self.win.destroy()

    def poll(self):
        if self.state == "playing" and not self.bar.drag:
            ok, ns = self.player.query_position(Gst.Format.TIME)
            if ok:
                self.pos = self.from_ns(ns)
                self.bar.queue_draw()
                self.field.queue_draw()
                if self.until is not None and self.pos >= self.until:
                    self.ended()
        return True

    # ------------------------------------------------------------ window
    def key(self, _w, ev):
        ctrl, alt = ev.state & Gdk.ModifierType.CONTROL_MASK, ev.state & Gdk.ModifierType.MOD1_MASK
        k = Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval))
        if ctrl and k in ("p", "q", "s", "insert") or alt and k == "p":
            {"p": self.play_selection if alt else self.toggle, "q": self.play_selection, "s": self.stop,
             "insert": self.copy_object}[k]()
            return True
        if self.length and not ctrl and not alt and self.win.get_focus() is self.bar:
            f = {"left": lambda: self.seek(self.pos - self.one()), "right": lambda: self.seek(self.pos + self.one()),
                 "page_up": lambda: self.seek(self.pos - self.jump()), "page_down": lambda: self.seek(self.pos + self.jump()),
                 "home": lambda: self.seek(0), "end": lambda: self.seek(self.length), "space": self.toggle}.get(k)
            if f:
                f()
                return True
        return False

    def show_pos(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        thin_sunken(cr, 0, 0, W, H)
        if self.length:
            draw_text(cr, w, clock(self.pos, self.scale, True), 6, 0, h=H, w=W - 8, align="left")
        return True

    def redraw(self):
        on, playing = bool(self.length), self.state == "playing"
        b = self.buttons["play"]
        b.painter = glyph("pause" if playing else "play")
        b.set_tooltip_text(self.S.get(502 if playing else 501, ""))
        for n, w in self.buttons.items():
            w.set_enabled(n != "eject" and on and (n != "stop" or self.state != "stopped"))
        it = self.mb.items
        for n, v in (("Close", bool(self.uri)), ("Copy Object", on), ("Selection...", on), ("Time", on), ("Frames", on and self.fps > 0),
                     ("Tracks", False), ("Properties", False), ("2 CD Audio", False)):
            it[n].set_sensitive(v)
        title = self.S.get(100, "Media Player")
        self.win.set_title("%s - %s (%s)" % (self.name, title, self.state) if self.uri else title)
        self.bar.queue_draw()
        self.field.queue_draw()

    def volume(self):
        subprocess.Popen(["paneless-tray", "--mixer"], start_new_session=True)

    def copy_object(self):
        """The file, as Explorer copies it: WordPad's Paste makes an object of it that opens by a double click"""
        if self.uri and self.length:
            w = self.field
            if not getattr(self, "gives", False):
                self.gives = True
                Gtk.selection_add_target(w, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(FILES, False), 0)
                w.connect("selection-get", lambda _w, d, *_: d.set(Gdk.Atom.intern(FILES, False), 8, ("copy\n" + self.given).encode()))
            self.given = self.uri
            Gtk.selection_owner_set(w, Gdk.SELECTION_CLIPBOARD, Gtk.get_current_event_time())

    def options(self):
        d = dialog(self.win, MOD, "OPTIONS")
        p = d.page
        for cid, k in ((128, "rewind"), (256, "repeat")):
            p.check(cid, self.opt.get(k) == "1")
        for cid in (203, 32, 202, 160, 8, 16, 64):                      # how the object plays inside another document: here it opens in this window
            p.sensitive(cid, False)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            for cid, k in ((128, "rewind"), (256, "repeat")):
                self.opt[k] = "1" if p.check(cid) else "0"
            save_ini(MOD, self.ini)
        d.destroy()

    def selection(self):
        spins = {}

        def make(c):
            spins[c.id] = Spin(c, self)
            return spins[c.id]
        d = dialog(self.win, MOD, "SETSELECTION", title=self.S.get(122 if self.unit == "frames" else 121), custom={223: make, 224: make, 225: make})
        p = d.page
        lo, hi = self.sel
        p.check(221 if hi > lo else 222, True)
        busy = [False]

        def put(a, b):
            busy[0] = True
            for cid, v in ((223, a), (224, b), (225, b - a)):
                spins[cid].put(v)
            busy[0] = False

        def edited(cid):
            if busy[0]:
                return
            p.check(221, True)
            a, b, n = (value(spins[c].entry.get_text(), self.scale) for c in (223, 224, 225))
            busy[0] = True
            if cid == 225 and None not in (a, n):
                spins[224].put(a + n)
            elif cid != 225 and None not in (a, b):
                spins[225].put(max(0, b - a))
            busy[0] = False
        put(lo, hi)
        for cid, s in spins.items():
            s.entry.connect("changed", lambda _e, cid=cid: edited(cid))
        p.on(220, "toggled", lambda b: b.get_active() and put(0, self.length))
        p.on(222, "toggled", lambda b: b.get_active() and put(self.pos, self.pos))
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            a, b = (value(spins[c].entry.get_text(), self.scale) for c in (223, 224))
            if p.check(220):
                a, b = 0, self.length
            if p.check(222):
                a = b = self.pos
            if a is None or b is None or not 0 <= a <= b <= self.length:
                message(d, self.S.get(100, ""), self.S.get(140, ""), "warning")
                continue
            self.select(a, b)
            break
        d.destroy()

    def quit(self, *_):
        self.uri = None
        if self.player:
            self.player.set_state(Gst.State.NULL)
        self.drop_copy()
        Gtk.main_quit()


def main(argv):
    """mplay32 [/play] [/close] [/open] [/avi|/mid|/wav] [file]"""
    kinds, flags, name = {"avi", "mid", "wav"}, set(), None
    for a in argv[1:]:
        if a[:1] in "/-" and a[1:].lower() in kinds | {"play", "close", "open", "embedding"}:
            flags.add(a[1:].lower())
        elif name is None:
            name = a
    kind = next(iter(flags & kinds), None)
    p = Player(name, "play" in flags, {"play", "close"} <= flags, kind)
    if name is None and "open" in flags:
        GLib.idle_add(lambda: p.open(kind) and False)
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
