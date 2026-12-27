#!/usr/bin/python3
"""A telephone exchange with simulated modems (AT commands, data calls, fax class 1), for tests only.

  modemsim.py [--log FILE] LINE...      LINE = NUMBER=pty:/path/of/link  or  NUMBER=unix:/path/of/socket  [,flag...]
  --speed N times 14400 bit/s for the pages of a fax (default 4)
flags: nodialtone (ATD answers NO DIALTONE), nofax (data modem only), data (answers data calls by itself)
Numbers of the exchange itself: ...5550100 always busy, ...5550101 rings, nobody answers, ...5550102 a person (no carrier).
The digits after the dialling prefix decide: the line whose number the dialled digits end with is called. A dialled number that no
line has gives NO CARRIER. Each ATD is written to the log as it came, so a test can compare it with what a window showed."""
import os
import pty
import re
import select
import socket
import sys
import time
import tty

DLE, ETX = 0x10, 0x03


def rev(b):
    return bytes(int('{:08b}'.format(x)[::-1], 2) for x in b)


def fcs(data):
    """CRC of a HDLC frame as the modem appends it (bits in the order of the line)"""
    c = 0xFFFF
    for x in data:
        for i in range(8):
            bit = (x >> i) & 1
            c = (c >> 1) ^ 0x8408 if (c ^ bit) & 1 else c >> 1
    c ^= 0xFFFF
    return bytes((c & 0xFF, c >> 8))


class Line:
    def __init__(self, ex, number, where, flags):
        self.ex, self.number, self.flags = ex, number, flags
        kind, path = where.split(':', 1)
        if kind == 'pty':
            self.fd, self.slave = pty.openpty()
            tty.setraw(self.slave)
            if os.path.islink(path):
                os.unlink(path)
            os.symlink(os.ttyname(self.slave), path)
            if os.geteuid() == 0:
                os.chmod(os.ttyname(self.slave), 0o666)
        else:
            s = socket.socket(socket.AF_UNIX)
            s.connect(path)
            self.sock, self.fd = s, s.fileno()
        os.set_blocking(self.fd, False)
        self.out = bytearray()
        self.reset()
        self.hang()

    def reset(self):
        self.echo, self.verbose, self.quiet, self.s0, self.fclass, self.x = True, True, False, 0, 0, 4
        self.buf, self.last = b'', ''

    def hang(self):
        self.state, self.peer, self.caller = 'cmd', None, False       # cmd, wait (dialling), ring, data, tx, rx
        self.air, self.want, self.tx = [], None, None                # what comes from the other side; what the program asked to receive
        self.plus, self.lastdata, self.until = b'', 0, None
        self.started = False
        self.dead = False                                            # the other side has hung up during a fax: silence, no message
        self.budget = 0

    # ---- to the program
    def put(self, data):
        self.out += data

    def say(self, text):
        num = {'OK': '0', 'CONNECT': '1', 'RING': '2', 'NO CARRIER': '3', 'ERROR': '4', 'NO DIALTONE': '6', 'BUSY': '7', 'NO ANSWER': '8'}
        if not self.quiet:
            self.put(('\r\n%s\r\n' % text if self.verbose else num.get(text, text) + '\r').encode())
        self.ex.note(self, '-> ' + text)

    # ---- from the program
    def feed(self, data):
        if self.state == 'data':
            now = time.time()
            if data.strip(b'+') == b'' and (self.plus or now - self.lastdata > .8):
                self.plus += data
                self.lastplus = now
                return
            if self.plus:
                data, self.plus = self.plus + data, b''
            self.lastdata = now
            if self.peer:
                self.peer.put(data)
            return
        if self.state == 'tx':
            return self.transmit(data)
        if self.state == 'rx':                                    # any character ends the wait for a carrier
            self.state, self.want = 'cmd', None
            self.say('OK')
        if self.state == 'wait' and data.strip(b'\r\n'):
            self.ex.drop(self)
            self.say('NO CARRIER')
            return
        for b in data:
            c = bytes((b,))
            if self.echo and self.state in ('cmd', 'ring', 'online'):
                self.put(c)
            if c == b'\r':
                line, self.buf = self.buf, b''
                self.command(line.decode('latin-1').strip())
            elif c in b'\x08\x7f':
                self.buf = self.buf[:-1]
            elif c not in (b'\n', b'\x11', b'\x13', b'\x10', b'\x03', b'\x18'):
                self.buf = (self.buf + c)[-300:]

    def command(self, line):
        if not line:
            return
        self.ex.note(self, '<- ' + line)
        if line.upper() == 'A/':
            line = self.last
        m = re.match(r'(?i)at(.*)$', line)
        if not m:
            return
        self.last, rest = line, m.group(1)
        while rest:
            r = rest.upper()
            if r[0] == ' ' or r[0] == ';':
                rest = rest[1:]
                continue
            if r[0] == 'D':
                return self.dial(rest[1:])
            if r[0] == 'A' and not r.startswith('A+'):
                return self.answer()
            if r[0] == '+':
                part, _s, rest = rest.partition(';')
                if self.plus_command(part.upper()):
                    return
                continue
            m = re.match(r'S(\d+)(=(\d*)|\?)?', r) or re.match(r'([&\\%*-]?[A-Z])(\d*)', r)
            if not m:
                return self.say('ERROR')
            rest = rest[m.end():]
            if r[0] == 'S':
                if m.group(1) == '0' and m.group(3) is not None:
                    self.s0 = int(m.group(3) or 0)
                elif (m.group(2) or '') == '?':
                    self.put(b'\r\n%03d\r\n' % (self.s0 if m.group(1) == '0' else 0))
                continue
            k, v = m.group(1), int(m.group(2) or 0)
            if k == 'Z' or k == '&F':
                if self.state not in ('ring', 'cmd'):
                    self.ex.drop(self)
                e = self.echo
                self.reset()
                self.echo = e if k == '&F' else True
            elif k == 'E':
                self.echo = bool(v)
            elif k == 'V':
                self.verbose = bool(v)
            elif k == 'Q':
                self.quiet = bool(v)
            elif k == 'X':
                self.x = v
            elif k == 'H':
                self.ex.drop(self)
            elif k == 'O':
                if self.peer:
                    self.state = 'data'
                    return self.say('CONNECT 33600')
                return self.say('NO CARRIER')
            elif k == 'I':
                self.put(b'\r\n%s\r\n' % (b'Simulated Fax Modem V.90' if v in (3, 6) else b'56000'))
        self.say('OK')

    def plus_command(self, c):
        """True: it has answered by itself"""
        if c == '+FCLASS=?':
            self.put(b'\r\n0%s\r\n' % (b'' if 'nofax' in self.flags else b',1'))
        elif c == '+FCLASS?':
            self.put(b'\r\n%d\r\n' % self.fclass)
        elif c.startswith('+FCLASS='):
            v = c[8:]
            if v not in ('0', '1') or v == '1' and 'nofax' in self.flags:
                self.say('ERROR')
                return True
            self.fclass = int(v)
        elif c in ('+FTM=?', '+FRM=?'):
            self.put(b'\r\n3,24,48,72,96,97,98,121,122,145,146\r\n')
        elif c in ('+FTH=?', '+FRH=?'):
            self.put(b'\r\n3\r\n')
        elif c == '+GMI' or c == '+FMFR?':
            self.put(b'\r\nTest\r\n')
        elif c == '+GMM' or c == '+FMDL?':
            self.put(b'\r\nSimulated Fax Modem V.90\r\n')
        elif c == '+GCAP':
            self.put(b'\r\n+GCAP: +FCLASS,+MS\r\n')
        elif re.match(r'\+F(TS|RS)=\d+$', c) and (self.peer or self.dead):
            self.until = (time.time() + int(c[5:]) / 100, 'OK')
            return True
        elif re.match(r'\+FT[HM]=\d+$', c) and (self.peer or self.dead):
            self.tx = [c[3] == 'H', int(c[5:]), bytearray(), False, False]             # HDLC?, modulation, data, after DLE, carrier announced
            self.state = 'tx'
            self.say('CONNECT')
            return True
        elif re.match(r'\+FR[HM]=\d+$', c) and (self.peer or self.dead):
            self.want, self.state = (c[3] == 'H', int(c[5:])), 'rx'
            self.rxdeadline = None
            self.receive()
            return True
        else:
            self.say('ERROR')
            return True
        return False

    # ---- fax class 1: this side sends
    def transmit(self, data):
        t = self.tx
        out = bytearray()
        for i, b in enumerate(data):
            if t[3]:
                t[3] = False
                if b == DLE:
                    out.append(DLE)
                elif b == ETX:
                    self.end(out)
                    if self.state != 'tx' and data[i + 1:]:
                        self.feed(data[i + 1:])
                    return
            elif b == DLE:
                t[3] = True
            else:
                out.append(b)
        t[2] += out
        if not t[0] and self.peer and len(t[2]) > 512:              # a page goes on while it comes
            self.peer.hear(('data', t[1], bytes(t[2])))
            t[2] = bytearray()

    def end(self, out):
        t = self.tx
        t[2] += out
        if t[0]:
            frame = bytes(t[2])
            self.ex.note(self, '   HDLC ' + frame[:40].hex())
            if self.peer and frame:
                self.peer.hear(('frame', t[1], frame + fcs(frame)))
            if len(frame) > 1 and frame[1] & 0x10:                  # the final frame: the carrier goes
                if self.peer:
                    self.peer.hear(('drop', t[1], b''))
                self.state = 'online'
                self.say('OK')
            else:
                t[2] = bytearray()
                self.say('CONNECT')
        else:
            if self.peer:
                self.peer.hear(('data', t[1], bytes(t[2])))
                self.peer.hear(('drop', t[1], b''))
            self.state = 'online'
            self.say('OK')

    # ---- fax class 1: this side receives
    def hear(self, what):
        self.air.append(what)
        self.receive()

    def receive(self):
        while self.state == 'rx' and self.air:
            hdlc, mod = self.want
            kind, m, data = self.air[0]
            if kind == 'drop':
                self.air.pop(0)
                if self.started:
                    self.started = False
                    self.put(bytes((DLE, ETX)))
                    self.state, self.want = 'online', None
                    self.say('NO CARRIER')
                continue                                            # an older carrier that ended before the program listened
            if (kind == 'frame') != hdlc or m != mod:
                self.ex.note(self, '   other carrier: %s %d, wanted %s' % (kind, m, self.want))
                if kind == 'data':                                  # missed: gone with the wind
                    self.air.pop(0)
                    continue
                self.state, self.want = 'online', None
                self.say('+FCERROR')
                return
            self.air.pop(0)
            if kind == 'frame':
                self.say('CONNECT')
                self.put(data.replace(b'\x10', b'\x10\x10') + bytes((DLE, ETX)))
                self.state, self.want = 'online', None
                self.say('OK')
                return
            if not self.started:
                self.started = True
                self.say('CONNECT')
            self.put(data.replace(b'\x10', b'\x10\x10'))

    # ---- calls
    def dial(self, number):
        self.ex.note(self, 'DIAL ' + number)
        self.until = (time.time() + .6, lambda: self.ex.call(self, number))
        self.state = 'wait'

    def answer(self):
        if self.state != 'ring':
            self.until = (time.time() + 1, 'NO CARRIER')
            return
        self.ex.connect(self.peer, self)


class Exchange:
    def __init__(self, log, speed):
        self.lines, self.log, self.t0, self.speed = [], log, time.time(), speed
        self.calls = []                                               # ringing: [caller, called or None, next ring, count, kind]

    def note(self, line, text):
        self.log.write('%8.2f %s %s\n' % (time.time() - self.t0, line.number, text))
        self.log.flush()

    def call(self, a, number):
        tail = number.rstrip()
        silent = tail.endswith(';')
        digits = re.sub(r'\D', '', tail)
        if 'nodialtone' in a.flags and a.x in (2, 4):
            a.hang()
            return a.say('NO DIALTONE')
        if silent:                                                    # voice call: the modem stays in command mode
            a.state = 'cmd'
            return a.say('OK')
        if digits.endswith('5550100'):
            a.hang()
            return a.say('BUSY')
        b = next((x for x in self.lines if x is not a and digits.endswith(x.number)), None)
        if b is not None and b.state != 'cmd':
            a.hang()
            return a.say('BUSY')
        kind = 'line' if b else 'nobody' if digits.endswith('5550101') else 'person' if digits.endswith('5550102') else 'wrong'
        if b:
            b.state, b.peer, b.buf = 'ring', a, b''
        a.caller = True
        self.calls.append([a, b, time.time() + .5, 0, kind])

    def connect(self, a, b):
        self.calls = [c for c in self.calls if c[0] is not a]
        a.peer, b.peer = b, a
        a.air, b.air = [], []
        if a.fclass and b.fclass:
            b.tx = [True, 3, bytearray(), False, False]              # the one that answers sends first; the caller listens for it
            b.state = 'tx'
            b.say('CONNECT')
            a.want, a.state = (True, 3), 'rx'
        elif a.fclass or b.fclass:
            for x in (a, b):
                x.hang()
                x.say('NO CARRIER')
        else:
            for x in (a, b):
                x.state, x.lastdata = 'data', time.time()
                x.say('CONNECT 33600')

    def drop(self, a):
        for c in self.calls:                                      # the caller gives up: the other telephone stops ringing
            if c[0] is a and c[1] is not None:
                c[1].hang()
        self.calls = [c for c in self.calls if a not in c[:2] or (c[1] is a and False)]
        b = a.peer
        ringing = b is not None and b.state in ('ring', 'wait')
        a.hang()
        if b is not None:
            was = b.state
            fax = b.fclass
            b.hang()
            if fax and was not in ('ring', 'wait'):
                b.dead, b.state = True, 'online'
            elif was in ('data', 'rx', 'online', 'wait') and not (ringing and was == 'ring'):
                if was != 'online':
                    b.say('NO CARRIER')

    def tick(self):
        now = time.time()
        for c in self.calls[:]:
            if now < c[2]:
                continue
            c[2], c[3] = now + 2, c[3] + 1
            a, b, _t, n, kind = c
            if kind == 'line':
                b.say('RING')
                if (b.s0 and n >= b.s0) or 'data' in b.flags and n >= 2:
                    self.connect(a, b)
                elif n > 12:
                    self.calls.remove(c)
                    b.hang(); a.hang()
                    a.say('NO ANSWER')
            elif n > {'nobody': 4, 'person': 3, 'wrong': 1}[kind]:
                self.calls.remove(c)
                a.hang()
                a.say('NO ANSWER' if kind == 'nobody' else 'NO CARRIER')
        for x in self.lines:
            if x.until and now >= x.until[0]:
                what, x.until = x.until[1], None
                x.say(what) if isinstance(what, str) else what()
            if x.state == 'data' and len(x.plus) >= 3 and now - x.lastplus > .8:
                x.state, x.plus = 'online', b''
                x.say('OK')
            elif x.state == 'data' and x.plus and now - x.lastplus > .8:
                x.peer and x.peer.put(x.plus)
                x.plus = b''

    def run(self):
        while True:
            now = time.time()
            for x in self.lines:                                     # a page takes its time on the telephone line
                x.budget = min(4096, x.budget + (now - getattr(self, 'before', now)) * 1800 * self.speed)
            self.before = now
            r = [x.fd for x in self.lines if not (x.state == 'tx' and x.tx and not x.tx[0] and x.budget < 256)]
            w = [x.fd for x in self.lines if x.out]
            rd, wr, _e = select.select(r, w, [], .05)
            for x in self.lines:
                if x.fd in wr:
                    try:
                        n = os.write(x.fd, bytes(x.out[:2048]))
                        del x.out[:n]
                    except OSError:
                        pass
                if x.fd in rd:
                    try:
                        slow = x.state == 'tx' and not x.tx[0]
                        d = os.read(x.fd, 256 if slow else 4096)
                        x.budget -= len(d) if slow else 0
                    except OSError:
                        d = b''
                    if d:
                        x.feed(d)
                    elif hasattr(x, 'sock'):
                        sys.exit('the machine is off')
            self.tick()


def main():
    a = sys.argv[1:]
    log = sys.stdout
    if a[:1] == ['--log']:
        log = open(a[1], 'a')
        a = a[2:]
    speed = 4
    if a[:1] == ['--speed']:
        speed = float(a[1])
        a = a[2:]
    if not a:
        sys.exit(__doc__)
    ex = Exchange(log, speed)
    for spec in a:
        number, rest = spec.split('=', 1)
        where, *flags = rest.split(',')
        ex.lines.append(Line(ex, number, where, flags))
    ex.run()


if __name__ == '__main__':
    main()
