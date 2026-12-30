"""HyperTerminal's Send File and Receive File: Xmodem, 1K Xmodem and Ymodem, written from the protocol descriptions (Christensen 1977,
Forsberg 1988) over whatever line is open. Zmodem and Kermit are not here."""
import os
import time

from .common import (HILIGHT, SHADOW, Gdk, GLib, Gtk, FACE, fill, message)
from .res import dialog, w2kdlg

SOH, STX, EOT, ACK, NAK, CAN, CRC = 1, 2, 4, 6, 21, 24, 67
PROTO = (270, 271, 272)                                       # 1K Xmodem, Xmodem, Ymodem


def S(n):
    return w2kdlg().S("hypertrm", n)


def crc16(d):
    c = 0
    for b in d:
        c ^= b << 8
        for _ in range(8):
            c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xffff
    return c


class Meter(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.v = 0
        self.connect("draw", self._draw)

    def set(self, v):
        self.v = max(0, min(1, v))
        self.queue_draw()

    def _draw(self, w, cr):
        a = w.get_allocation()
        fill(cr, 0, 0, a.width, a.height, FACE)
        fill(cr, 0, 0, a.width, 1, SHADOW); fill(cr, 0, 0, 1, a.height, SHADOW)
        fill(cr, 0, a.height - 1, a.width, 1, HILIGHT); fill(cr, a.width - 1, 0, 1, a.height, HILIGHT)
        fill(cr, 2, 2, int((a.width - 4) * self.v), a.height - 4, (0x0a / 255, 0x24 / 255, 0x6a / 255))


class Transfer:
    """One transfer: packets on one side, HyperTerminal's progress window on the other. win.xfer gets every received byte."""
    dlg = 1200

    def __init__(self, win, title, name, size=0):
        self.win, self.size, self.done, self.buf, self.errors, self.total_err, self.t0, self.timer = win, size, 0, b"", 0, 0, time.monotonic(), 0
        self.packet, self.bps, self.over = 0, False, False
        d = self.d = dialog(win, "hypertrm", self.dlg, title=title, custom={161: lambda c: Meter()})
        self.p = p = d.page
        p.get_style_context().add_class("w2k-mssans")
        p.text(126, name)
        p.click(103, lambda: self.cancel())
        p.click(106, self.unit)
        if 196 in p.w and size:
            p.text(196, "%dK" % ((size + 1023) // 1024))
        p.text(191, S(244))
        d.connect("delete-event", lambda *_: self.cancel() or True)
        self.clock = GLib.timeout_add(500, self.show)
        win.xfer = self
        win.update()
        self.show()
        d.show_all()

    def unit(self):
        self.bps = not self.bps
        self.show()

    def show(self):
        p, t = self.p, time.monotonic() - self.t0
        cps = self.done / t if t > .2 else 0
        clock = lambda s: "%02d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)
        p.text(141, str(self.packet))
        p.text(171, clock(int(t)))
        p.text(181, "%d %s" % (cps * (10 if self.bps else 1), "bps" if self.bps else "cps"))
        p.text(186, str(self.errors))
        p.text(146, str(self.total_err))
        if self.size:
            p.text(162, "%dK of %dK" % (self.done // 1024, (self.size + 1023) // 1024))
            if 176 in p.w:
                p.text(176, clock(int((self.size - self.done) / cps)) if cps else "")
            if 161 in p.w:
                p.w[161].set(self.done / self.size)
        else:
            p.text(162, "%dK" % (self.done // 1024))
        return True

    def put(self, d):
        if self.win.link:
            self.win.link.write(d)

    def wait(self, s, cb):
        if self.timer:
            GLib.source_remove(self.timer)

        def go():
            self.timer = 0
            cb()
            return False
        self.timer = GLib.timeout_add(int(s * 1000), go) if cb else 0

    def error(self, sid):
        self.errors += 1
        self.total_err += 1
        self.p.text(201, S(sid))
        if self.errors > 10:
            self.put(bytes((CAN, CAN, CAN)))
            self.finish(379)
            return False
        return True

    def cancel(self):
        self.put(bytes((CAN,) * 5 + (8,) * 5))
        self.finish(377)

    def finish(self, sid):
        """sid: 0 = everything arrived, else why not."""
        if self.over:
            return
        self.over = True
        if self.timer:
            GLib.source_remove(self.timer)
        GLib.source_remove(self.clock)
        self.close_file()
        self.win.xfer = None
        self.d.destroy()
        self.win.update()
        self.result = sid
        if sid and sid != 377:
            GLib.idle_add(lambda: message(self.win, S(100), S(sid), "warning") and False)

    def close_file(self):
        pass


class Send(Transfer):
    def __init__(self, win, path, proto):
        self.f = open(path, "rb")
        self.path, self.proto = path, proto
        self.crc, self.last, self.stage = None, None, "start"
        super().__init__(win, S(257).replace("%1", S(proto)).replace("%2", win.s["name"]), os.path.basename(path), os.fstat(self.f.fileno()).st_size)
        self.wait(60, lambda: self.finish(380))

    def close_file(self):
        self.f.close()

    def got(self, d):
        for c in d:
            if self.over:
                return
            if c == CAN:
                self.cans = getattr(self, "cans", 0) + 1
                if self.cans >= 2:
                    self.finish(376)
                continue
            self.cans = 0
            if self.stage == "start" and c in (CRC, NAK):
                self.crc = c == CRC
                self.p.text(191, S(244 if self.crc else 245))
                self.t0 = time.monotonic()
                self.stage = "data"
                if self.proto == 272:
                    self.stage = "name"
                    self.block(0, os.path.basename(self.path).encode("utf-8", "replace")[:100] + b"\0%d\0" % self.size, b"\0")
                else:
                    self.next()
            elif self.stage == "name" and c == ACK:
                self.stage = "go"
            elif self.stage == "go" and c == CRC:
                self.stage = "data"
                self.next()
            elif self.stage == "data" and c == ACK:
                self.errors = 0
                self.done = min(self.size, self.f.tell())
                self.next()
            elif self.stage in ("data", "name") and c == NAK or self.stage == "eot" and c == NAK:
                if self.error(502):
                    self.again()
            elif self.stage == "eot" and c == ACK:
                if self.proto == 272:
                    self.stage = "batch"
                else:
                    self.show()
                    self.finish(0)
            elif self.stage == "batch" and c == CRC:
                self.block(0, b"", b"\0")
                self.stage = "bye"
            elif self.stage == "bye" and c == ACK:
                self.finish(0)

    def next(self):
        big = self.proto in (270, 272) and self.crc
        d = self.f.read(1024 if big else 128)
        if not d:
            self.stage, self.last = "eot", bytes((EOT,))
            self.again()
            return
        self.packet += 1
        self.block(self.packet & 255, d, b"\x1a")

    def block(self, n, d, pad):
        k = 1024 if len(d) > 128 else 128
        d = d.ljust(k, pad)
        t = crc16(d).to_bytes(2, "big") if self.crc else bytes((sum(d) & 255,))
        self.last = bytes((STX if k == 1024 else SOH, n, 255 - n)) + d + t
        self.again()

    def again(self):
        self.put(self.last)
        self.wait(15, lambda: self.error(501) and self.again())


class Receive(Transfer):
    dlg = 1500

    def __init__(self, win, folder, name, proto):
        self.folder, self.proto, self.f, self.want, self.left = folder, proto, None, 0 if proto == 272 else 1, None
        self.crc, self.tries, self.started, self.files = True, 0, False, 0
        if proto == 272:
            self.dlg = 1300
        else:
            self.open(name)
        super().__init__(win, S(256).replace("%1", S(proto)).replace("%2", win.s["name"]), name or "")
        self.call()

    def open(self, name):
        name = os.path.basename(name.replace("\\", "/")).lstrip(".") or "RECEIVED"
        base, ext = os.path.splitext(name)
        p, n = os.path.join(self.folder, name), 0
        while self.proto == 272 and os.path.exists(p):         # never over a file that is there
            n += 1
            p = os.path.join(self.folder, "%s%d%s" % (base, n, ext))
        self.f, self.path = open(p, "wb"), p

    def close_file(self):
        if self.f:
            self.f.close()
            self.f = None

    def call(self):
        """Ask the sender to begin: C = with CRC; an old Xmodem that does not answer gets NAK = checksum."""
        self.tries += 1
        if self.tries > 20:
            self.finish(380)
            return
        self.crc = self.proto == 272 or self.tries <= 4
        self.p.text(191, S(244 if self.crc else 245))
        self.put(bytes((CRC if self.crc else NAK,)))
        self.wait(3, self.call)

    def got(self, d):
        self.buf += d
        while self.buf and not self.over:
            c = self.buf[0]
            if c in (SOH, STX):
                k = 1024 if c == STX else 128
                n = 3 + k + (2 if self.crc else 1)
                if len(self.buf) < n:
                    self.wait(5, self.bad)
                    return
                b, self.buf = self.buf[:n], self.buf[n:]
                body = b[3:3 + k]
                good = b[1] ^ b[2] == 255 and b[3 + k:] == (crc16(body).to_bytes(2, "big") if self.crc else bytes((sum(body) & 255,)))
                if not good:
                    self.bad()
                    return
                self.take(b[1], body)
            elif c == EOT:
                self.buf = self.buf[1:]
                self.put(bytes((ACK,)))
                if self.proto != 272:
                    self.finish(0)
                    return
                self.close_file()
                self.files += 1
                self.want, self.started, self.tries = 0, False, 0
                self.call()
            elif c == CAN:
                if len(self.buf) < 2:
                    return
                if self.buf[1] == CAN:
                    self.finish(376)
                    return
                self.buf = self.buf[1:]
            else:
                self.buf = self.buf[1:]                        # noise between packets

    def bad(self):
        self.buf = b""
        if self.error(503):
            self.put(bytes((NAK,)))
            self.wait(10, self.bad)

    def take(self, n, d):
        if self.proto == 272 and self.f is None:               # the header packet: name, size
            if n != 0:
                self.put(bytes((ACK,)))
                return
            name, _, rest = d.partition(b"\0")
            if not name:                                      # an empty one: that was the last file
                self.put(bytes((ACK,)))
                self.finish(0)
                return
            s = rest.split(b"\0")[0].split(b" ")[0]
            self.size = self.left = int(s) if s.isdigit() else None
            self.size = self.size or 0
            try:
                self.open(name.decode("utf-8", "replace"))
            except OSError:
                self.put(bytes((CAN,) * 3))
                self.finish(385)
                return
            self.p.text(111, name.decode("utf-8", "replace"))
            self.p.text(126, self.path)
            self.done, self.want, self.tries, self.t0 = 0, 1, 0, time.monotonic()
            self.put(bytes((ACK,)))
            self.call()
            return
        if n == self.want - 1 & 255 and self.started:          # it did not see our answer and sent it again
            self.put(bytes((ACK,)))
            self.wait(10, self.bad)
            return
        if n != self.want & 255:
            self.put(bytes((CAN,) * 3))
            self.finish(381)
            return
        self.started = True
        if self.left is not None:
            d = d[:self.left]
            self.left -= len(d)
        try:
            self.f.write(d)
        except OSError:
            self.put(bytes((CAN,) * 3))
            self.finish(384)
            return
        self.done += len(d)
        self.packet += 1
        self.want += 1
        self.errors = 0
        self.put(bytes((ACK,)))
        self.wait(10, self.bad)


def documents():
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser("~")


last = {"proto": 271, "folder": None}


def list_keys(p, pairs):
    """Alt+letter of a label moves to its drop-down list (GTK finds no target there: the field of the list takes no focus)."""
    def go(combo):
        found = []

        def look(c):
            if isinstance(c, Gtk.ToggleButton):
                found.append(c)
            elif isinstance(c, Gtk.Container):
                c.forall(look)
        combo.forall(look)
        if found:
            found[0].grab_focus()
        return True
    for lab, box in pairs:
        p.w[lab].connect("mnemonic-activate", lambda _l, _again, box=box: go(p.w[box]))


def default(d, cid, entry=None):
    """The template's default button: black ring, and Enter in the field presses it."""
    b = d.page.w[cid]
    b.set_can_default(True)
    d.set_default(b)
    b.grab_default()
    if entry:
        d.page.w[entry].set_activates_default(True)


def ask_send(win):
    d = dialog(win, "hypertrm", 100, closers=(108,))
    p = d.page
    p.get_style_context().add_class("w2k-mssans")
    p.text(107, os.path.basename(last["folder"] or documents()))
    p.combo(104, [(n, S(n)) for n in PROTO], last["proto"])
    p.sensitive(1, False)
    list_keys(p, ((103, 104),))
    ok = p.w[108]
    ok.set_sensitive(False)
    default(d, 108, 101)
    p.w[101].connect("changed", lambda e: ok.set_sensitive(bool(e.get_text().strip())))

    def browse():
        fn = win.files(S(205), False, pats=((200, 201),), start=last["folder"] or documents())
        if fn:
            last["folder"] = os.path.dirname(fn)
            p.text(101, fn)
    p.click(102, browse)
    d.show_all()
    fn = None
    if d.run() == 108:
        fn, last["proto"] = os.path.join(last["folder"] or documents(), os.path.expanduser(p.text(101).strip())), int(p.w[104].get_active_id())
    d.destroy()
    if fn:
        try:
            Send(win, fn, last["proto"])
        except OSError:
            message(win, S(100), S(385), "error")


def ask_receive(win):
    d = dialog(win, "hypertrm", 200, closers=(106,))
    p = d.page
    p.get_style_context().add_class("w2k-mssans")
    p.text(101, last["folder"] or documents())
    p.combo(104, [(n, S(n)) for n in PROTO], last["proto"])
    p.sensitive(105, False)
    list_keys(p, ((103, 104),))

    def browse():
        c = Gtk.FileChooserDialog(title=S(203), transient_for=d, action=Gtk.FileChooserAction.SELECT_FOLDER)
        c.add_button("Cancel", Gtk.ResponseType.CANCEL)
        c.add_button("OK", Gtk.ResponseType.OK)
        if c.run() == Gtk.ResponseType.OK:
            p.text(101, c.get_filename())
        c.destroy()
    p.click(102, browse)
    d.show_all()
    default(d, 106, 101)
    p.w[106].grab_focus()
    r = d.run()
    fd, last["proto"] = os.path.expanduser(p.text(101).strip()), int(p.w[104].get_active_id())
    d.destroy()
    if r != 106:
        return
    if not os.path.isdir(fd):
        message(win, S(100), S(110).split(".")[0].replace("%s", fd) + ".", "warning")
        return
    last["folder"], name = fd, None
    if last["proto"] != 272:                                  # Xmodem does not carry a file name
        d = dialog(win, "hypertrm", 400)
        d.page.get_style_context().add_class("w2k-mssans")
        q, ok = d.page, d.page.w[1]
        q.text(102, fd)
        q.w[102].get_style_context().add_class("w2k-flat")       # read-only and without an edge in the template
        q.w[104].set_activates_default(True)
        ok.set_sensitive(False)
        q.w[104].connect("changed", lambda e: ok.set_sensitive(bool(e.get_text().strip())))
        d.show_all()
        q.w[104].grab_focus()
        r = d.run()
        fd, name = os.path.expanduser(q.text(102).strip()), q.text(104).strip()
        d.destroy()
        if r != Gtk.ResponseType.OK or not name:
            return
        if os.path.exists(os.path.join(fd, name)) and message(win, S(100), S(107).replace("%s", name).replace("\r", "\n"), "question", ("Yes", "No")) != "Yes":
            return
    try:
        Receive(win, fd, name, last["proto"])
    except OSError:
        message(win, S(100), S(385), "error")
