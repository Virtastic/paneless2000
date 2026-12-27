#!/usr/bin/python3
"""media1.py: findings 11 (size of an H.264 picture) and 14 (one microphone pipeline). No real device is opened: source and sink are replaced"""
from base import *
from nm import media
from gi.repository import Gst, GLib, GObject
import random
# ---- 11
def ue(v): v += 1; b = bin(v)[2:]; return "0" * (len(b) - 1) + b
def sps(w, h):
    bits = ue(0) + ue(0) + ue(0) + ue(0) + ue(1) + "0" + ue(w // 16 - 1) + ue(h // 16 - 1) + "1" + "1" + "0" + "0" + "1"; bits += "0" * (-len(bits) % 8)
    return b"\x67" + bytes([66, 0xC0, 51]) + int(bits, 2).to_bytes(len(bits) // 8, "big")
sc = b"\0\0\0\1"; sei = sc + b"\x06\x05" + b"\xff" * 19 + b"\x82" + b"\x55" * (19 * 255 + 0x82) + b"\x80"
def probe(raw):
    """the real path of a picture: through the check in receive_video, up to the decoder"""
    got = []; m = media.Media.__new__(media.Media); m.vsock = m.video = 1; m.video = (0, 0, "h264", 96); m._end = lambda n: None; m.ui = None; m._picture = lambda *a: None
    def pipe(_text, _sock):
        p = Gst.parse_launch("appsrc name=in caps=video/x-h264,stream-format=byte-stream,alignment=au ! identity name=depay ! fakesink name=end sync=false signal-handoffs=true appsink name=out async=false"); p.get_by_name("end").connect("handoff", lambda *_: got.append(1)); return p
    m._pipe = pipe; m.receive_video(True); s = m.vdown.get_by_name("in"); s.emit("push-buffer", Gst.Buffer.new_wrapped(raw)); s.emit("end-of-stream"); time.sleep(.3); m.vdown.set_state(Gst.State.NULL); return bool(got)
ok("11 a normal picture reaches the decoder", probe(sc + sps(1280, 720) + sc + b"\x65" + b"\x11" * 3000)); ok("11 a giant one does not", not probe(sc + sps(8192, 8192)))
ok("11 not either with 5000 bytes of something else before it", not probe(sei + sc + sps(8192, 8192))); ok("11 nor as the second of two sizes", not probe(sc + sps(352, 288) + sei * 3 + sc + sps(8192, 8192)))
ok("11 a picture of 5 MB is dropped", not probe(sc + sps(352, 288) + sc + b"\x65" + b"\x11" * (5 << 20))); t = time.time(); r = media.too_big("h264", b"\0\0\1\x09" * 900000); ok("11 a million tiny parts are refused fast", r and time.time() - t < .5, "%.2f s" % (time.time() - t))
for i in range(20000): media.too_big("h264", b"\0\0\1\x67" + random.randbytes(random.randrange(40)))
# ---- 14
real = Gst.parse_launch
def fake(t):
    t = t.replace('pulsesrc name=dev client-name="NetMeeting"', "audiotestsrc is-live=true name=dev0 ! identity name=dev"); t = re.sub(r"dev0 ! identity name=dev buffer-time=\d+ latency-time=\d+", "dev0 ! identity name=dev", t)
    t = re.sub(r'pulsesink name=dev client-name="NetMeeting" buffer-time=\d+ latency-time=\d+', "fakesink name=dev", t); assert "pulse" not in t; return real(t)
class G:
    parse_launch = staticmethod(fake)
    def __getattr__(s, n): return getattr(Gst, n)
media.Gst = G(); _sp = GObject.Object.set_property; Gst.Element.set_property = lambda s, k, v: None if k == "device" else _sp(s, k, v); MIC, MODS = [], {}
class M(media.Media):
    def _pipe(self, text, sock):
        p = super()._pipe(text, sock)
        if text.startswith("pulsesrc"):
            i = len(MIC); MIC.append(0)
            def cb(_pad, _info): MIC[i] += 1; return Gst.PadProbeReturn.OK
            p.get_by_name("dev").get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, cb)
        return p
def pactl(*a, timeout=4):
    if a[0] == "load-module": time.sleep(1.2); n = str(70 + len(MODS)); MODS[n] = 1; return n
    return ""
def popen(c, **k): MODS.pop(c[-1], None)
media.cameras = lambda: []; media.pactl = pactl; media.default = lambda k: "mic0"; media.devices = lambda k: [("mic0", "m")]; media.clean_echo = lambda: None; media.subprocess = type("X", (), {"Popen": staticmethod(popen), "DEVNULL": None})
class Ui:
    def __getattr__(s, n): return lambda *a: None
st = store.Settings(); st["agc"] = False; m = M(st, Ui())
def loop(t): l = GLib.MainLoop(); GLib.timeout_add(int(t * 1000), l.quit); l.run()
peer = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); peer.bind(("127.0.0.66", 0)); peer.settimeout(.2); at = ("127.0.0.66", peer.getsockname()[1], "pcmu", 0)
def so(): s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.2", 0)); s.setblocking(False); return s
m.start(so(), at, None, None); loop(.3); m.stop(); loop(.3); m.start(so(), at, None, None); loop(4)
ok("14 hang up and call at once: one microphone pipeline, and it runs", len(MIC) == 1 and MIC[0] > 10, MIC); ok("14 one echo module", len(MODS) == 1, MODS); m.stop(); loop(.5); n = list(MIC); loop(1); ok("14 after the end nothing records", MIC == n and not MODS, (MIC, MODS))
done()
