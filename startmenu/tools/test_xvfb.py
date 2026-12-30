#!/usr/bin/env python3
"""Render the PANELESS Start menu headless and take screenshots.

usage: <venv>/bin/python -I test_xvfb.py <startmenu dir> [scale] [display]

Needs on the host: Xvfb, xdotool, dbus-run-session, python3-gobject (GTK3), and the
PANELESS theme / Win2K icon theme / wine Tahoma from the build tree (paths below).
Starts its own Xvfb (and kills it), runs paneless-startmenu inside a private D-Bus
session with a throw-away HOME, drives it with xdotool and saves PNGs into
<startmenu>/screenshots/.
"""
import os
import re
import shutil
import subprocess
import sys
import time

from PIL import ImageGrab

S = os.path.abspath(sys.argv[1])
SCALE = int(sys.argv[2]) if len(sys.argv) > 2 else 1
DISP = sys.argv[3] if len(sys.argv) > 3 else ":92"
WS = os.path.dirname(S)
T = "/tmp/paneless-scratch/smenv"
UPPER = "/var/tmp/paneless-build/upper"
# .desktop files of the Xubuntu 26.04 ISO (unsquashfs'd usr/share/applications); when
# present the test menu is built from these (Exec stubbed to `true`) instead of the
# host's own applications, so the screenshots show what the image will show.
ISO_ROOTS = [os.path.join(S, "tools/fixtures")]   # fixtures/xubuntu-26.04-applications
OUT = os.path.join(S, "screenshots")
W, H = (1024 * SCALE, 768 * SCALE)


def setup_env():
    for d in ("share/icons", "share/themes", "config/gtk-3.0", "home", "data"):
        os.makedirs(os.path.join(T, d), exist_ok=True)

    def link(src, dst):
        dst = os.path.join(T, dst)
        if os.path.islink(dst) or os.path.exists(dst):
            os.remove(dst)
        os.symlink(src, dst)
    link(os.path.join(WS, "icons/theme/Win2K"), "share/icons/Win2K")
    link(UPPER + "/usr/share/icons/Idk2k", "share/icons/Idk2k")
    link(UPPER + "/usr/share/themes/PANELESS", "share/themes/PANELESS")
    with open(os.path.join(T, "config/gtk-3.0/settings.ini"), "w") as f:
        f.write("[Settings]\ngtk-theme-name=PANELESS\ngtk-icon-theme-name=Win2K\n"
                "gtk-font-name=Tahoma 8\n")
    with open(os.path.join(T, "fonts.conf"), "w") as f:
        f.write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
                '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
                '<dir>%s/usr/share/fonts/truetype/wine</dir></fontconfig>' % UPPER)
    # sample recent documents
    docs = os.path.join(T, "home/My Documents")
    os.makedirs(docs, exist_ok=True)
    entries = []
    for i, n in enumerate(("Budget 2001.xls", "Letter to Bob.doc", "readme.txt",
                           "Vacation.bmp", "notes.txt")):
        p = os.path.join(docs, n)
        open(p, "w").close()
        entries.append('<bookmark href="file://%s" added="2001-01-0%dT10:00:00Z" '
                       'modified="2001-01-0%dT10:00:00Z" visited="2001-01-0%dT10:00:00Z">'
                       '<info><metadata owner="http://freedesktop.org"><mime:mime-type '
                       'type="text/plain"/></metadata></info></bookmark>'
                       % (p.replace(" ", "%20"), i + 1, i + 1, i + 1))
    with open(os.path.join(T, "data/recently-used.xbel"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<xbel version="1.0" '
                'xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks" '
                'xmlns:mime="http://www.freedesktop.org/standards/shared-mime-info">%s</xbel>'
                % "".join(entries))
    with open(os.path.join(T, "home/.config-user-dirs"), "w") as f:
        f.write("")
    # host /usr/share minus applications/, plus stubbed Xubuntu .desktop files
    sysshare = os.path.join(T, "sysshare")
    os.makedirs(sysshare, exist_ok=True)
    for n in os.listdir("/usr/share"):
        if n != "applications" and not os.path.lexists(os.path.join(sysshare, n)):
            os.symlink(os.path.join("/usr/share", n), os.path.join(sysshare, n))
    iso = os.path.join(T, "isoapps/applications")
    if os.path.isdir(iso):
        shutil.rmtree(iso)
    os.makedirs(iso)
    have_iso = False
    for r in ISO_ROOTS:
        d = os.path.join(r, "xubuntu-26.04-applications")
        if not os.path.isdir(d):
            continue
        have_iso = True
        for n in os.listdir(d):
            if n.endswith(".desktop") and not os.path.exists(os.path.join(iso, n)):
                txt = open(os.path.join(d, n), encoding="utf-8", errors="replace").read()
                txt = re.sub(r"(?m)^TryExec=.*$", "", txt)
                txt = re.sub(r"(?m)^Exec=.*$", "Exec=true", txt)
                open(os.path.join(iso, n), "w").write(txt)
    # stand-ins for snaps / packages whose binaries live outside the squashfs layers
    for n, name, icon, cats in (("thunderbird.desktop", "Thunderbird Mail", "thunderbird",
                                 "Network;Email;"),
                                ("firefox_firefox.desktop", "Firefox Web Browser", "firefox",
                                 "Network;WebBrowser;"),
                                ("libreoffice-writer.desktop", "LibreOffice Writer",
                                 "libreoffice-writer", "Office;WordProcessor;")):
        if not os.path.exists(os.path.join(iso, n)):
            open(os.path.join(iso, n), "w").write(
                "[Desktop Entry]\nType=Application\nName=%s\nIcon=%s\nExec=true\n"
                "Categories=%s\n" % (name, icon, cats))
    stubbin = os.path.join(T, "stubbin")
    os.makedirs(stubbin, exist_ok=True)
    for b in ("thunderbird", "yelp", "update-manager", "xfce4-session-logout"):
        bp = os.path.join(stubbin, b)
        open(bp, "w").write("#!/bin/sh\nexit 0\n")
        os.chmod(bp, 0o755)
    data_dirs = [os.path.join(T, "share")] + ([os.path.join(T, "isoapps")] if have_iso else []) \
        + ([sysshare] if have_iso else ["/usr/local/share", "/usr/share"])
    env = {
        "DISPLAY": DISP,
        "HOME": os.path.join(T, "home"),
        "XDG_CONFIG_HOME": os.path.join(T, "config"),
        "XDG_DATA_HOME": os.path.join(T, "data"),
        "XDG_CACHE_HOME": os.path.join(T, "cache"),
        "XDG_DATA_DIRS": ":".join(data_dirs),
        "XDG_CURRENT_DESKTOP": "XFCE",
        "FONTCONFIG_FILE": os.path.join(T, "fonts.conf"),
        "GDK_BACKEND": "x11",
        "GDK_SCALE": str(SCALE),
        "NO_AT_BRIDGE": "1",
        "PANELESS_STARTMENU_SHARE": os.path.join(S, "rootfs/usr/share/paneless/startmenu"),
        "PATH": os.path.join(S, "rootfs/usr/local/bin") + ":" +
                "".join(os.path.join(WS, w, "rootfs/usr/local/bin") + ":" for w in
                        ("sounds", "accessories", "apps", "everyday", "security")) +
                stubbin + ":/usr/bin:/bin",
        "LANG": "C.UTF-8",
    }
    with open(os.path.join(T, "config/mimeapps.list"), "w") as f:
        f.write("[Default Applications]\nx-scheme-handler/http=firefox_firefox.desktop\n"
                "x-scheme-handler/https=firefox_firefox.desktop\n"
                "x-scheme-handler/mailto=thunderbird.desktop\n")
    with open(os.path.join(T, "config/user-dirs.dirs"), "w") as f:
        f.write('XDG_DOCUMENTS_DIR="$HOME/My Documents"\n')
    return env


def shot(name, box=None):
    im = ImageGrab.grab(xdisplay=DISP)
    if box:
        im = im.crop(box)
    p = os.path.join(OUT, "%s-%dx.png" % (name, SCALE))
    im.save(p)
    print("saved", p)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    env = setup_env()
    xvfb = subprocess.Popen(["Xvfb", DISP, "-screen", "0", "%dx%dx24" % (W, H), "-nolisten",
                             "tcp", "-dpi", "96"], stderr=subprocess.DEVNULL)
    procs = [xvfb]
    try:
        time.sleep(1.0)
        # Win2K desktop colour
        subprocess.run(["xsetroot", "-solid", "#3a6ea5"], env=env) \
            if shutil.which("xsetroot") else None
        bar = subprocess.Popen(["/usr/bin/python3", os.path.join(S, "tools/fake_taskbar.py"),
                                UPPER + "/etc/windowsstart2.png"], env=env,
                               stderr=subprocess.DEVNULL)
        procs.append(bar)
        # private session bus, resident start menu inside it
        dbus = subprocess.Popen(["dbus-run-session", "--", "/usr/bin/python3",
                                 os.path.join(S, "rootfs/usr/local/bin/paneless-startmenu")],
                                env=env, stdout=open(os.path.join(T, "app.log"), "w"),
                                stderr=subprocess.STDOUT)
        procs.append(dbus)
        time.sleep(3.0)
        # the client must talk to the same bus: find its address from the child env
        addr = None
        for pid in subprocess.run(["pgrep", "-f", "rootfs/usr/local/bin/paneless-startmenu"],
                                  capture_output=True, text=True).stdout.split():
            try:
                envs = open("/proc/%s/environ" % pid, "rb").read().split(b"\0")
            except OSError:
                continue
            for e in envs:
                if e.startswith(b"DBUS_SESSION_BUS_ADDRESS=") and \
                        b"DISPLAY=" + DISP.encode() in envs:
                    addr = e.split(b"=", 1)[1].decode()
        if not addr:
            print("could not find the private bus")
            return 1
        cenv = dict(env, DBUS_SESSION_BUS_ADDRESS=addr)
        s = SCALE

        def xdo(*a):
            subprocess.run(["xdotool"] + [str(x) for x in a], env=cenv)

        def client(*a):
            # the shipped fast client (gdbus -> org.gtk.Actions.Activate), as the panel
            # launcher and the keybindings call it; --quit goes to the Python app
            if a and a[0] in ("--toggle", "--keyboard", "--run"):
                arg = [] if a[0] == "--toggle" else [a[0]]
                r = subprocess.run(
                    [os.path.join(S, "rootfs/usr/local/bin/paneless-startmenu-toggle")] + arg,
                    env=cenv)
                if r.returncode:
                    print("toggle client failed:", r.returncode)
                return
            subprocess.run(["/usr/bin/python3",
                            os.path.join(S, "rootfs/usr/local/bin/paneless-startmenu")] + list(a),
                           env=cenv)

        xdo("mousemove", 600 * s, 300 * s)
        client("--toggle")
        time.sleep(1.0)
        menu_box = (0, H - 330 * s, 260 * s, H)
        shot("startmenu", menu_box)
        # menu: bottom at H-28+4, 279 tall -> top at H-303; Programs row centre 60px down
        top = H - 28 * s + 4 * s - 279 * s
        xdo("mousemove", 80 * s, top + 60 * s)
        time.sleep(0.9)
        # locate the Programs submenu: its frame's white inner line, right of the menu
        im = ImageGrab.grab(xdisplay=DISP)
        sx = 2 * s + 176 * s + 20 * s
        sub_top = next(y for y in range(H) if im.getpixel((sx, y))[:3] == (255, 255, 255)) - s
        acc_y = sub_top + 3 * s + 10 * s
        xdo("mousemove", 2 * s + 176 * s - 10 * s, acc_y)   # slide along the parent item
        time.sleep(0.1)
        xdo("mousemove", sx, acc_y)
        time.sleep(0.9)
        xdo("mousemove", sx + 100 * s, acc_y)
        time.sleep(0.9)
        shot("programs-accessories", (0, top - 120 * s, min(W, 760 * s), H))
        # Accessories > Accessibility (the toastytech reference shows this cascade).
        # The Accessories submenu: first column right of the Programs submenu whose
        # pixel on the Accessories row is the submenu frame's white line.
        im = ImageGrab.grab(xdisplay=DISP)
        hl = [y for y in range(H) if im.getpixel((sx + 40 * s, y))[:3] == (10, 36, 106)]
        row = (hl[0] + hl[-1]) // 2
        x = sx + 40 * s
        # the Accessories submenu's left white frame line: the only column that is
        # white for 20 rows below the highlighted row
        while x < W - 1 and not all(im.getpixel((x, y))[:3] == (255, 255, 255)
                                    for y in range(row + 12 * s, row + 32 * s)):
            x += 1
        print("accessibility hover at", x + 20 * s, row)
        xdo("mousemove", x + 20 * s, row)           # first item = Accessibility
        time.sleep(0.9)
        xdo("mousemove", x + 60 * s, row)
        time.sleep(0.9)
        shot("programs-accessories-accessibility", (0, 0, W, H))
        xdo("key", "Escape")
        xdo("key", "Escape")
        xdo("key", "Escape")
        time.sleep(0.3)
        # Documents
        client("--toggle")
        time.sleep(0.6)
        xdo("mousemove", 80 * s, top + 92 * s)
        time.sleep(0.9)
        shot("documents", (0, top - 60 * s, 520 * s, H))
        xdo("mousemove", 80 * s, top + 124 * s)
        time.sleep(0.9)
        shot("settings", (0, top - 20 * s, 520 * s, H))
        xdo("mousemove", 80 * s, top + 156 * s)
        time.sleep(0.9)
        shot("search", (0, top - 20 * s, 520 * s, H))
        xdo("key", "Escape")
        xdo("key", "Escape")
        time.sleep(0.3)
        # keyboard-opened (mnemonics shown)
        client("--keyboard")
        time.sleep(0.6)
        shot("startmenu-keyboard", menu_box)
        xdo("key", "Escape")
        time.sleep(0.3)
        # Run dialog
        client("--run")
        time.sleep(1.0)
        shot("run", (0, H - 260 * s, 420 * s, H))
        xdo("key", "Escape")
        time.sleep(0.3)
        client("--quit")
        time.sleep(0.5)
        out = open(os.path.join(T, "app.log"), errors="replace").read()
        errs = [ln for ln in out.splitlines()
                if ("paneless" in ln.lower() or "Traceback" in ln or "Error" in ln
                    or "WARNING" in ln) and "portal" not in ln and "dbus-daemon" not in ln
                and "Theme parsing error" not in ln]
        if errs:
            print("--- app output ---\n" + "\n".join(errs[-40:]))
    finally:
        for p in reversed(procs):
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(3)
                except subprocess.TimeoutExpired:
                    p.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
