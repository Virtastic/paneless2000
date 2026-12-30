#!/usr/bin/env python3
"""PANELESS smoke test, part 2: boots the ISO in its own QEMU/KVM machine and uses it like a person would.

    qa/smoke/boot.py ISO [--hidpi] [--vnc N] [--memory MB] [--res 1280x800]
    qa/smoke/boot.py ISO --dry-run          show what would run; starts nothing

Result: PASS / FAIL on the last line, exit code 0 pass, 1 fail, 2 could not run. The folder it names holds index.html
(all screenshots), result.json and the guest's logs. Needs Python with PIL (found by itself, or set SMOKE_PYTHON)."""
import argparse, glob, html, json, os, re, signal, socket, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
try:
    import PIL                                                          # noqa: F401
except ImportError:
    for py in [os.environ.get("SMOKE_PYTHON", ""), os.path.expanduser("~/.cache/paneless-smoke/bin/python")]:
        if py and os.access(py, os.X_OK) and not os.environ.get("SMOKE_REEXEC"):
            os.environ["SMOKE_REEXEC"] = "1"
            os.execv(py, [py, os.path.abspath(__file__)] + sys.argv[1:])
    sys.exit("boot.py needs Python with PIL: python3 -m venv DIR && DIR/bin/pip install pillow, then SMOKE_PYTHON=DIR/bin/python")
import guest, screen, vm                                                # noqa: E402

LIVE_USER = "xubuntu"
SHUTDOWN_LIMIT = 40                 # seconds from Enter to power off
DESKMENU = "/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so"
# desktop icon, title of the window it opens, seconds it may take
ICONS = [("My Documents", r"My Documents", 30), ("My Computer", r"My Computer", 30),
         ("My Network Places", r"My Network Places", 30), ("Recycle Bin", r"Recycle Bin", 30),
         ("Internet Explorer", r".*Internet Explorer", 120), ("Windows 2000 Setup", r"Windows 2000.*Setup", 40)]
# name typed, window title, how, and (where Ubuntu has a program with the same title) what its command line must name
RUN = [("notepad", r".*Notepad", "startmenu", None), ("calc", r"Calculator", "keys", "paneless-calc"),
       ("mspaint", r".*Paint", "keys", "paneless-mspaint"), ("wordpad", r".*WordPad", "keys", "paneless-wordpad"),
       ("charmap", r"Character Map", "keys", "paneless-charmap"), ("inetcpl.cpl", r"Internet Properties", "keys", "paneless-inetcpl"),
       ("cmd", r"Command Prompt|.*cmd\.exe.*", "keys", None), ("control", r"Control Panel", "keys", None)]
# log lines that mean something is broken / worth a look
BAD = [(r"\[Desktop: not found", "a desktop icon was run as a shell script (icons do nothing)"),
       (r"Traceback \(most recent call last\)", "a Python program crashed"),
       (r"segfault at|general protection fault|traps: .* trap |dumped core|Segmentation fault|SIGSEGV|SIGABRT", "a program crashed"),
       (r"Out of memory: Killed|oom-kill:", "a program was killed for lack of memory"),
       (r"error while loading shared libraries|undefined symbol|cannot open shared object file", "a library is missing"),
       (r"Failed to load module|GLIBC_[\d.]+. not found", "a GTK module does not load"),
       (r"(?:ba|da)?sh: .*(?:command )?not found|: \d+: \S+: not found", "a command is missing"),
       (r"SyntaxError:|ModuleNotFoundError:|ImportError:", "a Python program is broken")]
ODD = [(r"-CRITICAL \*\*", "GTK critical messages"), (r"Theme parsing error", "theme errors")]

STEPS = []


def step(name, title, final=False):
    def add(f):
        STEPS.append((name, title, final, f))
        return f
    return add


class Stop(Exception):
    """The current step cannot go on; its messages say why."""


class Test:
    def __init__(self, a, folder):
        self.a, self.dir, self.shots = a, folder, folder + "/shots"
        os.makedirs(self.shots)
        self.slow, self.scale = a.slow, a.scale
        self.m = vm.Machine(a.iso, folder, a.vnc, a.memory, a.size, a.cpus, scale=a.scale if a.scale > 1 else None)
        self.results, self.cur, self.facts, self.nshot = [], None, {}, 0
        self.desktop, self.clean = False, None
        self.xvt = 7
        self.accepted = [(re.compile(e["match"]), e["why"]) for e in json.load(open(HERE + "/accepted-boot.json"))["accepted"]]

    # ---- messages --------------------------------------------------------------------------------------------
    def _say(self, level, text):
        self.cur["messages"].append({"level": level, "text": text})
        order = ["PASS", "WARN", "FAIL"]
        if level in order and order.index(level) > order.index(self.cur["status"]):
            self.cur["status"] = level
        print("      %-4s %s" % (level, text), flush=True)

    def info(self, t): self._say("INFO", t)
    def warn(self, t): self._say("WARN", t)
    def fail(self, t): self._say("FAIL", t)

    def stop(self, t):
        self.fail(t)
        raise Stop

    def shot(self, name):
        self.nshot += 1
        f = "%02d-%s.png" % (self.nshot, name)
        im = self.m.screen("%s/%s" % (self.shots, f))
        self.cur["shots"].append(f)
        return im

    def wait(self, what, timeout, every=0.7):
        """First true value of what(), or None after timeout seconds (longer with --slow)."""
        end = time.monotonic() + timeout * self.slow
        while True:
            v = what()
            if v or time.monotonic() > end:
                return v or None
            time.sleep(every)

    def rest(self, s):
        time.sleep(s * self.slow)

    # ---- windows ---------------------------------------------------------------------------------------------
    @property
    def g(self):
        return self.m.guest

    def has_guest(self):
        return self.g is not None and self.g.ready

    def park(self):
        """Mouse to a free place, so that it covers no icon and shows no tooltip."""
        w, h = self.m.size
        self.m.move(int(w * 0.62), int(h * 0.9))

    def tidy(self):
        """Closes every window and menu that earlier steps left open."""
        if not self.desktop or not self.m.running():
            return
        if not self.has_guest():                       # by picture: back to the look of the empty desktop
            self.m.key("esc")
            for _ in range(3):
                self.park()
                self.rest(1.5)
                if self.clean is None or screen.changed(self.clean, self.m.screen()) < 0.015:
                    return
                self.m.key("alt", "f4")
            return
        try:
            if self.g.menus(self.scale):
                self.m.key("esc"); self.m.key("esc"); self.m.key("esc")
            for i in range(3):
                left = [w for w, x in self.g.windows().items() if w not in self.g.sticky or x == "Windows Security"]
                if not left:
                    return
                for w in left:
                    self.g.close(w)
                self.rest(1.2)
            for w, t in self.g.windows().items():
                if w in self.g.sticky:
                    continue
                self.g.run("p=$(xprop -id %s _NET_WM_PID | sed 's/.*= //'); [ \"$p\" -gt 1 ] && kill $p" % w, user=True)
                self.info("'%s' did not close by itself; ended it" % t)
            self.rest(1)
        except guest.GuestGone as e:
            self.info("clean-up: %s" % e)

    def look(self):
        """What is there before an action: windows, or the picture when the guest does not answer."""
        if self.has_guest():
            return self.g.windows()
        return self.m.screen()

    def opened(self, before, title, timeout, name, others=()):
        """Waits for the window that an action must open; takes the screenshot. Returns (id, title)."""
        if not self.has_guest():
            self.rest(min(timeout, 25) / 2)
            im = self.shot(name)
            if screen.changed(before, im) < 0.015:
                self.stop("nothing happened on the screen")
            self.warn("something opened; checked by picture only (no contact with the guest)")
            return None, None
        end, seen_at, seen = time.monotonic() + timeout * self.slow, None, {}
        while time.monotonic() < end:
            new = {i: t for i, t in self.g.windows().items() if i not in before}
            for i, t in new.items():
                if re.fullmatch(title, t):
                    self.rest(1.5)
                    im = self.shot(name)
                    self.check_drawn(i, t, im)
                    self.check_active(i, t, before)
                    return i, t
            for i, t in new.items():
                if any(re.fullmatch(o, t) for o in others):
                    self.shot(name)
                    self.stop("opened '%s' instead" % t)
            if new and new == seen and time.monotonic() - seen_at > max(12, timeout / 3) * self.slow:
                break                                   # another window is there and stays as it is
            if new != seen:
                seen, seen_at = new, time.monotonic()
            time.sleep(0.5)
        self.shot(name)
        if seen:
            self.stop("wrong window: %s (expected /%s/)" % (", ".join(repr(t) for t in seen.values()), title))
        self.stop("no window opened within %d s (expected /%s/)" % (timeout * self.slow, title))

    def check_active(self, wid, title, before=()):
        """A window that was just asked for must have the focus (grey caption = the user has to click it first)."""
        now = lambda: self.g.run("xprop -root _NET_ACTIVE_WINDOW | sed 's/.*# //'", user=True)[1].strip()
        # Setup and Windows Security also open a full-screen background window: any window of this step will do
        ids = {int(wid, 16)} | {int(i, 16) for i in self.g.windows() if i not in before}
        same = lambda: now().startswith("0x") and int(now().split(",")[0], 16) in ids
        if not self.wait(same, 4, 0.4):
            self.fail("'%s' opened but is not the active window" % title)

    def check_drawn(self, wid, title, im):
        rc, out = self.g.run("xwininfo -id %s" % wid, user=True)
        v = dict(re.findall(r"^\s*(Absolute upper-left [XY]|Width|Height):\s*(-?\d+)", out, re.M))
        if len(v) < 4:
            return
        x, y, w, h = (int(v[k]) for k in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height"))
        box = (max(0, x), max(0, y), min(im.size[0], x + w), min(im.size[1], y + h))
        if box[2] - box[0] < 20 or box[3] - box[1] < 20:
            self.fail("'%s' is outside the screen (%dx%d at %d,%d)" % (title, w, h, x, y))
        elif screen.is_blank(im.crop(box)):
            self.warn("'%s' is still empty after it opened" % title)

    def gone(self, wid, title, timeout=8):
        if wid and not self.wait(lambda: wid not in self.g.windows(), timeout, 0.4):
            self.fail("'%s' did not close" % title)

    def menu(self, before, timeout=6):
        """New menus (popup windows) since `before`: [(x, y, w, h)]"""
        def new():
            return [g for i, g in self.g.menus(self.scale).items() if i not in before]
        return self.wait(new, timeout, 0.3) or []

    def since(self, t0):
        """Error lines from the guest since a step began; helps to read a failed step."""
        rc, out = self.g.run("journalctl -b -o cat --no-pager --since=@%d | tail -400; tail -c +%d ~%s/.xsession-errors 2>/dev/null"
                             % (t0[0], t0[1] + 1, LIVE_USER), timeout=20)
        hits = [l.strip()[:300] for l in out.splitlines() if any(re.search(p, l) for p, _ in BAD)]
        return list(dict.fromkeys(hits))[-8:]

    # ---- run -------------------------------------------------------------------------------------------------
    def run(self):
        t0 = time.monotonic()
        todo = [s for s in STEPS if (not self.a.only or s[0] in self.a.only or s[0] in ("bootmenu", "desktop", "guest"))
                and s[0] not in self.a.skip]
        for name, title, final, f in todo:
            self.cur = {"name": name, "title": title, "status": "PASS", "messages": [], "shots": [], "seconds": 0}
            self.results.append(self.cur)
            print("%-14s %s" % (name, title), flush=True)
            t = time.monotonic()
            clock = self.guest_clock() if self.desktop else None
            try:
                if not self.m.running():
                    self.cur["status"] = "SKIP"
                    self._say("INFO", "not run: the machine is not running")
                elif name not in ("bootmenu", "desktop") and not self.desktop:
                    self.cur["status"] = "SKIP"
                    self._say("INFO", "not run: there is no desktop")
                elif not final and time.monotonic() - t0 > self.a.minutes * 60:
                    self.cur["status"] = "SKIP"
                    self._say("INFO", "not run: the time limit (--minutes %g) is used up" % self.a.minutes)
                else:
                    f(self)
            except Stop:
                pass
            except (guest.GuestGone, vm.QmpError, OSError) as e:
                self.fail("lost contact with the machine: %s" % e)
            except Exception as e:                      # a fault of the test itself must not stop the rest
                self.fail("fault in the test: %s: %s" % (type(e).__name__, e))
                import traceback
                with open(self.dir + "/test-faults.txt", "a") as fh:
                    traceback.print_exc(file=fh)
            if self.cur["status"] == "FAIL" and self.m.running():
                try:
                    if not self.cur["shots"]:
                        self.shot(name)
                    if clock and self.has_guest():
                        for l in self.since(clock):
                            self.info("guest log: " + l)
                except Exception:
                    pass
            if not final and name not in ("desktop", "guest"):      # Getting Started stays for its own step
                try:
                    self.tidy()
                except Exception as e:
                    self.info("clean-up: %s" % e)
            self.cur["seconds"] = round(time.monotonic() - t, 1)
            print("      %-4s (%.0f s)" % (self.cur["status"], self.cur["seconds"]), flush=True)
            self.write()
        return self.verdict()

    def guest_clock(self):
        try:
            if not self.has_guest():
                return None
            now, size = self.g.run("date +%%s; stat -c %%s ~%s/.xsession-errors 2>/dev/null || echo 0" % LIVE_USER, timeout=5)[1].split()
            return int(now), int(size)
        except (guest.GuestGone, ValueError, OSError):
            return None

    def verdict(self):
        bad = [r for r in self.results if r["status"] in ("FAIL", "SKIP")]
        return "FAIL" if bad or not self.results else "PASS"

    # ---- report ----------------------------------------------------------------------------------------------
    def write(self):
        n = {s: sum(r["status"] == s for r in self.results) for s in ("PASS", "WARN", "FAIL", "SKIP")}
        doc = {"result": self.verdict(), "iso": os.path.basename(self.a.iso), "iso_bytes": os.path.getsize(self.a.iso),
               "iso_time": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(self.a.iso))),
               "screen": "%dx%d" % self.a.size, "scale": self.a.scale, "memory_mb": self.a.memory, "counts": n,
               "facts": self.facts, "partial": bool(self.a.only or self.a.skip), "steps": self.results}
        tmp = self.dir + "/result.json.new"
        with open(tmp, "w") as f:
            json.dump(doc, f, indent=1)
        os.replace(tmp, self.dir + "/result.json")
        with open(self.dir + "/index.html", "w") as f:
            f.write(sheet(doc))


def sheet(d):
    e = html.escape
    col = {"PASS": "#1a7f37", "WARN": "#9a6700", "FAIL": "#c1121f", "SKIP": "#57606a", "INFO": "#57606a"}
    o = ["<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
         "<title>Smoke test: %s</title><style>body{font:14px/1.45 Tahoma,Verdana,sans-serif;margin:24px;background:#fff;color:#1f2328}"
         "h1{font-size:20px;margin:0 0 4px}section{border-top:1px solid #d0d7de;padding:14px 0}h2{font-size:15px;margin:0 0 4px}"
         "b.s{display:inline-block;min-width:44px}ul{margin:4px 0 8px;padding-left:18px}.p{display:flex;flex-wrap:wrap;gap:10px}"
         "figure{margin:0}img{width:380px;max-width:100%%;border:1px solid #8c959f;display:block}figcaption{font-size:12px;color:#57606a}"
         "li{overflow-wrap:anywhere}</style>" % e(d["iso"]),
         "<h1 style='color:%s'>%s</h1><p>%s, built %s. Screen %s at %dx, %d MB. %s</p><p>%s</p>" % (
             col[d["result"]], d["result"], e(d["iso"]), d["iso_time"], d["screen"], d["scale"], d["memory_mb"],
             ", ".join("%d %s" % (v, k) for k, v in d["counts"].items() if v) + (" (partial run)" if d["partial"] else ""),
             e("; ".join("%s: %s" % (k, v) for k, v in d["facts"].items())))]
    for r in d["steps"]:
        o.append("<section><h2><b class=s style='color:%s'>%s</b> %s</h2><small>%s, %s s</small><ul>" % (
            col[r["status"]], r["status"], e(r["title"]), e(r["name"]), r["seconds"]))
        o += ["<li style='color:%s'>%s</li>" % (col[m["level"]], e(m["text"])) for m in r["messages"]]
        o.append("</ul><div class=p>")
        o += ["<figure><a href='shots/%s'><img src='shots/%s' alt='%s'></a><figcaption>%s</figcaption></figure>"
              % (s, s, e(s), e(s)) for s in map(e, r["shots"])]
        o.append("</div></section>")
    return "\n".join(o) + "</html>\n"


# =================================================================================================== the steps
@step("bootmenu", "The Windows 2000 boot menu appears")
def bootmenu(t):
    t.facts["guest agent"] = "not started"
    if not t.wait(lambda: screen.is_boot_menu(t.m.screen()), 90, 0.5):
        t.shot("bootmenu")
        t.fail("no boot menu within 90 s")          # go on: the system may start anyway
        return
    t.rest(0.7)
    im = t.shot("bootmenu")
    t.info("shown at %dx%d" % im.size)
    t.m.key("ret")
    t.booted = time.monotonic()


@step("desktop", "The system starts and the desktop is ready")
def desktop(t):
    start = getattr(t, "booted", time.monotonic())
    splash = [False]

    def ready():
        im = t.m.screen()
        if not splash[0] and not screen.is_blank(im) and not screen.is_boot_menu(im) and time.monotonic() - start > 6:
            t.shot("splash"); splash[0] = True
        return screen.is_desktop(im)
    ok = t.wait(ready, 300, 1.5)
    t.facts["seconds to desktop"] = round(time.monotonic() - start)
    if not ok:
        t.shot("no-desktop")
        t.stop("no desktop within %d s after the boot menu" % (300 * t.slow))
    t.desktop = True
    t.rest(8)                                       # session set-up, tray, Getting Started
    im = t.shot("desktop")
    if im.size != tuple(t.a.size):
        t.warn("the screen is %dx%d, not %dx%d as asked" % (*im.size, *t.a.size))
    t.info("%d s from the boot menu to the desktop" % t.facts["seconds to desktop"])


def type_agent(t):
    """Second way to reach the guest: log in at the text console and type a one-line starter."""
    t.m.key("ctrl", "alt", "f4")
    t.rest(3)
    t.m.type(LIVE_USER + "\n")
    t.rest(3)
    t.m.type(guest.TYPED + "\n")
    t.rest(2)
    t.shot("typed-starter")
    t.g.send_agent()
    ok = t.g.hello(20 * t.slow)
    if ok:
        t.m.type("exit\n")
    t.m.key("ctrl", "alt", "f7")
    t.rest(2)
    return ok


@step("guest", "Contact with the guest: session, window manager, taskbar, scale")
def contact(t):
    way = "boot credential"
    if not t.g.hello(30 * t.slow):
        way = "typed at the console"
        if not type_agent(t):
            t.facts["guest agent"] = "no contact"
            t.stop("no contact with the guest: the other steps can only compare pictures")
    t.facts["guest agent"] = way
    rc, out = t.g.run("cat /sys/class/tty/tty0/active")
    m = re.search(r"tty(\d+)", out)
    t.xvt = int(m.group(1)) if m else 7
    if not t.wait(lambda: t.g.run("true", user=True)[0] == 0, 20):
        t.stop("no desktop session is running (xfce4-session)")
    rc, out = t.g.run("for p in xfdesktop xfce4-panel marco; do pgrep -u $UID -x $p >/dev/null || echo $p; done; "
                      "pgrep -u $UID -f '[p]aneless-startmenu' >/dev/null || echo paneless-startmenu", user=True)
    if out.split():
        t.fail("not running in the session: " + ", ".join(out.split()))
    rc, out = t.g.run("wmctrl -m | sed -n 's/^Name: //p'; xfconf-query -c xsettings -p /Gdk/WindowScalingFactor", user=True)
    t.info("window manager and scale: " + " / ".join(out.split("\n")[:2]))
    got = re.findall(r"^\d+$", out, re.M)
    if got and int(got[-1]) != t.scale:
        t.fail("the desktop is scaled %sx, expected %dx" % (got[-1], t.scale))
        t.scale = int(got[-1]) or 1
    rc, out = t.g.run("grep -inE 'fail|error|not found' ~/.config/paneless/setup.log; [ -e ~/.config/paneless/applied-v1 ] || echo NOT-DONE", user=True)
    if "NOT-DONE" in out:
        t.fail("the first-login set-up (paneless-session-setup) has not finished")
    for l in out.splitlines()[:5]:
        if "NOT-DONE" not in l:
            t.warn("setup.log: " + l[:200])
    rc, out = t.g.run("free -m | awk '/^Mem/{print $3\" of \"$2\" MB\"}'")
    t.facts["memory in use at the desktop"] = out.strip()


@step("welcome", "Getting Started with Windows 2000 opens after login and closes")
def welcome(t):
    if not t.has_guest():
        t.warn("not checked: no contact with the guest")
        t.m.key("alt", "f4")
        return
    title = "Getting Started with Windows 2000"
    w = t.wait(lambda: [i for i, x in t.g.windows().items() if x == title], 20)
    t.shot("getting-started")
    if not w:
        t.stop("the window did not open; open windows: %s" % (list(t.g.windows().values()) or "none"))
    t.m.key("alt", "f4")
    t.gone(w[0], title)
    others = list(t.g.windows().values())
    if others:
        t.warn("other windows open right after login: " + ", ".join(map(repr, others)))


def icon_places(t):
    t.park()
    t.rest(0.6)
    n = None
    if t.has_guest():
        rc, out = t.g.run("ls ~/Desktop | wc -l", user=True)
        n = int(out) if rc == 0 and out.strip().isdigit() else None
    im = t.m.screen()
    return screen.find_icons(im, t.scale, n), n


@step("icons", "The desktop shows its icons")
def icons(t):
    t.places, n = icon_places(t)
    t.clean = t.shot("icons")
    if len(t.places) < len(ICONS):
        t.fail("%d icons on the desktop, expected %d (%s)" % (len(t.places), len(ICONS), ", ".join(i[0] for i in ICONS)))
    elif n and n != len(t.places):
        t.warn("the screen shows %d icons, ~/Desktop holds %d files" % (len(t.places), n))
    if t.has_guest():
        rc, out = t.g.run("for f in ~/Desktop/*.desktop; do [ -x \"$f\" ] || echo \"$f\"; done", user=True)
        for l in out.splitlines():
            t.fail("not marked as a program, so a double-click may do nothing: " + l)
        rc, out = t.g.run("dbus-send --session --print-reply=literal --dest=org.freedesktop.DBus / org.freedesktop.DBus."
                          "GetConnectionUnixProcessID string:org.xfce.FileManager 2>/dev/null | awk '{print $2}' | "
                          "xargs -r -I{} cat /proc/{}/comm", user=True)
        if out.strip():
            t.info("org.xfce.FileManager belongs to: " + out.strip())


@step("pointer", "The pointer has the size of the desktop's scale")
def pointer(t):
    """The arrow is 12x21 pixels and its shadow (on for new users since release 22) reaches 4 further, all doubled at 2x: over the desktop (the window manager's) and over the taskbar (GTK's).
    Measured in the picture, by comparing the same place with and without it."""
    from PIL import ImageChops
    w, h = t.m.size
    want = (16 * t.scale, 25 * t.scale)
    for where, x, y in (("desktop", int(w * 0.9), int(h * 0.4)), ("taskbar", int(w * 0.62), h - 24 * t.scale)):
        box = (x - 8, y - 8, x + 40 * t.scale, min(h, y + 40 * t.scale))
        t.m.move(x, y); t.rest(1)
        there = t.m.screen().convert("RGB").crop(box)
        t.m.move(int(w * 0.3), int(h * 0.75)); t.rest(1)
        d = ImageChops.difference(there, t.m.screen().convert("RGB").crop(box)).getbbox()
        got = (d[2] - d[0], d[3] - d[1]) if d else (0, 0)
        ok = abs(got[0] - want[0]) <= 2 * t.scale and abs(got[1] - want[1]) <= 3 * t.scale
        (t.info if ok else t.fail)("over the %s: %dx%d, expected about %dx%d" % (where, *got, *want))
    t.park()


def icon_step(k):
    name, title, limit = ICONS[k]

    def f(t):
        places = getattr(t, "places", None) or icon_places(t)[0]
        if k >= len(places):
            t.stop("the icon is not on the desktop")
        before = t.look()
        t.m.click(*places[k], times=2)
        wid, got = t.opened(before, title, limit, "icon-" + name.lower().replace(" ", "-"),
                            others=[i[1] for i in ICONS if i[0] != name])
        if wid:
            t.info("opened '%s'" % got)
            if name == "Windows 2000 Setup":
                t.m.key("esc")                      # Cancel: never start the installer
                t.gone(wid, got)
            else:
                t.g.close(wid)
                t.gone(wid, got, 15)
    return f


for _k, _i in enumerate(ICONS):
    step("icon%d" % (_k + 1), "Double-click on %s opens its window" % _i[0])(icon_step(_k))


def right_click(t, x, y, name, expect):
    """Menu appears; its last entry (Properties) opens the right window."""
    if not t.has_guest():
        before = t.m.screen()
        t.m.click(x, y, "right")
        t.rest(2)
        if screen.changed(before, t.shot(name)) < 0.01:
            t.stop("no menu on the screen")
        t.warn("a menu appeared; checked by picture only")
        t.m.key("esc")
        return
    pop, win = t.g.menus(t.scale), t.look()
    t.m.click(x, y, "right")
    got = t.menu(pop)
    t.rest(0.5)
    t.shot(name)
    if not got:
        t.stop("no menu appeared")
    t.info("menu %dx%d at %d,%d" % (got[0][2], got[0][3], got[0][0], got[0][1]))
    rc, out = t.g.run("[ -e %s ] && ! grep -q libpaneless-deskmenu /proc/$(pgrep -u $UID -x xfdesktop | head -1)/maps && echo missing"
                      % DESKMENU, user=True)
    if "missing" in out:
        t.fail("the Windows 2000 menu module is installed but not loaded in xfdesktop: this is the stock Xfce menu")
    t.m.key("up")
    t.rest(0.4)
    t.shot(name + "-properties")
    t.m.key("ret")
    t.opened(win, expect, 25, name + "-opened")


@step("rclick-desktop", "Right-click on the desktop: menu, and Properties opens Display Properties")
def rclick_desktop(t):
    t.park()
    x, y = screen.empty_spot(t.m.screen(), t.scale)
    right_click(t, x, y, "rclick-desktop", r"Display Properties")


@step("rclick-icon", "Right-click on My Computer: menu, and Properties opens System Properties")
def rclick_icon(t):
    places = getattr(t, "places", None) or icon_places(t)[0]
    if len(places) < 2:
        t.stop("the icon is not on the desktop")
    right_click(t, *places[1], "rclick-icon", r"System Properties")


def open_start(t):
    """Clicks Start; returns (popups before, menu place)."""
    w, h = t.m.size
    pop = t.g.menus(t.scale) if t.has_guest() else {}
    t.m.click(28 * t.scale, h - 13 * t.scale)
    if not t.has_guest():
        t.rest(2)
        return pop, None
    got = [g for g in t.menu(pop) if g[3] > 150 * t.scale]
    if not got:
        t.shot("no-start-menu")
        t.stop("the Start menu did not open")
    return pop, got[0]


@step("startmenu", "The Start menu opens, Programs opens beside it, Esc closes both")
def startmenu(t):
    before = t.m.screen()
    pop, g = open_start(t)
    t.rest(0.5)
    im = t.shot("startmenu")
    if g is None:
        if screen.changed(before, im) < 0.02:
            t.stop("nothing happened on the screen")
        t.warn("checked by picture only")
    else:
        w, h = im.size
        if g[0] > 8 * t.scale or not h - 40 * t.scale <= g[1] + g[3] <= h:
            t.warn("the menu is not at the Start button: %dx%d at %d,%d" % (g[2], g[3], g[0], g[1]))
    first = set(t.g.menus(t.scale)) if t.has_guest() else set()
    t.m.key("p")
    t.rest(1)
    if t.has_guest():
        sub = t.menu(first)
        t.shot("programs")
        if not sub:
            t.stop("Programs did not open")
        if sub[0][0] < g[0] + g[2] // 2:
            t.warn("Programs is not beside the Start menu (x = %d)" % sub[0][0])
        t.info("Start %dx%d, Programs %dx%d" % (g[2], g[3], sub[0][2], sub[0][3]))
        for _ in range(3):
            t.m.key("esc")
        if not t.wait(lambda: not [i for i in t.g.menus(t.scale) if i not in pop], 5, 0.4):
            t.shot("menu-stays")
            t.fail("Esc does not close the Start menu")
        rc, out = t.g.run("paneless-startmenu --dump", user=True, timeout=20)
        if rc != 0 or len(out.splitlines()) < 20:
            t.fail("the menu list is short or broken: %d lines, exit code %s" % (len(out.splitlines()), rc))
    else:
        t.shot("programs")


@step("startkey", "The Windows key opens the Start menu")
def startkey(t):
    if not t.has_guest():
        t.warn("not checked: no contact with the guest")
        return
    pop = t.g.menus(t.scale)
    t.m.key("meta_l")
    got = [g for g in t.menu(pop) if g[3] > 150 * t.scale]
    t.shot("startkey")
    if not got:
        t.fail("the Start menu did not open")


def run_step(cmd, title, how, program):
    def f(t):
        before = t.look()
        if how == "startmenu":
            open_start(t)
            t.rest(0.4)
            t.m.key("r")
        else:
            t.m.key("meta_l", "r")
        if t.has_guest():
            if not t.wait(lambda: "Run" in t.g.windows().values(), 15, 0.4):
                t.shot("run-" + cmd)
                t.stop("the Run dialog did not open (%s)" % ("Start > Run" if how == "startmenu" else "Windows key + R"))
        t.rest(1)
        t.m.type(cmd)
        t.rest(0.5)
        t.shot("run-%s-typed" % cmd)
        if t.has_guest():
            before = t.g.windows()
        t.m.key("ret")
        wid, got = t.opened(before, title, 30, "run-" + cmd)
        if wid:
            t.info("opened '%s'" % got)
            if program:
                rc, line = t.g.run("p=$(xprop -id %s _NET_WM_PID | sed 's/.*= //'); tr '\\0' ' ' < /proc/$p/cmdline" % wid, user=True)
                if program not in line:
                    t.fail("this is not our program but: %s" % (line.strip()[:120] or "unknown"))
            if "Run" in t.g.windows().values():
                t.fail("the Run dialog stays open")
    return f


for _c, _t, _h, _p in RUN:
    step("run-" + _c, "Run (%s): %s" % ("from the Start menu" if _h == "startmenu" else "Windows key + R", _c))(run_step(_c, _t, _h, _p))


@step("props", "Properties of a folder (with Sharing and Security) and of drive C: open")
def props(t):
    if not t.has_guest():
        t.warn("not checked: no contact with the guest")
        return
    t.g.run("mkdir -p ~/smoke-folder; wc -c < ~/.xsession-errors > /tmp/smoke-xse", user=True)
    for cmd, title in (("paneless-explorer --properties ~/smoke-folder", r"smoke-folder Properties"), ("paneless-drive-properties /", r".*Properties")):
        before = t.look()
        t.g.run("setsid %s >/tmp/smoke-props.txt 2>&1 </dev/null &" % cmd, user=True)
        wid, got = t.opened(before, title, 30, "props-" + cmd.split()[0])
        rc, out = t.g.run("cat /tmp/smoke-props.txt; tail -c +$(($(cat /tmp/smoke-xse) + 1)) ~/.xsession-errors", user=True)
        bad = [l for l in out.splitlines() if "Traceback" in l or "Properties pages:" in l or "Error:" in l]
        if bad:
            t.fail("a page of '%s' did not come: %s" % (got or cmd, " / ".join(bad)[:300]))
        if wid:
            t.g.close(wid)
            t.gone(wid, got, 10)
    t.g.run("rmdir ~/smoke-folder", user=True)


@step("cad", "Ctrl+Alt+Del opens Windows Security; Esc returns to the desktop")
def cad(t):
    before = t.look()
    t.m.key("ctrl", "alt", "delete")
    wid, got = t.opened(before, r"Windows Security", 15, "windows-security")
    t.m.key("esc")
    if wid:
        if not t.wait(lambda: "Windows Security" not in t.g.windows().values(), 8, 0.4):
            t.fail("Esc does not close Windows Security")
    t.rest(1)
    if not screen.is_desktop(t.shot("after-security")):
        t.fail("the desktop did not come back")


@step("taskmgr", "Ctrl+Shift+Esc opens the Task Manager")
def taskmgr(t):
    before = t.look()
    t.m.key("ctrl", "shift", "esc")
    t.opened(before, r"Windows Task Manager", 25, "taskmgr")


def console_text(t, n):
    rc, out = t.g.run("python3 -c \"d=open('/dev/vcsa%d','rb').read(2);t=open('/dev/vcs%d','rb').read().decode('latin-1');"
                      "print('\\n'.join(t[i:i+d[1]].rstrip() for i in range(0,len(t),d[1])).strip())\"" % (n, n))
    return out if rc == 0 else ""


@step("console", "Text console (Ctrl+Alt+F3): login works, no failed units, desktop comes back", final=True)
def console(t):
    t.tidy()
    t.m.key("ctrl", "alt", "f3")
    if not t.has_guest():
        t.rest(4)
        im = t.shot("console")
        (t.warn if screen.is_text_console(im) else t.fail)("console: checked by picture only")
        t.m.key("ctrl", "alt", "f7")
        t.rest(3)
        return
    try:
        if not t.wait(lambda: "login:" in console_text(t, 3), 20):
            t.shot("console")
            t.stop("no login prompt; the console shows: %r" % console_text(t, 3)[-200:])
        t.m.type(LIVE_USER + "\n")
        if not t.wait(lambda: re.search(r"\$\s*\Z", console_text(t, 3)), 20):
            t.shot("console")
            t.stop("login as %s with an empty password does not work: %r" % (LIVE_USER, console_text(t, 3)[-200:]))
        t.m.type("systemctl --failed --no-pager\n")
        t.wait(lambda: "loaded units listed" in console_text(t, 3), 15)
        t.shot("console")
        m = re.search(r"(\d+) loaded units listed", console_text(t, 3))
        t.info("systemctl --failed at the console: %s" % (m.group(0) if m else "no answer seen"))
        if not m:
            t.fail("systemctl gives no answer at the console")
        t.m.type("exit\n")
        # the console restarts its login prompt: a switch during that moment is lost
        t.wait(lambda: re.search(r"login:\s*\Z", console_text(t, 3)), 15)
        t.rest(1)
    finally:
        t.m.key("ctrl", "alt", "f%d" % t.xvt)
        t.rest(3)
    if not t.wait(lambda: screen.is_desktop(t.m.screen()), 12):
        t.m.key("ctrl", "alt", "f%d" % t.xvt)
        t.rest(3)
    if not t.wait(lambda: screen.is_desktop(t.m.screen()), 12):
        t.shot("after-console")
        t.fail("the desktop does not come back from the text console")


@step("health", "Failed units, crashes and errors in the logs", final=True)
def health(t):
    if not t.has_guest():
        t.stop("not checked: no contact with the guest")
    ok = lambda s: any(p.search(s) for p, _ in t.accepted)
    for who, user in (("system", False), ("user", True)):
        rc, out = t.g.run("systemctl %s --failed --no-legend --plain" % ("--user" if user else ""), user=user)
        for l in out.splitlines():
            u = l.split()[0] if l.split() else ""
            if "." in u and not ok(u):
                why = t.g.run("journalctl %s -b -u %s -o cat --no-pager | tail -3" % ("--user" if user else "", u), user=user)[1]
                t.fail("%s unit failed: %s: %s" % (who, u, " | ".join(why.split("\n"))[:300]))
    rc, out = t.g.run("ls /var/crash /var/lib/systemd/coredump 2>/dev/null | grep -vE '^$|:$|^\\.lock$'; "
                      "find /home /tmp / -xdev -maxdepth 3 -type f -name 'core*' -size +100k 2>/dev/null | sort -u", timeout=30)
    for l in out.splitlines():
        if re.search(r"\.crash$|core(\.|$)", l) and not ok(l):
            t.fail("crash file: " + l)
    logs = {"journal": t.g.run("journalctl -b -o short --no-pager", timeout=60)[1],
            "xsession-errors": t.g.run("cat ~/.xsession-errors 2>/dev/null", user=True)[1],
            "paneless-setup": t.g.run("cat ~/.config/paneless/setup.log ~/.cache/paneless-hidpi.log 2>/dev/null", user=True)[1]}
    os.makedirs(t.dir + "/logs", exist_ok=True)
    for n, x in logs.items():
        with open("%s/logs/%s.txt" % (t.dir, n), "w") as f:
            f.write(x)
    for table, say, most in ((BAD, t.fail, 4), (ODD, t.info, 1)):
        for pat, what in table:
            hits = {}
            for n, x in logs.items():
                lines = x.splitlines()
                for i, l in enumerate(lines):
                    if re.search(pat, l) and "paneless-smoke" not in l:
                        tail = ""
                        if "Traceback" in l:         # the last line of a traceback says what went wrong
                            tail = next((y for y in lines[i + 1:i + 60] if re.search(r"(Error|Exception|Interrupt)\b[^/]*:|(Error|Exception)\s*$", y)), "")
                        if ok(l) or (tail and ok(tail)):
                            continue
                        key = re.sub(r"\d+", "#", (tail or l)[-160:])
                        hits.setdefault(key, [n, (l.strip()[:200] + (" ... " + tail.strip()[-200:] if tail else "")), 0])[2] += 1
            for n, l, c in list(hits.values())[:most]:
                say("%s (%s, %dx): %s" % (what, n, c, l))
            if len(hits) > most:
                say("%s: %d more kinds, see logs/" % (what, len(hits) - most))
    t.facts["error lines in the journal"] = t.g.run("journalctl -b -p err -q --no-pager | wc -l", timeout=30)[1].strip()


@step("shutdown", "Start > Shut Down, Enter: powers off within %d s" % SHUTDOWN_LIMIT, final=True)
def shutdown(t):
    t.tidy()
    before = t.look()
    open_start(t)
    t.rest(0.5)
    t.m.key("u")
    t.opened(before, r"Shut Down Windows", 15, "shutdown-dialog")
    pop = set(t.g.popups()) if t.has_guest() else set()
    t.m.key("ret")
    t0, shots, note = time.monotonic(), 0, None
    limit = max(SHUTDOWN_LIMIT, 90) * max(1, t.slow)
    while time.monotonic() - t0 < limit:
        if t.m.qmp.event("SHUTDOWN") or t.m.qmp.gone or not t.m.running():
            break
        el = time.monotonic() - t0
        if el > 1.5 + 5 * shots and shots < 5:
            shots += 1
            try:
                t.shot("shutdown-%ds" % round(el))
            except (vm.QmpError, OSError):
                pass
            if shots == 1 and t.has_guest():
                try:
                    if set(t.g.popups()) - pop and "Shut Down Windows" in t.g.windows().values():
                        note = "Enter opened the list in the dialog instead of pressing OK"
                except (guest.GuestGone, OSError):
                    pass
        t.m.qmp.pump(0.3)
    took = time.monotonic() - t0
    ev = t.m.qmp.event("SHUTDOWN")
    if not ev and t.m.running():
        if note:
            t.fail(note)
        t.stop("not powered off %d s after Enter" % took)
    why = (ev or {}).get("data", {}).get("reason", "unknown")
    t.facts["seconds to power off"] = round(took, 1)
    if why == "guest-reset":
        t.fail("the machine restarted instead of powering off")
    elif why not in ("guest-shutdown", "unknown"):
        t.fail("the machine stopped for another reason: " + why)
    if took > SHUTDOWN_LIMIT:
        t.fail("powering off took %.0f s (limit %d s)" % (took, SHUTDOWN_LIMIT))
    else:
        t.info("powered off %.0f s after Enter" % took)


# ======================================================================================================= main
def available_mb():
    m = re.search(r"MemAvailable:\s*(\d+)", open("/proc/meminfo").read())
    return int(m.group(1)) // 1024 if m else 0


def free_vnc(n):
    s = socket.socket()
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", 5900 + n))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iso")
    ap.add_argument("--hidpi", action="store_true", help="2400x1600 with the desktop forced to 2x, like the Pixelbook")
    ap.add_argument("--res", default=None, help="screen size, default 1280x800")
    ap.add_argument("--scale", type=int, choices=(1, 2), default=None, help="expected desktop scale; 2 is forced in the guest")
    ap.add_argument("--vnc", type=int, default=None, help="VNC display to watch along (default: first free one from :40)")
    ap.add_argument("--memory", type=int, default=3072, help="MB, default 3072")
    ap.add_argument("--cpus", type=int, default=4)
    ap.add_argument("--slow", type=float, default=1.0, help="multiply all waiting times (busy host: 2)")
    ap.add_argument("--minutes", type=float, default=15, help="skip the remaining middle steps after this time")
    ap.add_argument("--only", default="", help="comma-separated step names (the start steps always run)")
    ap.add_argument("--skip", default="", help="comma-separated step names")
    ap.add_argument("--force", action="store_true", help="start even if the host has too little free memory")
    ap.add_argument("--out", default=None, help="result folder, default a new one in /var/tmp/paneless-smoke")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    a.iso = os.path.abspath(a.iso)
    a.only, a.skip = set(filter(None, a.only.split(","))), set(filter(None, a.skip.split(",")))
    a.scale = a.scale or (2 if a.hidpi else 1)
    try:
        a.size = tuple(int(v) for v in (a.res or ("2400x1600" if a.hidpi else "1280x800")).split("x"))
        assert len(a.size) == 2
    except (ValueError, AssertionError):
        ap.error("--res must look like 1280x800")
    names = [s[0] for s in STEPS]
    if (a.only | a.skip) - set(names):
        ap.error("unknown step; the steps are: " + " ".join(names))
    problems = []
    if not os.path.isfile(a.iso):
        problems.append("no such ISO: " + a.iso)
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        problems.append("/dev/kvm is not usable")
    if a.vnc is None:
        a.vnc = next((n for n in range(40, 90) if free_vnc(n)), None)
    elif not free_vnc(a.vnc):
        problems.append("VNC display :%d is in use" % a.vnc)
    free = available_mb()
    if free < a.memory + 1024 and not a.force:
        problems.append("only %d MB of host memory available, %d MB needed (--force starts anyway)" % (free, a.memory + 1024))
    base = os.environ.get("SMOKE_WORK", "/var/tmp/paneless-smoke")
    folder = os.path.abspath(a.out) if a.out else "%s/boot-%s%s" % (base, time.strftime("%m%d-%H%M%S"), "-2x" if a.scale == 2 else "")
    if os.path.exists(folder):
        problems.append("the result folder exists already: " + folder)
    if len(folder) > 90:
        problems.append("the result folder's path is too long for a socket")
    if a.dry_run:
        m = vm.Machine(a.iso, folder, a.vnc or 40, a.memory, a.size, a.cpus, scale=a.scale if a.scale > 1 else None)
        print("steps:", " ".join(names)); print("folder:", folder); print("host memory available: %d MB" % free)
        print(" ".join(m.argv))
    if problems:
        print("\n".join("cannot run: " + p for p in problems), file=sys.stderr)
        return 2
    if a.dry_run:
        return 0
    os.makedirs(folder)
    t = Test(a, folder)
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(2))
    print("ISO %s\nresults in %s\nwatch: VNC 127.0.0.1:%d\n" % (a.iso, folder, a.vnc), flush=True)
    began = time.monotonic()
    result = None
    try:
        t.m.start(a.slow)
        result = t.run()
    except RuntimeError as e:
        print("cannot run: %s" % e, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted")
        return 2
    finally:
        t.m.stop()
        for f in ["OVMF_VARS.fd", "screen.png", "qmp.sock", "guest.sock"] + ["cred%d" % i for i in range(len(t.m.creds))]:
            try:
                os.unlink(folder + "/" + f)
            except OSError:
                pass
    print("\n%-14s %-5s %s" % ("step", "", "what is wrong"))
    for r in t.results:
        bad = [x["text"] for x in r["messages"] if x["level"] in ("FAIL", "WARN")]
        print("%-14s %-5s %s" % (r["name"], r["status"], "; ".join(bad)[:230]))
    print("\n%s/index.html" % folder)
    n = {s: sum(r["status"] == s for r in t.results) for s in ("PASS", "WARN", "FAIL", "SKIP")}
    print("%s: %s in %d min %02d s%s" % (result, ", ".join("%d %s" % (v, k) for k, v in n.items() if v),
                                       *divmod(int(time.monotonic() - began), 60), " (partial run)" if a.only or a.skip else ""))
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
