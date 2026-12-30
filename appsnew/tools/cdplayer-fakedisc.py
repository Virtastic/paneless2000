#!/usr/bin/python3
"""Test only, never shipped: CD Player with a pretend drive (/tmp/t/fakedisc.json) and WAV files instead of cdparanoiasrc. Everything
else (window, playlist, GStreamer pipeline, volume, sound server) is the shipped code. State goes to /tmp/t/state.json, and
/tmp/t/disc-event = "something changed in the drive". fakedisc.json: {"status": "disc", "seconds": [..], "data": false}"""
import json, os, sys, wave
sys.path.insert(0, "/usr/lib/paneless-accessories")
from w2k import cddrive, cdengine, cdplayer
from gi.repository import GLib, Gst
J = "/tmp/t/fakedisc.json"
conf = lambda: json.load(open(J))


class Fake(cddrive.Drive):
    def name(self): return "TEST CD-ROM"
    def status(self): return conf()["status"]
    def eject(self):
        c = conf(); c["status"] = "open" if c["status"] != "open" else "disc"; json.dump(c, open(J, "w"))
    def read(self):
        s, t = 0, []
        for i, n in enumerate(conf()["seconds"]):
            t.append((i + 1, s, n * 75)); s += n * 75
        return cddrive.Disc([] if conf().get("data") else t, s, conf().get("data", False))


def source(dev, track):
    n = conf()["seconds"][track - 1]; f = "/tmp/t/track%d.wav" % track
    if not os.path.exists(f):
        with wave.open(f, "w") as w:
            w.setparams((2, 2, 44100, 0, "NONE", "")); w.writeframes(bytes(44100 * 4 * n))
    b = Gst.parse_bin_from_description("filesrc location=%s ! wavparse" % f, True)
    return b


cddrive.drives = lambda: [Fake("/dev/sr%d" % i) for i in range(conf().get("drives", 1))]
def watch(cb):
    def look():
        if os.path.exists("/tmp/t/disc-event"):
            os.unlink("/tmp/t/disc-event"); cb()
        return True
    GLib.timeout_add(100, look); return 1
cddrive.watch = watch
if not conf().get("real_source"): cdengine.disc_source = source
P0 = cdplayer.Player
class P1(P0):
    def __init__(self, *a):
        super().__init__(*a); GLib.timeout_add(100, self.dump)
    def dump(self):
        json.dump({"state": self.state, "track": self.index + 1 if self.disc else 0, "pos": round(self.eng.position(), 2), "time": self.time_text(), "order": [i + 1 for i in self.order],
                   "vol": self.eng.vol, "mute": self.eng.mute, "note": self.note, "disc": bool(self.disc), "id": self.disc.id if self.disc else ""}, open("/tmp/t/state.new", "w"))
        os.replace("/tmp/t/state.new", "/tmp/t/state.json"); return True
cdplayer.Player = P1
sys.exit(cdplayer.main(["cdplayer"] + sys.argv[1:]))
