#!/usr/bin/python3 -I
"""Keyboard light timeout of pixelbook-tablet, against a real X server (Xvfb) with xdotool as the user.
Usage: xvfb-run -a tests/keyboard-light.py PATH/pixelbook-tablet      (run-tests.sh does this)"""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile

import gi
from gi.repository import GLib

sys.dont_write_bytecode = True
ld = importlib.machinery.SourceFileLoader("pt", sys.argv[1])
spec = importlib.util.spec_from_loader("pt", ld)
pt = importlib.util.module_from_spec(spec)
ld.exec_module(pt)

led = tempfile.mkdtemp()
bad = 0


def level(v=None):
    if v is not None:
        with open(led + "/brightness", "w") as f:
            f.write("%d\n" % v)
        writes.append(v)
    with open(led + "/brightness") as f:
        return int(f.read())


writes = []
level(40)
writes.clear()
pt.KeyboardLight.LED = led
light = pt.KeyboardLight(lambda v: (level(v), True)[1])
subprocess.run(["xdotool", "mousemove", "10", "10"], check=True)
idle = pt.IdleAlarm(GLib, 1.0, lambda gone: light.off("idle", gone))
loop = GLib.MainLoop()


def check(what, want):
    global bad
    got = level()
    print("%s %s (light %d, expected %d)" % ("PASS" if got == want else "FAIL", what, got, want))
    bad += got != want


def wait(ms):
    GLib.timeout_add(ms, loop.quit)
    loop.run()


def touch(x):
    subprocess.run(["xdotool", "mousemove", str(x), "20"], check=True)


wait(600)
check("still on after 0.6 s", 40)
wait(900)
check("off after 1.5 s without input", 0)
touch(30)
wait(300)
check("back on at the next input", 40)
for i in range(6):              # keeps moving for 1.8 s: must stay on
    touch(40 + i)
    wait(300)
check("stays on while in use", 40)
wait(1500)
check("off again (the alarm is not one-shot)", 0)
light.off("folded", True)
touch(60)
wait(300)
check("folded: input does not turn it on", 0)
light.off("folded", False)
check("unfolded: back to the old level", 40)
wait(1500)
level(20)                       # somebody picks another level while it is dark
touch(70)
wait(300)
check("a level chosen meanwhile is kept", 20)
level(0)
wait(1500)
touch(80)
wait(300)
check("a light the user turned off stays off", 0)
writes.clear()
cpu = os.times()
wait(3000)
used = sum(os.times()[:2]) - sum(cpu[:2])
print("%s idle for 3 s: %d writes, %.3f s CPU" % ("PASS" if not writes and used < 0.02 else "FAIL", len(writes), used))
bad += bool(writes) or used >= 0.02
sys.exit(1 if bad else 0)
