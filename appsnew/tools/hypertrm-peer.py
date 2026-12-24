#!/usr/bin/python3
"""Test only: the other computer, inside the harness sandbox.
  serial       a pseudo terminal linked as /dev/ttyUSB0: echoes, answers OK to a line, "stty" shows the port settings it was given,
               and rx/rb/sx/sb run its own small Xmodem/Ymodem (written apart from the program's)
  telnet PORT  a Telnet server that asks for terminal type and window size and then runs a shell"""
import fcntl
import os
import pty
import select
import socket
import struct
import subprocess
import sys
import termios
import time
import tty

LOG = open("/tmp/t/peer.log", "ab", 0)


def crc(d):
    c = 0
    for b in d:
        for i in range(8):
            f = (c >> 15 & 1) ^ (b >> (7 - i) & 1)
            c = c << 1 & 0xffff
            if f:
                c ^= 0x1021
    return struct.pack(">H", c)


def rd(fd, n, t=10):
    o = b""
    while len(o) < n:
        if not select.select([fd], [], [], t)[0]:
            return o
        o += os.read(fd, n - len(o))
    return o


def rx(fd, path, y=False):
    """Take a file from HyperTerminal's Send File; refuses the first Xmodem packet once, to test the retry."""
    out, first, head, size = b"", True, y, None
    os.write(fd, b"C")
    while True:
        c = rd(fd, 1)
        if c == b"\x04":
            os.write(fd, b"\x06")
            break
        k = 1024 if c == b"\x02" else 128
        b = rd(fd, k + 4)
        if first and not y:
            first = False
            os.write(fd, b"\x15")
            continue
        if b[0] ^ b[1] != 255 or crc(b[2:2 + k]) != b[2 + k:]:
            LOG.write(b"BAD PACKET\n")
            os.write(fd, b"\x15")
            continue
        if head:
            name, rest = b[2:2 + k].split(b"\0")[:2]
            size, head = int(rest.split()[0]), False
            LOG.write(b"ymodem name %r size %d\n" % (name, size))
            os.write(fd, b"\x06C")
            continue
        out += b[2:2 + k]
        os.write(fd, b"\x06")
    if y:
        out = out[:size]
        os.write(fd, b"C")
        rd(fd, 133)
        os.write(fd, b"\x06")
    open(path, "wb").write(out)
    LOG.write(b"received %d\n" % len(out))


def sx(fd, data, y=None):
    """Send a file to HyperTerminal's Receive File; the third packet goes out once with a wrong checksum."""
    def wait(ok):
        while True:
            c = rd(fd, 1, 30)
            if not c or c in ok:
                return c

    def pkt(n, d, k=128, spoil=False, pad=b"\x1a"):
        d = d.ljust(k, pad)
        while True:
            t = crc(d)
            if spoil:
                t, spoil = bytes((t[0] ^ 255, t[1])), False
            os.write(fd, (b"\x02" if k == 1024 else b"\x01") + bytes((n & 255, 255 - (n & 255))) + d + t)
            a = wait(b"\x06\x15")
            if a != b"\x15":
                return
    wait(b"C")
    if y:
        pkt(0, y.encode() + b"\0%d\0" % len(data), pad=b"\0")
        wait(b"C")
    k = 1024 if y else 128
    for i in range(0, len(data), k):
        pkt(i // k + 1, data[i:i + k], k, spoil=i == 2 * k)
    os.write(fd, b"\x04")
    wait(b"\x06")
    if y:
        wait(b"C")
        pkt(0, b"", pad=b"\0")
    LOG.write(b"sent %d\n" % len(data))


def settings(s):
    a = termios.tcgetattr(s)
    speed = {getattr(termios, "B%d" % n): n for n in (300, 1200, 9600, 19200, 57600, 115200)}.get(a[4], 0)
    bits = {termios.CS5: 5, termios.CS6: 6, termios.CS7: 7, termios.CS8: 8}[a[2] & termios.CSIZE]
    return b"speed %d bits %d stop2 %d parity %d odd %d rtscts %d ixon %d" % (
        speed, bits, bool(a[2] & termios.CSTOPB), bool(a[2] & termios.PARENB), bool(a[2] & termios.PARODD), bool(a[2] & termios.CRTSCTS),
        bool(a[0] & termios.IXON))


def serial():
    m, s = pty.openpty()
    tty.setraw(s)
    try:
        os.unlink("/dev/ttyUSB0")
    except OSError:
        pass
    os.symlink(os.ttyname(s), "/dev/ttyUSB0")
    line = b""
    while True:
        while not select.select([m], [], [], .5)[0]:
            fcntl.ioctl(s, termios.TIOCNXCL)                   # a real port forgets "exclusive" when its last user is gone; this one is kept open
        for c in os.read(m, 4096):
            c = bytes((c,))
            LOG.write(b"key %r\n" % c)
            if c != b"\r":
                line += c
                os.write(m, c)
                continue
            cmd, line = line.strip(), b""
            if cmd == b"stty":
                o = settings(s)
                LOG.write(o + b"\n")
                os.write(m, b"\r\n" + o + b"\r\n")
            elif cmd in (b"rx", b"rb"):
                time.sleep(6)
                rx(m, "/tmp/t/got.bin", cmd == b"rb")
            elif cmd in (b"sx", b"sb"):
                sx(m, open("/tmp/t/src.bin", "rb").read(), "blob.bin" if cmd == b"sb" else None)
            else:
                os.write(m, b"\r\nOK\r\n")


def telnet(port):
    srv = socket.create_server(("127.0.0.1", port))
    while True:
        c, _ = srv.accept()
        c.sendall(b"\xff\xfd\x18\xff\xfd\x1f\xff\xfb\x01\xff\xfb\x03\xff\xfa\x18\x01\xff\xf0")
        m, s = pty.openpty()
        p = subprocess.Popen(["bash", "--norc", "-i"], stdin=s, stdout=s, stderr=s, start_new_session=True,
                             env=dict(os.environ, TERM="vt100", PS1="login$ "))
        os.close(s)
        buf = b""
        while True:
            r = select.select([c, m], [], [])[0]
            if m in r:
                try:
                    c.sendall(os.read(m, 4096).replace(b"\xff", b"\xff\xff"))
                except OSError:
                    break
            if c in r:
                d = c.recv(4096)
                if not d:
                    p.kill()
                    break
                LOG.write(b"tcp %r\n" % d)
                buf += d
                o = b""
                while buf:
                    if buf[0] != 255:
                        o, buf = o + buf[:1], buf[1:]
                        continue
                    if len(buf) < 3:
                        break
                    if buf[1] != 250:
                        buf = buf[3:]
                        continue
                    e = buf.find(b"\xff\xf0")
                    if e < 0:
                        break
                    if buf[2] == 24:
                        LOG.write(b"ttype %r\n" % buf[4:e])
                    if buf[2] == 31:
                        w, h = struct.unpack(">HH", buf[3:7])
                        LOG.write(b"naws %d %d\n" % (w, h))
                        fcntl.ioctl(m, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))
                    buf = buf[e + 2:]
                if o:
                    os.write(m, o.replace(b"\r\0", b"\r").replace(b"\r\n", b"\r"))
        c.close()


serial() if sys.argv[1] == "serial" else telnet(int(sys.argv[2]))
