"""The camera of this computer: a small window with the picture, Take Picture and Record Clip, and the camera's Properties.

Windows 2000 had no program of its own for that (only NetMeeting's video and Scanners and Cameras), so this is one in its manner. The camera is on only
while the window shows its picture, and the window says so. Nothing is sent, and nothing is written without a click."""
import errno
import fcntl
import os
import re
import struct
import subprocess
import sys
import time

import cairo

from .common import MenuBuilder, about, help_topics, install_css, message
from .nm import media
from .nm.media import Gst
from .nm.watch import Watch
from .nm.ui import Gdk, GLib, Gtk, Status, tool_window, w2kdlg

ICON = "paneless-nm-camera"
# template, slider -> (control of V4L2, its "automatic", value that means automatic, value that means by hand)
PAGES = {101: {141: (0x980900, 0, 0, 0), 142: (0x980901, 0, 0, 0), 143: (0x980903, 0x980919, 1, 0), 144: (0x980902, 0, 0, 0), 145: (0x98091B, 0, 0, 0), 140: (0x98091A, 0x98090C, 1, 0),
               147: (0x980910, 0, 0, 0), 148: (0x98091C, 0, 0, 0)},
         100: {149: (0x9A090D, 0, 0, 0), 146: (0x9A090A, 0x9A090C, 1, 0), 151: (0x9A0902, 0x9A0901, 3, 1), 152: (0x9A0911, 0, 0, 0), 150: (0x9A0909, 0, 0, 0), 153: (0x9A0908, 0, 0, 0), 154: (0, 0, 0, 0)}}
VALUE = {141: 161, 142: 162, 143: 160, 144: 163, 145: 164, 140: 166, 147: 168, 148: 169, 149: 165, 146: 167, 151: 171, 152: 172, 150: 170, 153: 173, 154: 174}
AUTO = {141: 180, 142: 181, 143: 182, 144: 183, 145: 184, 140: 185, 147: 186, 148: 187, 149: 188, 146: 189, 151: 191, 152: 192, 150: 190, 153: 193, 154: 194}


class Controls:
    """the camera's own settings. They work at once, also while another program has the picture"""

    def __init__(self, device):
        self.fd = os.open(device, os.O_RDWR | os.O_NONBLOCK)

    def query(self, i):
        """(least, most, step, usual value) or None"""
        b = bytearray(68)
        struct.pack_into("<I", b, 0, i)
        try:
            fcntl.ioctl(self.fd, 0xC0445624, b)
        except OSError:
            return None
        lo, hi, st, d, flags = struct.unpack_from("<iiiiI", b, 40)
        return None if flags & 0x1 or hi <= lo else (lo, hi, max(1, st), d)

    def get(self, i):
        b = bytearray(struct.pack("<Ii", i, 0))
        try:
            fcntl.ioctl(self.fd, 0xC008561B, b)
        except OSError:
            return None
        return struct.unpack("<Ii", b)[1]

    def set(self, i, v):
        try:
            fcntl.ioctl(self.fd, 0xC008561C, bytearray(struct.pack("<Ii", i, int(v))))
            return True
        except OSError:
            return False

    def close(self):
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1


def controls_page(ctl, n, before):
    """template 100 or 101. What the camera does not have is grey. before: what to set again at Cancel"""
    p = w2kdlg().DlgPage("dcap32", n)
    rows = PAGES[n]

    def show(s):
        i, auto, yes, _no = rows[s]
        v = ctl.get(i) if i else None
        on = auto and ctl.get(auto) == yes
        p.busy = True
        if v is not None:
            p.w[s].set_value(v)
            p.text(VALUE[s], str(v))
        p.w[AUTO[s]].set_active(bool(on))
        p.sensitive(s, v is not None and not on)
        p.busy = False

    def moved(s):
        if not p.busy:
            ctl.set(rows[s][0], p.w[s].get_value())
            p.text(VALUE[s], str(ctl.get(rows[s][0])))

    def auto(s):
        if not p.busy:
            _i, a, yes, no = rows[s]
            on = p.w[AUTO[s]].get_active()
            if not ctl.set(a, yes if on else no) and on:
                ctl.set(a, 2 if a == 0x9A0901 else yes)                 # some have "shutter first" instead of "aperture first"
            show(s)

    def default():
        for s, (i, a, _y, _n) in rows.items():
            for c in (a, i):
                q = ctl.query(c) if c else None
                if q or c == a and a and ctl.get(a) is not None:
                    ctl.set(c, q[3] if q else 0)
            if ctl.query(i) if i else None:
                show(s)
    any_ = False
    for s, (i, a, _y, _n) in rows.items():
        q = ctl.query(i) if i else None
        p.sensitive(AUTO[s], bool(q and a and ctl.get(a) is not None))
        if not q:
            p.sensitive(s, False)
            continue
        any_ = True
        for c in (a, i):
            if c and ctl.get(c) is not None:
                before.setdefault(c, ctl.get(c))
        t = p.w[s]
        t.set_range(q[0], q[1])
        t.tick_freq = (q[1] - q[0]) / 10
        t.set_increments(q[2], max(q[2], (q[1] - q[0]) // 10))
        show(s)
        t.connect("value-changed", lambda _t, s=s: moved(s))
        p.w[AUTO[s]].connect("toggled", lambda _b, s=s: auto(s))
    p.click(102, default)
    p.sensitive(102, any_)
    return p


def format_page(device):
    """size of the pictures. A page of our own: every camera's driver brought another one"""
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    b.set_border_width(11)
    lab = Gtk.Label(label="_Size and form of the pictures this camera delivers:", use_underline=True, xalign=0)
    c = b.combo = Gtk.ComboBoxText()
    lab.set_mnemonic_widget(c)
    c.append("", "Automatic")
    for k, w, h, f in media.sizes(device):
        i = "%s %d %d" % (k, w, h)
        c.append(i, "%d x %d, %s, %d pictures a second" % (w, h, {"raw": "uncompressed", "jpeg": "Motion JPEG"}[k], f))
    now = media.chosen_format(device)
    c.set_active_id("%s %d %d" % now if now else "")
    if c.get_active() < 0:
        c.set_active(0)
    note = Gtk.Label(label="Automatic takes the smallest size that is enough for the window. Large pictures need more of the processor.", xalign=0, wrap=True)
    note.set_max_width_chars(48)
    for w in (lab, c, note):
        b.pack_start(w, False, False, 0)

    def apply():
        i = c.get_active_id()
        x = i.split()
        media.choose_format(device, [x[0], int(x[1]), int(x[2])] if x else None)
    b.apply_ = apply
    return b


def sheet(parent, title, device, which, done=None, live=None):
    """a property sheet with some of the pages general, settings, controls, format"""
    m = w2kdlg()
    from cplbase import Sheet
    try:
        ctl = Controls(device)
    except OSError as e:
        return message(parent, title, "The camera cannot be opened." + (" It is not connected any more." if e.errno in (errno.ENOENT, errno.ENODEV, errno.ENXIO) else ""), "error")
    before, fmt = {}, None

    st = {"ok": False}

    class Own(Sheet):
        def on_ok(self):
            st["ok"] = True
            self.destroy()

    def finish(*_):
        """OK, Cancel, the X: Cancel puts everything back"""
        if st["ok"] and fmt:
            fmt.apply_()
        if not st["ok"]:
            for i, v in before.items():
                ctl.set(i, v)
        ctl.close()
        if done:
            done(st["ok"])
    sh = Own(title, ICON, parent=parent)
    if "general" in which:
        sh.notebook.append_page(general_page(sh, device, live), Gtk.Label(label="General"))
    for k, n in (("settings", 101), ("controls", 100)):
        if k in which:
            m.add_page(sh, controls_page(ctl, n, before))
    if "format" in which:
        fmt = format_page(device)
        sh.notebook.append_page(fmt, Gtk.Label(label="Video Format"))
    m.fit_sheet(sh)
    sh.connect("destroy", finish)
    sh.show_all()
    sh.apply.hide()
    return sh


def controls_dialog(parent, device):
    if device:
        sheet(parent, "Video Source", device, ("settings", "controls"))


def format_dialog(parent, device):
    if device:
        sheet(parent, "Video Format", device, ("format",))


def info(device):
    """(name, maker, where it is connected, driver)"""
    name = next((n for d, n in media.cameras() if d == device), "Camera")
    p, out = os.path.realpath("/sys/class/video4linux/%s/device" % os.path.basename(device)), ["", "", ""]

    def read(q):
        try:
            with open(q, encoding="utf-8", errors="replace") as f:
                return f.read().strip()
        except OSError:
            return ""
    out[2] = os.path.basename(os.path.realpath(p + "/driver")) if os.path.exists(p + "/driver") else ""
    q = p
    while q.startswith("/sys/devices/") and len(q) > 13:
        if os.path.exists(q + "/busnum"):
            out[0], out[1] = read(q + "/manufacturer"), "USB (bus %s, port %s)" % (read(q + "/busnum"), read(q + "/devpath"))
            break
        q = os.path.dirname(q)
    return name, out[0] or "(Unknown)", out[1] or "Built in", out[2] or "(Unknown)"


def general_page(sh, device, live=None):
    name, maker, port, driver = info(device)
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    b.set_border_width(11)
    top = Gtk.Box(spacing=12)
    i = Gtk.Image.new_from_icon_name(ICON, Gtk.IconSize.DND)
    i.set_pixel_size(32)
    lab = Gtk.Label(label=name, xalign=0)
    lab.set_ellipsize(3)
    top.pack_start(i, False, False, 0)
    top.pack_start(lab, True, True, 0)
    g = Gtk.Grid(row_spacing=8, column_spacing=16)
    for n, (k, v) in enumerate((("Manufacturer:", maker), ("Port:", port), ("Driver:", driver), ("Status:", "Device Ready"))):
        g.attach(Gtk.Label(label=k, xalign=0), 0, n, 1, 1)
        w = Gtk.Label(label=v, xalign=0)
        w.set_ellipsize(3)
        w.set_hexpand(True)
        g.attach(w, 1, n, 1, 1)
    f = Gtk.Frame(label="Diagnostics")
    fb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    fb.set_border_width(9)
    t = Gtk.Label(label="To see whether the camera works, click Test Camera. It is on only for a moment, and the picture is not kept.", xalign=0, wrap=True)
    t.set_max_width_chars(46)
    btn = Gtk.Button(label="_Test Camera", use_underline=True, halign=Gtk.Align.END)
    btn.connect("clicked", lambda *_: test(sh, device, live))
    for w in (t, btn):
        fb.pack_start(w, False, False, 0)
    f.add(fb)
    line = Gtk.Separator()
    for w in (top, line, g, f):
        b.pack_start(w, False, False, 0)
    return b


def test(parent, device, live=None):
    """one picture, or an error. live(): our own window shows its pictures right now"""
    got = []
    st = {"cam": None}

    def end(ok):
        if st.get("over"):
            return False
        st["over"] = True
        if st["cam"]:
            st["cam"].stop()
        m = w2kdlg()
        message(parent, m.S("sticpl", 27 if ok else 26, "Test"), m.S("sticpl", 28 if ok else 29, "Your scanner or camera %s the diagnostic test." % ("completed" if ok else "failed")) + (
            "" if ok else "\n\nThe camera may be in use by another program."), "info" if ok else "error")
        return False
    if live and live():
        return end(True)
    st["cam"] = media.Camera(device, (320, 240), 15, lambda *a: got or (got.append(1), GLib.idle_add(end, True)), lambda: GLib.idle_add(end, False))
    GLib.timeout_add_seconds(6, end, False)


# ---------------------------------------------------------------- files
def reserve(folder, stem, ext):
    """a new file "Picture 001.jpg": never one that is there"""
    os.makedirs(folder, exist_ok=True)
    last = [int(m[1]) for m in (re.fullmatch(re.escape(stem) + r" (\d{1,6})\.\w+", f) for f in os.listdir(folder)) if m]
    n = max(last, default=0) + 1
    while True:
        p = os.path.join(folder, "%s %03d%s" % (stem, n, ext))
        try:
            return p, os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        except FileExistsError:
            n += 1


def folder(kind):
    d = GLib.get_user_special_dir(kind)
    return d if d and d != GLib.get_home_dir() else os.path.join(GLib.get_home_dir(), "My Documents")


PICTURES, DOCUMENTS = GLib.UserDirectory.DIRECTORY_PICTURES, GLib.UserDirectory.DIRECTORY_DOCUMENTS


class Clip:
    """the window's pictures, and the microphone if wanted, into an AVI file (Motion JPEG) that every player here knows"""
    MOST = 1900 << 20

    def __init__(self, size, sound, failed):
        self.path, fd = reserve(folder(DOCUMENTS), "Clip", ".avi")
        self.since, self.over = time.monotonic(), None
        try:
            self.pipe = self.build(fd, size, sound)
        except GLib.Error:
            os.close(fd)
            os.remove(self.path)
            raise
        self.fd, self.src = fd, self.pipe.get_by_name("v")
        bus = self.bus = self.pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", lambda *_: self.done(True))
        bus.connect("message::error", lambda _b, m: (print("clip:", m.parse_error()[0].message), self.done(False), failed()))
        self.pipe.set_state(Gst.State.PLAYING)

    @staticmethod
    def build(fd, size, sound):
        w, h = size
        return Gst.parse_launch(
            "appsrc name=v is-live=true do-timestamp=true format=time max-bytes=20000000 caps=video/x-raw,format=BGRx,width=%d,height=%d,framerate=0/1 ! queue leaky=downstream max-size-buffers=20 ! videoconvert ! "
            "videorate ! video/x-raw,format=I420,framerate=15/1 ! jpegenc quality=85 ! queue ! mux. avimux name=mux ! fdsink name=out fd=%d sync=false %s" % (
                w, h, fd, "pulsesrc ! queue ! audioconvert ! audioresample ! audio/x-raw,format=S16LE,rate=22050,channels=1 ! queue ! mux." if sound else ""))

    def frame(self, raw):
        """in the camera's thread"""
        self.src.emit("push-buffer", Gst.Buffer.new_wrapped(raw))

    def size(self):
        try:
            return os.fstat(self.fd).st_size if self.fd >= 0 else 0
        except OSError:
            return 0

    def stop(self, over):
        """the index of the file is written now; over() comes afterwards"""
        self.over = over
        self.pipe.send_event(Gst.Event.new_eos())
        GLib.timeout_add_seconds(4, lambda: self.done(True) and False)

    def done(self, _ok):
        if self.fd < 0:
            return
        self.pipe.set_state(Gst.State.NULL)
        self.bus.remove_signal_watch()
        os.close(self.fd)
        self.fd = -1
        if not os.path.getsize(self.path):
            os.remove(self.path)
        if self.over:
            self.over()


# ---------------------------------------------------------------- the window
class CameraWindow:
    SIZES = ((320, 240), (640, 480), (1280, 720))

    def __init__(self, device, name):
        self.device, self.name, self.cam, self.clip, self.surf, self.raw = device, name, None, None, None, None
        self.size, self.leaving, self.timer = (640, 480), False, 0
        w = self.win = tool_window(name, ICON, False)
        mb = self.mb = MenuBuilder(w)
        bar = mb.build([
            ("_File", [("_Take Picture", "F5", self.picture), ("_Record Clip", "F6", self.record), "-", ("Open My _Pictures", None, lambda: self.open(PICTURES)), ("Open My _Documents", None, lambda: self.open(DOCUMENTS)),
                       "-", ("E_xit", None, self.close)]),
            ("_View", [("radio", "size", "_Small (320 x 240)", None, lambda: self.resize(0), False), ("radio", "size", "_Medium (640 x 480)", None, lambda: self.resize(1), True),
                       ("radio", "size", "_Large (1280 x 720)", None, lambda: self.resize(2), False), "-", ("check", "Status _Bar", None, lambda on: self.status.set_visible(on), True)]),
            ("_Options", [("check", "Record _Sound with Clips", None, lambda on: None, False), "-", ("Camera _Properties...", None, self.properties)]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(w, "camera")), "-", ("_About Camera", None, lambda: about(w, "Camera", ICON))])])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        w.add(box)
        box.pack_start(bar, False, False, 0)
        f = Gtk.Frame(shadow_type=Gtk.ShadowType.IN)
        f.set_border_width(6)
        a = self.area = Gtk.DrawingArea()
        a.set_size_request(*self.size)
        a.connect("draw", self.draw)
        f.add(a)
        box.pack_start(f, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.set_margin_start(6)
        row.set_margin_end(6)
        row.set_margin_bottom(6)
        self.shot, self.rec = (Gtk.Button.new_with_mnemonic(t) for t in ("_Take Picture", "_Record Clip"))
        self.shot.connect("clicked", lambda *_: self.picture())
        self.rec.connect("clicked", lambda *_: self.record())
        for b in (self.shot, self.rec):
            b.set_size_request(94, 23)
            row.pack_start(b, False, False, 0)
        self.sign = Gtk.DrawingArea()                                   # the light: red while recording, green while the camera is on
        self.sign.set_size_request(12, 12)
        self.sign.set_valign(Gtk.Align.CENTER)
        self.sign.connect("draw", self.light)
        self.word = Gtk.Label(xalign=0)
        row.pack_start(self.sign, False, False, 6)
        row.pack_start(self.word, True, True, 0)
        box.pack_start(row, False, False, 0)
        self.status = Status(grip=False)
        box.pack_start(self.status, False, False, 0)
        w.connect("delete-event", lambda *_: self.close() or True)
        w.connect("window-state-event", self.state)
        w.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_Escape and not self.clip and (self.close() or True))
        if not (GLib.find_program_in_path("pactl") and media.devices("sources")):
            mb.items["Record Sound with Clips"].set_sensitive(False)
        w.show_all()
        self.shot.grab_focus()
        self.look()
        self.watch = Watch(self.hidden, self.start)                     # nobody sees the window while the computer is locked
        w.connect("destroy", lambda *_: self.watch.end())
        self.start()

    # -- the camera
    def hidden(self):
        if self.clip and self.clip.over is None:
            self.record()
        self.off()

    def start(self):
        g = self.win.get_window()
        if self.cam or self.leaving or self.watch.away or g and g.get_state() & Gdk.WindowState.ICONIFIED:
            return
        try:
            self.cam = media.Camera(self.device, self.size, 30 if self.size[0] < 1280 else 15, self.frame, lambda: GLib.idle_add(self.lost), "BGRx")
        except GLib.Error as e:
            print("camera:", e)
            self.lost()
        self.since = time.monotonic()
        self.look()

    def off(self):
        c, self.cam = self.cam, None
        if c:
            c.stop()
        self.surf = self.raw = None
        self.area.queue_draw()
        self.look()

    def frame(self, w, h, raw):
        """in the camera's thread"""
        c = self.clip
        if c and c.over is None:
            c.frame(raw)
        first, self.raw = self.raw is None, (w, h, raw)
        GLib.idle_add(self.fresh, priority=GLib.PRIORITY_DEFAULT) if not self.pending else None
        self.pending = True
        if first:
            GLib.idle_add(self.look)

    pending = False

    def fresh(self):
        self.pending = False
        if self.cam and self.raw:
            w, h, raw = self.raw
            self.surf = cairo.ImageSurface.create_for_data(bytearray(raw), cairo.FORMAT_RGB24, w, h, w * 4)
            self.area.queue_draw()
        return False

    def lost(self):
        if self.leaving or not self.win.get_visible():
            return False
        if self.clip:
            self.record()
        self.off()
        there = any(d == self.device for d, _n in media.cameras())
        r = message(self.win, self.name, "The camera is in use by another program. Close that program, and then click Retry." if there else "The camera is not connected any more.", "error",
                    ("_Retry", "Cancel") if there else ("OK",))
        if r == "_Retry":
            self.start()
        else:
            self.close()
        return False

    def state(self, _w, ev):
        """as an icon it shows no picture, so the camera is off, unless a clip is being recorded"""
        if ev.changed_mask & Gdk.WindowState.ICONIFIED:
            if ev.new_window_state & Gdk.WindowState.ICONIFIED:
                if not self.clip:
                    self.off()
            else:
                self.start()
        return False

    # -- drawing
    def draw(self, a, cr):
        cr.set_source_rgb(0, 0, 0)
        cr.paint()
        if self.surf:
            k = a.get_allocated_width() / self.surf.get_width()
            cr.scale(k, k)
            cr.set_source_surface(self.surf, 0, 0)
            cr.paint()
        return True

    def light(self, w, cr):
        on = self.cam is not None
        cr.set_source_rgb(*((1, 0, 0) if self.clip else (0, .75, 0) if on else (.5, .5, .5)))
        cr.arc(6, 6, 4.5, 0, 7)
        cr.fill_preserve()
        cr.set_source_rgb(0, 0, 0)
        cr.set_line_width(1)
        cr.stroke()
        return True

    def look(self):
        on, c = bool(self.cam and self.raw), self.clip
        t = int(time.monotonic() - c.since) if c else 0
        self.word.set_text("Recording %d:%02d%s" % (t // 60, t % 60, " with sound" if self.sound else "") if c else "The camera is on" if self.cam else "The camera is off")
        self.win.set_title(("Recording - " if c else "") + self.name)
        self.shot.set_sensitive(on)
        self.rec.set_sensitive(on or bool(c))
        self.rec.set_label("S_top Recording" if c else "_Record Clip")
        i = self.mb.items
        i["Take Picture"].set_sensitive(on)
        i["Record Clip"].set_sensitive(on or bool(c))
        i["Record Clip"].set_label("S_top Recording" if c else "_Record Clip")
        i["Record Clip"].set_use_underline(True)
        for n in ("Small (320 x 240)", "Medium (640 x 480)", "Large (1280 x 720)", "Camera Properties..."):
            i[n].set_sensitive(not c)
        self.sign.queue_draw()
        return False

    sound = False

    def resize(self, n):
        if self.clip or self.size == self.SIZES[n]:
            return
        self.off()
        self.size = self.SIZES[n]
        self.area.set_size_request(*self.size)
        self.win.resize(1, 1)
        self.start()

    # -- what it is for
    def picture(self):
        if not self.raw:
            return
        w, h, raw = self.raw
        try:
            p, fd = reserve(folder(PICTURES), "Picture", ".jpg")
            with os.fdopen(fd, "wb") as f:
                s = cairo.ImageSurface.create_for_data(bytearray(raw), cairo.FORMAT_RGB24, w, h, w * 4)
                ok, data = Gdk.pixbuf_get_from_surface(s, 0, 0, w, h).save_to_bufferv("jpeg", ["quality"], ["92"])
                f.write(data)
        except (OSError, GLib.Error) as e:
            return self.cannot(e)
        self.status.say("Saved in My Pictures as " + os.path.basename(p))

    def cannot(self, e):
        message(self.win, self.name, "The file cannot be saved. " + ("The disk is full." if getattr(e, "errno", 0) in (errno.ENOSPC, errno.EDQUOT) else "Make sure that you may write to the folder."), "error")

    def record(self):
        if self.clip:
            c = self.clip
            if c.over is None:
                self.status.say("Saving the clip...")
                c.stop(lambda: self.saved(c))
            return
        self.sound = self.mb.items["Record Sound with Clips"].get_active()
        try:
            self.clip = Clip(self.size, self.sound, lambda: self.broken())
        except (OSError, GLib.Error) as e:
            return self.cannot(e)
        self.status.say("Recording to " + os.path.basename(self.clip.path))
        self.timer = GLib.timeout_add(500, self.tick)
        self.look()

    def tick(self):
        c = self.clip
        if not c:
            return False
        if c.size() > c.MOST and c.over is None:                        # what every player can still read
            self.record()
            message(self.win, self.name, "The clip has reached the largest size that is possible and was saved.")
        self.look()
        return True

    def saved(self, c):
        self.clip = None
        self.status.say("Saved in My Documents as " + os.path.basename(c.path) if os.path.exists(c.path) else "Nothing was recorded")
        self.look()
        if self.leaving:
            self.win.destroy()
        elif self.win.get_window() and self.win.get_window().get_state() & Gdk.WindowState.ICONIFIED:
            self.off()

    def broken(self):
        self.clip = None
        self.look()
        if self.leaving:
            return self.win.destroy()
        message(self.win, self.name, "The recording was stopped. Make sure that the disk is not full" + (" and that a microphone is connected." if self.sound else "."), "error")

    def open(self, kind):
        subprocess.Popen(["paneless-explorer" if GLib.find_program_in_path("paneless-explorer") else "xdg-open", folder(kind)], start_new_session=True)

    def properties(self):
        def done(ok):
            if ok:
                self.off()
                self.start()
        sheet(self.win, self.name + " Properties", self.device, ("general", "settings", "controls", "format"), done, lambda: bool(self.cam and self.raw))

    def close(self):
        self.leaving = True
        self.off()
        if self.clip:
            self.win.hide()
            if self.clip.over is None:
                self.record()
            return
        self.win.destroy()


def main(argv):
    """camera [/dev/videoN] | camera --properties /dev/videoN"""
    GLib.set_prgname("paneless-camera")
    install_css(b"")
    w2kdlg()
    props = "--properties" in argv
    want = next((a for a in argv[1:] if a.startswith("/dev/video")), None)
    cams = media.cameras()
    dev = next((c for c in cams if c[0] == want), None if want else cams[0] if cams else None)
    if not dev:
        message(None, "Camera", "There is no camera connected to this computer.", "warning")
        return 1
    if props:
        sh = sheet(None, dev[1] + " Properties", dev[0], ("general", "settings", "controls", "format"))
        if not isinstance(sh, Gtk.Widget):
            return 1
        sh.connect("destroy", Gtk.main_quit)
    else:
        c = CameraWindow(*dev)
        c.win.connect("destroy", Gtk.main_quit)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
