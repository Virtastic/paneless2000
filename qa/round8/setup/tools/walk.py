#!/usr/bin/env python3
"""Walks through every page and box of the wizard that harness.py runs, and takes a picture of each. Runs on the host.
usage: DISPLAY=:N walk.py WORKDIR OUTDIR      WORKDIR = the harness' folder as seen from the host"""
import os, socket, subprocess, sys, time
work, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)


def say(code):
    c = socket.socket(socket.AF_UNIX)
    c.connect(work + "/say")
    c.sendall(code.encode())
    c.shutdown(1)
    return c.makefile().read()


def shot(name, wait=0.7):
    time.sleep(wait)
    g = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^Windows 2000 Professional Setup$", "getwindowgeometry"], capture_output=True, text=True).stdout
    subprocess.run(["import", "-window", "root", "%s/%s.png" % (out, name)], check=True)
    print(name, " ".join(g.split()[1:]), flush=True)


def until(page, s=30):
    for _ in range(s * 10):
        if say("print(next(n for n, p in z.pages.items() if p is z.page), z.busy)").split() == [page, "False"]:
            return
        time.sleep(0.1)
    sys.exit("never came to " + page + ": " + say("print(next(n for n, p in z.pages.items() if p is z.page), z.busy)"))


def later(code):
    say("GLib.timeout_add(1, lambda: (%s) and False)" % code)


def key(*k):
    subprocess.run(["xdotool", "key", *k], check=True)


def box(name, code, end="Escape", wait=1.0):
    later(code)
    shot(name, wait)
    key(end)
    time.sleep(0.5)


subprocess.run(["xdotool", "mousemove", "5", "5"])
until("regional"); shot("regional", 1.5)
box("box-locale", "z.page.pick_locale(None)")
box("box-quit", "z.on_close()")
later("z.on_next(None)"); until("network"); shot("network")
later("z.on_next(None)"); until("personalize"); shot("personalize-empty")
box("box-name", "z.on_next(None)")
say("z.page.name.set_text('Max Muster')")
shot("personalize")
later("z.on_next(None)"); until("account"); shot("account-empty")
say("z.page.pw.set_text('Secret-1'); z.page.pw2.set_text('Secret-1')")
shot("account")
later("z.on_next(None)"); until("datetime"); shot("datetime", 1.5)
later("z.page.combo.popup()"); shot("datetime-list", 1.0); key("Escape")
later("z.on_next(None)"); until("disks"); shot("disks")
box("box-advanced", "z.page.advanced(None)")
later("z.on_next(None)"); until("confirm"); shot("confirm")
open(work + "/faults", "w").write("slow=6")
later("z.on_next(None)"); time.sleep(1); say("z.page.bar.set_fraction(0.37)"); shot("copy")
for i in (1, 2, 3):
    say("z.page.n = %d; z.page.show_slide()" % i); shot("slide%d" % (i + 1), 0.4)
for _ in range(300):
    if say("print(z.page.final)").strip() == "True":
        break
    time.sleep(0.1)
shot("final-tasks", 0.3)
until("finish", 60); shot("finish")
say("z.progress.error = 'install_fail: the engine stopped'; z.show('failed')"); shot("failed")
say("z.pages['prepare'].enter = lambda: None; z.show('prepare'); z.page.bar.set_fraction(0.4)"); shot("prepare", 0.1)
