"""Sound and picture of a call (GStreamer, RTP), the devices, and the levels that the windows show.

The camera runs only while somebody asked for it: use_camera(who, True) ... use_camera(who, False). Pipelines have threads of their own; pictures reach the
window thread as plain bytes, always only the newest one."""
import json
import os
import re
import subprocess
import threading

import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, Gst  # noqa: E402

from . import store  # noqa: E402

Gst.init(None)
SIZES = ((128, 96), (176, 144), (352, 288))                           # small, medium, large, as NetMeeting sends them
LARGEST = (1920, 1200)                                                # of a picture from the other side

# ---------------------------------------------------------------- devices


def pactl(*a, timeout=4):
    try:
        r = subprocess.run(["pactl", *a], capture_output=True, text=True, timeout=timeout, env=dict(os.environ, LC_ALL="C.UTF-8"))
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def devices(kind):
    """[(name, description)] of "sources" (microphones, no monitors) or "sinks\""""
    try:
        return [(d["name"], d.get("description") or d["name"]) for d in json.loads(pactl("-f", "json", "list", kind) or "[]")
                if not d["name"].endswith(".monitor") and not d["name"].startswith("netmeeting_") and d["name"] != "auto_null"]
    except (ValueError, KeyError, TypeError):
        return []


def default(kind):
    return pactl("get-default-" + kind[:-1]).strip()


def volume(kind, name=""):
    """0-100"""
    import re
    m = re.search(r"(\d+)%", pactl("get-%s-volume" % kind[:-1], name or "@DEFAULT_%s@" % kind[:-1].upper()))
    return min(100, int(m[1])) if m else 0


def set_volume(kind, value, name=""):
    subprocess.Popen(["pactl", "set-%s-volume" % kind[:-1], name or "@DEFAULT_%s@" % kind[:-1].upper(), "%d%%" % value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cameras():
    """[(device, name)]: V4L2 devices that can deliver pictures"""
    import fcntl
    import glob
    import struct
    out = []
    for p in sorted(glob.glob("/dev/video*"), key=lambda p: (len(p), p)):
        try:
            fd = os.open(p, os.O_RDWR | os.O_NONBLOCK)
        except OSError:
            continue
        try:
            raw = bytearray(104)
            fcntl.ioctl(fd, 0x80685600, raw)                          # VIDIOC_QUERYCAP
            caps, dev = struct.unpack_from("<II", raw, 84)
            if (dev if caps & 0x80000000 else caps) & 1:              # V4L2_CAP_VIDEO_CAPTURE
                name = raw[16:48].split(b"\0")[0].decode("utf-8", "replace")
                out.append((p, name.split(": ")[0] if name.count(": ") and name.split(": ")[1].startswith(name.split(": ")[0][:8]) else name))
        except OSError:
            pass
        finally:
            os.close(fd)
    return out


# ---------------------------------------------------------------- the size of a picture before it is decoded
def _bits(raw):
    raw = raw.replace(b"\0\0\3", b"\0\0")
    n, pos = int.from_bytes(raw, "big"), [0]
    total = len(raw) * 8

    def u(k):
        if pos[0] + k > total:
            raise ValueError
        pos[0] += k
        return (n >> (total - pos[0])) & ((1 << k) - 1)

    def ue():
        z = 0
        while not u(1):
            z += 1
            if z > 31:
                raise ValueError
        return (1 << z) - 1 + (u(z) if z else 0)
    return u, ue


MOST = 4 << 20                                                          # bytes of one compressed picture


def h264_size(nal):
    """(width, height) that a sequence parameter set (without start code) announces"""
    u, ue = _bits(nal[1:80])
    profile = u(8)
    u(16)
    ue()
    chroma = 1
    if profile in (100, 110, 122, 244, 44, 83, 86, 118, 128):
        chroma = ue()
        if chroma == 3:
            u(1)
        ue(), ue(), u(1)
        if u(1):
            raise ValueError                                            # scaling lists: nobody in a video call sends them
    ue()
    t = ue()
    if t == 0:
        ue()
    elif t == 1:
        u(1), ue(), ue()
        for _ in range(min(ue(), 256)):
            ue()
    ue(), u(1)
    w, h = ue() + 1, ue() + 1
    return w * 16, h * 16 * (2 - u(1))


def too_big(codec, raw):
    """True for a picture that is larger than anything we want to give the decoder, or that cannot be read"""
    try:
        if codec == "vp8":
            if len(raw) >= 10 and not raw[0] & 1:
                w, h = int.from_bytes(raw[6:8], "little") & 0x3FFF, int.from_bytes(raw[8:10], "little") & 0x3FFF
                return not (0 < w <= LARGEST[0] and 0 < h <= LARGEST[1])
            return False
        nals = raw.split(b"\0\0\1")
        if len(nals) > 4000:
            return True
        for nal in nals[1:]:
            if nal and nal[0] & 31 == 7:
                w, h = h264_size(nal)
                if not (0 < w <= LARGEST[0] and 0 < h <= LARGEST[1]):
                    return True
        return False
    except (ValueError, IndexError):
        return True


# ---------------------------------------------------------------- the camera
def formats(device):
    """what the camera offers, as caps"""
    e = Gst.ElementFactory.make("v4l2src")
    e.set_property("device", device)
    try:
        return e.get_static_pad("src").query_caps() if e.set_state(Gst.State.READY) != Gst.StateChangeReturn.FAILURE else Gst.Caps.new_empty()
    finally:
        e.set_state(Gst.State.NULL)


def sizes(device):
    """[(kind, width, height, pictures a second)] the camera offers, the largest first"""
    out, caps = {}, formats(device)

    def numbers(text, field):
        """a number, a list { a, b } or a range [ a, b, step ]"""
        m = re.search(field + r"=\((?:int|fraction)\)(\{[^}]*\}|\[[^\]]*\]|[\d/]+)", text)
        t = [int(x[0]) / int(x[1] or 1) for x in re.findall(r"(\d+)(?:/(\d+))?", m[1])] if m else []
        if m and m[1][0] == "[" and field != "framerate":
            return [x for x in ((320, 640, 1280, 1920) if field == "width" else (240, 480, 720, 1080)) if t[0] <= x <= t[1]]
        return t
    for i in range(caps.get_size()):
        c = caps.get_structure(i)
        k = {"video/x-raw": "raw", "image/jpeg": "jpeg"}.get(c.get_name())
        f = caps.get_features(i)
        if not k or f and "SystemMemory" not in f.to_string():
            continue
        t = c.to_string()
        for w in numbers(t, "width"):
            for h in numbers(t, "height"):
                if 0 < w <= 7680 and 0 < h <= 4320:
                    out[k, int(w), int(h)] = max(out.get((k, int(w), int(h)), 0), min(120, max(numbers(t, "framerate") or [30])))
    return sorted(((k, w, h, round(f)) for (k, w, h), f in out.items()), key=lambda r: (-r[1] * r[2], r[0] != "raw"))


FORMATS = os.path.join(GLib.get_user_config_dir(), "paneless", "camera.json")


def chosen_format(device):
    """what "Video Format" was set to for this camera: (kind, width, height), or None"""
    try:
        with open(FORMATS, encoding="utf-8") as f:
            k, w, h = json.load(f)[next(n for d, n in cameras() if d == device)]
        return (k, int(w), int(h)) if k in ("raw", "jpeg") else None
    except (OSError, ValueError, TypeError, KeyError, StopIteration):
        return None


def choose_format(device, fmt):
    try:
        with open(FORMATS, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    name = next((n for x, n in cameras() if x == device), "")
    d.pop(name, None)
    if fmt:
        d[name] = fmt
    os.makedirs(os.path.dirname(FORMATS), exist_ok=True)
    store.write(FORMATS, json.dumps(d).encode())


def source(device, w, h):
    """The start of a pipeline: plain pictures at 15 a second or more if the camera has them in about this size, else its JPEG ones"""
    have, set_ = formats(device), chosen_format(device)
    if set_:
        c = "%s,width=%d,height=%d" % ({"raw": "video/x-raw", "jpeg": "image/jpeg"}[set_[0]], set_[1], set_[2])
        if have.can_intersect(Gst.Caps.from_string(c)):
            return 'v4l2src name=src device="%s" ! %s%s' % (device, c, " ! jpegdec" if set_[0] == "jpeg" else "")
    for kind, rate in (("video/x-raw", 15), ("image/jpeg", 15), ("video/x-raw", 1), ("image/jpeg", 1)):
        for most in (2, 4, 100):
            c = "%s,width=[%d,%d],height=[%d,%d],framerate=[%d/1,60/1]" % (kind, w, w * most, h, h * most, rate) if most < 100 else "%s,framerate=[%d/1,120/1]" % (kind, rate)
            if have.can_intersect(Gst.Caps.from_string(c)):
                return 'v4l2src name=src device="%s" ! %s%s' % (device, c, " ! jpegdec" if kind == "image/jpeg" else "")
    return 'v4l2src name=src device="%s"' % device


class Camera:
    """device -> I420 pictures of one size; frame(w, h, bytes) is called in the camera's own thread"""

    def __init__(self, device, size, fps, frame, failed, fmt="I420"):
        self.size = size
        self.pipe = Gst.parse_launch(source(device, max(320, size[0]), max(240, size[1])) + (
            " ! videoconvert ! videoscale add-borders=true ! video/x-raw,format=%s,width=%d,height=%d,pixel-aspect-ratio=1/1 ! videorate ! video/x-raw,framerate=%d/1 ! "
            "appsink name=out max-buffers=1 drop=true sync=false emit-signals=true" % ((fmt,) + size + (fps,))))

        def got(sink):
            b = sink.emit("pull-sample").get_buffer()
            frame(size[0], size[1], b.extract_dup(0, b.get_size()))
            return Gst.FlowReturn.OK
        self.pipe.get_by_name("out").connect("new-sample", got)
        self.bus = self.pipe.get_bus()
        self.bus.add_signal_watch()
        self.bus.connect("message::error", lambda _b, m: (print("camera:", m.parse_error()[0].message), failed()))
        self.pipe.set_state(Gst.State.PLAYING)

    def stop(self):
        self.pipe.set_state(Gst.State.NULL)
        self.bus.remove_signal_watch()


def i420_bgrx(w, h, raw):
    """for drawing, in the window thread: GStreamer's converter in one call"""
    s = Gst.Sample.new(Gst.Buffer.new_wrapped(raw), Gst.Caps.from_string("video/x-raw,format=I420,width=%d,height=%d,framerate=1/1" % (w, h)))
    import gi
    gi.require_version("GstVideo", "1.0")
    from gi.repository import GstVideo
    r = GstVideo.video_convert_sample(s, Gst.Caps.from_string("video/x-raw,format=BGRx,width=%d,height=%d" % (w, h)), Gst.SECOND)
    b = r.get_buffer() if not isinstance(r, tuple) else r[0].get_buffer()
    return b.extract_dup(0, b.get_size())


# ---------------------------------------------------------------- a call
ENC = {"opus": "audioresample ! audio/x-raw,rate=48000,channels=1 ! opusenc name=aenc bitrate=%(ab)d audio-type=voice frame-size=20 dtx=true ! rtpopuspay pt=%(pt)d",
       "g722": "audioresample ! audio/x-raw,rate=16000,channels=1 ! avenc_g722 ! rtpg722pay pt=%(pt)d max-ptime=20000000 min-ptime=20000000",
       "pcmu": "audioresample ! audio/x-raw,rate=8000,channels=1 ! mulawenc ! rtppcmupay pt=%(pt)d max-ptime=20000000 min-ptime=20000000",
       "pcma": "audioresample ! audio/x-raw,rate=8000,channels=1 ! alawenc ! rtppcmapay pt=%(pt)d max-ptime=20000000 min-ptime=20000000",
       "h264": "x264enc name=venc tune=zerolatency speed-preset=veryfast key-int-max=60 threads=2 bitrate=%(vb)d ! video/x-h264,profile=constrained-baseline ! rtph264pay pt=%(pt)d config-interval=1 mtu=1200",
       "vp8": "vp8enc name=venc deadline=1 cpu-used=8 keyframe-max-dist=60 end-usage=cbr error-resilient=1 target-bitrate=%(vb)d000 ! rtpvp8pay pt=%(pt)d mtu=1200 picture-id-mode=1"}
DEC = {"opus": ("OPUS,clock-rate=48000", "rtpopusdepay ! opusdec plc=true"), "g722": ("G722,clock-rate=8000", "rtpg722depay ! avdec_g722"),
       "pcmu": ("PCMU,clock-rate=8000", "rtppcmudepay ! mulawdec"), "pcma": ("PCMA,clock-rate=8000", "rtppcmadepay ! alawdec"),
       "h264": ("H264,clock-rate=90000", "rtph264depay name=depay ! video/x-h264,stream-format=byte-stream,alignment=au ! avdec_h264 max-threads=2 output-corrupt=false"),
       "vp8": ("VP8,clock-rate=90000", "rtpvp8depay name=depay ! vp8dec threads=2")}


def gsocket(s):
    g = Gio.Socket.new_from_fd(os.dup(s.fileno()))
    g.set_blocking(False)
    return g


class Media:
    """Everything a call hears and sees. ui (all in the window thread): on_picture("mine" | "theirs", w, h, BGRx bytes or None), on_level(mic, speaker), on_media(text)"""

    def __init__(self, settings, ui):
        self.set, self.ui = settings, ui
        self.cam, self.users, self.cam_dead = None, set(), False
        self.up = self.down = self.vup = self.vdown = None              # pipelines: microphone, speakers, our video, their video
        self.audio = self.video = self.asock = self.vsock = None
        self.mute_mic = self.mute_spk = False
        self.sending = self.receiving = False
        self.new, self.lock, self.want_quality = {}, threading.Lock(), 50
        self.gain, self.floor, self.quiet, self.their_level = 1.0, -60.0, 0, -100.0
        self.echo, self.pts, self.device = "", 0, ("", "")
        self.turn, self.loading = 0, threading.Lock()                   # each call and each end has its own number: a helper that is late sees that it is late
        self.muted = False                                              # the microphone is off because nobody was there, not because somebody clicked

    # -- pictures
    def _picture(self, kind, w, h, raw):
        """any thread: keep the newest, wake the window once"""
        with self.lock:
            first = kind not in self.new
            self.new[kind] = (w, h, raw)
        if first:
            GLib.idle_add(self._show, kind)

    def _show(self, kind):
        with self.lock:
            f = self.new.pop(kind, None)
        if f and (kind == "theirs" and self.vdown or kind == "mine" and self.cam):
            w, h, raw = f
            self.ui.on_picture(kind, w, h, i420_bgrx(w, h, raw) if kind == "mine" else raw)
        return False

    # -- the camera, shared by the preview and the call
    def has_camera(self):
        return bool(self.camera_device())

    def camera_device(self):
        c = cameras()
        return next((d for d, n in c if n == self.set["camera"]), c[0][0] if c else "")

    def use_camera(self, who, on):
        """True when the camera runs"""
        (self.users.add if on else self.users.discard)(who)
        if self.users and not self.cam:
            dev = self.camera_device()
            if not dev:
                self.users.discard(who)
                return False
            self.cam_dead = False
            self.cam = Camera(dev, SIZES[self.set["size"]], 10 if self.set["speed"] < 2 else 15, self._mine, self._camera_failed)
            self.ui.on_camera(True)
        elif not self.users and self.cam:
            self.cam.stop()
            self.cam = None
            self.ui.on_camera(False)
            self.ui.on_picture("mine", 0, 0, None)
        return bool(self.cam)

    def restart_camera(self):
        """other device or size"""
        u = set(self.users)
        if self.cam:
            self.cam.stop()
            self.cam = None
        for w in u:
            self.use_camera(w, True)
        if self.sending:
            self._video_up()

    def _camera_failed(self):
        for w in list(self.users):
            self.use_camera(w, False)
        self.send_video(False)
        self.ui.on_media("camera")

    def _mine(self, w, h, raw):
        self._picture("mine", w, h, raw)
        src = self.vup and self.vup.get_by_name("in")
        if src:
            b = Gst.Buffer.new_wrapped(raw)
            src.emit("push-buffer", b)

    # -- the call
    def bitrates(self):
        s, big = self.set["speed"], self.set["size"]
        ab = (6000, 12000, 24000, 32000)[s]
        vb = ((8, 14, 90, 300), (8, 14, 110, 450), (8, 14, 110, 900))[big][s]
        return ab, max(8, int(vb * (0.5 + self.want_quality / 100)))

    def start(self, asock, audio, vsock, video, quiet=False):
        """quiet: nobody is there (accepted automatically, or the computer is locked), so nothing of this room goes out"""
        self.stop()
        if quiet and not self.mute_mic:
            self.mute_mic = self.muted = True
        self.asock, self.audio, self.vsock, self.video = asock, audio, vsock, video
        for s, t in ((asock, audio), (vsock, video)):
            if s and t:
                s.connect(t[:2])                                        # from now on the kernel drops what comes from anywhere else
        self.gain, self.quiet, self.their_level = 1.0, 0, -100.0
        if asock and audio:
            threading.Thread(target=self._echo_on, args=(self.turn,), daemon=True).start()
        if vsock and video:
            self.receive_video(self.set["recv_video"])
            if self.set["send_video"] and not quiet:
                self.send_video(True)

    def move(self, kind, t):
        s = self.asock if kind == "audio" else self.vsock
        if s:
            s.connect(t[:2])
            p = self.up if kind == "audio" else self.vup
            if p:
                p.get_by_name("net").emit("clear")
                p.get_by_name("net").emit("add", t[0], t[1])

    def _echo_on(self, turn):
        """(helper thread) echo cancelling between the chosen devices, only for the time of the call"""
        with self.loading:                                              # one after the other: a second module of the same name would take the first one's place
            if turn != self.turn:
                return
            mic, spk = self.set["mic"] or default("sources"), self.set["spk"] or default("sinks")
            names = [n for n, _d in devices("sources")]
            mic = mic if mic in names else default("sources")
            got = ""
            if mic in names and self.set["duplex"]:
                clean_echo()
                got = pactl("load-module", "module-echo-cancel", "aec_method=webrtc", "source_name=netmeeting_mic", "sink_name=netmeeting_spk",
                            "source_master=" + mic, "sink_master=" + spk, "rate=48000", "channels=1", timeout=8).strip()
        GLib.idle_add(self._audio_up, turn, got, mic if mic in names else "", spk)

    def _audio_up(self, turn, echo, mic, spk):
        if turn != self.turn or not self.audio:                         # that call is over
            if echo:
                subprocess.Popen(["pactl", "unload-module", echo], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return False
        self.echo, self.device = echo, (mic, spk)
        ip, port, codec, pt = self.audio
        lat = 20000 if self.set["lowlat"] else 100000
        ab, _vb = self.bitrates()
        caps, dec = DEC[codec]
        self.down = self._pipe(
            'udpsrc name=net caps="application/x-rtp,media=audio,payload=%d,encoding-name=%s" ! rtpjitterbuffer latency=%d drop-on-latency=true ! %s ! audioconvert ! audioresample ! '
            'level name=level interval=100000000 ! volume name=vol ! pulsesink name=dev client-name="NetMeeting" buffer-time=%d latency-time=%d'
            % (pt, caps, 60 if self.set["lowlat"] else 150, dec, lat * 4, lat), self.asock)
        self.down.get_by_name("dev").set_property("device", "netmeeting_spk" if echo else spk)
        self.down.get_by_name("vol").set_property("mute", self.mute_spk)
        self.down.set_state(Gst.State.PLAYING)
        if mic:
            self.up = self._pipe(
                'pulsesrc name=dev client-name="NetMeeting" buffer-time=%d latency-time=%d ! audioconvert ! audio/x-raw,channels=1 ! level name=level interval=100000000 ! '
                'volume name=agc ! volume name=vol ! audioconvert ! %s ! udpsink name=net sync=false async=false' % (lat * 4, lat, ENC[codec] % {"ab": ab, "pt": pt}), self.asock)
            self.up.get_by_name("dev").set_property("device", "netmeeting_mic" if echo else mic)
            net = self.up.get_by_name("net")
            net.set_property("host", ip)
            net.set_property("port", port)
            self.up.get_by_name("vol").set_property("mute", self.mute_mic)
            self.up.set_state(Gst.State.PLAYING)
        else:
            self.ui.on_media("nomic")
        return False

    def _pipe(self, text, sock):
        p = Gst.parse_launch(text)
        g = gsocket(sock)
        p.get_by_name("net").set_property("socket", g)
        p.get_by_name("net").set_property("close-socket", False)
        p._sock = g
        bus = p.get_bus()
        bus.add_signal_watch()
        bus.connect("message::element", self._level)
        bus.connect("message::error", self._error)
        return p

    def _end(self, name):
        p = getattr(self, name)
        setattr(self, name, None)
        if p:
            p.get_bus().remove_signal_watch()
            p.set_state(Gst.State.NULL)
            try:
                p._sock.close()
            except GLib.Error:
                pass

    def _error(self, _bus, m):
        text = m.parse_error()[0].message
        print("sound/picture:", m.src.get_name(), text)
        for n in ("up", "down", "vup", "vdown"):
            p = getattr(self, n)
            if p and (m.src is p or m.src.has_as_ancestor(p)):
                if m.src.get_name() == "net":                           # "connection refused": the other side is not there (yet)
                    return
                self._end(n)
                if n in ("up", "down"):
                    self.ui.on_media("busy")

    # -- levels: meters, automatic gain, silence detection, half duplex
    def _level(self, _bus, m):
        s = m.get_structure()
        if not s or s.get_name() != "level":
            return
        try:
            rms, peak = max(s.get_value("rms")), max(s.get_value("peak"))
        except (TypeError, ValueError):
            return
        if self.down and m.src.has_as_ancestor(self.down):
            self.their_level = rms
            self.ui.on_level(None, 0 if self.mute_spk else meter(peak))
            return
        if not self.up or not m.src.has_as_ancestor(self.up):
            return
        self.floor = min(-30.0, rms if rms < self.floor else self.floor + 0.05)
        speech = rms > (max(-60, self.floor + 9) if self.set["silence_auto"] else -65 + self.set["silence"] * 0.55)
        self.quiet = 0 if speech else self.quiet + 1
        closed = self.quiet > 8 or not self.set["duplex"] and self.their_level > -42
        if self.set["agc"] and speech:
            want = min(8.0, max(0.4, self.gain * 10 ** ((-20 - (rms + 20 * _log10(self.gain))) / 20)))
            self.gain += (want - self.gain) * 0.08
        self.up.get_by_name("agc").set_property("volume", self.gain if self.set["agc"] else 1.0)
        self.up.get_by_name("vol").set_property("mute", self.mute_mic or closed)
        if self.set["automix"] and peak > -1.0 and self.set["micvol"] > 20:
            self.ui.on_mic_too_loud()
        self.ui.on_level(0 if self.mute_mic else meter(peak), None)

    def mute(self, mic=None, spk=None):
        if mic is not None:
            self.mute_mic, self.muted = mic, False
            if self.up:
                self.up.get_by_name("vol").set_property("mute", mic)
        if spk is not None:
            self.mute_spk = spk
            if self.down:
                self.down.get_by_name("vol").set_property("mute", spk)

    # -- video of the call
    def send_video(self, on):
        """returns whether it is sent now"""
        self.sending = bool(on and self.vsock and self.video and self.use_camera("call", True))
        if self.sending:
            self._video_up()
        else:
            self._end("vup")
            self.use_camera("call", False)
        return self.sending

    def _video_up(self):
        self._end("vup")
        ip, port, codec, pt = self.video
        _ab, vb = self.bitrates()
        w, h = SIZES[self.set["size"]]
        p = self._pipe("appsrc name=in is-live=true format=time do-timestamp=true max-buffers=2 leaky-type=downstream block=false caps=video/x-raw,format=I420,width=%d,height=%d,framerate=%d/1 ! "
                       "queue max-size-buffers=2 leaky=downstream ! %s ! udpsink name=net sync=false async=false"
                       % (w, h, 10 if self.set["speed"] < 2 else 15, ENC[codec] % {"vb": vb, "pt": pt}), self.vsock)
        p.get_by_name("net").set_property("host", ip)
        p.get_by_name("net").set_property("port", port)
        p.set_state(Gst.State.PLAYING)
        self.vup = p

    def prefer(self, quality):
        """what the other side prefers to receive: faster (0) or better (100)"""
        self.want_quality = max(0, min(100, int(quality)))
        if self.vup:
            self._video_up()

    def keyframe(self):
        if self.vup:
            s = Gst.Structure.new_empty("GstForceKeyUnit")
            s.set_value("all-headers", True)
            self.vup.get_by_name("venc").get_static_pad("src").send_event(Gst.Event.new_custom(Gst.EventType.CUSTOM_UPSTREAM, s))

    def receive_video(self, on):
        self._end("vdown")
        self.receiving = bool(on and self.vsock and self.video)
        if not self.receiving:
            self.ui.on_picture("theirs", 0, 0, None)
            return False
        _ip, _port, codec, pt = self.video
        caps, dec = DEC[codec]
        p = self._pipe('udpsrc name=net buffer-size=524288 caps="application/x-rtp,media=video,payload=%d,encoding-name=%s" ! rtpjitterbuffer latency=80 drop-on-latency=true ! %s ! '
                       "videoconvert ! video/x-raw,format=BGRx ! appsink name=out max-buffers=1 drop=true sync=false emit-signals=true" % (pt, caps, dec), self.vsock)

        def check(_pad, info):
            b = info.get_buffer()
            if b.get_size() > MOST:
                return Gst.PadProbeReturn.DROP
            raw = b.extract_dup(0, b.get_size() if codec == "h264" else min(b.get_size(), 16))    # a size can stand anywhere in an H.264 picture
            return Gst.PadProbeReturn.DROP if too_big(codec, raw) else Gst.PadProbeReturn.OK
        p.get_by_name("depay").get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, check)

        def got(sink):
            s = sink.emit("pull-sample")
            c = s.get_caps().get_structure(0)
            w, h, b = c.get_value("width"), c.get_value("height"), s.get_buffer()
            if 0 < w <= LARGEST[0] and 0 < h <= LARGEST[1]:
                self._picture("theirs", w, h, b.extract_dup(0, b.get_size()))
            return Gst.FlowReturn.OK
        p.get_by_name("out").connect("new-sample", got)
        p.set_state(Gst.State.PLAYING)
        self.vdown = p
        return True

    def stop(self):
        """the end of the call: microphone, camera and speakers are free again"""
        self.turn += 1
        if self.muted:                                                  # the next call is another one
            self.mute_mic = self.muted = False
        for n in ("up", "down", "vup", "vdown"):
            self._end(n)
        self.sending = self.receiving = False
        self.use_camera("call", False)
        if self.echo:
            subprocess.Popen(["pactl", "unload-module", self.echo], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.echo = ""
        self.audio = self.video = self.asock = self.vsock = None
        self.ui.on_picture("theirs", 0, 0, None)
        self.ui.on_level(0, 0)


def _log10(x):
    import math
    return math.log10(max(x, 1e-6))


def meter(db):
    """dB -> 0..100"""
    return max(0, min(100, int((db + 50) * 2)))


def clean_echo():
    """what a crashed NetMeeting may have left behind"""
    for line in pactl("list", "short", "modules").splitlines():
        if "netmeeting_mic" in line:
            pactl("unload-module", line.split()[0])


class Meter:
    """the microphone's level for the Audio Tuning Wizard: nothing is kept"""

    def __init__(self, source, level):
        self.pipe = Gst.parse_launch('pulsesrc name=dev client-name="NetMeeting" ! audioconvert ! level interval=80000000 ! fakesink sync=false')
        if source:
            self.pipe.get_by_name("dev").set_property("device", source)
        self.bus = self.pipe.get_bus()
        self.bus.add_signal_watch()

        def got(_b, m):
            s = m.get_structure()
            if s and s.get_name() == "level":
                level(meter(max(s.get_value("peak"))))
        self.bus.connect("message::element", got)
        self.pipe.set_state(Gst.State.PLAYING)

    def stop(self):
        self.pipe.set_state(Gst.State.NULL)
        self.bus.remove_signal_watch()


class Player:
    """a sound file on the chosen speakers, once or until stopped"""

    def __init__(self, path, sink="", loop=False, ended=None):
        self.pipe = Gst.parse_launch('filesrc name=f ! decodebin ! audioconvert ! audioresample ! pulsesink name=dev client-name="NetMeeting"')
        self.pipe.get_by_name("f").set_property("location", path)
        if sink:
            self.pipe.get_by_name("dev").set_property("device", sink)
        self.bus = self.pipe.get_bus()
        self.bus.add_signal_watch()
        self.failed = False

        def over(_b, m):
            if loop and m.type == Gst.MessageType.EOS:
                self.pipe.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH, 0)
                return
            self.failed = m.type == Gst.MessageType.ERROR
            self.stop()
            if ended:
                ended(self.failed)
        self.bus.connect("message::eos", over)
        self.bus.connect("message::error", over)
        self.pipe.set_state(Gst.State.PLAYING)

    def stop(self):
        if self.pipe:
            self.pipe.set_state(Gst.State.NULL)
            self.bus.remove_signal_watch()
            self.pipe = None
