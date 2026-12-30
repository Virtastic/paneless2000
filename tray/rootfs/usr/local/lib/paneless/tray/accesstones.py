"""The tones of the accessibility features: ToggleKeys (high = lock on, low = lock off), StickyKeys (a modifier latched, locked,
let go) and the rising or falling tone when a feature is switched on or off. Windows 2000 makes them on the PC's speaker, so there
are no files for them on its CD; here they are written once per session and played like every other sound."""
import math
import os
import struct
import subprocess
import wave

TONES = {"high": [(1760, 90)], "low": [(440, 90)], "latch": [(440, 50), (880, 50)], "lock": [(880, 70)], "unlatch": [(440, 70)],
         "on": [(440, 60), (660, 60), (880, 60), (1320, 90)], "off": [(1320, 60), (880, 60), (660, 60), (440, 90)]}
RATE = 22050
DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp/paneless-%d" % os.getuid(), "paneless-tones")


def make(name):
    path = os.path.join(DIR, name + ".wav")
    if not os.path.exists(path):
        os.makedirs(DIR, mode=0o700, exist_ok=True)
        out = bytearray()
        for hz, ms in TONES[name]:
            n = RATE * ms // 1000
            for i in range(n):
                edge = min(1, i / 80, (n - i) / 80)                 # no click at the ends
                out += struct.pack("<h", int(7000 * edge * math.copysign(1, math.sin(2 * math.pi * hz * i / RATE))))
        with wave.open(path + ".new", "wb") as w:
            w.setparams((1, 2, RATE, 0, "NONE", ""))
            w.writeframes(bytes(out))
        os.replace(path + ".new", path)
    return path


def play(name):
    try:
        subprocess.Popen(["canberra-gtk-play", "-f", make(name)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass
