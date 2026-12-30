#!/usr/bin/python3
"""media.py: two Media objects in one program talk to each other over 127.0.0.1, with every codec; camera = v4l2loopback fed by a test picture"""
import os, socket, sys, time
sys.path.insert(0, "/usr/lib/paneless-accessories")
import importlib.util
base = "/usr/lib/paneless-accessories/w2k/nm"
spec = importlib.util.spec_from_file_location("nm", base + "/__init__.py", submodule_search_locations=[base]); nm = importlib.util.module_from_spec(spec); sys.modules["nm"] = nm; spec.loader.exec_module(nm)
from nm import media, store
from gi.repository import GLib
bad = 0
def ok(w, v, more=""):
    global bad; bad += not v; print("PASS" if v else "FAIL", w, more, flush=True)
class Ui:
    def __init__(s): s.pics, s.lv, s.cam, s.msg = {}, {}, [], []
    def on_picture(s, k, w, h, raw): s.pics[k] = (w, h, len(raw)) if raw else None; s.pics[k + "n"] = s.pics.get(k + "n", 0) + bool(raw); s.pics[k + "raw"] = raw
    def on_level(s, a, b):
        if a is not None: s.lv["mic"] = max(s.lv.get("mic", 0), a)
        if b is not None: s.lv["spk"] = max(s.lv.get("spk", 0), b)
    def on_camera(s, on): s.cam.append(on)
    def on_media(s, t): s.msg.append(t)
    def on_mic_too_loud(s): pass
def spin(sec, cond=None):
    end = time.time() + sec; c = GLib.MainContext.default()
    while time.time() < end and not (cond and cond()): c.iteration(False) or time.sleep(.005)
def pair():
    a, b = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM); a.bind(("127.0.0.1", 0)); b.bind(("127.0.0.1", 0)); return a, b
print("sources", media.devices("sources"), "sinks", media.devices("sinks"), "cameras", media.cameras())
os.environ["XDG_CONFIG_HOME"] = "/tmp/nmmedia"
sa, sb = store.Settings(), store.Settings(); ua, ub = Ui(), Ui(); A, B = media.Media(sa, ua), media.Media(sb, ub); sa["speed"] = sb["speed"] = 3
for ac, vc, size in (("opus", "h264", 2), ("g722", "vp8", 1), ("pcmu", "h264", 0), ("pcma", "vp8", 2)):
    sa["size"] = size; sa["send_video"] = True; sa["duplex"] = sb["duplex"] = ac == "opus"
    a1, a2 = pair(); v1, v2 = pair(); ua.pics.clear(); ub.pics.clear(); ub.lv.clear(); ua.lv.clear()
    A.start(a1, a2.getsockname() + (ac, 96), v1, v2.getsockname() + (vc, 97)); B.start(a2, a1.getsockname() + (ac, 96), v2, v1.getsockname() + (vc, 97)); spin(7 if ac == "opus" else 5)
    ok("%s %s: picture arrives in its size" % (ac, vc), (ub.pics.get("theirs") or (0,))[:2] == media.SIZES[size], (ub.pics.get("theirs"), ub.pics.get("theirsn"), ua.pics.get("mine")))
    ok("%s %s: sound arrives" % (ac, vc), ub.lv.get("spk", 0) > 20, (ua.lv, ub.lv, ua.msg, ub.msg))
    if ac == "opus": ok("echo canceller in use", bool(A.echo), media.pactl("list", "short", "modules").count("echo-cancel"))
    A.mute(mic=True); B.mute(mic=True); spin(1.2); ub.lv.clear(); spin(1); ok("mute", ub.lv.get("spk", 0) == 0, ub.lv); A.mute(mic=False); B.mute(mic=False)
    n = ub.pics["theirsn"]; A.send_video(False); spin(1); n = ub.pics["theirsn"]; spin(1); ok("stop video, camera off", ub.pics["theirsn"] == n and ua.cam[-1] is False and not A.cam)
    A.stop(); B.stop(); spin(.5)
ok("no echo module left", "netmeeting" not in media.pactl("list", "short", "modules")); ok("no open camera", not any("/dev/video" in os.path.realpath("/proc/self/fd/" + f) for f in os.listdir("/proc/self/fd")))
# sizes of hostile pictures
sps = lambda w, h: None
ok("vp8 giant refused", media.too_big("vp8", b"\x10\0\0\x9d\x01\x2a" + (16383).to_bytes(2, "little") * 2) and not media.too_big("vp8", b"\x10\0\0\x9d\x01\x2a" + (352).to_bytes(2, "little") + (288).to_bytes(2, "little")))
def sps(w, h):
    bits = "01000010" "0000000000011110" "1" "1" "011"            # baseline, level, sps id 0, log2 0, poc type 2
    ue = lambda n: bin(n + 1)[2:].rjust(2 * len(bin(n + 1)[2:]) - 1, "0")
    bits += ue(1) + "0" + ue(w // 16 - 1) + ue(h // 16 - 1) + "1" + "1" + "0" + "0" + "1"; bits += "0" * (-len(bits) % 8)
    return b"\0\0\0\1\x67" + int(bits, 2).to_bytes(len(bits) // 8, "big")
ok("h264 size read", media.h264_size(sps(352, 288)[4:]) == (352, 288)); ok("h264 giant refused", media.too_big("h264", sps(8192, 8192)) and not media.too_big("h264", sps(1280, 720)))
import random
for i in range(20000): media.too_big("h264", b"\0\0\1\x67" + random.randbytes(random.randrange(40)))
ok("random headers survive", True); print("failed:", bad)
