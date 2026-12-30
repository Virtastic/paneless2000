"""Volume Control (sndvol32.exe) for PANELESS: the original Windows 2000 window and dialogs over the real sound server.

Playback: "Volume Control" is the output device itself, "Wave" is what the programs are playing on it right now (it is greyed
while nothing plays, because then there is nothing it could move), and every playing program can have its own column
(Options > Properties). Recording: one column per input device; "Select" makes it the one programs record from.
Everything is read from and written to PipeWire/PulseAudio (pulse.py), and follows changes made elsewhere at once.
  sndvol32 [/r] [/p] [/t]     /r recording   /p Properties first   /t the little volume box of the taskbar
"""
import json
import os
import subprocess
import sys

from .common import (Gtk, Gdk, GLib, FACE, HILIGHT, SHADOW, MenuBuilder, about, config_dir, draw_text, fill, help_topics,
                     install_css, message, thin_sunken)
import paneless_a11y as a11y
from .pulse import INVALID, Pulse
from .res import dialog, w2kdlg
from .trackbar import Trackbar
from gi.repository import Gio

# "MS Shell Dlg" of a plain (not DS_SHELLFONT) template is MS Sans Serif on Windows 2000, not Tahoma: measured on the real window
CSS = b'''.w2k-mssans, .w2k-mssans * { font-family: "PANELESS MS Shell Dlg", "Tahoma"; font-size: 8pt; }
.w2k-mssans checkbutton label { padding-left: 3px; }
treeview.w2k-lines, .w2k-lines { -GtkTreeView-vertical-separator: 0; }'''
ICON = "multimedia-volume-control"
PITCH, PANE_H = 90, 225                                   # one column = 60 DLU; the pane above the status bar
# programs that carry a Windows 2000 name here
NAMES = {"firefox": "Internet Explorer", "firefox-bin": "Internet Explorer", "thunderbird": "Outlook Express",
         "thunderbird-bin": "Outlook Express", "parole": "Media Player", "paneless-mplayer2": "Media Player",
         "paneless-sndrec32": "Sound Recorder", "cdplayer": "CD Player"}


def S(n, default=""):
    return w2kdlg().S("sndvol32", n, default)


class Group:
    """A column's lines: one device, or several streams that move together and keep their proportions."""

    def __init__(self, key, title, lines, tip="", master=False, select=False):
        self.key, self.title, self.lines, self.tip, self.master, self.select = key, title, lines, tip, master, select

    @property
    def live(self):
        return [ln for ln in self.lines if ln.writable]


def program(ln):
    b = os.path.basename(ln.binary or "")
    if (ln.app or b).startswith(("speech-dispatcher", "sd_")):
        return "Speech"
    if b.startswith("python") and ln.app:
        b = ln.app
    return NAMES.get(b.lower()) or NAMES.get(ln.app.lower()) or ln.app or b or ln.media or "Program"


def short(name):
    return name.replace("Microphone", "Mic") if len(name) > 13 else name


class Model:
    """The sound server's lists as Win2K mixer devices, destinations and lines."""

    def __init__(self, pulse):
        self.p = pulse

    @staticmethod
    def key(ln):
        return "card%d" % ln.card if ln.card != INVALID else ln.name

    def devices(self):
        """[(key, name, sinks, sources)]; a device is a sound card, or a device without one (network, Bluetooth, virtual)."""
        out = {}
        for ln in list(self.p.sinks.values()) + list(self.p.sources.values()):
            if ln.name == "auto_null" or ln.name == "auto_null.monitor":        # the server's stand-in for "no sound card"
                continue
            k = self.key(ln)
            if ln.kind == "source" and ln.monitor:
                own = [s for s in self.p.sinks.values() if s.name == ln.monitor_name]
                k = self.key(own[0]) if own else k
            d = out.setdefault(k, [k, "", [], []])
            d[2 if ln.kind == "sink" else 3].append(ln)
        for d in out.values():
            d[2].sort(key=lambda s: (s.name != self.p.default_sink, s.name))
            d[3].sort(key=lambda s: (s.monitor, s.index))             # not by "default": the columns must stay where they are
            d[1] = (d[2] or [s for s in d[3] if not s.monitor] or d[3])[0].description
        return sorted(out.values(), key=lambda d: not d[2])

    def device(self, key, recording):
        """The chosen device, or the one the system uses now."""
        ds = self.devices()
        usable = [d for d in ds if (d[3] if recording else d[2])]
        for d in usable:
            if d[0] == key:
                return d
        want = self.p.default_source if recording else self.p.default_sink
        for d in usable:
            if any(ln.name == want for ln in (d[3] if recording else d[2])):
                return d
        return usable[0] if usable else None

    def groups(self, dev, recording, sink_name=None):
        if not dev:
            return []
        if recording:
            out = []
            for ln in dev[3]:
                if ln.monitor:
                    out.append(Group("mon:" + ln.name, "Stereo Mix", [ln], "What the speakers play (" + ln.description + ")", select=True))
                else:
                    n = ln.port or ln.description or S(217)
                    out.append(Group("src:" + ln.name, short(n), [ln], n, select=True))
            return out
        sink = next((s for s in dev[2] if s.name == sink_name), dev[2][0])
        streams = [i for i in self.p.inputs.values() if i.sink == sink.index and "dummy" not in (i.app or "")]
        out = [Group("master", S(203), [sink], master=True),
               Group("wave", "Wave", streams, "" if streams else "No program is playing sound.")]
        by = {}
        for i in streams:
            by.setdefault(program(i), []).append(i)
        for n in sorted(by):
            out.append(Group("app:" + n, n, by[n], n))
        return out


def rule(_w, cr):
    fill(cr, 0, 0, 71, 1, SHADOW)
    fill(cr, 71, 0, 1, 1, HILIGHT)
    fill(cr, 0, 1, 72, 1, HILIGHT)


class Column:
    """One channel strip from the original dialog template (101 with "Mute all", 102 with "Mute" or "Select")."""

    def __init__(self, win, g):
        self.win, self.g, self.lock, self.hold, self.ratio, self.pending = win, g, False, 0, {}, None
        m = w2kdlg()
        self.vol = Trackbar(True, 6)
        self.bal = Trackbar(False, 2, page=0.25, line=0.05)
        page = self.page = m.DlgPage("sndvol32", 101 if g.master else 102, skip=(1005, 1022, 1023),
                                     custom={1001: lambda c: self.vol, 1002: lambda c: self.bal})
        page.get_style_context().add_class("w2k-mssans")
        page.move_ctrl(1000, x=page.outer[1000]._w2k_rect[0] - 2)         # GTK puts 2 px before the square
        for w in page.get_children():
            if getattr(w, "kind", "") == "horz":            # the etched rule: 72 x 2
                w._w2k_rect = w._w2k_rect[:2] + (72, 2)
                w.disconnect_by_func(w.draw)
                w.connect("draw", rule)
        page.move_ctrl(1002, h=28)
        import cplbase
        speakers = [w for w in page.get_children() if isinstance(w, Gtk.Image)]
        sf = cplbase.scale_factor()
        for w, n in zip(speakers, (301, 302)):              # 32 x 32 icons drawn from the corner of an 8 x 8 DLU box
            cut = 3 if n == 302 and not g.master else 0     # there the balance slider's window covers the first 3 pixels
            pb = cplbase.pixbuf("sndvol32-%d-32" % n, "ico", sf).new_subpixbuf(cut * sf, 0, (32 - cut) * sf, 32 * sf)
            w.set_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, sf, None))
            w.set_halign(Gtk.Align.START)
            w.set_valign(Gtk.Align.START)
            w._w2k_rect = (w._w2k_rect[0] + cut, w._w2k_rect[1], 32 - cut, 32)
        self.name, self.mute = page.w[1004], page.w[1000]
        self.name.set_text(g.title)
        self.name.set_ellipsize(3)
        if g.select:
            self.mute.set_label(m.mnemonic(S(230)))
        for w, n in ((self.vol, "%s volume"), (self.bal, "%s balance")):
            a = w.get_accessible()
            if a:
                a.set_name(n % g.title)
        self.vol.connect("moved", self.user)
        self.bal.connect("moved", self.user)
        self.mute.connect("toggled", self.toggled)
        self.load(g)

    def load(self, g):
        """Show what the sound server says, except while the user is holding a slider."""
        self.g = g
        live = g.live
        for w in (self.vol, self.mute):
            w.set_sensitive(bool(live))
        self.bal.set_sensitive(any(ln.can_balance for ln in live))
        self.name.set_tooltip_text(g.tip or None)
        self.vol.set_tooltip_text(g.tip if not live else None)
        self.lock = True
        if g.select:
            self.mute.set_active(any(ln.name == self.win.pulse.default_source for ln in g.lines))
        else:
            self.mute.set_active(bool(g.lines) and all(ln.mute for ln in g.lines))
        self.lock = False
        if self.busy():
            return
        top = max([ln.volume for ln in live] or [0.0])
        self.vol.set_value(top / 100.0)
        self.ratio = {ln.index: ln.volume / top for ln in live} if top > 0.05 else {}
        if top > 0.05 or not live:                          # at 0 the balance cannot be read back: keep what is shown
            b = next((ln.balance for ln in live if ln.can_balance and abs(ln.volume - top) < 0.01), 0.0)
            self.bal.set_value((b + 1) / 2)

    def busy(self):
        return self.vol.drag is not None or self.bal.drag is not None or bool(self.hold)

    def user(self, *_):
        """A slider moved: send it, at most every 20 ms while dragging, and always the last position."""
        if self.pending is None:
            self.pending = GLib.timeout_add(20, self.send)
        if self.hold:
            GLib.source_remove(self.hold)
        self.hold = GLib.timeout_add(300, self.settle)

    def send(self):
        self.pending = None
        v, b = self.vol.value * 100.0, self.bal.value * 2 - 1
        if abs(b) < 0.03:
            b = 0.0
        for ln in self.g.live:
            self.win.pulse.set_volume(ln, v * self.ratio.get(ln.index, 1.0), b)
        return False

    def settle(self):
        self.hold = 0
        if self.vol.drag is not None or self.bal.drag is not None:
            self.hold = GLib.timeout_add(300, self.settle)
        else:
            self.win.pulse.refresh("sinks", "sources", "inputs")
        return False

    def toggled(self, b):
        if self.lock:
            return
        if self.g.select:
            if b.get_active():
                self.win.pulse.set_default(self.g.lines[0])
            else:                                           # one line is always selected
                self.lock = True
                b.set_active(True)
                self.lock = False
            return
        for ln in self.g.lines:
            self.win.pulse.set_mute(ln, b.get_active())

    def stop(self):
        for t in (self.pending, self.hold):
            if t:
                GLib.source_remove(t)
        self.pending, self.hold = None, 0


class Pane(Gtk.Fixed):
    """The strips side by side with Windows' rules between them."""

    def __init__(self):
        super().__init__()
        self.n = 1
        self.connect("draw", self._draw)

    def do_get_preferred_width(self):
        return max(1, self.n) * PITCH, max(1, self.n) * PITCH

    def do_get_preferred_height(self):
        return PANE_H, PANE_H

    def _draw(self, w, cr):
        W = self.get_allocated_width()
        fill(cr, 0, 0, W, PANE_H, FACE)
        fill(cr, 0, 0, W, 1, SHADOW)
        fill(cr, 0, 1, W, 1, HILIGHT)
        for i in range(self.n - 1):                         # after the first strip the rule is taller (template 101: 148 DLU)
            y = 2 if i == 0 else 7
            h = PANE_H - y if i == 0 else 218
            fill(cr, i * PITCH + 92, y, 1, h, SHADOW)
            fill(cr, i * PITCH + 93, y, 1, h, HILIGHT)
        return False


class Mixer(Gtk.ApplicationWindow):
    def __init__(self, app, recording=False):
        super().__init__(application=app, title=S(203))
        install_css(CSS)
        self.set_icon_name(ICON)
        self.set_wmclass("sndvol32", "Volume Control")
        self.set_resizable(False)
        self.state = self.load_state()
        self.recording, self.dev_key, self.sink_name = recording, None, None
        self.columns, self.keys, self.dead = [], None, 0
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(box)
        self.mb = MenuBuilder(self)
        bar = self.mb.build([
            ("O_ptions", [("P_roperties", None, self.properties), ("_Advanced Controls", None, None), "-",
                          ("E_xit", None, self.destroy)]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self, "sndvol32")), "-",
                       ("_About Volume Control", None, lambda: about(self, S(203), ICON))])])
        box.pack_start(bar, False, False, 0)
        self.pane = Pane()
        box.pack_start(self.pane, False, False, 0)
        self.status = Gtk.DrawingArea()
        self.status.set_size_request(-1, 20)
        self.status.connect("draw", self.draw_status)
        self.status_text = ""
        a11y.text(self.status, lambda: self.status_text)
        box.pack_start(self.status, False, False, 0)
        self.connect("key-press-event", self.key)
        self.connect("destroy", self.closed)
        x, y = self.state.get("pos", (None, None))
        if x is not None:
            self.move(x, y)
        self.pulse = Pulse(self.refresh, S(203))
        self.model = Model(self.pulse)
        self.wait = GLib.timeout_add(4000, self.no_device)

    # -- settings
    @staticmethod
    def path():
        return os.path.join(config_dir("sndvol32"), "sndvol32.json")

    def load_state(self):
        try:
            with open(self.path(), encoding="utf-8") as f:
                s = json.load(f)
            return s if isinstance(s, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_state(self):
        try:
            with open(self.path(), "w", encoding="utf-8") as f:
                json.dump(self.state, f)
        except OSError:
            pass

    def shown(self, g):
        """Volume Control, Wave and the inputs are shown; single programs and the speaker mix only when ticked."""
        return self.state.get("show", {}).get(g.key, not g.key.startswith(("app:", "mon:")))

    # -- window
    def draw_status(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, 20, FACE)
        thin_sunken(cr, 0, 2, W, 18)
        draw_text(cr, w, self.status_text, 2, 4)
        return True

    def key(self, w, ev):
        if ev.keyval == Gdk.KEY_F1:
            help_topics(self, "sndvol32")
            return True
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def closed(self, *_):
        if self.wait:
            GLib.source_remove(self.wait)
            self.wait = 0
        for c in self.columns:
            c.stop()
        self.pulse.close()

    def do_configure_event(self, ev):
        r = Gtk.ApplicationWindow.do_configure_event(self, ev)
        if self.get_visible():
            self.state["pos"] = list(self.get_position())
        return r

    def do_delete_event(self, ev):
        self.save_state()
        return False

    def no_device(self):
        """Nothing to control after a few seconds: say it as sndvol32 does, and end."""
        self.wait = 0
        if self.columns:
            return False
        message(self if self.get_visible() else None, S(203), S(227), "error")
        self.destroy()
        return False

    def refresh(self):
        """The sound server changed something (or answered for the first time)."""
        dev = self.model.device(self.dev_key, self.recording)
        if not dev:
            for c in self.columns:
                c.page.set_sensitive(False)
            if self.pulse.ready and not self.wait:
                self.wait = GLib.timeout_add(4000, self.no_device)
            self.dead = 1
            return
        groups = [g for g in self.model.groups(dev, self.recording, self.sink_name) if self.shown(g)]
        groups = groups or self.model.groups(dev, self.recording, self.sink_name)[:1]
        self.status_text = dev[1]
        self.status.queue_draw()
        keys = (self.recording, dev[0], [(g.key, g.title) for g in groups])
        if keys != self.keys:
            self.build(groups)
            self.keys = keys
        else:
            for c, g in zip(self.columns, groups):
                if self.dead:
                    c.page.set_sensitive(True)
                c.load(g)
        self.dead = 0
        if self.wait:
            GLib.source_remove(self.wait)
            self.wait = 0
        if not self.get_visible():
            self.set_title("Recording Control" if self.recording else S(203))
            self.show_all()
            self.present_with_time(Gtk.get_current_event_time())
            if self.columns:
                self.columns[0].vol.grab_focus()
            self.set_focus_visible(False)

    def build(self, groups):
        old = {c.g.key: c for c in self.columns}
        had = next((c.g.key for c in self.columns if self.get_focus() in (c.vol, c.bal, c.mute)), None)
        self.columns = []
        for i, g in enumerate(groups):
            c = old.pop(g.key, None)
            if c and c.g.title == g.title:
                self.pane.move(c.page, i * PITCH, 0)
                c.page.set_sensitive(True)
                c.load(g)
            else:
                c = Column(self, g)
                c.page.show_all()
                self.pane.put(c.page, i * PITCH, 0)
            self.columns.append(c)
        for c in old.values():
            c.stop()
            c.page.destroy()
        self.pane.n = len(self.columns)
        self.pane.queue_resize()
        self.set_title("Recording Control" if self.recording else S(203))
        self.resize(1, 1)
        for c in self.columns:
            if c.g.key == had:
                c.vol.grab_focus()

    # -- Options > Properties
    def properties(self):
        Properties(self).run()


class Properties:
    def __init__(self, win):
        self.win = win
        self.show = dict(win.state.get("show", {}))
        self.d = dialog(win, "sndvol32", 107, custom={1017: self.make_list})
        p = self.p = self.d.page
        p.get_style_context().add_class("w2k-mssans")
        self.devs = win.model.devices()
        cur = win.model.device(win.dev_key, win.recording)
        # names may repeat (two equal sound cards), so the list goes by position
        self.lock = True
        p.combo(1012, [(str(i), d[1]) for i, d in enumerate(self.devs)], str(next((i for i, d in enumerate(self.devs) if cur and d[0] == cur[0]), 0)))
        p.w[1014 if win.recording else 1013].set_active(True)
        self.sink = win.sink_name
        self.lock = False
        p.w[1012].connect("changed", lambda *_: self.fill(True))
        for i in (1013, 1014, 1015):
            p.w[i].connect("toggled", lambda b: b.get_active() and self.fill(False))
        p.w[1016].connect("changed", lambda *_: self.fill(False))
        p.w[1012].grab_focus()
        self.fill(True)

    def make_list(self, c):
        self.store = Gtk.ListStore(bool, str, str)
        tv = self.tv = Gtk.TreeView(model=self.store)
        tv.get_style_context().add_class("w2k-lines")
        tv.set_headers_visible(False)
        tv.set_enable_search(False)
        col = Gtk.TreeViewColumn()
        t, n = Gtk.CellRendererToggle(), Gtk.CellRendererText()
        t.connect("toggled", lambda r, path: self.tick(path))
        t.set_padding(2, 0)
        t.set_fixed_size(17, 17)                              # rows as tall as in Windows' list view
        n.set_padding(2, 0)
        n.set_fixed_height_from_font(1)
        col.pack_start(t, False)
        col.pack_start(n, True)
        col.add_attribute(t, "active", 0)
        col.add_attribute(n, "text", 1)
        tv.append_column(col)
        tv.connect("key-press-event", self.space)
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        return sw

    def space(self, tv, ev):
        if ev.keyval == Gdk.KEY_space:
            path = tv.get_cursor()[0]
            if path:
                self.tick(path)
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.p.w[1].get_sensitive():
            self.d.response(Gtk.ResponseType.OK)              # GTK would "activate" the row instead of pressing OK
            return True
        return False

    def tick(self, path):
        row = self.store[path]
        row[0] = not row[0]
        self.show[row[2]] = row[0]
        self.p.w[1].set_sensitive(any(r[0] for r in self.store))      # a window without columns makes no sense

    def dev(self):
        i = self.p.w[1012].get_active_id()
        return self.devs[int(i)] if i is not None and int(i) < len(self.devs) else None

    def fill(self, newdev):
        """Playback / Recording / Other as this device has them, and the lines of the chosen one."""
        if self.lock:
            return
        self.lock = True
        p, d = self.p, self.dev()
        play, rec, other = p.w[1013], p.w[1014], p.w[1015]
        sinks, sources = (d[2], d[3]) if d else ([], [])
        play.set_sensitive(bool(sinks))
        rec.set_sensitive(bool(sources))
        other.set_sensitive(len(sinks) > 1)                          # further outputs of the same card (HDMI, headphones)
        if newdev:
            p.combo(1016, [(s.name, s.port or s.description) for s in sinks[1:]], self.sink if self.sink else None)
            if len(sinks) > 1 and p.w[1016].get_active() < 0:
                p.w[1016].set_active(0)
        if play.get_active() and not sinks:
            rec.set_active(True)
        elif rec.get_active() and not sources:
            play.set_active(True)
        if other.get_active() and len(sinks) < 2:
            play.set_active(True)
        p.sensitive(1016, other.get_active())
        self.store.clear()
        if d:
            old = self.win.state.get("show", {})
            self.win.state["show"] = self.show                       # shown() with this dialog's ticks
            for g in self.win.model.groups(d, rec.get_active(), self.other()):
                self.store.append([self.win.shown(g), g.title if not g.key.startswith("src:") else g.tip, g.key])
            self.win.state["show"] = old
        p.w[1].set_sensitive(any(r[0] for r in self.store))
        self.lock = False

    def other(self):
        return self.p.w[1016].get_active_id() if self.p.w[1015].get_active() else None

    def run(self):
        w = self.win
        self.d.show_all()
        if self.d.run() == Gtk.ResponseType.OK:
            d = self.dev()
            w.recording, w.sink_name = self.p.w[1014].get_active(), self.other()
            # the device the system uses now is followed (plugging in headphones changes it); any other one stays
            now = w.model.device(None, w.recording)
            w.dev_key = None if not d or (now and now[0] == d[0]) else d[0]
            w.state["show"] = self.show
            w.save_state()
            w.keys = None
            w.refresh()
        self.d.destroy()


class App(Gtk.Application):
    """One window for playing and one for recording (Windows starts a second copy); asking again brings it to the front."""

    def __init__(self):
        super().__init__(application_id="org.paneless.sndvol32", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def do_command_line(self, cl):
        a = [x.lower().replace("-", "/", 1) for x in cl.get_arguments()[1:]]
        rec = "/r" in a
        win = next((w for w in self.get_windows() if isinstance(w, Mixer) and w.recording == rec), None)
        if win and win.get_visible():
            win.present_with_time(Gdk.CURRENT_TIME)
        elif not win:
            win = Mixer(self, rec)
        if "/p" in a:
            def later():
                if win.get_visible():
                    win.properties()
                return not win.get_visible() and win in self.get_windows()
            GLib.timeout_add(50, later)
        return 0


def main(argv):
    if any(a.lower() in ("/t", "-t") for a in argv[1:]):       # the taskbar's volume box lives in paneless-tray
        os.execvp("paneless-tray", ["paneless-tray", "--volume"])
    GLib.set_prgname("sndvol32")
    return App().run(argv)
