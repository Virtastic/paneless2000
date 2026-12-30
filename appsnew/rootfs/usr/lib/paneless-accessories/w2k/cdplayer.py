"""CD Player (cdplayer.exe) for PANELESS: Windows 2000's "Deluxe CD" window, drawn from the program's own bitmaps, over a real drive.

Disc and tracks come from the drive itself (cddrive.py), the sound goes through GStreamer into the sound server as this program's own
stream (cdengine.py); the volume knob is that stream's volume, so Volume Control shows the same value. Titles are typed in the CD
Playlist Editor and kept in ~/.config/paneless/cdplayer/albums.json. There is no album service on the Internet behind the Internet
menu any more (CDnow and Tunes.com are gone), so those commands are greyed.
  cdplayer [/play] [/track:N] [/dev/srN]"""
import json
import math
import os
import random
import sys

import cairo

from .common import Gtk, Gdk, GLib, Pango, about, config_dir, draw_text, help_topics, install_css, message
from .res import dialog, w2kdlg
from . import cddrive
from .cdengine import Engine
import paneless_a11y as a11y

SHARE = os.environ.get("PANELESS_CD_SHARE", "/usr/share/paneless/cdplayer")
ICON = "paneless-cdplayer"
CSS = b'''.w2k-mssans, .w2k-mssans * { font-family: "PANELESS MS Shell Dlg", "Tahoma"; font-size: 8pt; }
.w2k-mssans checkbutton label, .w2k-mssans radiobutton label { padding-left: 3px; }'''
W, H, TINY_H = 480, 150, 107
LEFT = [11, 7, 6, 4, 3, 3, 2, 2, 1, 1, 1, 1]                  # the rounded corners, row by row: first and last visible column
BOTTOM = [1, 1, 1, 1, 2, 2, 3, 3, 4, 6, 7, 11]
STANDARD, TRACK, ALL, RANDOM, PREVIEW = range(5)
MODES = ("&Standard", "Repeat &Track", "Repeat &All", "&Random", "&Preview")
CYAN, WHITE = (0, 1, 1), (1, 1, 1)
DEFAULTS = {"autoplay": False, "stop_on_exit": True, "topmost": False, "tray": False, "time": 0, "preview": 10, "mode": 0, "volume": 1.0, "mute": False,
            "tiny": False}
_img = {}


def S(n, default=""):
    return w2kdlg().S("cdplayer", n, default)


def mn(s):
    return s.replace("_", "__").replace("&&", "\0").replace("&", "_").replace("\0", "&")


def img(name):
    if name not in _img:
        try:
            _img[name] = cairo.ImageSurface.create_from_png(os.path.join(SHARE, name + ".png"))
        except Exception:
            _img[name] = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1)
    return _img[name]


def blit(cr, name, x, y, sx=0, w=None, sy=0, h=None):
    s = img(name)
    w, h = w or s.get_width() - sx, h or s.get_height() - sy
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    cr.set_source_surface(s, x - sx, y - sy)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


def text(cr, wid, t, x, y, color, font, **kw):
    if font not in _img:
        _img[font] = Pango.FontDescription(font)
    draw_text(cr, wid, t, x, y, color, font=_img[font], **kw)


def letter(dev):
    """The letter Explorer shows for this drive."""
    b = os.path.basename(dev)
    try:
        for n in os.listdir("/run/paneless-drives"):
            if len(n) == 1 and open("/run/paneless-drives/" + n).read().strip() == b:
                return n
    except OSError:
        pass
    return "DEFGHIJ"[int(b[2:])] if b[2:].isdigit() and int(b[2:]) < 7 else "D"


class Store:
    """Settings and the album list."""

    def __init__(self):
        d = config_dir("cdplayer")
        self.p, self.a = os.path.join(d, "cdplayer.json"), os.path.join(d, "albums.json")
        self.opt = dict(DEFAULTS, **self._read(self.p))
        self.albums = self._read(self.a)

    @staticmethod
    def _read(p):
        try:
            with open(p) as f:
                v = json.load(f)
            return v if isinstance(v, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _write(p, v):
        try:
            with open(p + ".new", "w") as f:
                json.dump(v, f, indent=1)
            os.replace(p + ".new", p)
        except OSError:
            pass

    def save(self):
        self._write(self.p, self.opt)

    def album(self, disc):
        """This disc's entry; a new one is only stored once something was typed."""
        a = self.albums.get(disc.id) or {}
        names = a.get("tracks") or []
        return {"artist": a.get("artist") or S(3334), "title": a.get("title") or S(3335),
                "tracks": [names[i] if i < len(names) and names[i] else S(3336).replace("%d", str(n)) for i, (n, _s, _f) in enumerate(disc.tracks)],
                "playlist": [i for i in a.get("playlist", range(len(disc.tracks))) if 0 <= i < len(disc.tracks)] or list(range(len(disc.tracks)))}

    def put(self, disc_id, a):
        self.albums[disc_id] = a
        self._write(self.a, self.albums)


class Player:
    """What is in the drive and what is playing. changed() is called after every change."""

    def __init__(self, store, changed):
        self.store, self.changed = store, changed
        self.eng = Engine(self.ended, self.failed, self._volume)
        self.eng.vol, self.eng.mute = min(1.0, float(store.opt["volume"])), bool(store.opt["mute"])
        self.drives, self.drive, self.disc, self.album = [], None, None, None
        self.state, self.item, self.note, self.scanning = "stop", 0, "", 0
        self.order = []
        self._wait = 0

    # -- disc
    def scan(self, want=None):
        """Look at the drives again (at the start and after each event)."""
        self.drives = cddrive.drives()
        dev = want or (self.drive.dev if self.drive else None)
        new = next((d for d in self.drives if d.dev == dev), None) or (self.drives[0] if self.drives else None)
        if self.drive is None or new is None or new.dev != self.drive.dev:
            self.halt()
            self.disc = None
        self.drive = new
        self.look()

    def look(self):
        if self._wait:
            GLib.source_remove(self._wait)
            self._wait = 0
        disc, note = None, S(3117)
        if self.drive is not None:
            st = self.drive.status()
            if st == "disc":
                try:
                    disc = self.drive.read()
                    if not disc.tracks:
                        disc, note = None, S(3121)
                except OSError:
                    note = S(3117)
            elif st == "wait":
                self._wait = GLib.timeout_add(1000, self._again)
            elif st == "busy":
                note = S(3343)
        if disc is None or self.disc is None or disc.id != self.disc.id:
            self.halt()
            self.disc = disc
            self.album = self.store.album(disc) if disc else None
            self.item = 0
            self.shuffle()
        self.note = note
        self.changed()

    def _again(self):
        self._wait = 0
        self.look()
        return False

    def choose(self, dev):
        self.halt()
        self.scan(dev)

    def shuffle(self):
        self.order = list(self.album["playlist"]) if self.album else []
        if self.store.opt["mode"] == RANDOM:
            random.shuffle(self.order)

    # -- playing. item = index into order
    @property
    def index(self):
        return self.order[self.item] if self.order else 0

    def length(self, i=None):
        return self.disc.tracks[self.index if i is None else i][2] / 75 if self.disc else 0

    def play_item(self, k, pos=0, play=True):
        if not self.disc or not self.order:
            return
        self.item = k % len(self.order)
        self.state = "play" if play else "pause"
        if not self.eng.load(self.drive.dev, self.disc.tracks[self.index][0], pos, play):
            self.state = "stop"
        self.changed()

    def play(self):
        if self.state == "play":
            self.eng.pause(True)
            self.state = "pause"
            self.changed()
        elif self.state == "pause":
            self.eng.pause(False)
            self.state = "play"
            self.changed()
        else:
            self.play_item(self.item)

    def halt(self):
        self.eng.stop()
        self.state = "stop"

    def stop(self):
        self.halt()
        self.item = 0
        self.changed()

    def goto(self, i):
        """Track i of the disc; one that is not on the playlist is added to its start for now."""
        if i not in self.order:
            self.order.insert(0, i)
        self.play_item(self.order.index(i), play=self.state != "pause")

    def step(self, d):
        if not self.order:
            return
        if d < 0 and self.state != "stop" and self.eng.position() > 3:
            k = self.item                                     # "previous" first goes back to the beginning of this one
        else:
            k = self.item + d
        if self.state == "stop":
            self.item = k % len(self.order)
            self.changed()
        else:
            self.play_item(k, play=self.state == "play")

    def ended(self):
        m = self.store.opt["mode"]
        if m == TRACK:
            self.play_item(self.item)
        elif self.item + 1 < len(self.order):
            self.play_item(self.item + 1)
        elif m in (ALL, RANDOM):
            self.shuffle()
            self.play_item(0)
        else:
            self.stop()

    def failed(self, _why):
        self.halt()
        self.note = S(3341)
        self.look()
        self.broken = True
        self.changed()

    broken = False

    def scan_by(self, s):
        """Fast forward / rewind; past an end it goes on in the next or previous track."""
        if self.state == "stop":
            return
        p = self.eng.position() + s
        if p >= self.length():
            if self.item + 1 < len(self.order):
                self.play_item(self.item + 1, play=self.state == "play")
        elif p < 0:
            if self.item > 0:
                self.play_item(self.item - 1, max(0, self.length(self.order[self.item - 1]) + p), self.state == "play")
            else:
                self.eng.seek(0)
        else:
            self.eng.seek(p)
        self.changed()

    def tick(self):
        """Called while playing: preview mode moves on after the chosen number of seconds."""
        o = self.store.opt
        if self.state == "play" and o["mode"] == PREVIEW and self.eng.position() >= o["preview"]:
            if self.item + 1 < len(self.order):
                self.play_item(self.item + 1)
            else:
                self.stop()

    def eject(self):
        if self.drive is None:
            return None
        self.halt()
        try:
            self.drive.eject()
        except OSError as e:
            return e.strerror or str(e)
        finally:
            GLib.timeout_add(300, self._again)
        return None

    def set_mode(self, m):
        cur = self.index
        self.store.opt["mode"] = m
        self.store.save()
        self.shuffle()
        if cur in self.order:
            if m == RANDOM:                                   # what plays now stays first
                self.order.remove(cur)
                self.order.insert(0, cur)
            self.item = self.order.index(cur)
        self.changed()

    def _volume(self):
        self.store.opt["volume"], self.store.opt["mute"] = self.eng.vol, self.eng.mute
        self.changed()

    def volume(self, v=None, mute=None):
        o = self.store.opt
        o["volume"] = min(1.0, max(0.0, o["volume"] if v is None else v))
        o["mute"] = o["mute"] if mute is None else mute
        self.eng.set_volume(o["volume"], o["mute"])
        self.changed()

    def time_text(self):
        if not self.disc:
            return ""
        t, mode = self.eng.position() if self.state != "stop" else 0, self.store.opt["time"]
        if mode in (2, 3):
            before = sum(self.length(i) for i in self.order[:self.item])
            t = t + before if mode == 2 else sum(self.length(i) for i in self.order) - before - t
        elif mode == 1:
            t = self.length() - t
        t = max(0, int(t))
        return "%s%02d:%02d" % ("-" if mode in (1, 3) else "", t // 60, t % 60)


# buttons: name, picture, x, y, width, tip (string id), icon or label, x of the menu half
BUTTONS = [("options", "menu", 11, 102, 76, 58014, "Options", 54), ("internet", "menu", 11, 125, 76, 58012, "Internet", 54),
           ("play", "wide", 103, 102, 64, 58000, None, None), ("stop", "wide", 174, 102, 64, 58002, "icon-202-32", None),
           ("eject", "eject", 245, 102, 51, 58003, "icon-203-32", None),
           ("rewind", "pair", 103, 125, 32, 58004, "icon-204-32", None), ("forward", "pair", 135, 125, 32, 58005, "icon-205-32", None),
           ("prev", "pair", 174, 125, 32, 58006, "icon-206-32", None), ("next", "pair", 206, 125, 32, 58007, "icon-208-32", None),
           ("mode", "mode", 245, 125, 51, 58008, None, 29),
           ("track", "menu", 312, 102, 76, 58010, "Track", 54), ("disc", "menu", 312, 125, 76, 58013, "Disc", 54)]
WORDS = {"options": (20, 108), "internet": (20, 131), "track": (325, 108), "disc": (329, 131)}    # where the real window has them
CAPTION = [("min", 427, 58018), ("tiny", 442, 58019), ("close", 456, 58009)]


class Window(Gtk.Window):
    def __init__(self, player, store):
        super().__init__(title=S(3101))
        self.p, self.store = player, store
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_wmclass("cdplayer", S(3101))
        self.set_icon_name(ICON)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.da = Gtk.DrawingArea()
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                           | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK)
        self.add(self.da)
        self.hot = self.down = None
        self.knob = None
        self.spin = 1
        self.timer = self.repeat = 0
        self.menu_open = None
        self.last = None
        self.status = None
        self.da.connect("draw", self.draw)
        for sig, cb in (("button-press-event", self.press), ("button-release-event", self.release), ("motion-notify-event", self.motion),
                        ("leave-notify-event", self.motion), ("scroll-event", self.scroll)):
            self.da.connect(sig, cb)
        self.da.set_has_tooltip(True)
        self.da.connect("query-tooltip", self.tip)
        self.connect("key-press-event", self.key)
        a11y.items(self.da, self.names, lambda n: self.popup(n, None) if n in ("options", "track", "disc") else self.do(n), "panel", S(3101))
        for sig in ("focus-in-event", "focus-out-event"):
            self.connect(sig, lambda *_: self.da.queue_draw())
        self.connect("realize", lambda *_: self.shape())
        self.connect("delete-event", lambda *_: self.quit())
        self.connect("window-state-event", self.minimized)
        self.icon = False
        self.size()
        self.set_keep_above(store.opt["topmost"])

    # -- frame
    @property
    def tiny(self):
        return self.store.opt["tiny"]

    def size(self):
        h = TINY_H if self.tiny else H
        self.da.set_size_request(W, h)
        self.resize(W, h)
        if self.get_realized():
            self.shape()

    def shape(self):
        h = TINY_H if self.tiny else H
        r = cairo.Region()
        for y in range(h):
            a = LEFT[y] if y < 12 else BOTTOM[y - h + 12] if y >= h - 12 else 0
            b = 5 if a == 4 else a
            r.union(cairo.RectangleInt(a, y, W - a - b, 1))
        w = self.get_window()
        w.shape_combine_region(r, 0, 0)
        w.input_shape_combine_region(r, 0, 0)

    def title(self):
        p = self.p
        if not p.disc:
            return S(3101)
        t = S(3115).replace("%s", p.album["title"], 1)
        return S(3120).replace("%s", t) if p.state == "pause" else t

    def draw(self, w, cr):
        p, o = self.p, self.store.opt
        act = self.is_active()
        if self.tiny:
            blit(cr, "base", 0, 0, 0, W, 0, 97)
            blit(cr, "base", 0, 97, 0, W, 140, 10)
        else:
            blit(cr, "base", 0, 0)
        # caption
        g = cairo.LinearGradient(20, 0, 423, 0)
        for k, c in enumerate(((0x0a, 0x24, 0x6a), (0xa6, 0xca, 0xf0)) if act else ((0x80,) * 3, (0xc0,) * 3)):
            g.add_color_stop_rgb(k, *(v / 255 for v in c))
        cr.set_source(g)
        cr.rectangle(20, 7, 403, 14)
        cr.fill()
        cr.save()
        cr.rectangle(20, 7, 401, 14)
        cr.clip()
        text(cr, w, self.title(), 23, 7, WHITE if act else (0xd4 / 255, 0xd0 / 255, 0xc8 / 255), font="PANELESS CD Caption 7.5")
        cr.restore()
        for n, x, _t in CAPTION:
            blit(cr, "%s-%s" % ("normal" if n == "tiny" and self.tiny else n, self.look(n)), x, 7)
        # display
        blit(cr, "disc", 28, 36, 22 * (self.spin if p.disc else 0), 22)
        f = "PANELESS CD Display 9.75"
        if p.disc:
            blit(cr, "mode", 50, 36, 22 * o["mode"], 22)
            i = p.index
            cr.save()
            cr.rectangle(76, 32, 296, 56)
            cr.clip()
            for y, t in ((36, p.album["title"]), (52, p.album["tracks"][i]), (68, p.album["artist"])):
                text(cr, w, t, 79, y, CYAN, font=f)
            cr.restore()
            text(cr, w, "%s %d" % (S(19), p.disc.tracks[i][0]), 376, 36, CYAN, font=f, align="right", w=75)
            t = p.time_text()
            x = 451 - sum(8 if c == ":" else 10 if c == "-" else 15 for c in t)
            for c in t:
                blit(cr, "digits", x, 60, 15 * "0123456789:-".index(c), 15)
                x += 8 if c == ":" else 10 if c == "-" else 15
        else:
            text(cr, w, p.note, 79, 36, CYAN, font=f)
        if self.tiny:
            return
        # buttons
        for n, pic, x, y, bw, _t, face, arrow in BUTTONS:
            st = self.look(n)
            off = 1 if st == "p" else 0
            if pic == "pair":
                second = n in ("forward", "next")
                blit(cr, "pair-" + st, x, y, 32 if second else 0, bw)
            else:
                blit(cr, "%s-%s" % (pic, st), x, y)
            if n == "play":
                face = "icon-216-32" if p.state == "play" else "icon-217-32"
            if n == "mode":
                face = "icon-%d-32" % (500 + o["mode"])
            if face.startswith("icon"):
                fw = arrow or bw
                blit(cr, face, x + fw // 2 - 16 + off + (n in ("forward", "next", "mode")), y - 6 + off)
            else:
                wx, wy = WORDS[n]
                blit(cr, "word-" + n, wx + off, wy + off)
        # volume
        blit(cr, "knob-h" if self.hot == "knob" or self.knob else "knob-n", 403, 93)
        a = math.radians(-135 + 270 * o["volume"])
        blit(cr, "dot-on" if self.knob else "dot", round(425 + 15 * math.sin(a)) - 3, round(115 - 15 * math.cos(a)) - 3)
        blit(cr, "ball-" + ("p" if o["mute"] else self.look("mute")), 450, 122)
        if o["mute"]:
            blit(cr, "icon-214-32", 431, 24 + 12)

    def look(self, n):
        return "p" if self.menu_open == n or self.down == n and self.hot == n else "h" if self.hot == n and not self.down else "n"

    # -- mouse
    def hit(self, x, y):
        for n, bx, _t in CAPTION:
            if bx <= x < bx + 14 and 7 <= y < 21:
                return n
        if y < 24:
            return "caption"
        if self.tiny:
            return "led" if 372 <= x < 455 and 32 <= y < 88 else None
        for n, _p, bx, by, bw, *_r in BUTTONS:
            if bx <= x < bx + bw and by <= y < by + 19:
                return n
        if (x - 425) ** 2 + (y - 115) ** 2 <= 23 ** 2:
            return "knob"
        if 451 <= x < 466 and 121 <= y < 136:
            return "mute"
        return "led" if 372 <= x < 455 and 32 <= y < 88 else None

    def names(self):
        """For screen readers: the display's texts, the buttons with the words of their descriptions, the volume knob"""
        p, o = self.p, self.store.opt
        said = [p.album["artist"], p.album["title"], p.album["tracks"][p.index], "%s %d" % (S(19), p.disc.tracks[p.index][0]), p.time_text()] if p.disc else [p.note]
        out = [a11y.item("display", "label", ", ".join(t for t in said if t), 28, 32, 420, 56)]
        for n, x, t in CAPTION:
            out.append(a11y.item(n, "push button", S(58020 if n == "tiny" and self.tiny else t), x, 7, 14, 14, "p"))
        if self.tiny:
            return out
        for n, _p, x, y, w, t, *_r in BUTTONS:
            out.append(a11y.item(n, "push button", S(58001 if n == "play" and p.state == "play" else t), x, y, w, 19, "p"))
        return out + [a11y.item("mute", "toggle button", S(58011), 451, 121, 15, 15, "p" + ("P" if o["mute"] else "")),
                      a11y.item("knob", "slider", S(58017), 402, 92, 46, 46, "", round(o["volume"] * 100), 0, 100)]

    def tip(self, w, x, y, kb, tt):
        n = self.hit(x, y)
        i = {b[0]: b[5] for b in BUTTONS}.get(n) or {c[0]: c[2] for c in CAPTION}.get(n) or {"knob": 58017, "mute": 58011}.get(n)
        if n == "play" and self.p.state == "play":
            i = 58001
        if n == "tiny" and self.tiny:
            i = 58020
        if n == "led" and self.p.disc:
            i = (5004, 5003, 5006, 5005)[self.store.opt["time"]]
        if not i:
            return False
        tt.set_text(S(i))
        return True

    def press(self, w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        n = self.hit(ev.x, ev.y)
        if ev.button == 3:
            self.context().popup_at_pointer(ev)
            return True
        if ev.button != 1:
            return False
        self.hot = n
        if n == "caption" or n is None:
            self.begin_move_drag(1, int(ev.x_root), int(ev.y_root), ev.time)
            return True
        self.down = n
        if n == "knob":
            self.knob = True
            self.turn(ev.x, ev.y)
        elif n in ("rewind", "forward"):
            s = 1 if n == "forward" else -1
            self.p.scan_by(2 * s)
            self.repeat = GLib.timeout_add(200, self._scan, s)
        elif n in ("options", "track", "disc") or n == "mode" and ev.x >= 274:
            self.down = None
            self.popup(n, ev)
        self.da.queue_draw()
        return True

    def _scan(self, s):
        self.p.scan_by(2 * s)
        return True

    def end_repeat(self):
        if self.repeat:
            GLib.source_remove(self.repeat)
            self.repeat = 0

    def release(self, w, ev):
        self.end_repeat()
        n, self.down = self.down, None
        if self.knob:
            self.knob = None
            self.store.save()
        elif n and n == self.hit(ev.x, ev.y):
            self.do(n)
        self.da.queue_draw()
        return True

    def motion(self, w, ev):
        if self.knob:
            self.turn(ev.x, ev.y)
            return True
        n = self.hit(ev.x, ev.y) if ev.type == Gdk.EventType.MOTION_NOTIFY else None
        if n != self.hot:
            self.hot = n
            self.da.queue_draw()
        return False

    def turn(self, x, y):
        a = math.degrees(math.atan2(x - 425, 115 - y))
        self.p.volume((max(-135, min(135, a)) + 135) / 270)

    def scroll(self, w, ev):
        ok, _dx, dy = ev.get_scroll_deltas()
        d = -dy if ok else {Gdk.ScrollDirection.UP: 1, Gdk.ScrollDirection.DOWN: -1}.get(ev.direction, 0)
        self.p.volume(self.store.opt["volume"] + 0.05 * d)
        self.store.save()
        return True

    def key(self, w, ev):
        k, p = Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)), self.p
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        act = {"space": "play", "p": "play", "s": "stop", "e": "eject", "Left": "prev", "Right": "next", "m": "mute", "o": "options", "t": "track",
               "d": "disc", "AudioPlay": "play", "AudioStop": "stop", "AudioPrev": "prev", "AudioNext": "next", "l": "led"}.get(k)
        if k in ("Up", "Down"):
            p.volume(self.store.opt["volume"] + (0.05 if k == "Up" else -0.05))
            self.store.save()
        elif k == "F1":
            help_topics(self, "cdplayer")
        elif act in ("options", "track", "disc"):
            self.popup(act, ev)
        elif act:
            self.do(act)
        else:
            return False
        return True

    # -- commands
    def do(self, n):
        p, o = self.p, self.store.opt
        if n == "play":
            if not p.disc:
                p.look()
            p.play()
        elif n == "stop":
            p.stop()
        elif n == "eject":
            e = p.eject()
            if e:
                message(self, S(3101), "%s\n\n%s" % (S(5000).replace("%s", letter(p.drive.dev) + ":"), e), "error")
        elif n in ("prev", "next"):
            p.step(-1 if n == "prev" else 1)
        elif n == "mode":
            p.set_mode((o["mode"] + 1) % 5)
        elif n == "mute":
            p.volume(mute=not o["mute"])
            self.store.save()
        elif n == "led":
            o["time"] = (o["time"] + 1) % 4
            self.store.save()
        elif n == "min":
            self.iconify()
        elif n == "close":
            self.quit()
        elif n == "tiny":
            o["tiny"] = not self.tiny
            self.store.save()
            self.size()
        self.da.queue_draw()

    def item(self, m, text, cb=None, radio=None):
        it = Gtk.CheckMenuItem.new_with_mnemonic(text) if radio is not None else Gtk.MenuItem.new_with_mnemonic(text)
        if radio is not None:
            it.set_draw_as_radio(True)
            it.set_active(radio)
        it.set_sensitive(cb is not None)
        if cb:
            it.connect("activate", lambda *_: cb())
        m.append(it)
        return it

    def fill(self, m, n):
        p, o = self.p, self.store.opt
        if n == "options":
            self.item(m, mn(S(35000)), lambda: Preferences(self).run())
            self.item(m, mn(S(35001)), (lambda: Editor(self, p.disc, p.album).run()) if p.disc else None)
            m.append(Gtk.SeparatorMenuItem())
            self.item(m, mn(S(35004)), lambda: self.tiny and self.do("tiny"), not self.tiny)
            self.item(m, mn(S(35005)), lambda: self.tiny or self.do("tiny"), self.tiny)
            m.append(Gtk.SeparatorMenuItem())
            self.item(m, mn(S(35002)), lambda: help_topics(self, "cdplayer"))
            self.item(m, mn(S(35003)), lambda: about(self, S(3101), ICON))
            m.append(Gtk.SeparatorMenuItem())
            self.item(m, mn(S(35006)), self.quit)
        elif n == "internet":
            for i in (30000, 30002, 30003):
                self.item(m, mn(S(i)))
        elif n == "track":
            if p.disc:
                for i, (_t, _s, fr) in enumerate(p.disc.tracks):
                    t = p.album["tracks"][i].replace("_", "__")
                    self.item(m, "%d. %s" % (i + 1, t), lambda i=i: p.goto(i), i == p.index)
            else:
                self.item(m, S(8))
        elif n == "disc":
            for d in p.drives:
                cur = p.drive is not None and d.dev == p.drive.dev
                t = (p.album["title"] if p.disc else S(3118)) if cur else d.name()
                self.item(m, "<%s:> %s" % (letter(d.dev), t.replace("_", "__")), lambda d=d: cur_choose(p, d), cur)
            if not p.drives:
                self.item(m, S(3118))
        elif n == "mode":
            for i, t in enumerate(MODES):
                self.item(m, mn(t), lambda i=i: p.set_mode(i) if i != o["mode"] else None, i == o["mode"])

    def popup(self, n, ev):
        m = Gtk.Menu()
        m.attach_to_widget(self.da)
        self.fill(m, n)
        m.show_all()
        b = next(b for b in BUTTONS if b[0] == n)
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = b[2], b[3], b[4], 19
        if self.tiny:
            r.x, r.y = 20, 88
        self.menu_open = n

        def closed(*_):
            self.menu_open = self.hot = None
            self.da.queue_draw()
        m.connect("selection-done", closed)
        m.connect("deactivate", closed)
        self.m = m
        m.popup_at_rect(self.da.get_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)

    def context(self):
        """The right-click menu, in the window and on the taskbar icon."""
        m = Gtk.Menu()
        m.attach_to_widget(self.da)
        p = self.p
        for i, n in ((58051, "track"), (58053, "disc"), (58054, "options"), (58055, "mode")):
            it = Gtk.MenuItem.new_with_mnemonic(mn(S(i)))
            s = Gtk.Menu()
            self.fill(s, n)
            it.set_submenu(s)
            m.append(it)
        m.append(Gtk.SeparatorMenuItem())
        on = p.disc is not None
        self.item(m, mn(S(58058 if p.state == "play" else 58056)), (lambda: self.do("play")) if on else None)
        self.item(m, mn(S(58057)), (lambda: self.do("stop")) if on and p.state != "stop" else None)
        self.item(m, mn(S(58059)), (lambda: self.do("eject")) if p.drive else None)
        self.item(m, mn(S(58060)), (lambda: self.do("prev")) if on else None)
        self.item(m, mn(S(58061)), (lambda: self.do("next")) if on else None)
        m.show_all()
        self.m = m
        return m

    # -- following the player
    def refresh(self):
        self.set_title(self.title())
        run = self.p.state == "play" and not self.icon
        need = run or self.p.state == "play" and self.store.opt["mode"] == PREVIEW
        if need and not self.timer:
            self.timer = GLib.timeout_add(250, self._tick)
        self.tray()
        self.da.queue_draw()
        if self.p.broken:
            self.p.broken = False
            GLib.idle_add(lambda: message(self, S(3101), S(3341), "error") and False)

    def _tick(self):
        p = self.p
        p.tick()
        if p.state != "play" or self.icon and self.store.opt["mode"] != PREVIEW:
            self.timer = 0
            return False
        self.spin = self.spin % 4 + 1
        self.da.queue_draw_area(28, 36, 22, 22)
        t = p.time_text()
        if t != self.last:
            self.last = t
            self.da.queue_draw_area(376, 58, 78, 24)
        return True

    def minimized(self, w, ev):
        self.icon = bool(ev.new_window_state & Gdk.WindowState.ICONIFIED)
        if not self.icon:
            self.refresh()
        return False

    def tray(self):
        """Preferences > Show control on taskbar: the notification-area icon."""
        if not self.store.opt["tray"]:
            if self.status:
                self.status.set_visible(False)
                self.status = None
            return
        if self.status is None:
            try:
                sys.path.append("/usr/local/lib/paneless/tray")
                from trayconf import status_icon
                self.status = status_icon(S(3101))
            except ImportError:
                self.status = Gtk.StatusIcon()
                self.status.set_title(S(3101))
            self.status.connect("activate", lambda *_: self.do("play"))
            self.status.connect("popup-menu", lambda i, b, t: self.context().popup(None, None, None, None, b, t))
        self.status.set_from_file(os.path.join(SHARE, "tray-%s.png" % {"play": 505, "pause": 506, "stop": 507}[self.p.state]))
        self.status.set_tooltip_text(self.title())

    def quit(self):
        # "Automatically stop playback on exit" cannot be turned off here: the sound comes from this program, not from the drive's own output
        self.p.halt()
        self.store.save()
        Gtk.main_quit()
        return True


def cur_choose(p, d):
    if p.drive is None or p.drive.dev != d.dev:
        p.choose(d.dev)


def rule(_c):
    e = w2kdlg().Etched("horz")
    e._fixed_h = 2
    return e


def pictures(tv, names):
    """The original's own small pictures in a list: column 0 names one."""
    from cplbase import surface
    col = tv.get_column(0)
    pr = col.get_cells()[0]
    col.clear_attributes(pr)
    col.set_cell_data_func(pr, lambda _c, r, m, it, _d: r.set_property("surface", surface("cdplayer-%s-16" % names[m[it][0]], "ico")))


PICS = {"disc": 110, "discs": 111, "none": 112, "note": 116}


class Preferences:
    """The original's Preferences sheet. Album Options is greyed: nothing stands behind it any more."""

    def __init__(self, win):
        self.win, self.st = win, win.store
        m = w2kdlg()
        d = self.d = Gtk.Dialog(title=S(1), transient_for=win, modal=True)
        d.set_resizable(False)
        d.connect("realize", lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        nb = Gtk.Notebook()
        nb.get_style_context().add_class("paneless-sheet")
        a = self.a = m.DlgPage("cdplayer", 102)
        c = m.DlgPage("cdplayer", 121)                        # Internet album information: its providers no longer exist
        for w in c.outer.values():
            w.set_sensitive(False)
        b = self.b = m.DlgPage("cdplayer", 105)
        for pg in (a, c, b):
            pg.get_style_context().add_class("w2k-mssans")
            pg.set_margin_start(2); pg.set_margin_end(2); pg.set_margin_top(1); pg.set_margin_bottom(3)
            nb.append_page(pg, Gtk.Label(label=pg.title))
        area = d.get_content_area()
        area.set_border_width(5)
        area.pack_start(nb, False, False, 0)
        for t, r in (("OK", Gtk.ResponseType.OK), ("Cancel", Gtk.ResponseType.CANCEL), ("_Apply", Gtk.ResponseType.APPLY)):
            x = d.add_button(t, r)
            x.set_size_request(75, 23)
        d.set_default_response(Gtk.ResponseType.OK)
        d.set_response_sensitive(Gtk.ResponseType.APPLY, False)
        o = self.st.opt
        for cid, k in ((1001, "autoplay"), (1003, "topmost"), (1066, "tray")):
            a.check(cid, o[k])
        a.check(1002, True)
        a.sensitive(1002, False)
        a.sensitive(1020, False)
        for i, cid in enumerate((1005, 1006, 1004, 1007)):
            if o["time"] == i:
                a.check(cid, True)
        tb = a.w[1008]
        tb.set_range(5, 15)
        tb.set_increments(1, 5)
        tb.set_value(o["preview"])
        self.sec()
        tb.connect("value-changed", lambda *_: (self.sec(), self.changed()))
        a.watch(self.changed, (1001, 1003, 1066, 1004, 1005, 1006, 1007))
        a.click(1019, self.defaults)
        # playlists
        self.tree = b.w[1030]
        self.tree.set_model(Gtk.TreeStore(str, str, object))
        pictures(self.tree, PICS)
        self.fill()
        b.on(1032, "toggled", lambda *_: self.fill())
        b.click(1029, self.edit)
        self.tree.connect("row-activated", lambda *_: self.edit())
        self.tree.get_selection().connect("changed", lambda *_: b.sensitive(1029, self.chosen() is not None))
        b.sensitive(1029, False)

    def sec(self):
        v = int(self.a.w[1008].get_value())
        self.a.text(1009, "%d %s" % (v, S(2).capitalize()))

    def changed(self):
        self.d.set_response_sensitive(Gtk.ResponseType.APPLY, True)

    def defaults(self):
        a = self.a
        for cid, k in ((1001, "autoplay"), (1003, "topmost"), (1066, "tray")):
            a.check(cid, DEFAULTS[k])
        a.check(1005, True)
        a.w[1008].set_value(DEFAULTS["preview"])

    def fill(self):
        t, artist = self.tree.get_model(), self.b.check(1032)
        t.clear()
        cur = t.append(None, ["discs", S(3), None])
        p = self.win.p
        if p.disc:
            r = t.append(cur, ["disc", "%s (%s)" % (p.album["title"], p.album["artist"]), p.disc.id])
            for n in p.album["tracks"]:
                t.append(r, ["note", n, None])
        else:
            t.append(cur, ["none", S(8), None])
        db = t.append(None, ["discs", S(4), None])
        groups = {}
        for k, v in sorted(self.st.albums.items(), key=lambda kv: (kv[1].get("artist", "") if artist else "", kv[1].get("title", ""))):
            par = db
            if artist:
                n = v.get("artist") or S(10)
                par = groups.get(n) or groups.setdefault(n, t.append(db, ["discs", n, None]))
            r = t.append(par, ["disc", v.get("title") or S(22), k])
            for n in v.get("tracks", []):
                t.append(r, ["note", n, None])
        self.tree.expand_row(Gtk.TreePath.new_first(), False)
        self.tree.expand_row(Gtk.TreePath.new_from_indices([1]), False)

    def chosen(self):
        m, it = self.tree.get_selection().get_selected()
        while it:
            if m[it][2]:
                return m[it][2]
            it = m.iter_parent(it)
        return None

    def edit(self):
        k, p = self.chosen(), self.win.p
        if not k:
            return
        if p.disc and p.disc.id == k:
            Editor(self.win, p.disc, p.album, self.d).run()
        else:
            v = dict(self.st.albums[k])
            v.setdefault("playlist", list(range(len(v.get("tracks", [])))))
            Editor(self.win, None, v, self.d, k).run()
        self.fill()

    def apply(self):
        o, a, w = self.st.opt, self.a, self.win
        for cid, k in ((1001, "autoplay"), (1003, "topmost"), (1066, "tray")):
            o[k] = a.check(cid)
        o["time"] = next(i for i, c in enumerate((1005, 1006, 1004, 1007)) if a.check(c))
        o["preview"] = int(a.w[1008].get_value())
        self.st.save()
        w.set_keep_above(o["topmost"])
        w.refresh()
        self.d.set_response_sensitive(Gtk.ResponseType.APPLY, False)

    def run(self):
        self.d.show_all()
        while True:
            r = self.d.run()
            if r in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
                self.apply()
            if r != Gtk.ResponseType.APPLY:
                break
        self.d.destroy()


class Editor:
    """CD Playlist Editor: artist, title, track names, and which tracks play in which order."""

    def __init__(self, win, disc, album, parent=None, key=None):
        self.win, self.disc, self.key = win, disc, key or disc.id
        self.names, self.list = list(album["tracks"]), list(album["playlist"])
        d = self.d = dialog(parent or win, "cdplayer", 118, custom={1064: rule, 1065: rule})
        p = self.p = d.page
        p.get_style_context().add_class("w2k-mssans")
        p.text(2014, album.get("artist", ""))
        p.text(2016, album.get("title", ""))
        self.combo = p.w[1042]                                # its edit field renames the track that is chosen in it
        self.names_to_combo(0)
        self.combo.connect("changed", self.picked)
        self.combo.get_child().connect("changed", self.renamed)
        self.cur = 0
        self.lb = p.w[1037]
        pictures(self.lb, PICS)
        self.lb.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.lb.get_selection().connect("changed", lambda s: p.sensitive(1038, s.count_selected_rows() > 0))
        p.click(1043, self.add)
        p.click(1038, self.remove)
        p.click(1039, lambda: (self.list.clear(), self.show()))
        p.click(1040, lambda: (self.list.__setitem__(slice(None), range(len(self.names))), self.show()))
        p.sensitive(1067, False)                              # nobody collects album information from CD Player any more
        self.show()
        p.sensitive(1038, False)

    def names_to_combo(self, i):
        self.busy = True
        self.combo.remove_all()
        for n in self.names:
            self.combo.append_text(n)
        self.combo.set_active(i)
        self.busy = False

    busy = False

    def picked(self, cb):
        if not self.busy and cb.get_active() >= 0:
            self.cur = cb.get_active()

    def renamed(self, e):
        if self.busy or self.combo.get_active() >= 0:
            return
        self.names[self.cur] = e.get_text()
        self.show()

    def show(self):
        m = self.lb.get_model()
        m.clear()
        for i in self.list:
            m.append(["note", self.names[i], None])

    def add(self):
        self.list.append(self.cur)
        self.show()

    def remove(self):
        for r in sorted((pt.get_indices()[0] for pt in self.lb.get_selection().get_selected_rows()[1]), reverse=True):
            del self.list[r]
        self.show()

    def run(self):
        self.d.show_all()
        ok = self.d.run() == Gtk.ResponseType.OK
        if ok:
            p = self.p
            a = {"artist": p.text(2014).strip() or S(3334), "title": p.text(2016).strip() or S(3335), "tracks": self.names,
                 "playlist": self.list or list(range(len(self.names)))}
            self.win.store.put(self.key, a)
            pl = self.win.p
            if pl.disc and pl.disc.id == self.key:
                cur = pl.index
                pl.album = self.win.store.album(pl.disc)
                pl.shuffle()
                if cur not in pl.order and pl.state != "stop":
                    pl.order.insert(0, cur)
                pl.item = pl.order.index(cur) if cur in pl.order else 0
                pl.changed()
        self.d.destroy()


def main(argv):
    GLib.set_prgname("cdplayer")
    install_css(CSS)
    args = [a for a in argv[1:]]
    low = [a.lower().lstrip("/-") for a in args]
    store = Store()
    win = None
    pl = Player(store, lambda: win and win.refresh())
    if not cddrive.drives():
        message(None, S(3101), S(3104), "error")
        return 1
    dev = next((a for a in args if a.startswith("/dev/")), None)
    pl.scan(dev)
    win = Window(pl, store)
    keep = cddrive.watch(lambda: pl.scan())                   # noqa: F841 (the socket must live)
    win.show_all()
    win.refresh()
    tr = next((a[6:] for a in low if a.startswith("track:")), "")
    if tr.isdigit() and pl.disc and 1 <= int(tr) <= len(pl.disc.tracks):
        pl.item = pl.order.index(int(tr) - 1) if int(tr) - 1 in pl.order else 0
        pl.play()
    elif "play" in low or store.opt["autoplay"]:
        pl.play()
    Gtk.main()
    return 0
