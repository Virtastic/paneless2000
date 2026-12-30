#!/usr/bin/env python3
"""Functional test of Volume Control in the harness: moves the controls with a real mouse/keyboard and asks PipeWire (pw-dump, wpctl)
what happened, and the other way round. Needs `run.sh start` with an empty sandbox. usage: test-sndvol.py"""
import json, os, re, subprocess, sys, time
RUN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run.sh")
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
fails = []


def r(*a):
    return subprocess.run([RUN, *a], capture_output=True, text=True).stdout


def inside(c):
    return r("in", c)


def x(*a):
    return r("x", "xdotool", *map(str, a))


def nodes():
    """{name: (percent left, percent right, mute)} from the server itself (channel volumes are linear, the cube root is the percent)"""
    d = {}
    for o in json.loads(inside("pw-dump")):
        i = o.get("info") or {}
        p = i.get("props") or {}
        if o.get("type", "").endswith("Node") and p.get("media.class", "").split("/")[0] in ("Audio", "Stream"):
            q = [z for z in i.get("params", {}).get("Props", []) if "channelVolumes" in z]
            if q:
                v = [round(c ** (1 / 3) * 100) for c in q[0]["channelVolumes"]] or [0]
                d.setdefault(p.get("node.name"), []).append((v[0], v[-1], q[0].get("mute"), o["id"]))
    return d


def default(kind):
    m = json.loads(re.search(r"value:'(\{.*?\})'", inside("pw-metadata 0 default.audio.%s" % kind)).group(1))
    return m["name"]


def check(what, ok, got=""):
    print("%-4s %s   %s" % ("ok" if ok else "FAIL", what, got))
    if not ok:
        fails.append(what)


def near(a, b, t=3):
    return abs(a - b) <= t


def win(title="Volume Control"):
    i = x("search", "--onlyvisible", "--name", title).split()
    if not i:
        return None
    g = dict(l.split("=") for l in x("getwindowgeometry", "--shell", i[-1]).split() if "=" in l)
    return int(g["X"]), int(g["Y"]), int(g["WIDTH"]), int(g["HEIGHT"]), i[-1]


def drag(px, py, qx, qy):
    X, Y = win()[:2]
    x("mousemove", X + px, Y + py, "mousedown", 1)
    for k in range(1, 9):
        x("mousemove", X + px + (qx - px) * k // 8, Y + py + (qy - py) * k // 8)
        time.sleep(.02)
    x("mouseup", 1)
    time.sleep(.6)


def click(px, py, n=1):
    X, Y = win()[:2]
    x("mousemove", X + px, Y + py, "click", "--repeat", n, 1)
    time.sleep(.5)


SP, MIC, HS = "test.speakers", "test.mic", "test.headset"
# client coordinates (frame 3, caption 18 + frame 3): thumbs of column n
VX, Y100, Y50, Y0 = 46, 144 - 1, 175, 207
BX, BY = 48, 83
r("start")
inside("""python3 -c "
import wave;w=wave.open('/tmp/t/silence.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100);w.writeframes(bytes(44100*4*900))" """)
inside("wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.5")
r("cmd", "sndvol32"); time.sleep(3)
W = win()
check("window opens, two columns", W and W[2] == 180, W)

drag(VX, Y50, VX, Y100 - 25)
n = nodes()[SP][0]; check("master slider to the top = 100 %, not above", n[:2] == (100, 100), n)
drag(VX, Y100, VX, Y0 + 30)
n = nodes()[SP][0]; check("master slider to the bottom = 0 %", n[:2] == (0, 0), n)
x("key", "Home"); time.sleep(.6)
n = nodes()[SP][0]; check("Home key = top", n[0] == 100, n)
x("key", "Next"); time.sleep(.6)
n = nodes()[SP][0]; check("Page Down lowers it", 50 < n[0] < 100, n)
inside("wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.5"); time.sleep(.6)
r("win", "Volume Control", OUT + "/t-back50.png")
drag(BX, BY, BX - 30, BY)
n = nodes()[SP][0]; check("balance to the left: right channel falls, left stays", near(n[0], 50) and n[1] <= 3, n)
drag(BX - 9, BY, BX, BY)
n = nodes()[SP][0]; check("balance back to the middle", near(n[0], 50) and near(n[1], 50), n)
click(20, 229); n = nodes()[SP][0]; check("Mute all mutes the device", n[2] is True, n)
click(20, 229); n = nodes()[SP][0]; check("Mute all again unmutes", n[2] is False, n)

# Wave
n0 = nodes()
drag(90 + VX, Y100, 90 + VX, Y0)
check("Wave without a playing program is greyed: nothing changes", nodes() == n0)
r("cmd", "pw-play /tmp/t/silence.wav"); r("cmd", "pw-play /tmp/t/silence.wav"); time.sleep(1.5)
inside("wpctl set-volume %d 0.6" % nodes()["pw-play"][0][3]); time.sleep(.6)
a = sorted(v[0] for v in nodes()["pw-play"]); print("     two streams:", a)
drag(90 + VX, Y100, 90 + VX, Y50)
b = sorted(v[0] for v in nodes()["pw-play"])
check("Wave slider moves both streams, keeps their ratio, master stays", near(max(b), 50, 4) and near(min(b) / max(b), a[0] / a[1], .04) and nodes()[SP][0][0] == n0[SP][0][0], b)
click(90 + 20, 229); check("Mute under Wave mutes the streams, not the device", all(v[2] for v in nodes()["pw-play"]) and not nodes()[SP][0][2])
click(90 + 20, 229)
inside("pkill -x pw-play"); time.sleep(1)

# the other way round: changed elsewhere, shown here
from PIL import Image


def thumb(col=0, title="Volume Control"):
    """percent read from the picture: the thumb's dark lower edge"""
    r("win", title, OUT + "/t-now.png")
    im = Image.open(OUT + "/t-now.png").convert("RGB")
    for y in range(130, 250):
        if all(im.getpixel((x0, y)) == (64, 64, 64) for x0 in range(45 + 90 * col, 55 + 90 * col)):
            return round((235 - y) / 64 * 100)
    return None


for v in (0.25, 0.75, 1.4):
    inside("wpctl set-volume @DEFAULT_AUDIO_SINK@ %s" % v); time.sleep(.5)
    check("wpctl %s is shown" % v, near(thumb() or -99, min(100, v * 100), 3), thumb())
check("a louder value set elsewhere is not touched by looking", nodes()[SP][0][0] == 140, nodes()[SP][0])
click(20, 229); click(20, 229)
check("... and mute does not change it", nodes()[SP][0][0] == 140, nodes()[SP][0])
x("key", "--window", win()[4], "Down"); time.sleep(.2)
drag(VX, Y100, VX, Y100 + 3)
check("the first touch of the slider brings it to 100 % or less", nodes()[SP][0][0] <= 100, nodes()[SP][0])
inside("wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.5")
inside("wpctl set-default %d" % nodes()["test.hdmi"][0][3]); time.sleep(.8)
check("another default output is followed", near(thumb() or -99, 100), thumb()); r("win", "Volume Control", OUT + "/t-hdmi.png")
inside("wpctl set-default %d" % nodes()[SP][0][3]); time.sleep(.8)
check("and back", near(thumb() or -99, 50), thumb())

# recording
inside("wpctl set-default %d" % nodes()[MIC][0][3]); time.sleep(.5)
r("cmd", "sndvol32 /r"); time.sleep(1.5)
W = win("Recording Control"); r("win", "Recording Control", OUT + "/t-rec.png")
check("sndvol32 /r opens the recording window", bool(W), W)
_w = win; win = lambda t="Recording Control": _w(t)
drag(VX, Y100, VX, Y50)
n = nodes(); check("recording slider sets the microphone only", near(n[MIC][0][0], 50) and n[SP][0][0] == 50 and n[HS][0][0] == 100, n[MIC])
win = _w
x("windowactivate", "--sync", W[4], "key", "Escape"); time.sleep(.5)
check("closing one window leaves the other", bool(win()))

# the same with all devices on one card, as a laptop has them: columns for each input, "Select" moves the default source
inside("""cat > /tmp/t/onecard.py <<'E'
import sys; sys.path[:0] = ['/usr/lib/paneless-accessories', '/usr/lib/paneless/cpl2']
from w2k import sndvol32 as v
v.Model.key = staticmethod(lambda ln: 'card0')
v.App.__init__ = lambda s: v.Gtk.Application.__init__(s, application_id='org.test.x', flags=v.Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
v.App().run(['x', '/r'])
E"""); r("cmd", "python3 /tmp/t/onecard.py"); time.sleep(3)
W = win("Recording Control"); r("win", "Recording Control", OUT + "/t-rec2.png")
check("two inputs of one card = two columns", bool(W) and W[2] == 180, W)
win = lambda t="Recording Control": _w(t)
before = default("source"); click(90 + 20, 229); a = default("source"); click(20, 229); b = default("source")
check("Select changes the default source, there and back", before == b != a, (before, a, b))
click(20, 229); check("Select cannot be cleared", default("source") == b)
win = _w
x("windowactivate", "--sync", W[4], "key", "Escape"); time.sleep(.5)

# idle cost
t = "cat /proc/$(pgrep -xf '.*python.*sndvol32.*' | head -1)/stat | cut -d' ' -f14,15; grep ctxt /proc/$(pgrep -xf '.*python.*sndvol32.*' | head -1)/status"
a = inside(t); time.sleep(10); b = inside(t); print("     idle, 10 s apart:", a.split(), b.split())

# the sound server goes away and comes back
inside("pkill -x pipewire-pulse"); time.sleep(1.5); r("win", "Volume Control", OUT + "/t-dead.png")
r("cmd", "pipewire-pulse"); time.sleep(5)
drag(VX, Y50, VX, Y100 - 10); n = nodes()[SP][0]; check("works again after the sound server was restarted", n[0] == 100, n)
json.dump(fails, open(OUT + "/t-fails.json", "w"))
print("FAILED: %d" % len(fails), fails)
