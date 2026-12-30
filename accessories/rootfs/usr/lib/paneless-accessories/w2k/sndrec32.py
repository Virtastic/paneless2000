"""Sound Recorder - a replica of Windows 2000 sndrec32.exe (GTK3 + GStreamer).

Client layout measured from a Windows 2000 screenshot (268 x 107 below the menu
bar): Position box, green-on-black wave display, Length box, seek trackbar and
the five buttons (Seek to Start, Seek to End, Play, Stop, Record).
Records and plays through GStreamer (PipeWire/Pulse/ALSA). The samples, their
format, the files and the Edit and Effects commands are in sndwave.py.
"""
import array
import os
import sys
import tempfile

from .common import (Gtk, Gdk, GLib, MenuBuilder, about, help_topics, app_window, message, FACE, WHITE, BLACK,
                     SHADOW, DKSHADOW, HILIGHT, fill, raised, pushed, push_button, vline, DLG_FONT, thin_sunken, edge, draw_text, focus_rect,
                     load_ini, save_ini)
import paneless_a11y as a11y
from . import res
from .sndwave import Sound, NotWave, Unsupported

try:
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst
    Gst.init(None)
except Exception:   # pragma: no cover
    Gst = None

ICON = "sndrec32"   # Win2K theme: sndrec32.exe 10 (apps2 icon overlay)
MAX_RECORD = 60                    # seconds a press of Record adds at most, like sndrec32
WAVE_ATOM = "audio/x-wav"
RATES = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000)
QUALITY = {"CD Quality": (44100, 2, 2), "Radio Quality": (22050, 1, 1), "Telephone Quality": (11025, 1, 1)}
NO_DEVICE = ("Sound Recorder cannot record or play back because a sound device is not installed. To install a sound device, "
             "click 'Add/Remove Hardware' in Control Panel.")
CW_, CH_ = 270, 108
BTN_X = [9, 60, 111, 162, 213]      # 1 px left of the white line
BTN_Y, BTN_W, BTN_H = 79, 48, 24
DARKRED = (0.5, 0, 0)
GREEN = (0, 1, 0)


class SoundRecorder:
    def __init__(self, path=None, play=False, close=False):
        self.snd = Sound()
        self.pos = 0                      # in frames
        self.mode = "stop"                # stop | play | rec
        self.path = None
        self.dirty = False
        self.pressed = None
        self.focus = 4
        self.pipe = None
        self.tmp = None
        self.drag_thumb = False
        self.take = 0                     # number of the current recording: late buffers of the last one are dropped
        self.timer = 0
        self.close_after = close
        self.clip = None                  # the sound we put on the clipboard

        self.win = app_window("Sound - Sound Recorder", ICON)
        self.win.connect("delete-event", self.on_close)
        self.win.connect("key-press-event", self.on_key)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        mb = self.mb = MenuBuilder(self.win)
        bar = mb.build([
            ("_File", [("_New", None, self.new), ("_Open...", None, self.open), ("_Save", None, self.save),
                       ("Save _As...", None, self.save_as), ("_Revert...", None, self.revert),
                       ("_Properties", None, self.properties), "-", ("E_xit", None, self.quit)]),
            ("_Edit", [("_Copy", "<Control>c", self.copy), ("_Paste Insert", "<Control>v", self.paste_insert),
                       ("Paste Mi_x", None, self.paste_mix), "-", ("_Insert File...", None, self.insert_file),
                       ("_Mix with File...", None, self.mix_file), "-",
                       ("Delete _Before Current Position", None, self.delete_before),
                       ("Delete _After Current Position", None, self.delete_after), "-",
                       ("A_udio Properties", None, self.audio_props)]),
            ("Effect_s", [("_Increase Volume (by 25%)", None, lambda: self.effect(self.snd.volume, 1.25)),
                          ("_Decrease Volume", None, lambda: self.effect(self.snd.volume, 0.8)), "-",
                          ("I_ncrease Speed (by 100%)", None, lambda: self.effect(self.snd.faster)),
                          ("D_ecrease Speed", None, lambda: self.effect(self.snd.slower)), "-",
                          ("_Add Echo", None, lambda: self.effect(self.snd.echo)),
                          ("_Reverse", None, lambda: self.effect(self.snd.reverse))]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self.win, "sndrec32")), "-",
                       ("_About Sound Recorder", None, lambda: about(self.win, "Sound Recorder", ICON))]),
        ])
        for t in ("File", "Edit", "Effects"):
            mb.items[t].connect("select", lambda *_: self.update_menus())
        vb.pack_start(bar, False, False, 0)
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(CW_, CH_)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK)
        self.da.connect("draw", self.draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("button-release-event", self.on_release)
        self.da.connect("motion-notify-event", self.on_motion)
        vb.pack_start(self.da, False, False, 0)
        a11y.items(self.da, self.names, lambda k: self.enabled(int(k)) and self.do(int(k)), "panel", "Sound Recorder")
        if path:
            self.load(path)
        # copying gives other programs (and other Sound Recorder windows) the sound itself
        Gtk.selection_add_target(self.da, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(WAVE_ATOM, False), 0)
        self.da.connect("selection-get", self.give_clip)
        self.win.show_all()
        self.update_menus()
        if play:
            GLib.idle_add(lambda: self.play() and False)

    # ------------------------------------------------------------ helpers
    @property
    def length(self):
        return len(self.snd)

    def secs(self, n):
        return "%.2f sec." % (n / self.snd.rate)

    def set_title(self):
        name = os.path.splitext(os.path.basename(self.path))[0] if self.path else "Sound"
        self.win.set_title("%s - Sound Recorder" % name)

    def update_menus(self):
        """Greyed like sndrec32: commands that need a sound, a position inside it, a file or the clipboard."""
        it, n, still = self.mb.items, self.length, self.mode == "stop"
        wave = self.clip is not None or Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_target_available(
            Gdk.Atom.intern(WAVE_ATOM, False))
        for name, on in (("Save", n), ("Save As...", n), ("Revert...", self.path and self.dirty), ("Properties", True),
                         ("Copy", n), ("Paste Insert", wave), ("Paste Mix", wave), ("Insert File...", True),
                         ("Mix with File...", True), ("Delete Before Current Position", n and self.pos > 0),
                         ("Delete After Current Position", n and self.pos < n), ("Increase Volume (by 25%)", n),
                         ("Decrease Volume", n), ("Increase Speed (by 100%)", n), ("Decrease Speed", n), ("Add Echo", n),
                         ("Reverse", n)):
            it[name].set_sensitive(bool(on and (still or name == "Properties")))

    def enabled(self, i):
        if self.mode == "rec":
            return i == 3
        if self.mode == "play":
            return i in (0, 1, 3)
        return {0: self.pos > 0, 1: self.pos < self.length, 2: self.length > 0, 3: False, 4: True}[i]

    def do(self, i):
        [self.seek_start, self.seek_end, self.play, self.stop, self.record][i]()

    def names(self):
        on = "" if self.length else "d"
        return [a11y.item("position", "label", "Position: " + self.secs(self.pos), 9, 8, 60, 37),
                a11y.item("length", "label", "Length: " + self.secs(self.length), 201, 8, 60, 37),
                a11y.item("wave", "image", "Wave", 78, 8, 114, 37),
                a11y.item("bar", "slider", "Position", 17, 52, 236, 21, on, self.pos / self.snd.rate, 0, self.length / self.snd.rate)] + [
                a11y.item(i, "push button", n, BTN_X[i], BTN_Y, BTN_W, BTN_H, "pf" + ("F" if i == self.focus and self.win.is_active() else "") +
                          ("P" if i == self.pressed else "") + ("" if self.enabled(i) else "d"))
                for i, n in enumerate(("Seek To Start", "Seek To End", "Play", "Stop", "Record"))]

    # ------------------------------------------------------------ drawing
    def draw(self, w, cr):
        fill(cr, 0, 0, CW_, CH_, FACE)
        for x, title, val in ((9, "Position:", self.pos), (201, "Length:", self.length)):
            thin_sunken(cr, x, 8, 60, 37)
            vline(cr, x, 8, 44, SHADOW)
            fill(cr, x + 59, 8, 1, 1, SHADOW)            # the real window's boxes: the top line has the corner
            draw_text(cr, w, title, x, 12, BLACK, DLG_FONT, align="center", w=60)
            draw_text(cr, w, self.secs(val), x, 29, BLACK, DLG_FONT, align="center", w=60)
        # wave display: thin sunken, black, green trace
        thin_sunken(cr, 78, 8, 114, 37, BLACK)
        vline(cr, 78, 8, 44, SHADOW)
        fill(cr, 191, 8, 1, 1, SHADOW)
        self.draw_wave(cr, 79, 9, 112, 35)
        self.draw_track(cr)
        for i in range(5):
            self.draw_button(cr, w, i)
        return True

    def draw_wave(self, cr, x, y, w, h):
        mid = y + h // 2
        cr.set_source_rgb(*GREEN)
        n = self.length
        if n == 0:
            cr.rectangle(x, mid, w, 1)
            cr.fill()
            return
        # sndrec32 shows the samples around the current position, one column per sample block
        block, ch, data = max(1, self.snd.rate // 200), self.snd.ch, self.snd.data
        start = self.pos - (w // 2) * block
        prev = None
        for cx in range(w):
            i = start + cx * block
            if 0 <= i < n:
                v = data[i * ch]
                yy = mid - int(v * (h // 2 - 1) / 32768)
            else:
                yy = mid
            if prev is None:
                cr.rectangle(x + cx, yy, 1, 1)
            else:
                a, b = sorted((prev, yy))
                cr.rectangle(x + cx, a, 1, b - a + 1)
            prev = yy
        cr.fill()

    def thumb_x(self):
        lo, hi = 17, 253 - 11
        if self.length == 0:
            return lo
        return lo + int((hi - lo) * self.pos / self.length)

    def draw_track(self, cr):
        # channel (sunken 4px) and 11x21 thumb
        x0, x1, y = 17, 253, 60
        edge(cr, x0, y, x1 - x0, 4, SHADOW, HILIGHT)
        edge(cr, x0 + 1, y + 1, x1 - x0 - 2, 2, DKSHADOW, FACE)
        tx = self.thumb_x()
        raised(cr, tx, 52, 11, 21)

    def draw_button(self, cr, w, i):
        x, y = BTN_X[i], BTN_Y
        down = self.pressed == i
        if down:
            pushed(cr, x, y, BTN_W, BTN_H)
        else:
            push_button(cr, x, y, BTN_W, BTN_H)
        if i == self.focus:
            focus_rect(cr, x + 3, y + 3, BTN_W - 7, BTN_H - 7)
        on = self.enabled(i)
        o = 1 if down else 0
        cx, cy = x + BTN_W // 2 + o, y + BTN_H // 2 + o

        # glyphs measured pixel-by-pixel from sndrec32.exe: flat 11x11 triangles (2px per row step)
        bx, by = x + o + 1, y + o + 1

        def tri(edge_x, right, color):
            cr.set_source_rgb(*color)
            for r in range(-5, 6):
                wdt = 11 - 2 * abs(r)
                cr.rectangle(edge_x if right else edge_x - wdt + 1, by + 10 + r, wdt, 1)
            cr.fill()

        def glyph(dx, dy, color):
            nonlocal bx, by
            bx, by = x + o + 1 + dx, y + o + 1 + dy
            if i == 0:
                tri(bx + 20, False, color)
                tri(bx + 31, False, color)
            elif i == 1:
                tri(bx + 10, True, color)
                tri(bx + 21, True, color)
            elif i == 2:
                tri(bx + 17, True, color)
            elif i == 3:
                cr.set_source_rgb(*color)
                cr.rectangle(bx + 15, by + 6, 13, 9)
                cr.fill()
        if i == 4:
            cr.set_source_rgb(*(DARKRED if on else SHADOW))
            for r, n in enumerate((4, 8, 10, 10, 12, 12, 12, 12, 10, 10, 8, 4)):      # the round spot, row by row
                cr.rectangle(x + o + 23 - n // 2, y + o + 6 + r, n, 1)
            cr.fill()
            return
        if on:
            glyph(0, 0, BLACK)
        else:
            glyph(1, 1, WHITE)
            glyph(0, 0, SHADOW)

    # ------------------------------------------------------------ input
    def on_press(self, w, ev):
        if ev.button != 1:
            return True
        x, y = ev.x, ev.y
        for i, bx in enumerate(BTN_X):
            if bx <= x < bx + BTN_W and BTN_Y <= y < BTN_Y + BTN_H and self.enabled(i):
                self.pressed = i
                self.focus = i
                self.da.queue_draw()
                return True
        if 50 <= y < 75 and 17 <= x < 253 and self.mode == "stop" and self.length:
            self.drag_thumb = True
            self.seek_to_x(x)
        return True

    def on_motion(self, w, ev):
        if self.drag_thumb:
            self.seek_to_x(ev.x)
        return True

    def seek_to_x(self, x):
        frac = min(1, max(0, (x - 21) / (252 - 11 - 16)))
        self.pos = int(frac * self.length)
        self.da.queue_draw()

    def on_release(self, w, ev):
        self.drag_thumb = False
        i = self.pressed
        self.pressed = None
        self.da.queue_draw()
        if i is None:
            return True
        bx = BTN_X[i]
        if bx <= ev.x < bx + BTN_W and BTN_Y <= ev.y < BTN_Y + BTN_H:
            [self.seek_start, self.seek_end, self.play, self.stop, self.record][i]()
        return True

    def on_key(self, w, ev):
        name = Gdk.keyval_name(ev.keyval)
        if name == "Escape":                             # sndrec32's accelerators: Esc, F1, Ctrl+Ins, Shift+Ins
            self.stop()
            return True
        if name == "F1":
            help_topics(self.win, "sndrec32")
            return True
        if name == "Insert" and ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK):
            (self.copy if ev.state & Gdk.ModifierType.CONTROL_MASK else self.paste_insert)()
            return True
        if name in ("Left", "Right", "Tab"):
            self.focus = (self.focus + (1 if name != "Left" else -1)) % 5
            self.da.queue_draw()
            return True
        if name in ("space", "Return") and self.enabled(self.focus):
            [self.seek_start, self.seek_end, self.play, self.stop, self.record][self.focus]()
            return True
        return False

    # ------------------------------------------------------------ transport
    def seek_start(self):
        was = self.mode == "play"
        self.stop()
        self.pos = 0
        if was:
            self.play()
        self.da.queue_draw()

    def seek_end(self):
        self.stop()
        self.pos = self.length
        self.da.queue_draw()

    def start(self, mode):
        self.mode = mode
        self.focus = 3
        if not self.timer:
            self.timer = GLib.timeout_add(50, self.poll)
        self.update_menus()
        self.da.queue_draw()

    def play(self):
        self.stop()
        if not self.length:
            return
        if Gst is None:
            message(self.win, "Sound Recorder", NO_DEVICE, "error")
            return
        if self.pos >= self.length:
            self.pos = 0
        fd, self.tmp = tempfile.mkstemp(suffix=".wav", prefix="sndrec-")
        try:
            with os.fdopen(fd, "wb") as f:
                self.snd.write(f)
        except OSError as e:
            self.stop()
            self.no_room(self.tmp or "Sound", e)
            return
        self.pipe = Gst.ElementFactory.make("playbin", None)
        if self.pipe is None:
            self.failed(NO_DEVICE)
            return
        self.pipe.set_property("uri", Gst.filename_to_uri(self.tmp))
        self.pipe.set_property("video-sink", Gst.ElementFactory.make("fakesink", None))
        self.pipe.set_state(Gst.State.PAUSED)
        if self.pipe.get_state(3 * Gst.SECOND)[0] == Gst.StateChangeReturn.FAILURE:
            self.failed(NO_DEVICE)
            return
        self.pipe.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
                              self.pos * Gst.SECOND // self.snd.rate)
        self.pipe.set_state(Gst.State.PLAYING)
        self.start("play")

    def record(self):
        self.stop()
        if Gst is None:
            message(self.win, "Sound Recorder", NO_DEVICE, "error")
            return
        desc = ("autoaudiosrc ! audioconvert ! audioresample ! audio/x-raw,format=S16LE,layout=interleaved,channels=%d,"
                "rate=%d ! appsink name=sink emit-signals=true sync=false" % (self.snd.ch, self.snd.rate))
        try:
            self.pipe = Gst.parse_launch(desc)
        except GLib.Error:
            self.failed(NO_DEVICE)
            return
        self.take += 1
        self.rec_end = self.pos + MAX_RECORD * self.snd.rate
        self.pipe.get_by_name("sink").connect("new-sample", self.on_sample, self.take)
        if self.pipe.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            self.failed("Your audio hardware does not support recording.")
            return
        self.start("rec")

    def failed(self, text):
        self.stop()
        message(self.win, "Sound Recorder", text, "error")

    def on_sample(self, sink, take):
        s = sink.emit("pull-sample")
        buf = s.get_buffer() if s else None
        ok, info = buf.map(Gst.MapFlags.READ) if buf else (False, None)
        if ok:
            data = bytes(info.data)
            buf.unmap(info)
            GLib.idle_add(self.add_rec, data, take)
        return Gst.FlowReturn.OK

    def add_rec(self, data, take):
        if self.mode != "rec" or take != self.take:
            return False
        a, ch = array.array("h"), self.snd.ch
        a.frombytes(data[:len(data) // (2 * ch) * 2 * ch])
        if sys.byteorder != "little":
            a.byteswap()
        full = self.pos + len(a) // ch >= self.rec_end
        if full:
            del a[(self.rec_end - self.pos) * ch:]
        self.snd.overwrite(self.pos, a)                  # from the current position on, like sndrec32
        self.pos += len(a) // ch
        self.dirty = True
        if full:
            self.stop()
        self.da.queue_draw()
        return False

    def stop(self):
        if self.pipe is not None:
            self.pipe.set_state(Gst.State.NULL)
            self.pipe = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.tmp:
            try:
                os.unlink(self.tmp)
            except OSError:
                pass
            self.tmp = None
        if self.mode != "stop":
            self.mode = "stop"
            self.focus = 2 if self.length else 4
        self.update_menus()
        self.da.queue_draw()

    def poll(self):
        """Runs only while playing or recording."""
        if self.pipe is None or self.mode == "stop":
            self.timer = 0
            return False
        if self.mode == "play":
            ok, t = self.pipe.query_position(Gst.Format.TIME)
            if ok:
                self.pos = min(self.length, t * self.snd.rate // Gst.SECOND)
        # one look for all kinds: pop_filtered throws away what it was not asked for, so the end of the sound could get lost
        msg = self.pipe.get_bus().pop_filtered(Gst.MessageType.EOS | Gst.MessageType.ERROR | Gst.MessageType.WARNING)
        if msg:
            self.timer = 0
            was = self.mode
            if msg.type == Gst.MessageType.WARNING:
                # GStreamer's automatic source and sink only warn when there is no sound device and then use a silent stand-in
                self.failed(NO_DEVICE)
                return False
            if msg.type == Gst.MessageType.ERROR:
                self.failed(NO_DEVICE if was == "play" else "Your audio hardware does not support recording.")
                return False
            if was == "play":
                self.pos = self.length
            self.stop()
            if self.close_after:
                self.quit()
            return False
        self.da.queue_draw()
        return True

    # ------------------------------------------------------------ files
    def read(self, fn):
        """A Sound, or None after telling why not. WAVE files with a compressed format are decoded by GStreamer."""
        try:
            try:
                return Sound.load(fn)
            except Unsupported:
                snd = decode(fn)
                if snd is None:
                    raise
                return snd
        except NotWave:
            t = "The file '%s' is not a valid WAVE sound file."
        except MemoryError:
            t = "There is not enough memory available to load '%s'. Quit one or more application to increase available memory, " \
                "and then try again."
        except (OSError, Unsupported):
            t = "Cannot open '%s'."
        message(self.win, "Sound Recorder", t % os.path.basename(fn), "warning")
        return None

    def no_room(self, fn, e):
        import errno
        if e.errno in (errno.ENOSPC, errno.EDQUOT):
            t = ("Not enough disk space to save the file '%s'.\n\nDelete one or more files to increase available disk space, "
                 "or save the file to a different disk." % os.path.basename(fn))
        else:
            t = "%s\n%s" % (fn, "Access is denied." if e.errno in (errno.EACCES, errno.EPERM, errno.EROFS) else e.strerror)
        message(self.win, "Sound Recorder", t, "warning")

    def file_dialog(self, title, save=False):
        d = Gtk.FileChooserDialog(title=title, transient_for=self.win,
                                  action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Save" if save else "Open", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Sounds (*.wav)")
        f.add_pattern("*.wav")
        f.add_pattern("*.WAV")
        d.add_filter(f)
        f = Gtk.FileFilter()
        f.set_name("All Files (*.*)")
        f.add_pattern("*")
        d.add_filter(f)
        if save:
            d.set_do_overwrite_confirmation(True)
            d.set_current_name(os.path.basename(self.path) if self.path else "Sound.wav")
        r = d.run()
        fn = d.get_filename() if r == Gtk.ResponseType.OK else None
        d.destroy()
        return fn

    def confirm(self):
        self.stop()
        if not self.dirty:
            return True
        name = os.path.basename(self.path) if self.path else "Sound"
        r = message(self.win, "Sound Recorder", "The file '%s' has been changed. Do you want to save these changes?" % name,
                    "warning", ("Yes", "No", "Cancel"))
        if r == "Yes":
            return self.save()
        return r == "No"

    def take_sound(self, snd, path):
        self.snd, self.path, self.pos, self.dirty = snd, path, 0, False
        self.focus = 2 if self.length else 4
        self.set_title()
        self.update_menus()
        self.da.queue_draw()

    def new(self):
        if self.confirm():
            self.take_sound(Sound(), None)

    def load(self, fn):
        snd = self.read(fn)
        if snd is not None:
            self.take_sound(snd, fn)

    def open(self):
        if self.confirm():
            fn = self.file_dialog("Open")
            if fn:
                self.load(fn)

    def save(self):
        self.stop()
        if not self.path or self.snd.lossy:          # saving would replace a better or compressed original
            return self.save_as()
        try:
            self.snd.save(self.path)
        except OSError as e:
            self.no_room(self.path, e)
            return False
        self.dirty = False
        self.update_menus()
        return True

    def save_as(self):
        fn = self.file_dialog("Save As", True)
        if not fn:
            return False
        if not fn.lower().endswith(".wav"):
            fn += ".wav"
            # the dialog asked about the name without the extension
            if os.path.exists(fn) and message(self.win, "Sound Recorder", "%s already exists.\nDo you want to replace it?"
                                              % fn, "warning", ("Yes", "No"), "No") != "Yes":
                return False
        old, lossy = self.path, self.snd.lossy
        self.path, self.snd.lossy = fn, False
        if not self.save():
            self.path, self.snd.lossy = old, lossy
            return False
        self.set_title()
        return True

    def revert(self):
        if self.path and self.dirty and message(self.win, "Sound Recorder", "Do you want to lose all changes since you last "
                                                "saved the file?", "warning", ("Yes", "No")) == "Yes":
            self.load(self.path)

    # -- properties (sheet page 103) and the format picker (msacm32 dialog 70)
    def properties(self):
        m = res.w2kdlg()
        from cplbase import Sheet
        self.stop()
        name = os.path.basename(self.path) if self.path else "Sound"

        def icon(_c):
            i = Gtk.Image.new_from_icon_name(ICON, Gtk.IconSize.DIALOG)
            i.set_pixel_size(32)
            return i
        p = m.DlgPage("sndrec32", 103, custom={1001: icon})
        res.fix_page(p)
        sh = Sheet("Properties for %s" % name, ICON, width=m.mx(p.dw) + 28, parent=self.win)
        for c in (1002, 1003, 1005):
            p.w[c].set_has_frame(False)
            p.w[c].set_editable(False)
            p.w[c].get_style_context().add_class("w2k-plain")
        new = [self.snd]

        def show():
            s = new[0]
            p.text(1002, name)
            p.text(1003, s.copyright or "No Copyright information")
            p.text(1004, self.secs(self.length))
            p.text(1012, "%u bytes" % s.size)
            p.text(1005, s.describe())

        def convert():
            f = self.pick_format(new[0].format)
            if f and f != new[0].format:
                new[0] = self.snd.convert(*f)
                show()
        p.combo(1011, ["All formats", "Playback formats", "Recording formats"], 0)
        p.click(1000, convert)
        show()
        m.add_page(sh, p, "Details")

        def apply():
            if new[0] is not self.snd:
                self.pos = self.pos * new[0].rate // self.snd.rate
                self.snd, self.dirty = new[0], True
                self.changed()
        sh.apply_cb = apply
        sh.run() if hasattr(sh, "run") else sh.show_all()

    def pick_format(self, cur):
        """The "Sound Selection" box: a name, or rate, size and channels; returns (rate, channels, bytes) or None."""
        ini = load_ini("sndrec32")
        if not ini.has_section("formats"):
            ini.add_section("formats")
        own = {}
        for k, v in ini["formats"].items():
            try:
                r, c, w = (int(x) for x in v.split())
                own[k] = (r, c, w)
            except ValueError:
                pass
        kinds = [(r, c, w) for r in RATES for w in (1, 2) for c in (1, 2)]
        if cur not in kinds:
            kinds = sorted(kinds + [cur])
        d = res.dialog(self.win, "msacm32", 70)
        p = d.page
        names = {}

        def fill(sel=None):
            names.clear()
            names.update(QUALITY)
            names.update(own)
            p.w[100].remove_all()
            for n in ["[untitled]"] + list(names):
                p.w[100].append_text(n)
            p.w[100].set_active((["[untitled]"] + list(names)).index(sel) if sel else 0)
        p.combo(101, ["PCM"], 0)
        p.combo(102, ["%d.%03d kHz, %d Bit, %s    %d kb/sec" % (r // 1000, r % 1000, w * 8, "Mono" if c == 1 else "Stereo",
                                                             r * c * w // 1024) for r, c, w in kinds])
        p.w[102].set_active(kinds.index(cur))
        fill(next((n for n, f in list(QUALITY.items()) + list(own.items()) if f == cur), None))
        busy = [False]

        def named(c):
            f = names.get(c.get_active_text())
            if f and not busy[0]:
                busy[0] = True
                if f not in kinds:
                    kinds.append(f)
                p.w[102].set_active(kinds.index(f))
                busy[0] = False
            p.w[104].set_sensitive(c.get_active_text() in own)

        def attr(_c):
            if not busy[0]:
                busy[0] = True
                p.w[100].set_active(0)
                busy[0] = False
                p.w[104].set_sensitive(False)

        def store():
            try:
                save_ini("sndrec32", ini)
            except OSError:
                pass

        def save_name():
            q = res.dialog(d, "msacm32", 75)
            q.show_all()
            while q.run() == Gtk.ResponseType.OK:
                n = q.page.text(100).strip().lower()
                if n and not set(n) & set("=:[]%#;"):
                    own[n] = kinds[p.w[102].get_active()]
                    ini["formats"][n] = "%d %d %d" % own[n]
                    store()
                    fill(n)
                    break
                message(q, "Sound Recorder", "An invalid name has been entered.  Enter a different name." if n else
                        "A name cannot be blank.", "warning")
            q.destroy()

        def remove():
            n = p.w[100].get_active_text()
            own.pop(n, None)
            ini.remove_option("formats", n)
            store()
            fill()
        p.w[100].connect("changed", named)
        p.w[102].connect("changed", attr)
        p.click(103, save_name)
        p.click(104, remove)
        p.w[104].set_sensitive(p.w[100].get_active_text() in own)
        p.click(9, lambda: help_topics(d, "sndrec32"))
        d.show_all()
        r = d.run()
        f = kinds[p.w[102].get_active()] if r == Gtk.ResponseType.OK else None
        d.destroy()
        return f

    def audio_props(self):
        import subprocess
        try:
            subprocess.Popen(["paneless-cpl", "sounds"])
        except OSError:
            message(self.win, "Audio Properties", NO_DEVICE, "error")

    # ------------------------------------------------------------ edit / effects
    def changed(self):
        self.dirty = True
        self.pos = min(self.pos, self.length)
        self.update_menus()
        self.da.queue_draw()

    def effect(self, fn, *a):
        self.stop()
        if self.length:
            n = self.length
            fn(*a)
            self.pos = self.pos * self.length // n
            self.changed()

    def give_clip(self, _w, data, _info, _t):
        if self.clip is not None:
            import io
            b = io.BytesIO()
            b.close = lambda: None                       # wave closes what it writes to
            self.clip.write(b)
            data.set(Gdk.Atom.intern(WAVE_ATOM, False), 8, b.getvalue())

    def copy(self):
        if self.length:
            self.clip = self.snd.copy()
            Gtk.selection_owner_set(self.da, Gdk.SELECTION_CLIPBOARD, Gtk.get_current_event_time())
            self.update_menus()

    def get_clip(self):
        """The wave on the clipboard: ours if we still own it, else another program's."""
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        c = cb.wait_for_contents(Gdk.Atom.intern(WAVE_ATOM, False))
        raw = c.get_data() if c else None
        if not raw:
            return None
        fd, tmp = tempfile.mkstemp(suffix=".wav", prefix="sndrec-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
            return Sound.load(tmp)
        except (OSError, NotWave, Unsupported):
            message(self.win, "Sound Recorder", "Sound Recorder cannot paste the contents of the clipboard into this file "
                    "because their formats are incompatible.", "warning")
            return None
        finally:
            os.unlink(tmp)

    def put(self, other, mix):
        """Insert or mix at the current position; an empty sound takes the other one's format."""
        if other is None:
            return
        self.stop()
        if not self.length:
            self.snd.rate, self.snd.ch, self.snd.width = other.format
            self.pos = 0
        if mix:
            self.snd.mix(self.pos, other)
        else:
            self.pos = self.snd.insert(self.pos, other)
        self.changed()

    def paste_insert(self):
        self.put(self.get_clip(), False)

    def paste_mix(self):
        self.put(self.get_clip(), True)

    def insert_file(self):
        fn = self.file_dialog("Insert File")
        if fn:
            self.put(self.read(fn), False)

    def mix_file(self):
        fn = self.file_dialog("Mix With File")
        if fn:
            self.put(self.read(fn), True)

    def ask_delete(self, which):
        return message(self.win, "Sound Recorder", "All data %s the position %.2f seconds will be deleted.  Do you want to "
                       "continue?" % (which, self.pos / self.snd.rate), "warning", ("OK", "Cancel")) == "OK"

    def delete_before(self):
        self.stop()
        if self.pos and self.ask_delete("before"):
            self.snd.delete_before(self.pos)
            self.pos = 0
            self.changed()

    def delete_after(self):
        self.stop()
        if self.pos < self.length and self.ask_delete("after"):
            self.snd.delete_after(self.pos)
            self.changed()

    # ------------------------------------------------------------
    def on_close(self, *_):
        if not self.confirm():
            return True
        Gtk.main_quit()
        return False

    def quit(self):
        if self.confirm():
            Gtk.main_quit()


def decode(fn):
    """A compressed WAVE file as 16-bit samples, through GStreamer into memory (nothing is played), or None."""
    if Gst is None:
        return None
    try:
        pipe = Gst.parse_launch("filesrc name=src ! decodebin ! audioconvert ! audio/x-raw,format=S16LE,layout=interleaved "
                                "! appsink name=sink sync=false")
    except GLib.Error:
        return None
    pipe.get_by_name("src").set_property("location", fn)
    sink = pipe.get_by_name("sink")
    out = None
    pipe.set_state(Gst.State.PLAYING)
    try:
        while True:
            s = sink.emit("try-pull-sample", 5 * Gst.SECOND)
            if s is None:
                break
            c = s.get_caps().get_structure(0)
            if out is None:
                out = Sound(c.get_value("rate"), c.get_value("channels"))
            ok, info = s.get_buffer().map(Gst.MapFlags.READ)
            if ok:
                a = array.array("h", bytes(info.data))
                if sys.byteorder != "little":
                    a.byteswap()
                out.data.extend(a)
                s.get_buffer().unmap(info)
    finally:
        pipe.set_state(Gst.State.NULL)
    if out is not None:
        out.lossy = True
    return out


def main(argv=None):
    """sndrec32 [/play] [/close] [file]"""
    args = list(argv or [])[1:]
    opts = {a.lower() for a in args if a.lower() in ("/play", "/close", "-play", "-close")}
    files = [a for a in args if a.lower() not in opts]
    SoundRecorder(files[0] if files else None, any("play" in o for o in opts), any("close" in o for o in opts))
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
