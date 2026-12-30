"""Windows Media Player 6.4 (mplayer2.exe) replica - GTK3 + GStreamer playbin.

Standard view of WMP 6.4 as shipped with Windows 2000, laid out to the pixel after a real screenshot and drawn with
the player's own bitmaps (msdxm.ocx, see accessories2/): navigation bar, video area with the Windows Media logo when
idle, seek bar, transport buttons, volume, "Go to" bar and the Show/Clip/Author/Copyright panel with the status line.
Compact / Minimal views, Favorites (~/Favorites/Media), Options and Statistics from the original dialog templates.
"""
import tempfile
import re
import html
import os
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlparse

from .common import (DLG_FONT, Gtk, Gdk, GLib, MenuBuilder, about, help_topics, app_window, message, load_ini, save_ini,
                     FACE, WHITE, BLACK, SHADOW, DKSHADOW, HILIGHT, fill, thin_sunken, thin_raised, draw_text,
                     layout)
import paneless_a11y as a11y
from .res import surface, blit, dialog, w2kdlg

try:
    import gi
    gi.require_version("Gst", "1.0")
    gi.require_version("GstVideo", "1.0")
    from gi.repository import Gst, GstVideo  # noqa: F401
    Gst.init(None)
except Exception:  # pragma: no cover
    Gst = None

ICON = "mplayer2"   # Win2K theme: mplayer2.exe 110 (apps2 icon overlay)
TITLE = "Windows Media Player"
W0 = 286
NAV_H, VIDEO_H, SEEK_H, CTRL_H, COMBO_H, INFO_H = 24, 187, 21, 27, 26, 98
STRIP = ["play", "pause", "stop", "skipback", "rewind", "ffwd", "skipfwd", "preview"]     # order in the bitmap
BTN_X = {"play": 2, "pause": 24, "stop": 46, "skipback": 78, "rewind": 100, "ffwd": 122, "skipfwd": 144,
         "preview": 176, "mute": 212}
SEP_X = (72, 170, 202)
NAV_CELL = {"back": 0, "forward": 1, "guide": 2, "music": 3, "radio": 4}
FAV_DIR = os.path.join(os.path.expanduser("~"), "Favorites", "Media")
# The player's own links went through www.microsoft.com/isapi/redir.dll, which no longer exists. These are the same
# pages as they were in 2000/2001. Change them in ~/.config/paneless/mplayer2/mplayer2.ini, section [links].
LINKS = {"guide": "http://web.archive.org/web/20001018144733/http://windowsmedia.com/mediaguide/defaultalt.asp",
         "music": "http://web.archive.org/web/20010410151603/http://windowsmedia.com/mediaguide/middle/music/musicalt.asp",
         "radio": "http://web.archive.org/web/20010330083553/http://windowsmedia.com/radiotuner/defaultalt.asp",
         "home": "http://web.archive.org/web/20000815053312/http://www.microsoft.com/windows/windowsmedia/EN/default.asp"}
FORMATS = [  # mplayer2.inf: Player\\Extensions\\Descriptions
    ("Audio file", "*.wav;*.snd;*.au;*.aif;*.aifc;*.aiff;*.wma;*.mp3", ("audio/x-wav", "audio/basic", "audio/x-aiff", "audio/x-ms-wma", "audio/mpeg")),
    ("MIDI file", "*.mid;*.rmi;*.midi", ("audio/midi",)),
    ("Movie File (MPEG)", "*.mpeg;*.mpg;*.m1v;*.mp2;*.mpa;*.mpe", ("video/mpeg", "audio/mp2")),
    ("Media playlist", "*.asx;*.wax;*.m3u;*.wvx", ("audio/x-ms-asx", "audio/x-mpegurl")),
    ("Windows Media file", "*.asf;*.wm;*.wma;*.wmv", ("video/x-ms-asf", "application/vnd.ms-asf", "video/x-ms-wmv")),
    ("QuickTime file", "*.mov;*.qt", ("video/quicktime",)),
    ("Video file", "*.avi;*.wmv", ("video/x-msvideo", "video/vnd.avi")),
]
SOUND_FONTS = ["/usr/share/sounds/sf2/TimGM6mb.sf2", "/usr/share/sounds/sf2/default-GM.sf2", "/usr/share/sounds/sf2/FluidR3_GM.sf2"]
PROTOCOLS = ["HTTP", "RTSP", "MMS", "UDP"]
VIEW_PARTS = [("nav", 320), ("ctrl", 261), ("seek", 260), ("combo", 262), ("info", 263), ("status", 264)]
VIEW_PARTS_MIN = {"nav": 321, "ctrl": 268, "seek": 267, "combo": 269, "info": 270, "status": 271}


def fmt_t(ns):
    s = int(ns // 1_000_000_000) if ns and ns > 0 else 0
    return "%02d:%02d" % (s // 60, s % 60) if s < 3600 else "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)


def new_folder_image():
    """The file dialog's own button bitmap (filedlg/), or the themed icon."""
    p = "/usr/local/lib/paneless/filedlg/res/newfolder.png"
    return Gtk.Image.new_from_file(p) if os.path.exists(p) else Gtk.Image.new_from_icon_name("folder-new",
                                                                                             Gtk.IconSize.MENU)


def to_uri(name):
    return name if "://" in name else Gst.filename_to_uri(os.path.abspath(name))


def playlist(uri):
    """The clips of a playlist file (.asx .wax .wvx .m3u .pls .wpl .xspf .smil .ram) as addresses, relative ones from its folder; None for other files."""
    ext = os.path.splitext(unquote(uri).split("?")[0])[1].lower()
    if ext not in (".asx", ".wax", ".wvx", ".m3u", ".m3u8", ".pls", ".wpl", ".xspf", ".smil", ".smi", ".ram") or not uri.startswith("file:"):
        return None
    path = GLib.filename_from_uri(uri)[0]
    try:
        with open(path, "rb") as f:
            raw = f.read(1 << 20)
    except OSError:
        return None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    if "#EXT-X-" in text:                            # a live stream's list: GStreamer's own work
        return None
    if re.match(r"\s*<asx", text, re.I):
        refs = [html.unescape(x or y) for x, y in re.findall(r"""<ref\s[^>]*?href\s*=\s*(?:"([^"]*)"|'([^']*)')""", text, re.I)]
    elif ext == ".xspf":
        refs = [html.unescape(x.strip()) for x in re.findall(r"<track\b.*?<location>(.*?)</location>", text, re.I | re.S)]
    elif ext in (".wpl", ".smil", ".smi"):
        refs = [html.unescape(x or y) for x, y in
                re.findall(r"""<(?:media|audio|video|ref)\s[^>]*?src\s*=\s*(?:"([^"]*)"|'([^']*)')""", text, re.I)]
    elif ext == ".pls" or re.match(r"\s*\[(playlist|reference)\]", text, re.I):
        refs = re.findall(r"^(?:file|ref)\d+\s*=\s*(\S.*?)\s*$", text, re.I | re.M)
    else:
        refs = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    out = []
    for x in refs:
        if "://" not in x:
            x = Gst.filename_to_uri(os.path.join(os.path.dirname(path), x.replace("\\", "/")))
        out.append(x)
    return out


def captions(uri):
    """Accessibility Options > Sound > "Use ShowSounds": a film shows the captions that lie beside it under its own name"""
    try:
        with open(os.path.join(GLib.get_user_config_dir(), "paneless", "cues"), encoding="utf-8") as f:
            if "sounds=1" not in f.read().split() or not uri.startswith("file:"):
                return None
        path = GLib.filename_from_uri(uri)[0]
    except (OSError, ValueError, GLib.Error):
        return None
    base = os.path.splitext(path)[0]
    got = next((base + e for e in (".smi", ".SMI", ".srt", ".vtt", ".sub") if os.path.isfile(base + e)), None)
    return GLib.filename_to_uri(got) if got else None


class MediaPlayer:
    def __init__(self, uri=None):
        self.ini = load_ini("mplayer2")
        o = self.ini["mplayer2"]
        self.opt = {k: o.get(k, d) for k, d in (
            ("volume", "70"), ("balance", "0"), ("repeat", "1"), ("forever", "0"), ("rewind", "0"), ("zoom", "100"),
            ("accel", "4"), ("same", "1"), ("view", "standard"), ("ontop", "0"), ("autozoom", "1"), ("fscontrols", "0"),
            ("uniqueid", "0"), ("compact", "ctrl seek status"), ("minimal", "ctrl"))}
        self.uri = None
        self.state = "stopped"
        self.volume = min(100, max(0, int(self.opt["volume"]))) / 100
        self.muted = False
        self.duration = 0
        self.position = 0
        self.pressed = None
        self.hover = None
        self.nav_hover = self.nav_pressed = None
        self.drag = None
        self.meta = {"Show": "", "Clip": "", "Author": "", "Copyright": ""}
        self.status = ""
        self.view = "standard"
        self.played = 0
        self.history, self.hpos = [], -1
        self.has_video = self.zoomed = self.ended = False
        self._fs = False

        self.win = app_window(TITLE, ICON, resizable=True)
        self.win.set_default_size(W0, 402)
        self.win.connect("destroy", self.quit)
        self.win.connect("key-press-event", self.on_key)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        mb = MenuBuilder(self.win)
        self.mb = mb
        self.menubar = mb.build([
            ("_File", [("_Open...", "<Control>o", self.open), ("_Close", None, self.close), "-",
                       ("Save _As...", "<Control>s", self.save_as), "-", ("P_roperties", None, self.properties),
                       ("sub", "More _Information", [("_Show", None, None), ("_Clip", None, None),
                                                     ("_Banner", None, None)]), "-",
                       ("E_xit", None, self.win.destroy)]),
            ("_View", [("radio", "view", "_Standard", "<Control>1", lambda: self.set_view("standard"), True),
                       ("radio", "view", "_Compact", "<Control>2", lambda: self.set_view("compact"), False),
                       ("radio", "view", "_Minimal", "<Control>3", lambda: self.set_view("minimal"), False), "-",
                       ("_Full Screen", "<Alt>Return", self.fullscreen),
                       ("sub", "_Zoom", [("_50%", "<Alt>1", lambda: self.zoom(0.5)),
                                         ("_100%", "<Alt>2", lambda: self.zoom(1)),
                                         ("_200%", "<Alt>3", lambda: self.zoom(2))]), "-",
                       ("S_tatistics", None, self.statistics), "-", ("C_aptions", None, None),
                       ("check", "Al_ways on Top", "<Control>t", self.set_ontop, self.opt["ontop"] == "1"),
                       ("_Options...", None, self.options)]),
            ("_Play", [("_Play/Pause", None, self.play_pause), ("_Stop", None, self.stop), "-",
                       ("Skip _Back", None, self.skip_back), ("Skip _Forward", None, self.skip_fwd),
                       ("Re_wind", "<Control>Left", lambda: self.seek_rel(-5)),
                       ("Fast F_orward", "<Control>Right", lambda: self.seek_rel(5)), "-",
                       ("Pre_view", "<Control>v", None), ("_Go to...", "<Control>g", None), "-",
                       ("sub", "_Language", [("(not available)", None, None)]),
                       ("sub", "Vol_ume", [("_Up", None, lambda: self.set_volume(self.volume + 0.1)),
                                           ("_Down", None, lambda: self.set_volume(self.volume - 0.1)),
                                           ("check", "_Mute", "<Control>m", self.set_mute, False)])]),
            ("F_avorites", []),
            ("_Go", [("Back", "<Alt>Left", lambda: self.go(-1)), ("Forward", "<Alt>Right", lambda: self.go(1)), "-",
                     ("Media _Guide", "<Control>Home", lambda: self.link("guide")),
                     ("_Music", "<Control>u", lambda: self.link("music")),
                     ("_Radio", "<Control>f", lambda: self.link("radio")),
                     ("_Windows Media Player Home Page", None, lambda: self.link("home"))]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self.win, "mplayer2")), "-",
                       ("Check for Player _Upgrade", None, self.upgrade),
                       ("_About Windows Media Player", None, lambda: about(self.win, TITLE, ICON, "Version: 6.4.09.1109"))]),
        ])
        for it, txt in (("Play/Pause", "Space"), ("Stop", "Period"), ("Skip Back", "Page Up"), ("Skip Forward", "Page Down"),
                        ("Up", "Up Arrow"), ("Down", "Down Arrow")):
            self.show_key(mb.items[it], txt)
        fav = mb.items["Favorites"]
        self.fill_favorites(fav.get_submenu())
        fav.connect("select", lambda w: self.fill_favorites(w.get_submenu()))
        vb.pack_start(self.menubar, False, False, 0)

        self.nav = self.area(NAV_H, self.draw_nav)
        self.nav.connect("button-press-event", self.nav_press)
        self.nav.connect("button-release-event", self.nav_release)
        self.nav.connect("motion-notify-event", lambda w, ev: self.set_nav_hover(self.nav_hit(ev.x, ev.y)))
        self.nav.connect("leave-notify-event", lambda *a: self.set_nav_hover(None))
        self.nav.set_margin_top(1)              # one free row under the menu bar, as in every window with a toolbar
        vb.pack_start(self.nav, False, False, 0)
        # video area: the logo (or an X window for overlay sinks), and the gtksink widget while a video plays
        self.video_box = Gtk.EventBox()
        self.video_box.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.video_box.connect("button-press-event", self.video_click)
        self.black = Gtk.DrawingArea()
        self.black.connect("draw", self.draw_idle)
        self.stack = Gtk.Stack()
        self.stack.add_named(self.black, "idle")
        self.stack.set_border_width(1)
        self.video_box.add(self.stack)
        self.video_box.connect("draw", self.draw_video_edge)
        self.video_box.set_size_request(-1, VIDEO_H)
        vb.pack_start(self.video_box, True, True, 0)
        self.seek = self.area(SEEK_H, self.draw_seek)
        self.ctrl = self.area(CTRL_H, self.draw_ctrl)
        for w in (self.seek, self.ctrl):
            w.connect("button-press-event", self.ctrl_press)
            w.connect("button-release-event", self.ctrl_release)
            w.connect("motion-notify-event", self.ctrl_motion)
            w.connect("leave-notify-event", lambda *a: self._set_hover(None))
            vb.pack_start(w, False, False, 0)
        self.ctrl.set_has_tooltip(True)
        self.ctrl.connect("query-tooltip", self.tooltip)
        self.combo = self.area(COMBO_H, self.draw_combo)
        vb.pack_start(self.combo, False, False, 0)
        self.info = self.area(INFO_H, self.draw_info)
        vb.pack_start(self.info, False, False, 0)
        self.parts = {"nav": self.nav, "ctrl": self.ctrl, "seek": self.seek, "combo": self.combo, "info": self.info}
        self.status_on = True
        words = {"back": "Back", "forward": "Forward", "radio": "Radio", "music": "Music", "guide": "Media Guide"}
        a11y.items(self.nav, lambda: [a11y.item(n, "push button", words[n], x, 2, w, 22, "p" + ("" if self.nav_enabled(n) else "d"))
                                      for n, x, w, _l in self.nav_items(self.nav.get_allocated_width())], lambda n: self.nav_enabled(n) and self.nav_action(n), "tool bar", "Navigation")
        a11y.items(self.seek, lambda: [a11y.item("s", "slider", "Seek", 0, 4, self.seek.get_allocated_width(), 15, "" if self.duration else "d",
                                                 self.position / 1e9, 0, (self.duration or 0) / 1e9)], None, "panel")
        a11y.items(self.ctrl, self.ctrl_names, lambda b: self.btn_enabled(b) and self.press_button(b), "tool bar", "Controls")
        a11y.live(self.combo, lambda: ("combo box", "Go To Bar", "d"))
        a11y.text(self.info, lambda: ", ".join(["%s: %s" % (k, v) for k, v in self.meta.items() if v] + [self.status] + (
            ["%s / %s" % (fmt_t(self.position), fmt_t(self.duration))] if self.duration else [])))
        a11y.live(self.black, lambda: ("image", "Media Player", ""))

        self.player = None
        if Gst is not None:
            self.player = Gst.ElementFactory.make("playbin", "player")
        if self.player is not None:
            sink = Gst.ElementFactory.make("gtksink", None)
            if sink is not None:
                self.stack.add_named(sink.props.widget, "video")
                self.player.set_property("video-sink", sink)
            self.panorama = Gst.ElementFactory.make("audiopanorama", None)
            if self.panorama is not None:
                self.player.set_property("audio-filter", self.panorama)
                self.panorama.set_property("panorama", int(self.opt["balance"]) / 100)
            bus = self.player.get_bus()
            bus.add_signal_watch()
            bus.enable_sync_message_emission()
            bus.connect("message", self.on_message)
            bus.connect("sync-message::element", self.on_sync)
            self.player.set_property("volume", self.volume ** 2)
        self.build_popup()
        self.update_menus()
        self.win.show_all()
        self.win.set_keep_above(self.opt["ontop"] == "1")
        if self.opt["view"] in ("compact", "minimal"):
            self.mb.items[self.opt["view"].capitalize()].set_active(True)
        GLib.timeout_add(250, self.poll)
        if uri:
            self.load(to_uri(uri) if Gst else uri)

    @staticmethod
    def area(h, draw):
        w = Gtk.DrawingArea()
        w.set_size_request(-1, h)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                     Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        w.connect("draw", draw)
        return w

    def show_key(self, item, text):
        """Accelerator text for keys that GTK cannot bind in a menu (Space, Page Up, arrows); on_key handles them."""
        lab = item.get_child()
        box = Gtk.Box()
        item.remove(lab)
        box.pack_start(lab, True, True, 0)
        k = Gtk.Label(label=text)
        k.set_margin_start(18)
        box.pack_end(k, False, False, 0)
        item.add(box)

    # ------------------------------------------------------------ drawing
    def draw_video_edge(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK)
        thin_sunken(cr, 0, 0, W, H)
        return False

    def draw_idle(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK)
        logo = surface("mplayer2/logo.png")
        if logo and not self.has_video:
            blit(cr, logo, (W - logo.get_width()) // 2, (H - logo.get_height()) // 2)
        return True

    def nav_items(self, W):
        """(name, x, width, label): Back and Forward at the left, the three links at the right."""
        return [("back", 0, 24, None), ("forward", 24, 24, None), ("radio", W - 198, 54, "Radio"),
                ("music", W - 142, 54, "Music"), ("guide", W - 87, 86, "Media Guide")]

    def nav_enabled(self, name):
        return self.can_go({"back": -1, "forward": 1}[name]) if name in ("back", "forward") else True

    def draw_nav(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, NAV_H, FACE)
        fill(cr, 0, 0, W, 1, SHADOW)
        fill(cr, 0, 1, W, 1, HILIGHT)
        strip = surface("mplayer2/nav.png")
        for name, x, bw, label in self.nav_items(W):
            hot = self.nav_hover == name and self.nav_enabled(name)
            down = hot and self.nav_pressed == name
            row = 0 if not self.nav_enabled(name) else 3 if down else 2 if hot else 1
            blit(cr, strip, x, 2, 24 * NAV_CELL[name], 22 * row, 24, 22)
            if label:
                draw_text(cr, w, label, x + 26 + down, 6 + down, BLACK)
            if hot:
                (thin_sunken if down else thin_raised)(cr, x, 2, bw, 22)
        return True

    def draw_seek(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, SEEK_H, FACE)
        fill(cr, 2, 8, W - 11, 1, SHADOW)                  # the channel: 7 px, open towards the panel face
        fill(cr, 2, 8, 1, 7, SHADOW)
        fill(cr, 2, 14, W - 10, 1, HILIGHT)
        fill(cr, W - 9, 9, 1, 6, HILIGHT)
        frac = min(1, self.position / self.duration) if self.duration else 0
        x = 2 + int((W - 11 - 13) * frac)
        fill(cr, x, 4, 13, 15, FACE)
        fill(cr, x, 4, 11, 1, HILIGHT)
        fill(cr, x, 4, 1, 14, HILIGHT)
        fill(cr, x + 11, 5, 1, 13, SHADOW)
        fill(cr, x, 17, 12, 1, SHADOW)
        fill(cr, x + 12, 4, 1, 15, BLACK)
        fill(cr, x, 18, 13, 1, BLACK)
        for r in (7, 8, 14):                               # the little grip
            fill(cr, x + 2, r, 8, 1, SHADOW if r == 7 else HILIGHT)
        fill(cr, x + 2, 7, 1, 8, SHADOW)
        fill(cr, x + 5, 9, 1, 5, SHADOW)
        fill(cr, x + 6, 8, 1, 1, BLACK)
        fill(cr, x + 6, 14, 1, 1, BLACK)
        return True

    def btn_enabled(self, b):
        on = self.player is not None and self.uri is not None
        return {"play": on and self.state != "playing", "pause": on and self.state == "playing",
                "stop": on and self.state != "stopped", "preview": False, "mute": True}.get(
                    b, on and self.duration > 0)

    def draw_ctrl(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, CTRL_H, FACE)
        for x in SEP_X:
            fill(cr, x, 2, 1, 20, SHADOW)
            fill(cr, x + 1, 3, 1, 20, HILIGHT)
            fill(cr, x, 22, 2, 1, HILIGHT)
        for b, x in BTN_X.items():
            enabled = self.btn_enabled(b)
            down = self.pressed == b and self.hover == b and enabled
            if b == "mute":
                blit(cr, surface("mplayer2/speaker.png"), x + down, 2 + down, 20 if self.muted else 0, 0, 20, 20)
            else:
                blit(cr, surface("mplayer2/buttons%s.png" % ("" if enabled else "-grey")), x + down, 2 + down,
                     20 * STRIP.index(b), 0, 20, 20)
            if down:
                thin_sunken(cr, x - 1, 1, 22, 22)
            elif self.hover == b and enabled:
                thin_raised(cr, x - 1, 1, 22, 22)
        # volume: the wedge line, a white lower and right edge, and the thumb
        x0, x1 = W - 52, W - 4
        fill(cr, x0, 19, x1 - x0 + 1, 1, HILIGHT)
        fill(cr, x1, 6, 1, 14, HILIGHT)
        cr.set_source_rgb(*SHADOW)
        cr.rectangle(x0 + 1, 19, 1, 1)
        for i in range(x1 - x0 - 1):
            cr.rectangle(x0 + 2 + i, 18 - int((i + 0.3) * 0.293), 1, 1)
        cr.fill()
        x = x0 + int((x1 - x0 - 9) * self.volume)
        fill(cr, x, 2, 10, 21, FACE)
        fill(cr, x, 2, 8, 1, HILIGHT)
        fill(cr, x, 2, 1, 19, HILIGHT)
        fill(cr, x + 8, 3, 1, 19, SHADOW)
        fill(cr, x, 21, 9, 1, SHADOW)
        fill(cr, x + 9, 2, 1, 21, BLACK)
        fill(cr, x, 22, 10, 1, BLACK)
        return True

    def draw_combo(self, w, cr):
        """The Go To bar: flat with a white outline while the clip has no markers."""
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, COMBO_H, FACE)
        for r in ((4, 4, W - 7, 1), (4, 18, W - 7, 1), (4, 4, 1, 15), (W - 4, 4, 1, 15)):
            fill(cr, *r, HILIGHT)
        for k in range(3):
            fill(cr, W - 11 + k, 10 + k, 5 - 2 * k, 1, BLACK)
        return True

    def draw_info(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK)
        thin_sunken(cr, 0, 0, W, H)
        y = {"Show": 4, "Clip": 25, "Author": 41, "Copyright": 57}
        for k, ty in y.items():
            draw_text(cr, w, k + ":", 0, ty, WHITE, DLG_FONT, align="right", w=79)
            draw_text(cr, w, self.meta[k], 88, ty, WHITE, DLG_FONT)
        fill(cr, 1, 21, W - 2, 1, SHADOW)
        fill(cr, 1, 74, W - 2, 1, SHADOW)
        if self.status_on:
            draw_text(cr, w, self.status, 5, 79, WHITE, DLG_FONT)
            if self.duration:
                draw_text(cr, w, "%s / %s" % (fmt_t(self.position), fmt_t(self.duration)), 0, 79, WHITE, DLG_FONT,
                          align="right", w=W - 6)
        return True

    # ------------------------------------------------------------ input
    def set_nav_hover(self, n):
        if n != self.nav_hover:
            self.nav_hover = n
            self.nav.queue_draw()

    def nav_hit(self, x, y):
        for name, bx, bw, _ in self.nav_items(self.nav.get_allocated_width()):
            if bx <= x < bx + bw and 2 <= y < 24:
                return name
        return None

    def nav_press(self, w, ev):
        if ev.button == 1:
            self.nav_pressed = self.nav_hit(ev.x, ev.y)
            self.nav.queue_draw()
        return True

    def nav_release(self, w, ev):
        n, self.nav_pressed = self.nav_pressed, None
        self.nav.queue_draw()
        if n and n == self.nav_hit(ev.x, ev.y) and self.nav_enabled(n):
            self.nav_action(n)
        return True

    def nav_action(self, n):
        self.go({"back": -1, "forward": 1}[n]) if n in ("back", "forward") else self.link(n)

    def hit_btn(self, w, x, y):
        if w is not self.ctrl or not 1 <= y < 23:
            return None
        return next((b for b, bx in BTN_X.items() if bx - 1 <= x < bx + 21), None)

    BTN_NAMES = {"play": "Play", "pause": "Pause", "stop": "Stop", "skipback": "Skip Back", "rewind": "Rewind",
                 "ffwd": "Fast Forward", "skipfwd": "Skip Forward", "preview": "Preview each clip in a playlist", "mute": "Mute"}

    def ctrl_names(self):
        W = self.ctrl.get_allocated_width()
        return [a11y.item(b, "push button", self.BTN_NAMES[b], x - 1, 1, 22, 22, "p" + ("P" if b == self.pressed or b == "mute" and self.muted else "") +
                          ("" if self.btn_enabled(b) else "d")) for b, x in BTN_X.items()] + [
                a11y.item("volume", "slider", "Volume Control", W - 52, 2, 48, 21, "", round(self.volume * 100), 0, 100)]

    def tooltip(self, w, x, y, kb, tip):
        t = self.BTN_NAMES.get(self.hit_btn(w, x, y)) or ("Volume Control" if x > w.get_allocated_width() - 54 else None)
        if t:
            tip.set_text(t)
        return bool(t)

    def _set_hover(self, b):
        if b != self.hover:
            self.hover = b
            self.ctrl.queue_draw()

    def ctrl_press(self, w, ev):
        if ev.button != 1:
            return True
        if w is self.seek:
            if self.duration:
                self.drag = "seek"
                self.seek_x(ev.x)
            return True
        if ev.x >= w.get_allocated_width() - 54:
            self.drag = "vol"
            self.vol_x(ev.x)
            return True
        self.pressed = self.hover = self.hit_btn(w, ev.x, ev.y)
        self.ctrl.queue_draw()
        return True

    def ctrl_motion(self, w, ev):
        if self.drag == "seek":
            self.seek_x(ev.x)
        elif self.drag == "vol":
            self.vol_x(ev.x)
        else:
            self._set_hover(self.hit_btn(w, ev.x, ev.y))
        return True

    def ctrl_release(self, w, ev):
        if self.drag:
            self.drag = None
            return True
        b, self.pressed = self.pressed, None
        self.ctrl.queue_draw()
        if b and b == self.hit_btn(w, ev.x, ev.y) and self.btn_enabled(b):
            self.press_button(b)
        return True

    def press_button(self, b):
        {"play": self.play, "pause": self.pause, "stop": self.stop, "skipback": self.skip_back,
         "rewind": lambda: self.seek_rel(-5), "ffwd": lambda: self.seek_rel(5), "skipfwd": self.skip_fwd,
         "mute": lambda: self.mb.items["Mute"].set_active(not self.muted)}[b]()

    def click_targets(self):
        """For tools/clicktest.py: every button on the window that is not greyed."""
        return ([("button " + b, lambda b=b: self.press_button(b)) for b in BTN_X if self.btn_enabled(b)] +
                [("nav " + n, lambda n=n: self.nav_action(n)) for n in NAV_CELL if self.nav_enabled(n)])

    def seek_x(self, x):
        W = self.seek.get_allocated_width()
        self.seek_abs(int(min(1, max(0, (x - 8) / (W - 24))) * self.duration))

    def vol_x(self, x):
        W = self.ctrl.get_allocated_width()
        self.set_volume((x - (W - 52) - 5) / 39)

    def video_click(self, w, ev):
        if ev.button == 3:
            self.update_menus()
            self.popup.popup_at_pointer(ev)
        elif ev.type == Gdk.EventType._2BUTTON_PRESS and self.has_video:
            self.fullscreen()
        return True

    def on_key(self, w, ev):
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        act = {"space": self.play_pause, "period": self.stop, "Page_Up": self.skip_back, "Page_Down": self.skip_fwd,
               "Up": lambda: self.set_volume(self.volume + 0.1), "Down": lambda: self.set_volume(self.volume - 0.1),
               "m": lambda: self.press_button("mute"), "M": lambda: self.press_button("mute"),
               "Escape": self.fullscreen if self._fs else None}.get(Gdk.keyval_name(ev.keyval))
        if act:
            act()
        return bool(act)

    # ------------------------------------------------------------ playback
    def load(self, uri, remember=True):
        if self.player is None:
            message(self.win, TITLE, "GStreamer is not available.", "error")
            return
        self.clips, self.clip = playlist(uri) or [uri], 0
        self.start_clip()
        if remember and (not self.history or self.history[self.hpos] != uri):
            self.history = self.history[:self.hpos + 1] + [uri]
            self.hpos = len(self.history) - 1
        self.redraw()

    clips, clip = [], 0                              # the playlist that is open, or just the one file

    def start_clip(self, step=0):
        self.clip += step
        uri = self.clips[self.clip]
        self.player.set_state(Gst.State.NULL)
        self.uri = uri
        self.drop_copy()
        self.player.set_property("uri", uri)
        text = captions(uri)
        self.player.set_property("suburi", text)
        if text:
            self.player.set_property("subtitle-font-desc", "Arial Bold 24")
        name = os.path.basename(GLib.filename_from_uri(uri)[0]) if uri.startswith("file:") else unquote(uri)
        self.meta = {"Show": "", "Clip": name, "Author": "", "Copyright": ""}
        self.duration = self.position = self.played = self.bitrate = 0
        self.has_video = self.zoomed = self.ended = False
        self.win.set_title("%s - %s" % (name, TITLE))
        self.play()

    # GStreamer has no splitter for MPEG program streams (.mpg) and no synthesizer for MIDI without some 110 MB of packages:
    # ffmpeg (copies the pictures and sound as they are into another container) and fluidsynth do it, where they are installed
    copy = job = None

    def convert(self):
        if self.copy or not self.uri.startswith("file:"):
            return False
        src = GLib.filename_from_uri(self.uri)[0]
        try:
            with open(src, "rb") as f:
                head = f.read(12)
        except OSError:
            return False
        font = next((p for p in SOUND_FONTS if os.path.exists(p)), None)
        if head[:4].hex() == "000001ba" and shutil.which("ffmpeg"):
            out, cmd = "movie.mkv", ["ffmpeg", "-nostdin", "-v", "error", "-y", "-fflags", "+genpts", "-i", src, "-map", "0:v:0?",
                                     "-map", "0:a:0?", "-c", "copy"]
        elif (head[:4] == b"MThd" or head[:4] + head[8:] == b"RIFFRMID") and font and shutil.which("fluidsynth"):
            out, cmd = "music.wav", ["fluidsynth", "-ni", "-r", "44100", font, src, "-F"]
        else:
            return False
        self.copy = tempfile.mkdtemp(prefix="mplayer2-", dir=GLib.get_user_cache_dir())
        out = os.path.join(self.copy, out)
        try:
            self.job = subprocess.Popen(cmd + [out], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.drop_copy()
            return False
        self.status = "Opening..."
        self.redraw()
        GLib.timeout_add(100, self.converted, self.job, out)
        return True

    def converted(self, job, out):
        if job is not self.job:                      # another file was opened meanwhile
            return False
        if job.poll() is None:
            return True
        self.job = None
        if os.path.exists(out) and os.path.getsize(out):
            self.player.set_property("uri", Gst.filename_to_uri(out))
            self.play()
        else:
            self.status = "Error"
            self.redraw()
            message(self.win, TITLE, "Cannot open.  Please verify that the path and filename are correct and try again.", "error")
        return False

    def drop_copy(self):
        if self.job is not None:
            self.job.terminate()
            self.job.wait()
            self.job = None
        if self.copy:
            shutil.rmtree(self.copy, ignore_errors=True)
            self.copy = None

    def show_video(self):
        """The logo gives way to the picture as soon as the clip turns out to have one."""
        if self.stack.get_child_by_name("video"):
            self.stack.set_visible_child_name("video" if self.has_video and self.state != "stopped" else "idle")
        self.black.queue_draw()
        self.update_menus()

    def skip_back(self):
        if self.clip > 0 and self.position < 3_000_000_000:
            self.start_clip(-1)
        else:
            self.seek_abs(0)

    def skip_fwd(self):
        if self.clip + 1 < len(self.clips):
            self.start_clip(1)
        elif self.duration:
            self.stop()

    def play(self):
        if self.player is not None and self.uri:
            if self.ended:                           # after the end, Play starts over
                self.ended, self.played = False, 0
                self.seek_abs(0)
            self.player.set_state(Gst.State.PLAYING)
            self.state = "playing"
            self.status = "Playing"
            self.show_video()
            self.redraw()

    def pause(self):
        if self.player is not None and self.state == "playing":
            self.player.set_state(Gst.State.PAUSED)
            self.state = "paused"
            self.status = "Paused"
            self.redraw()

    def play_pause(self):
        self.pause() if self.state == "playing" else self.play()

    def stop(self):
        if self.player is not None and self.uri:
            self.player.set_state(Gst.State.PAUSED)
            self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH, 0)
            self.player.set_state(Gst.State.READY)
            self.state, self.ended = "stopped", False
            self.position = 0
            self.status = "Stopped"
            self.show_video()
            self.redraw()

    def seek_abs(self, ns):
        if self.player is not None and self.uri:
            self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT, max(0, ns))
            self.position = max(0, ns)
            self.ended = False
            self.redraw()

    def seek_rel(self, s):
        self.seek_abs(self.position + int(s * 1_000_000_000))

    def set_volume(self, v):
        self.volume = min(1.0, max(0.0, v))
        if self.player is not None:
            self.player.set_property("volume", self.volume ** 2)
        self.ctrl.queue_draw()

    def set_mute(self, on):
        self.muted = on
        if self.player is not None:
            self.player.set_property("mute", on)
        self.ctrl.queue_draw()

    def poll(self):
        if self.player is not None and self.uri and self.state != "stopped":
            ok, pos = self.player.query_position(Gst.Format.TIME)
            okd, dur = self.player.query_duration(Gst.Format.TIME)
            if ok:
                self.position = pos
            if okd:
                self.duration = dur
            n = self.player.get_property("n-video")
            if (n > 0) != self.has_video:
                self.has_video = n > 0
                self.show_video()
            if self.has_video and not self.zoomed and self.stream_info()["size"]:
                self.zoomed = True
                if self.opt["autozoom"] == "1" and self.view == "standard" and not self._fs:
                    self.zoom(int(self.opt["zoom"]) / 100)
            self.redraw()
        return True

    def on_message(self, bus, msg):
        t = msg.type
        if t == Gst.MessageType.EOS and self.clip + 1 < len(self.clips):
            self.start_clip(1)
        elif t == Gst.MessageType.EOS:
            self.played += 1
            if self.opt["forever"] == "1" or self.played < int(self.opt["repeat"]):
                self.seek_abs(0)
            elif self.opt["rewind"] == "1" or not self.has_video:
                self.stop()
            else:                                    # stays on the last picture
                self.player.set_state(Gst.State.PAUSED)
                self.state, self.status, self.ended = "paused", "Stopped", True
        elif t == Gst.MessageType.ERROR:
            err, dbg = msg.parse_error()
            self.player.set_state(Gst.State.NULL)
            self.state = "stopped"
            self.status = "Error"
            self.has_video = False
            self.show_video()
            self.redraw()
            no_codec = err.matches(Gst.CoreError.quark(), Gst.CoreError.MISSING_PLUGIN) or \
                err.matches(Gst.StreamError.quark(), Gst.StreamError.CODEC_NOT_FOUND)
            if no_codec and self.convert():
                return
            message(self.win, TITLE, "Unable to download an appropriate decompressor." if no_codec else       # strings 2555, 2500
                    "Cannot open.  Please verify that the path and filename are correct and try again.", "error")
        elif t == Gst.MessageType.TAG:
            tags = msg.parse_tag()
            for key, field in ((Gst.TAG_TITLE, "Clip"), (Gst.TAG_ARTIST, "Author"), (Gst.TAG_COPYRIGHT, "Copyright"),
                               (Gst.TAG_ALBUM, "Show")):
                ok, v = tags.get_string(key)
                if ok:
                    self.meta[field] = v
            ok, v = tags.get_uint(Gst.TAG_BITRATE)
            self.bitrate = v if ok else self.bitrate
        elif t == Gst.MessageType.BUFFERING:
            self.status = "Buffering (%d%%)" % msg.parse_buffering()
        self.redraw()

    def on_sync(self, bus, msg):
        if msg.get_structure() is not None and msg.get_structure().get_name() == "prepare-window-handle":
            try:
                gi.require_version("GdkX11", "3.0")
                from gi.repository import GdkX11  # noqa: F401
                xid = self.black.get_window().get_xid()
                msg.src.set_window_handle(xid)
            except Exception:
                pass

    def redraw(self):
        self.seek.queue_draw()
        self.ctrl.queue_draw()
        self.nav.queue_draw()
        self.info.queue_draw()
        self.update_menus()

    # ------------------------------------------------------------ menus
    def update_menus(self):
        on = self.player is not None and self.uri is not None
        it = self.mb.items
        local = on and self.uri.startswith("file:")
        for name, ok in (("Close", on), ("Save As...", local), ("Properties", on), ("Full Screen", self.has_video),
                         ("Zoom", self.has_video), ("Play/Pause", on), ("Stop", on and self.state != "stopped"),
                         ("Skip Back", self.btn_enabled("skipback")), ("Skip Forward", self.btn_enabled("skipfwd")),
                         ("Rewind", self.btn_enabled("rewind")), ("Fast Forward", self.btn_enabled("ffwd")),
                         ("More Information", False), ("Back", self.can_go(-1)), ("Forward", self.can_go(1))):
            it[name].set_sensitive(ok)
            if name in self.popup_items:
                self.popup_items[name].set_sensitive(ok)

    popup_items = {}

    def build_popup(self):
        """The right-click menu of the video area (menu 102)."""
        mb = MenuBuilder(self.win)
        self.popup = mb.menu([
            ("_Play/Pause", None, self.play_pause), ("_Stop", None, self.stop), "-", ("Save _As...", None, self.save_as), "-",
            ("sub", "_Navigate", [("Skip _Back", None, self.skip_back), ("Skip _Forward", None, self.skip_fwd),
                                  ("Re_wind", None, lambda: self.seek_rel(-5)),
                                  ("Fast F_orward", None, lambda: self.seek_rel(5)), "-", ("Pre_view", None, None),
                                  ("_Go to...", None, None)]), "-",
            ("sub", "_Language", [("(not available)", None, None)]),
            ("sub", "Vol_ume", [("_Up", None, lambda: self.set_volume(self.volume + 0.1)),
                                ("_Down", None, lambda: self.set_volume(self.volume - 0.1)),
                                ("_Mute", None, lambda: self.press_button("mute"))]), "-",
            ("_Full Screen", None, self.fullscreen),
            ("sub", "_Zoom", [("_50%", None, lambda: self.zoom(0.5)), ("_100%", None, lambda: self.zoom(1)),
                              ("_200%", None, lambda: self.zoom(2))]), "-",
            ("P_roperties", None, self.properties), ("S_tatistics", None, self.statistics), "-",
            ("_Options...", None, self.options), ("_Help", None, lambda: help_topics(self.win, "mplayer2")),
            ("A_bout", None, lambda: about(self.win, TITLE, ICON, "Version: 6.4.09.1109"))])
        self.popup.attach_to_widget(self.video_box, None)
        self.popup.show_all()
        self.popup_items = mb.items

    # -- Favorites: links in ~/Favorites/Media, in the format of the Explorer replica
    def fav_entries(self, d):
        try:
            names = sorted((n for n in os.listdir(d) if not n.startswith(".")), key=str.casefold)
        except OSError:
            return [], []
        dirs = [n for n in names if os.path.isdir(os.path.join(d, n))]
        return dirs, [n for n in names if n.endswith(".desktop")]

    @staticmethod
    def fav_uri(path):
        k = GLib.KeyFile()
        try:
            k.load_from_file(path, GLib.KeyFileFlags.NONE)
            return k.get_string("Desktop Entry", "URL")
        except GLib.Error:
            return None

    def fill_favorites(self, m, d=None):
        for c in m.get_children():
            m.remove(c)

        def item(label, cb, mnemonic=False):
            it = Gtk.MenuItem.new_with_mnemonic(label) if mnemonic else Gtk.MenuItem(label=label)
            it.connect("activate", lambda *_: cb())
            m.append(it)
            return it
        if d is None:
            item("_Add to Favorites...", self.add_favorite, True).set_sensitive(self.uri is not None)
            item("_Organize Favorites...", self.organize_favorites, True)
            m.append(Gtk.SeparatorMenuItem())
        d = d or FAV_DIR
        dirs, files = self.fav_entries(d)
        for n in dirs:
            it = Gtk.MenuItem(label=n)
            sub = Gtk.Menu()
            self.fill_favorites(sub, os.path.join(d, n))
            it.set_submenu(sub)
            m.append(it)
        for n in files:
            item(n[:-8], lambda p=os.path.join(d, n): self.open_favorite(p))
        if not dirs and not files:
            item("(Empty)", lambda: None).set_sensitive(False)
        m.show_all()

    def open_favorite(self, path):
        u = self.fav_uri(path)
        if u:
            self.load(u)

    @staticmethod
    def fav_tree(tv, selected=None):
        """Fill a template tree with the folders below ~/Favorites/Media."""
        store = Gtk.TreeStore(str, str, str)
        os.makedirs(FAV_DIR, exist_ok=True)

        def add(parent, path, name):
            it = store.append(parent, ["folder", name, path])
            for n in sorted(os.listdir(path), key=str.casefold):
                p = os.path.join(path, n)
                if os.path.isdir(p) and not n.startswith("."):
                    add(it, p, n)
        add(None, FAV_DIR, "Media")
        tv.set_model(store)
        tv.set_headers_visible(False)
        tv.expand_all()
        tv.get_selection().select_path(Gtk.TreePath.new_first())
        return store

    @staticmethod
    def selected_path(tv):
        model, it = tv.get_selection().get_selected()
        return model[it][2] if it else FAV_DIR

    def new_folder(self, parent, where):
        d = dialog(parent, "msdxm", 4056)
        e = d.page.w[4057]
        e.grab_focus()
        d.show_all()
        ok, name = d.run() == Gtk.ResponseType.OK, e.get_text().strip()
        d.destroy()
        if ok and self.good_name(parent, name):
            os.makedirs(os.path.join(where, name), exist_ok=True)
            return True
        return False

    def good_name(self, parent, name):
        if not name or name in (".", "..") or any(c in name for c in '\\/:*?<>|"'):
            message(parent, TITLE, "A filename cannot contain any of the following characters:\n"
                    '           \\  /  :  *  ?  <  >  |  "', "warning")
            return False
        return True

    def add_favorite(self):
        d = dialog(self.win, "msdxm", 4052)
        p = d.page
        p.w[4100].set_from_icon_name("user-bookmarks", Gtk.IconSize.DND)
        p.check(4052, True)
        p.sensitive(4049, bool(self.meta["Show"]))
        p.text(4050, self.meta["Clip"] or "Untitled")
        p.on(4049, "toggled", lambda w: p.text(4050, self.meta["Show"] if w.get_active() else self.meta["Clip"]))
        tv = p.w[4051]
        self.fav_tree(tv)
        full = p.dh
        # Create in >> unfolds the folder tree, like the original
        below = [w for w in p.get_children() if w._w2k_rect[1] > p.outer[4053]._w2k_rect[1] + 24]

        def unfold(on):
            for w in below:
                w.set_visible(on)
            p.dh = full if on else 112
            p.set_size_request(-1, -1)
            p.queue_resize()
            d.resize(1, 1)
            p.w[4053].set_label("<< _Create in" if on else "_Create in >>")
        p.w[4053].set_use_underline(True)
        p.click(4053, lambda: unfold(not p.outer[4051].get_visible()))
        p.click(4054, lambda: self.new_folder(d, self.selected_path(tv)) and self.fav_tree(tv))
        p.w[4050].select_region(0, -1)
        d.show_all()
        unfold(False)
        if d.run() == Gtk.ResponseType.OK:
            name = p.text(4050).strip()
            if self.good_name(d, name):
                path = os.path.join(self.selected_path(tv), name + ".desktop")
                if not os.path.exists(path) or message(
                        d, TITLE, "The name you have entered for the shortcut already exists on your Favorites menu. "
                        "Would you like to overwrite it?", "question", ("Yes", "No")) == "Yes":
                    self.write_favorite(path, name, self.uri)
        d.destroy()

    @staticmethod
    def write_favorite(path, name, uri):
        k = GLib.KeyFile()
        for a, b in (("Type", "Link"), ("Name", name), ("URL", uri), ("Icon", "mplayer2")):
            k.set_string("Desktop Entry", a, b)
        k.save_to_file(path)

    def organize_favorites(self):
        """Organize Favorites: a folder list with the original's row of buttons (4058)."""
        os.makedirs(FAV_DIR, exist_ok=True)
        d = Gtk.Dialog(title="Organize Favorites", transient_for=self.win, modal=True)
        d.set_resizable(False)
        area = d.get_content_area()
        area.set_border_width(0)
        m = w2kdlg()
        page = m.DlgPage("msdxm", 4058)
        store = Gtk.TreeStore(str, str, str)
        tv = Gtk.TreeView(model=store)
        tv.set_headers_visible(False)
        col = Gtk.TreeViewColumn()
        pb, tx = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(pb, False)
        col.pack_start(tx, True)
        col.add_attribute(pb, "icon-name", 0)
        col.add_attribute(tx, "text", 1)
        tv.append_column(col)
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        sw.set_size_request(400, 200)
        for f in ("start", "end", "top", "bottom"):
            getattr(sw, "set_margin_" + f)(8)
        # the original is a file dialog: "Look in" and its Create New Folder button above the list
        top = Gtk.Box(spacing=6)
        for f in ("start", "end", "top"):
            getattr(top, "set_margin_" + f)(8)
        lab = Gtk.Label.new_with_mnemonic("Look _in:")
        where = Gtk.ComboBoxText()
        where.append("m", "Media")
        where.set_active(0)
        lab.set_mnemonic_widget(where)
        nf = Gtk.Button()
        nf.set_tooltip_text("Create New Folder")
        nf.set_image(new_folder_image())
        nf.set_always_show_image(True)
        nf.get_style_context().add_class("flat")
        top.pack_start(lab, False, False, 0)
        top.pack_start(where, True, True, 0)
        top.pack_start(nf, False, False, 0)
        page.w[4100].set_from_pixbuf(None)
        ix, iy = page.ctrl[4100].px()[:2]
        page.put(new_folder_image(), ix + 2, iy + 3)
        area.pack_start(top, False, False, 0)
        area.pack_start(sw, True, True, 0)
        area.pack_start(page, False, False, 0)

        def fill_in():
            store.clear()

            def add(parent, path):
                dirs, files = self.fav_entries(path)
                for n in dirs:
                    add(store.append(parent, ["folder", n, os.path.join(path, n)]), os.path.join(path, n))
                for n in files:
                    store.append(parent, ["mplayer2", n[:-8], os.path.join(path, n)])
            add(None, FAV_DIR)
            tv.expand_all()
            state()

        def sel():
            model, it = tv.get_selection().get_selected()
            return (model[it][2], model[it][1]) if it else (None, None)

        def state(*_):
            path = sel()[0]
            for cid in (4059, 4060, 4061):
                page.sensitive(cid, path is not None)
            page.sensitive(4062, path is not None and path.endswith(".desktop"))

        def rename():
            path, name = sel()
            dd = dialog(d, "msdxm", 4056, title="Rename")
            for w in dd.page.get_children():
                if isinstance(w, Gtk.Label) and w._w2k_rect[1] < 20:
                    w.set_text("Type the new name.")
                elif isinstance(w, Gtk.Label):
                    w.set_text("Name:")
            e = dd.page.w[4057]
            e.set_text(name)
            e.grab_focus()
            dd.show_all()
            ok, new = dd.run() == Gtk.ResponseType.OK, e.get_text().strip()
            dd.destroy()
            if ok and new != name and self.good_name(d, new):
                if path.endswith(".desktop"):
                    uri = self.fav_uri(path)
                    dst = os.path.join(os.path.dirname(path), new + ".desktop")
                else:
                    uri, dst = None, os.path.join(os.path.dirname(path), new)
                if os.path.exists(dst):
                    message(d, TITLE, "%s already exists." % new, "warning")
                    return
                os.rename(path, dst)
                if uri:
                    self.write_favorite(dst, new, uri)
                fill_in()

        def delete():
            path, name = sel()
            if message(d, "Confirm File Delete", "Are you sure you want to send '%s' to the Recycle Bin?" % name,
                       "question", ("Yes", "No")) == "Yes":
                from gi.repository import Gio
                try:
                    Gio.File.new_for_path(path).trash(None)
                except GLib.Error as e:
                    message(d, TITLE, "Cannot delete %s: %s" % (name, e.message), "error")
                fill_in()

        def move():
            path, name = sel()
            dd = dialog(d, "msdxm", 4052, title="Browse for Folder", closers=())
            for cid in (4100, 4067, 4052, 4049, 4050, 4053, 4054):
                dd.page.outer[cid].set_no_show_all(True)
            for w in dd.page.get_children():
                if isinstance(w, Gtk.Label) and w._w2k_rect[1] in range(130, 180):
                    w.set_no_show_all(True)
            dd.page.text(4110, "Choose the folder to move '%s' to." % name)
            tree = dd.page.w[4051]
            self.fav_tree(tree)
            dd.show_all()
            ok, dst = dd.run() == Gtk.ResponseType.OK, self.selected_path(tree)
            dd.destroy()
            new = os.path.join(dst, os.path.basename(path))
            if ok and new != path and not (dst + "/").startswith(path + "/") and not os.path.exists(new):
                os.rename(path, new)
                fill_in()

        def open_it():
            path = sel()[0]
            d.response(Gtk.ResponseType.CLOSE)
            self.open_favorite(path)
        def create():
            path = sel()[0] or FAV_DIR
            if self.new_folder(d, path if os.path.isdir(path) else os.path.dirname(path)):
                fill_in()
        nf.connect("clicked", lambda *_: create())
        for cid, cb in ((4059, move), (4060, rename), (4061, delete), (4062, open_it),
                        (2, lambda: d.response(Gtk.ResponseType.CLOSE))):
            page.click(cid, cb)
        tv.get_selection().connect("changed", state)
        tv.connect("row-activated", lambda *_: open_it() if sel()[0] and sel()[0].endswith(".desktop") else None)
        fill_in()
        tv.grab_focus()
        d.show_all()
        d.run()
        d.destroy()

    # -- Go
    def can_go(self, d):
        return 0 <= self.hpos + d < len(self.history)

    def go(self, d):
        if self.can_go(d):
            self.hpos += d
            self.load(self.history[self.hpos], remember=False)

    def link(self, name):
        url = self.ini.get("links", name, fallback=LINKS[name], raw=True)
        try:
            Gtk.show_uri_on_window(self.win, url, Gdk.CURRENT_TIME)
        except GLib.Error as e:
            message(self.win, TITLE, "Cannot open the page.\n\n%s" % e.message, "error")

    def upgrade(self):
        """The player is updated with the system: hand over to Windows Update."""
        cmd = shutil.which("paneless-windowsupdate")
        if cmd:
            subprocess.Popen([cmd])
        else:
            message(self.win, TITLE, "There was a problem checking for an upgrade:\n\nWindows Update is not installed.",
                    "error")

    # -- File
    def open(self):
        d = dialog(self.win, "msdxm", 3019)
        p = d.page
        p.w[4100].set_from_icon_name(ICON, Gtk.IconSize.DND)
        e = p.w[3018].get_child()
        e.set_activates_default(True)
        for u in reversed(self.history[-8:]):
            p.w[3018].append_text(self.show_name(u))

        def browse():
            f = self.choose(d, "Open", Gtk.FileChooserAction.OPEN)
            if f:
                e.set_text(GLib.filename_from_uri(f)[0] if f.startswith("file:") else f)
                e.set_position(-1)
        p.click(1000, browse)
        e.grab_focus()
        d.show_all()
        ok, t = d.run() == Gtk.ResponseType.OK, e.get_text().strip()
        d.destroy()
        if ok and t:
            self.load(to_uri(os.path.expanduser(t)))

    @staticmethod
    def show_name(u):
        return GLib.filename_from_uri(u)[0] if u.startswith("file:") else u

    def choose(self, parent, title, action, name=None):
        d = Gtk.FileChooserDialog(title=title, transient_for=parent, action=action)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Save" if name else "Open", Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        if name:
            d.set_current_name(name)
        f = Gtk.FileFilter()
        f.set_name("Media Files (all types)")
        f.add_mime_type("audio/*")
        f.add_mime_type("video/*")
        d.add_filter(f)
        a = Gtk.FileFilter()
        a.set_name("All files (*.*)")
        a.add_pattern("*")
        d.add_filter(a)
        u = d.get_uri() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        return u

    def save_as(self):
        src = GLib.filename_from_uri(self.uri)[0]
        u = self.choose(self.win, "Save As", Gtk.FileChooserAction.SAVE, os.path.basename(src))
        if u:
            dst = GLib.filename_from_uri(u)[0]
            try:
                if not (os.path.exists(dst) and os.path.samefile(src, dst)):
                    shutil.copyfile(src, dst)
            except OSError as e:
                message(self.win, TITLE, "Cannot save the file.\n\n%s" % e.strerror, "error")

    def close(self):
        if self.player is not None:
            self.player.set_state(Gst.State.NULL)
        self.uri, self.state, self.status, self.has_video = None, "stopped", "", False
        self.drop_copy()
        self.position = self.duration = 0
        self.meta = {k: "" for k in self.meta}
        self.win.set_title(TITLE)
        self.show_video()
        self.redraw()

    def properties(self):
        """Clip Properties: the Clip (307) and Details (312) pages."""
        m = w2kdlg()
        from cplbase import Sheet
        sh = Sheet("Clip Properties", ICON, width=m.mx(258) + 28, parent=self.win)
        path = self.show_name(self.uri)
        info = self.stream_info()
        clip, det = m.DlgPage("msdxm", 307), m.DlgPage("msdxm", 312)
        size = created = ""
        if self.uri.startswith("file:") and os.path.exists(path):
            import time
            st = os.stat(path)
            size = "{:,} bytes".format(st.st_size)
            created = time.strftime("%A, %B %d, %Y %I:%M:%S %p", time.localtime(st.st_mtime))
        for page, vals in ((clip, {267: self.meta["Clip"], 268: self.meta["Clip"], 269: self.meta["Author"],
                                   270: self.meta["Copyright"], 276: path}),
                           (det, {267: self.meta["Clip"], 277: info["type"], 278: size, 273: fmt_t(self.duration),
                                  274: info["size"], 275: created})):
            page.w[407].set_from_icon_name(ICON, Gtk.IconSize.DND)
            for cid, v in vals.items():
                page.text(cid, v)
        m.add_page(sh, clip, "Clip")
        m.add_page(sh, det, "Details")
        sh.show_all()

    def stream_info(self):
        r = {"type": "", "size": "", "rate": "", "actual": "", "skipped": ""}
        if self.player is None or not self.uri:
            return r
        r["type"] = (os.path.splitext(urlparse(self.uri).path)[1][1:].upper() + " file").strip()
        sink = self.player.get_property("video-sink")
        pad = self.player.emit("get-video-pad", 0) if self.has_video else None
        caps = pad.get_current_caps() if pad is not None else None
        if caps is not None and caps.get_size():
            st = caps.get_structure(0)
            r["size"] = "%d x %d" % (st.get_int("width")[1], st.get_int("height")[1])
            ok, n, dd = st.get_fraction("framerate")
            r["rate"] = "%.1f" % (n / dd) if ok and dd else ""
        stats = sink.get_property("stats") if sink is not None and sink.find_property("stats") else None
        if stats is not None and self.has_video:
            r["skipped"] = str(stats.get_value("dropped") or 0)
            r["actual"] = "%.1f" % (stats.get_value("average-rate") * float(r["rate"] or 0))
        return r

    def statistics(self):
        d = dialog(self.win, "msdxm", 1103)
        d.set_title("Statistics")
        p = d.page

        def update():
            if not d.get_visible():
                return False
            i = self.stream_info()
            p.text(248, i["skipped"])
            p.text(247, i["rate"])
            p.text(251, i["actual"])
            net = self.uri and not self.uri.startswith("file:")
            p.text(222, urlparse(self.uri).scheme.upper() if net else "")
            p.text(220, "%d kbps" % (self.bitrate // 1000) if net and self.bitrate else "")
            return True
        d.show_all()
        update()
        t = GLib.timeout_add(500, update)
        d.run()
        GLib.source_remove(t)
        d.destroy()

    bitrate = 0

    # -- View
    def parts_of(self, view):
        return ("nav", "ctrl", "seek", "combo", "info", "status") if view == "standard" else self.opt[view].split()

    def set_view(self, v):
        self.view = v
        show = self.parts_of(v)
        for k, wdg in self.parts.items():
            wdg.set_visible(k in show)
        self.status_on = "status" in show
        self.info.set_visible("info" in show or self.status_on)
        self.info.queue_draw()
        self.win.resize(max(W0, self.video_box.get_size_request()[0]), 1)

    def zoom(self, f):
        w, h = W0, VIDEO_H
        pad = self.player.emit("get-video-pad", 0) if self.has_video else None
        caps = pad.get_current_caps() if pad is not None else None
        if caps is not None and caps.get_size():
            st = caps.get_structure(0)
            w, h = int(st.get_int("width")[1] * f) + 2, int(st.get_int("height")[1] * f) + 2
        self.video_box.set_size_request(w, h)
        self.win.resize(1, 1)

    def fullscreen(self):
        if not self._fs and not self.has_video:
            return
        self._fs = not self._fs
        self.menubar.set_visible(not self._fs)
        if self._fs:
            for k, wdg in self.parts.items():
                wdg.set_visible(self.opt["fscontrols"] == "1" and k in ("ctrl", "seek"))
            self.win.fullscreen()
        else:
            self.win.unfullscreen()
            self.set_view(self.view)

    def set_ontop(self, on):
        self.opt["ontop"] = "1" if on else "0"
        self.win.set_keep_above(on)

    def options(self):
        """Options: Playback, Player, Custom Views, Advanced and Formats from the player's templates."""
        m = w2kdlg()
        from cplbase import Sheet
        o = self.opt
        play, plr, views, adv, fmt = (m.DlgPage("msdxm", i) for i in (1102, 135, 126, 130, 330))
        sh = Sheet("Options", ICON, width=m.mx(300) + 28, parent=self.win)
        # Playback
        vol, bal, acc = play.w[228], play.w[229], play.w[235]
        for tb, lo, hi, v, freq in ((vol, 0, 100, int(o["volume"]), 10), (bal, -100, 100, int(o["balance"]), 20),
                                    (acc, 0, 4, int(o["accel"]), 1)):
            tb.set_range(lo, hi)
            tb.set_increments(max(1, freq), max(1, freq))
            tb.tick_freq = freq
            tb.set_value(v)
        play.check(233 if o["forever"] == "1" else 234, True)
        play.check(234 if o["forever"] != "1" else 233, True)
        play.text(226, o["repeat"])
        play.check(224, o["rewind"] == "1")
        play.combo(231, [("50", "50%"), ("100", "100%"), ("200", "200%")], o["zoom"])
        play.sensitive(235, False)            # decoding is chosen by GStreamer
        # Player
        plr.check(261 if o["same"] == "1" else 260, True)
        plr.combo(232, [("standard", "Standard"), ("compact", "Compact"), ("minimal", "Minimal")], self.view)
        for cid, k in ((256, "ontop"), (288, "autozoom"), (284, "fscontrols")):
            plr.check(cid, o[k] == "1")
        plr.sensitive(323, False)             # there is no player ID to send
        # Custom Views
        for name, cid in VIEW_PARTS:
            views.check(cid, name in o["compact"].split())
            views.check(VIEW_PARTS_MIN[name], name in o["minimal"].split())
        # Advanced
        for t in PROTOCOLS:
            adv.w[262].get_model().append(["", "Streaming Media (%s)" % t, t])
        # Formats
        boxes = self.formats_page(fmt)
        pages = (play, plr, views, adv, fmt)
        for w, t in zip(pages, ("Playback", "Player", "Custom Views", "Advanced", "Formats")):
            w.dh = max(q.dh for q in pages)          # a property sheet gives every page the size of the largest
            m.add_page(sh, w, t)
            w.watch(sh.changed)
        for tb in (vol, bal):
            tb.connect("value-changed", sh.changed)
        boxes[0].connect("row-changed", lambda *_: sh.changed())
        sh.apply.set_sensitive(False)

        def apply():
            o["balance"] = str(int(bal.get_value()))
            if self.player is not None and self.panorama is not None:
                self.panorama.set_property("panorama", bal.get_value() / 100)
            self.set_volume(vol.get_value() / 100)
            o["forever"] = "1" if play.check(233) else "0"
            t = play.text(226)
            o["repeat"] = str(max(1, int(t))) if t.isdigit() else "1"
            o["rewind"] = "1" if play.check(224) else "0"
            o["zoom"] = play.w[231].get_active_id() or "100"
            o["same"] = "1" if plr.check(261) else "0"
            for cid, k in ((288, "autozoom"), (284, "fscontrols")):
                o[k] = "1" if plr.check(cid) else "0"
            self.mb.items["Always on Top"].set_active(plr.check(256))
            o["compact"] = " ".join(n for n, cid in VIEW_PARTS if views.check(cid))
            o["minimal"] = " ".join(n for n, _ in VIEW_PARTS if views.check(VIEW_PARTS_MIN[n]))
            v = plr.w[232].get_active_id()
            item = self.mb.items[v.capitalize()]
            item.set_active(True) if not item.get_active() else self.set_view(v)
            self.apply_formats(*boxes)
            self.save_options()
        sh.apply_cb = apply
        sh.show_all()

    def formats_page(self, fmt):
        """Checked = this program opens the format. Returns (store, initial states)."""
        from gi.repository import Gio
        me = "paneless-mplayer2.desktop"
        store = Gtk.ListStore(bool, str, int)
        for i, (name, ext, types) in enumerate(FORMATS):
            apps = [Gio.AppInfo.get_default_for_type(t, False) for t in types]
            store.append([any(a is not None and a.get_id() == me for a in apps), "%s (%s)" % (name, ext), i])
        tv = fmt.w[334]
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_model(store)
        tg = Gtk.CellRendererToggle()
        tg.connect("toggled", lambda _r, p: store.__setitem__(p, [not store[p][0], store[p][1], store[p][2]]))
        tv.append_column(Gtk.TreeViewColumn("", tg, active=0))
        tv.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=1))

        def describe(s):
            mo, it = s.get_selected()
            if it:
                name, ext, _ = FORMATS[mo[it][2]]
                fmt.text(336, "The %s format(s) include files with %s extensions" % (name, ext.replace("*", "")))
        tv.get_selection().connect("changed", describe)
        tv.get_selection().select_path(Gtk.TreePath.new_first())
        fmt.click(337, lambda: [store.__setitem__(r.path, [True, r[1], r[2]]) for r in list(store)])
        return store, [r[0] for r in store]

    def apply_formats(self, store, initial):
        from gi.repository import Gio
        me = next((a for a in Gio.AppInfo.get_all() if a.get_id() == "paneless-mplayer2.desktop"), None)
        for r, was in zip(store, list(initial)):
            if r[0] == was:
                continue
            for t in FORMATS[r[2]][2]:
                if r[0] and me is not None:
                    me.set_as_default_for_type(t)
                elif not r[0]:
                    other = next((a for a in Gio.AppInfo.get_all_for_type(t) if a.get_id() != "paneless-mplayer2.desktop"), None)
                    if other is not None:
                        other.set_as_default_for_type(t)
            initial[r[2]] = r[0]

    def save_options(self):
        self.opt["volume"] = str(int(round(self.volume * 100)))
        self.opt["view"] = self.view
        for k, v in self.opt.items():
            self.ini["mplayer2"][k] = v
        try:
            save_ini("mplayer2", self.ini)
        except OSError:
            pass

    def quit(self, *_):
        self.save_options()
        if self.player is not None:
            self.player.set_state(Gst.State.NULL)
        self.drop_copy()
        Gtk.main_quit()


BUS = "org.paneless.MediaPlayer"
BUS_XML = "<node><interface name='%s'><method name='Load'><arg type='s' direction='in'/></method></interface></node>" % BUS


def hand_over(uri):
    """Options > Player > "Use the same player": give the file to the player that is already open."""
    from gi.repository import Gio
    try:
        con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        con.call_sync(BUS, "/", BUS, "Load", GLib.Variant("(s)", (uri,)), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None)
        return True
    except GLib.Error:
        return False


def listen(app):
    from gi.repository import Gio
    try:
        con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        node = Gio.DBusNodeInfo.new_for_xml(BUS_XML)

        def call(_c, _s, _p, _i, _m, params, inv):
            inv.return_value(None)
            app.load(params.unpack()[0])
            app.win.present()
        con.register_object("/", node.interfaces[0], call, None, None)
        Gio.bus_own_name_on_connection(con, BUS, Gio.BusNameOwnerFlags.NONE, None, None)
    except (GLib.Error, TypeError):
        pass


def main(argv=None):
    uri = argv[1] if argv and len(argv) > 1 else None
    if uri and Gst and load_ini("mplayer2")["mplayer2"].get("same", "1") == "1" and hand_over(to_uri(uri)):
        return
    listen(MediaPlayer(uri))
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
