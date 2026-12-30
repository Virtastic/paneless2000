"""Plays one track of an audio CD through GStreamer (cdparanoiasrc, else cdiocddasrc) into the sound server. The volume is that of
this program's own stream: 0-100 %, never more, and the sound card's controls are never touched."""
import gi
gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst  # noqa: E402

FRAME = Gst.SECOND // 75


def disc_source(dev, track):
    """The element that reads a track: Red Book audio straight from the drive, without the slow re-reading of scratched discs."""
    for name in ("cdparanoiasrc", "cdiocddasrc"):
        e = Gst.ElementFactory.make(name, None)
        if e is not None:
            e.set_property("device", dev)
            e.set_property("track", track)
            if name == "cdparanoiasrc":
                e.set_property("paranoia-mode", 0)
            return e
    return None


class Engine:
    def __init__(self, ended, failed, volume_changed):
        Gst.init(None)
        self.ended, self.failed, self.volume_changed = ended, failed, volume_changed
        self.pipe = self.sink = None
        self.vol, self.mute, self.start = 1.0, False, 0
        self.source = disc_source

    def load(self, dev, track, pos=0, play=True):
        self.stop()
        src = self.source(dev, track)
        if src is None:
            self.failed("no reader")
            return False
        self.pipe = Gst.Pipeline.new("cdplayer")
        conv, res = Gst.ElementFactory.make("audioconvert"), Gst.ElementFactory.make("audioresample")
        q = Gst.ElementFactory.make("queue")
        q.set_property("max-size-time", 2 * Gst.SECOND)
        self.sink = Gst.ElementFactory.make("pulsesink") or Gst.ElementFactory.make("autoaudiosink")
        if self.sink.find_property("client-name"):
            self.sink.set_property("client-name", "CD Player")
            self.sink.set_property("stream-properties", Gst.Structure.from_string("p,media.role=music,media.name=(string)\"CD Player\"")[0])
        for e in (src, q, conv, res, self.sink):
            self.pipe.add(e)
        src.link(q); q.link(conv); conv.link(res); res.link(self.sink)
        self.apply()
        if self.sink.find_property("volume"):
            self.sink.connect("notify::volume", lambda *_: GLib.idle_add(self._vol))
            self.sink.connect("notify::mute", lambda *_: GLib.idle_add(self._vol))
        bus = self.pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._msg, self.pipe)
        self._seek = pos if pos else None
        self.want = Gst.State.PLAYING if play else Gst.State.PAUSED
        self.pipe.set_state(Gst.State.PAUSED)
        return True

    def _msg(self, _bus, m, pipe):
        if pipe is not self.pipe:
            return
        if m.type == Gst.MessageType.EOS:
            self.ended()
        elif m.type == Gst.MessageType.ERROR:
            err, dbg = m.parse_error()
            self.stop()
            self.failed(err.message)
        elif m.type == Gst.MessageType.ASYNC_DONE:
            if self._seek is not None:
                p, self._seek = self._seek, None
                self.seek(p)
            elif self.pipe.get_state(0)[1] != self.want:
                self.pipe.set_state(self.want)
                self.apply()

    def _vol(self):
        """The volume was moved elsewhere (Volume Control's column for this program): follow it."""
        if self.sink is None or self.want != Gst.State.PLAYING:
            return False
        v, m = self.sink.get_property("volume") ** (1 / 3), self.sink.get_property("mute")
        if abs(min(v, 1.0) - self.vol) > 0.004 or m != self.mute:
            self.vol, self.mute = min(v, 1.0), m
            self.volume_changed()
        return False

    def apply(self):
        if self.sink is not None and self.sink.find_property("volume"):
            self.sink.set_property("volume", min(1.0, max(0.0, self.vol)) ** 3)      # the sound server's cubic scale, as in Volume Control
            self.sink.set_property("mute", self.mute)

    def set_volume(self, v, mute=None):
        self.vol = min(1.0, max(0.0, v))
        if mute is not None:
            self.mute = mute
        self.apply()

    def pause(self, on):
        if self.pipe is not None:
            self.want = Gst.State.PAUSED if on else Gst.State.PLAYING
            self.pipe.set_state(self.want)

    def position(self):
        """Seconds into the track."""
        if self.pipe is None:
            return 0.0
        if self._seek is not None:
            return self._seek
        ok, p = self.pipe.query_position(Gst.Format.TIME)
        return p / Gst.SECOND if ok and p >= 0 else 0.0

    def seek(self, seconds):
        if self.pipe is not None:
            self.pipe.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH, int(max(0, seconds) * Gst.SECOND))

    def stop(self):
        if self.pipe is not None:
            p, self.pipe, self.sink = self.pipe, None, None
            p.get_bus().remove_signal_watch()
            p.set_state(Gst.State.NULL)
