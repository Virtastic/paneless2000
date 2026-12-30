#!/usr/bin/env python3
"""Headless screenshot of one of the everyday GTK3 tools under Xvfb.

usage: shot.py <display> <scale> <out.png> <window-name-regex> <cmd...>

Uses the PANELESS GTK theme, Win2K icons and wine Tahoma from the build tree and
the assets from everyday/rootfs (via the PANELESS_*_SHARE variables). No window
manager is running, so captures show the client area only (no title bar).
Optional env: SHOT_KEYS="xdotool key args" run before the capture, SHOT_WAIT=sec.
"""
import os
import subprocess
import sys
import time

DISP, SCALE, OUT, NAME = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
CMD = sys.argv[5:]
HERE = os.path.dirname(os.path.abspath(__file__))
EV = os.path.dirname(HERE)
WS = os.path.dirname(EV)
ROOT = os.path.join(EV, "rootfs")
T = "/tmp/paneless-scratch/everyday-work/env"
UPPER = "/var/tmp/paneless-build/upper"

for d in ("share/icons", "share/themes", "config/gtk-3.0", "home"):
    os.makedirs(os.path.join(T, d), exist_ok=True)


def link(src, dst):
    dst = os.path.join(T, dst)
    if os.path.lexists(dst):
        os.remove(dst)
    os.symlink(src, dst)


link(os.path.join(WS, "icons/theme/Win2K"), "share/icons/Win2K")
link(UPPER + "/usr/share/icons/Idk2k", "share/icons/Idk2k")
link(UPPER + "/usr/share/themes/PANELESS", "share/themes/PANELESS")
with open(os.path.join(T, "config/gtk-3.0/settings.ini"), "w") as f:
    f.write("[Settings]\ngtk-theme-name=PANELESS\ngtk-icon-theme-name=Win2K\ngtk-font-name=Tahoma 8\n"
            "gtk-xft-antialias=0\ngtk-xft-hinting=1\ngtk-xft-hintstyle=hintfull\n")
with open(os.path.join(T, "fonts.conf"), "w") as f:
    f.write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
            '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
            '<dir>%s/usr/share/fonts/truetype/wine</dir>'
            '<match target="font"><edit name="antialias" mode="assign"><bool>false</bool></edit>'
            '<edit name="hintstyle" mode="assign"><const>hintfull</const></edit></match>'
            '</fontconfig>' % UPPER)

env = dict(os.environ)
env.update({
    "DISPLAY": DISP, "HOME": os.path.join(T, "home"), "XDG_CONFIG_HOME": os.path.join(T, "config"),
    "XDG_DATA_DIRS": os.path.join(T, "share") + ":" + os.path.join(ROOT, "usr/share") + ":/usr/share",
    "FONTCONFIG_FILE": os.path.join(T, "fonts.conf"), "GTK_THEME": "PANELESS",
    "GDK_SCALE": str(SCALE), "GIO_USE_VFS": "local", "GTK_A11Y": "none", "GDK_BACKEND": "x11", "NO_AT_BRIDGE": "1",
    "PANELESS_WELCOME_SHARE": os.path.join(ROOT, "usr/share/paneless/welcome"),
    "PANELESS_HELP_SHARE": os.path.join(ROOT, "usr/share/paneless/help"),
    "PANELESS_TRAY_SHARE": os.path.join(ROOT, "usr/share/paneless/tray"),
    "PANELESS_WU_SHARE": os.path.join(ROOT, "usr/share/paneless/windowsupdate"),
    "PATH": os.path.join(ROOT, "usr/local/bin") + ":" + os.environ["PATH"],
})
xvfb = subprocess.Popen(["Xvfb", DISP, "-screen", "0", "%dx%dx24" % (1024 * SCALE, 768 * SCALE),
                         "-nolisten", "tcp"], stderr=subprocess.DEVNULL)
time.sleep(1.2)
try:
    app = subprocess.Popen(["dbus-run-session", "--"] + CMD, env=env, start_new_session=True,
                           stdout=subprocess.DEVNULL, stderr=open(OUT + ".log", "w"))
    wid = None
    for _ in range(60):
        time.sleep(0.25)
        r = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", NAME],
                           env=env, capture_output=True, text=True)
        if r.stdout.strip():
            wid = r.stdout.split()[-1]
            break
    time.sleep(float(os.environ.get("SHOT_WAIT", "1.5")))
    if os.environ.get("SHOT_KEYS"):
        for step in os.environ["SHOT_KEYS"].split(";"):
            subprocess.call(["xdotool"] + step.replace("%W", wid or "").split(), env=env)
            time.sleep(0.6)
    if wid:
        subprocess.call(["import", "-window", wid, OUT], env=env)
    else:
        subprocess.call(["import", "-window", "root", OUT], env=env)
        print("window not found; captured root")
    import signal
    try:
        os.killpg(app.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    time.sleep(0.3)
finally:
    xvfb.terminate()
print(OUT)
