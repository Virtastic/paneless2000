"""The two ways HyperTerminal reaches another computer here: a serial port (termios) and TCP/IP with the Telnet protocol. Both deliver
received bytes to got(data) and report the end with lost(message); nothing runs while the line is silent."""
import errno
import fcntl
import glob
import os
import re
import socket
import struct
import termios

from gi.repository import Gio, GLib

BAUD = {n: getattr(termios, "B%d" % n) for n in (75, 110, 150, 300, 600, 1200, 1800, 2400, 4800, 9600, 19200, 38400, 57600, 115200, 230400,
                                                460800, 921600) if hasattr(termios, "B%d" % n)}
CMSPAR = 0o10000000000


def ports():
    """[(name, device, description)]: COM1... for the built-in ports that exist (as in Device Manager), then the USB adapters."""
    out, used = [], set()
    for p in sorted(glob.glob("/sys/class/tty/ttyS*"), key=lambda p: int(re.sub(r"\D", "", os.path.basename(p)))):
        try:
            if open(p + "/type").read().strip() in ("", "0"):
                continue                                      # an empty slot of the driver, no port behind it
        except OSError:
            continue
        n = int(re.sub(r"\D", "", os.path.basename(p))) + 1
        used.add(n)
        out.append(("COM%d" % n, "/dev/" + os.path.basename(p), "Communications Port"))
    n = 3
    for d in sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*")):
        while n in used:
            n += 1
        used.add(n)
        q = os.path.realpath("/sys/class/tty/%s/device" % os.path.basename(d))
        what = "USB Serial Port"
        for _ in range(4):
            q = os.path.dirname(q)
            try:
                what = open(q + "/product").read().strip() or what
                break
            except OSError:
                pass
        out.append(("COM%d" % n, d, what))
    return out


class Serial:
    def __init__(self, dev, cfg, got, lost):
        self.got, self.lost, self.out, self.w = got, lost, b"", 0
        self.fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            fcntl.ioctl(self.fd, termios.TIOCEXCL)            # one program at a time, as with a COM port
            self.configure(cfg)
        except Exception:
            os.close(self.fd)
            raise
        self.r = GLib.io_add_watch(self.fd, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._read)

    def configure(self, c):
        a = termios.tcgetattr(self.fd)
        bits = {5: termios.CS5, 6: termios.CS6, 7: termios.CS7, 8: termios.CS8}[int(c["bits"])]
        cf = bits | termios.CREAD | termios.CLOCAL | (termios.CSTOPB if c["stop"] != "1" else 0)
        cf |= {"None": 0, "Even": termios.PARENB, "Odd": termios.PARENB | termios.PARODD, "Mark": termios.PARENB | termios.PARODD | CMSPAR,
               "Space": termios.PARENB | CMSPAR}[c["parity"]]
        cf |= termios.CRTSCTS if c["flow"] == "Hardware" else 0
        i = termios.IXON | termios.IXOFF if c["flow"] == "Xon / Xoff" else 0
        i |= termios.INPCK | termios.ISTRIP if c["parity"] != "None" and int(c["bits"]) < 8 else termios.IGNPAR
        sp = BAUD[int(c["speed"])]
        cc = a[6]
        cc[termios.VMIN], cc[termios.VTIME] = 1, 0
        termios.tcsetattr(self.fd, termios.TCSANOW, [i, 0, cf, 0, sp, sp, cc])
        termios.tcflush(self.fd, termios.TCIOFLUSH)

    def _read(self, _fd, cond):
        try:
            d = os.read(self.fd, 65536)
        except BlockingIOError:
            return True
        except OSError:
            d = b""
        if not d:                                             # the adapter was pulled out
            self.r = 0
            self.close()
            self.lost("")
            return False
        self.got(d)
        return True

    def write(self, d):
        self.out += d
        if not self.w:
            self._write()

    def _write(self, *_):
        try:
            n = os.write(self.fd, self.out)
            self.out = self.out[n:]
        except BlockingIOError:
            pass
        except OSError:
            self.out = b""
        if self.out and not self.w:
            self.w = GLib.io_add_watch(self.fd, GLib.PRIORITY_DEFAULT, GLib.IO_OUT, self._write)
        elif not self.out:
            self.w = 0
        return bool(self.out)

    def close(self):
        for s in (self.r, self.w):
            if s:
                GLib.source_remove(s)
        self.r = self.w = 0
        if self.fd >= 0:
            try:
                termios.tcflush(self.fd, termios.TCOFLUSH)
            except termios.error:
                pass
            os.close(self.fd)
            self.fd = -1


IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
BINARY, ECHO, SGA, TTYPE, NAWS = 0, 1, 3, 24, 31


class Telnet:
    """RFC 854 with the options a terminal needs: echo by the host, suppress go-ahead, terminal type, window size, binary."""

    def __init__(self, host, port, ident, got, lost, up, size=(80, 24)):
        self.got, self.lost, self.up, self.ident, self.size = got, lost, up, ident, size
        self.buf, self.out, self.sock, self.r, self.w = b"", b"", None, 0, 0
        self.telnet = port == 23                              # another port may be a plain service: answer options, never start them
        self.me, self.him = set(), set()
        self.cancel = Gio.Cancellable()
        Gio.SocketClient(timeout=30).connect_to_host_async("[%s]" % host if ":" in host else host, port, self.cancel, self._up)

    def _up(self, c, res):
        try:
            self.con = c.connect_to_host_finish(res)
        except GLib.Error as e:
            if not self.cancel.is_cancelled():
                self.lost(e.message or "failed")
            return
        gs = self.con.get_socket()
        gs.set_timeout(0)
        gs.set_keepalive(True)
        self.sock = socket.socket(fileno=os.dup(gs.get_fd()))
        self.sock.setblocking(False)
        self.r = GLib.io_add_watch(self.sock.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._read)
        self.up()
        if self.telnet:
            self._ask(WILL, TTYPE), self._ask(WILL, NAWS), self._ask(DO, SGA)

    def _ask(self, verb, opt):
        (self.me if verb == WILL else self.him).add(opt)
        self._raw(bytes((IAC, verb, opt)))

    def _read(self, _fd, _cond):
        try:
            d = self.sock.recv(65536)
        except BlockingIOError:
            return True
        except OSError:
            d = b""
        if not d:
            self.r = 0
            self.close()
            self.lost("")
            return False
        self.buf += d
        t = self._parse()
        if t:
            self.got(t)
        return True

    def _parse(self):
        b, out, i = self.buf, bytearray(), 0
        while i < len(b):
            if b[i] != IAC:
                j = b.find(IAC, i)
                j = len(b) if j < 0 else j
                out += b[i:j]
                i = j
                continue
            if i + 1 >= len(b):
                break
            c = b[i + 1]
            if c == IAC:
                out.append(IAC)
                i += 2
            elif c in (DO, DONT, WILL, WONT):
                if i + 2 >= len(b):
                    break
                self._option(c, b[i + 2])
                i += 3
            elif c == SB:
                e = b.find(bytes((IAC, SE)), i)
                if e < 0:
                    if len(b) - i > 4096:
                        i = len(b)
                    break
                self._sub(b[i + 2:e])
                i = e + 2
            else:
                i += 2
        self.buf = b[i:]
        t = bytes(out)
        return t.replace(b"\r\0", b"\r")

    def _option(self, verb, o):
        if verb == DO:
            ok = o in (TTYPE, NAWS, SGA, BINARY)
            if o not in self.me:
                self._raw(bytes((IAC, WILL if ok else WONT, o)))
            if ok:
                self.me.add(o)
                if o == NAWS:
                    self._raw(bytes((IAC, SB, NAWS)) + struct.pack(">HH", *self.size).replace(b"\xff", b"\xff\xff") + bytes((IAC, SE)))
            else:
                self.me.discard(o)
        elif verb == DONT:
            if o in self.me:
                self.me.discard(o)
                self._raw(bytes((IAC, WONT, o)))
        elif verb == WILL:
            ok = o in (ECHO, SGA, BINARY)
            if o not in self.him:
                self._raw(bytes((IAC, DO if ok else DONT, o)))
            if ok:
                self.him.add(o)
        elif o in self.him:
            self.him.discard(o)
            self._raw(bytes((IAC, DONT, o)))

    def _sub(self, s):
        if s[:2] == bytes((TTYPE, 1)):
            self._raw(bytes((IAC, SB, TTYPE, 0)) + self.ident.encode("ascii", "replace") + bytes((IAC, SE)))

    @property
    def host_echo(self):
        return ECHO in self.him or not self.telnet

    def write(self, d):
        d = d.replace(b"\xff", b"\xff\xff")
        self._raw(d.replace(b"\r", b"\r\0") if BINARY not in self.me and self.telnet and b"\r\n" not in d else d)

    def _raw(self, d):
        self.out += d
        if not self.w and self.sock is not None:
            self._write()

    _write_err = (errno.EAGAIN, errno.EWOULDBLOCK)

    def _write(self, *_):
        try:
            n = self.sock.send(self.out)
            self.out = self.out[n:]
        except OSError as e:
            if e.errno not in self._write_err:
                self.out = b""
        if self.out and not self.w:
            self.w = GLib.io_add_watch(self.sock.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_OUT, self._write)
        elif not self.out:
            self.w = 0
        return bool(self.out)

    def close(self):
        self.cancel.cancel()
        for s in (self.r, self.w):
            if s:
                GLib.source_remove(s)
        self.r = self.w = 0
        if self.sock is not None:
            self.sock.close()
            self.sock = None
            self.con.close(None)
