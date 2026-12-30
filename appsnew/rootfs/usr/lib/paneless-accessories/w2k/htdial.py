"""HyperTerminal's telephone calls: the Connect box (dialog 2800), the box that dials (3000) and Wait for a Call, through a modem of Phone and
Modem Options (tapi.py) with the dialling rules of the location.  A number is dialled only after a click on Dial; the box shows what is dialled."""
import os
import subprocess
import sys
import termios
import threading
import time

from gi.repository import GLib, Gtk

from .commlink import Serial

sys.path.insert(0, "/usr/lib/paneless/cpl2") if "/usr/lib/paneless/cpl2" not in sys.path else None
try:
    import tapi
    import tapirules
except ImportError:                                               # an older Control Panel: HyperTerminal works as before, without modems
    tapi = None
KEY = "modem:"


def modems():
    return [(KEY + m["id"], m["name"]) for m in tapi.modems()] if tapi else []


def is_modem(via):
    return bool(tapi) and via.startswith(KEY)


def find(via):
    m = tapi.modem(via[len(KEY):]) if is_modem(via) else None
    return m if m and m.get("dev") else None


def countries():
    return [(str(c.id), c.name) for c in tapi.countries()] if tapi else []


def home():
    loc = tapi.current() if tapi else None
    return (str(loc["country"]), loc["area"]) if loc else (str(tapi.home_country()) if tapi else "1", "")


def number(s):
    """what tapi.translate() takes"""
    if s["usecodes"]:
        return tapi.country(int(s["country"])).code, s["area"], s["phone"]
    return s["phone"]


class ModemLink(Serial):
    """the open line of a call that is connected"""

    def __init__(self, line, got, lost):
        self.keep, fd = line.lent, line.detach()                  # keep: the Fax Service gets its modem back when this goes
        self.first, self.had_carrier, self.tail = line.rest, False, b""
        a = termios.tcgetattr(fd)
        a[6][termios.VMIN] = 1
        termios.tcsetattr(fd, termios.TCSANOW, a)
        self.got, self.lost, self.out, self.w, self.fd = self.data, lost, b"", 0, fd
        self.show = got
        self.r = GLib.io_add_watch(fd, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._read)
        self.watch = GLib.timeout_add(700, self.carrier)
        if self.first:
            GLib.idle_add(lambda: self.data(self.first) and False)

    def configure(self, _cfg):
        pass                                                      # the speed between the computer and the modem stays

    def data(self, d):
        self.tail = (self.tail + d)[-40:]
        self.show(d)
        if self.tail.endswith(b"\r\nNO CARRIER\r\n"):              # the modem itself says it: the other side has hung up
            GLib.idle_add(lambda: self.gone() and False)

    def carrier(self):
        import fcntl
        import struct
        try:
            on = struct.unpack("I", fcntl.ioctl(self.fd, termios.TIOCMGET, b"\0" * 4))[0] & termios.TIOCM_CD
        except (OSError, ValueError):
            return True
        if self.had_carrier and not on:
            self.watch = 0
            self.gone()
            return False
        self.had_carrier = bool(on)
        return True

    def gone(self):
        if self.fd >= 0:
            self.close()
            self.lost("")

    def close(self):
        fd = os.dup(self.fd) if self.fd >= 0 else -1
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = 0
        super().close()
        if fd >= 0:
            threading.Thread(target=hang, args=(fd, self.keep)).start()
        self.keep = None


def hang(fd, _keep):
    """in a thread that the program waits for at its end: DTR off, then the escape and ATH for a modem that does not mind DTR"""
    import fcntl
    import struct
    try:
        fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("I", termios.TIOCM_DTR))
    except OSError:
        pass
    time.sleep(1.1)
    try:
        fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("I", termios.TIOCM_DTR))
    except OSError:
        pass
    try:
        os.write(fd, b"+++")
        time.sleep(1.1)
        os.write(fd, b"ATH\r")
        time.sleep(.3)
    except OSError:
        pass
    try:
        termios.tcflush(fd, termios.TCIOFLUSH)
    except termios.error:
        pass
    os.close(fd)


class Connect:
    """dialog 2800.  run() -> what to dial or None"""

    def __init__(self, win, H):
        self.win, self.H = win, H
        d = self.d = H.mssans(H.dialog(win, "hypertrm", 2800, custom={101: lambda c: H.icon_image(win.s["icon"])}))
        p = self.p = d.page
        p.click(117, lambda *_: d.response(Gtk.ResponseType.OK))
        p.click(106, self.modify)
        p.click(109, self.rules)
        p.w[108].connect("changed", self.chosen)
        p.w[117].set_can_default(True)
        p.w[117].grab_default()
        self.busy = False
        self.fill()

    def fill(self):
        s, t = self.win.s, tapi.load()
        self.busy = True
        self.p.text(103, s["name"])
        cur = tapi.current(t)
        self.p.combo(108, [(str(x["id"]), x["name"]) for x in t["locations"]], str(cur["id"]) if cur else None)
        self.busy = False
        card = next((c["name"] for c in t["cards"] if cur and c["id"] == cur["card"]), "") if cur and cur["card"] else "None (Direct Dial)"
        self.p.text(110, card)
        self.what = tapi.translate(number(s), cur)
        self.p.text(105, self.what.shown)
        self.p.sensitive(117, bool(tapi.digits(self.what.dial)))

    def chosen(self, c):
        if self.busy or not c.get_active_id():
            return
        t = tapi.load()
        t["current"] = int(c.get_active_id())
        tapi.save(t)
        self.fill()

    def modify(self):
        self.win.properties(self.d)
        self.fill()

    def rules(self):
        p = subprocess.Popen(["paneless-cpl2", "telephon"])

        def look():
            if p.poll() is None:
                return True
            if self.d is not None:
                self.fill()
            return False
        GLib.timeout_add(400, look)

    def run(self):
        self.d.show_all()
        r = self.d.run()
        self.d.destroy()
        self.d = None
        return self.what if r == Gtk.ResponseType.OK else None


class Dial:
    """dialog 3000: dials, shows how it goes and dials again when the line is busy and the connection asks for it.  run() -> an open tapi.Line"""

    def __init__(self, win, H, m, what):
        self.win, self.H, self.m, self.what, self.line, self.left = win, H, m, what, None, 0
        self.over, self.round = False, 0
        d = self.d = H.mssans(H.dialog(win, "hypertrm", 3000, custom={101: lambda c: H.icon_image(win.s["icon"])}))
        for i, t in ((103, win.s["name"]), (104, what.shown), (105, m["name"])):
            d.page.text(i, t)
        d.page.sensitive(1, False)
        self.ok = d.page.w[1]
        self.ok.connect("clicked", lambda *_: GLib.idle_add(self.start))
        d.connect("response", self.answer)

    def answer(self, _d, r):
        if r != Gtk.ResponseType.OK:
            self.over = True
            if self.line:
                self.line.stop()
            Gtk.main_quit()

    def say(self, t):
        self.d.page.text(110, t)

    def start(self):
        if self.over:
            return False
        self.left, self.round = 0, self.round + 1
        self.d.page.sensitive(1, False)
        self.say(self.H.S(902))
        n = self.round
        threading.Thread(target=self.call, args=(n,), daemon=True).start()
        return False

    def call(self, n):
        line, r = None, "gone"
        try:
            line = self.line = tapi.open_line(self.m)
            r = "gone" if not line.setup(self.m) else "stopped" if self.over else line.dial(self.what.dial, 90)
        except tapi.NoModem as e:
            r = "used" if "busy" in str(e).lower() else "gone"
        if r != "connect" or self.over:
            self.line = None
            if line:
                if r == "connect":
                    line.stopped.clear()
                    line.hangup()
                line.close()
        GLib.idle_add(self.result, r)

    def result(self, r):
        if self.over:
            return False
        if r == "connect":
            self.over = True
            Gtk.main_quit()
            return False
        S = self.H.S
        self.say({"busy": S(904), "noanswer": S(907), "nodialtone": S(908), "nocarrier": S(907), "gone": S(620).replace("\n", " "), "used": S(609)}.get(r, S(513)))
        self.d.page.sensitive(1, True)
        if r == "busy" and self.win.s["redial"] and self.round < 11:
            self.left = 6
            GLib.timeout_add(1000, self.count, self.round)
        return False

    def count(self, n):
        if self.over or n != self.round or not self.left:
            return False
        self.left -= 1
        if not self.left:
            self.start()
            return False
        self.say(self.H.S(909).replace("%d", str(self.left)))
        return True

    def run(self):
        self.d.show_all()
        self.start()
        Gtk.main()
        self.d.destroy()
        return self.line


class Waiting:
    """Call > Wait for a Call: the modem listens, and the first ring is answered.  It starts and ends with a click only"""

    def __init__(self, m, up, failed):
        self.m, self.up, self.failed, self.line, self.over = m, up, failed, None, False
        threading.Thread(target=self.run, daemon=True).start()

    def stop(self):
        self.over = True
        if self.line:
            self.line.stop()

    def run(self):
        line = None
        try:
            line = self.line = tapi.open_line(self.m)
            if not line.setup(self.m):
                raise tapi.NoModem("gone")
            line.command("ATS0=0")
            while not self.over:
                if any(t.startswith("RING") for t in line.lines(2)) and not self.over:
                    if line.command("ATA", 60)[0] == "CONNECT":
                        GLib.idle_add(lambda: self.up(line) and False)
                        return
        except tapi.NoModem as e:
            GLib.idle_add(lambda e=e: self.failed("busy" in str(e).lower()) and False)
        if line:
            line.stopped.clear()
            line.close()


def configure(parent, via):
    """the Properties of the modem, as on the Modems tab of Phone and Modem Options"""
    import modemprops
    m = tapi.modem(via[len(KEY):])
    if m:
        modemprops.ModemProperties(parent, m)
