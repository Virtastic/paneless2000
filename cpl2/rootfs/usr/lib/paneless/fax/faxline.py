"""One fax call: efax talks to the modem through a pseudo terminal of the service.  So the number that is really dialled (it may hold a
calling card's PIN) is never on a command line, the modem's answers are read directly, and the call can be ended at any time."""
import array
import fcntl
import os
import pty
import re
import select
import signal
import struct
import subprocess
import termios
import time
import tty

EFAX = '/usr/bin/efax'
XON, XOFF = 0x11, 0x13
END = re.compile(rb'(?<!\x10)(?:\x10\x10)*\x10\x03')
WORDS = {'BUSY': 'busy', 'NO ANSWER': 'noanswer', 'NO CARRIER': 'nocarrier', 'NO DIALTONE': 'nodialtone', 'NO DIAL TONE': 'nodialtone', 'DELAYED': 'delayed',
         'BLACKLISTED': 'blacklisted'}


def queued(fd):
    a = array.array('i', [0])
    try:
        fcntl.ioctl(fd, termios.TIOCOUTQ, a)
    except OSError:
        return 0
    return a[0]


class Call:
    """run() is made for a thread; stop() may come from any.  Afterwards: result (ok, busy, noanswer, nocarrier, nodialtone, nofax, stopped, modem,
    error), pages, csid (what the other side calls itself), log."""

    def __init__(self, fd, workdir, ident, number='', files=(), header='', fine=True, init=(), said=None):
        self.fd, self.dir, self.ident, self.number, self.files, self.header, self.init = fd, workdir, ident, number, list(files), header, list(init)
        self.said = said or (lambda what, n=0: None)
        self.result, self.pages, self.csid, self.log, self.lines, self.fine, self.speed = '', 0, '', [], [], fine, ''
        self.stopping, self.word, self.connected, self.coming, self.dle = False, '', False, False, False

    def stop(self):
        self.stopping = True

    def argv(self, port):
        ident = re.sub(r'[^ -~]', '', self.ident)[:20]
        a = [EFAX, '-v', 'ewinc', '-d', port, '-c', '1,5,0,2,0,0,0,0', '-l', ident or ' ', '-i', 'E0V1Q0']
        for x in self.init:
            a += ['-i', x]
        if self.number:
            a += ['-h', self.header.replace('%', '').replace('\0PAGE\0', '%d of %d') or ' ', '-t', 'T0'] + self.files
        else:
            a += ['-r', os.path.join(self.dir, 'page')]
        return a

    def run(self):
        master, slave = pty.openpty()
        tty.setraw(slave)
        os.set_blocking(master, False)
        port = os.ttyname(slave)
        logr, logw = os.pipe()
        os.set_blocking(logr, False)
        p = subprocess.Popen(self.argv(port), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=logw, cwd=self.dir, start_new_session=True,
                             env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': self.dir})
        os.close(logw)
        try:
            self.relay(p, master, logr)
        finally:
            if p.poll() is None:
                p.kill()
            p.wait()
            for fd in (master, slave, logr):
                os.close(fd)
        rc = p.returncode
        with open(os.path.join(self.dir, 'log.txt'), 'w', encoding='utf-8') as f:            # for this device's last call
            f.write('\n'.join(re.sub(r'(?i)(ATD).*', r'\1...', x) for x in self.log) + '\nrc %d %s\n' % (rc, self.lines))
        if self.stopping:
            self.result = 'stopped'
        elif rc == 0:
            self.result = 'ok'
        elif self.word and not self.connected:
            self.result = self.word
        elif rc == 1:
            self.result = 'busy'
        elif rc == 4:
            self.result = 'modem'
        else:
            self.result = 'error' if self.connected else 'nofax'
        return self.result

    def relay(self, p, master, logr):
        up = down = b''                                           # up: from efax to the modem
        text, command, asked, tail, sending, held, stop_at, rest = b'', b'', b'', b'', False, 0, 0, b''
        while True:
            if self.stopping and not stop_at:
                stop_at = time.time()
                p.send_signal(signal.SIGTERM)                     # efax hangs up
            if stop_at and time.time() - stop_at > 6 or p.poll() is not None:
                break
            now = time.time()
            out = []
            if up and (not held or now - held > 5) and queued(self.fd) < 64:
                out.append(self.fd)
            if down:
                out.append(master)
            r, w, _x = select.select([self.fd, logr] + ([master] if len(up) < 512 else []), out, [], .02 if up else .2)
            if master in r:
                try:
                    d = os.read(master, 512)
                except OSError:
                    d = b''
                if sending:                                       # the data of a page or a frame, up to DLE ETX
                    tail += d
                    up += d
                    if END.search(tail):
                        sending, tail = False, b''
                    elif len(tail) > 600:                         # not between the two of a pair
                        cut = len(tail) - 600
                        while tail[cut - 1] == 16:
                            cut -= 1
                        tail = tail[cut:]
                elif d:
                    command += d
                    while b'\r' in command:                       # commands go as a whole: the dialling one gets its number here
                        c, command = command.split(b'\r', 1)
                        c += b'\r'
                        if re.search(rb'(?i)ATDT0\r$', c) and self.number:
                            c = b'ATD' + self.number.encode('ascii') + b'\r'
                            self.said('dialing')
                        up += c
                        asked, text = c.upper(), b''
                    if command and not re.match(rb'(?i)\s*A', command):
                        up, command = up + command, b''           # DC2 and CAN while a page comes in
            if self.fd in w and up:
                try:
                    n = os.write(self.fd, up[:64])
                    up = up[n:]
                except BlockingIOError:
                    pass
            if self.fd in r:
                d = os.read(self.fd, 4096)
                if not d:
                    raise OSError('the modem is gone')
                if up and d.strip(b'\x11\x13') == b'':            # software flow control while a page goes out
                    held = now if d.rstrip(b'\0')[-1] == XOFF else 0
                    d = b''
                elif len(up) > 128 and XOFF in d:
                    held, d = now, d.replace(b'\x13', b'')
                elif XON in d and held:
                    held = 0
                text += d
                self.look(text)
                m = re.search(rb'CONNECT[^\n]*\n', text)
                if m and re.search(rb'\+F(?:T[HM]=|DT)', asked):
                    sending, asked, tail = True, b'', b''
                elif m and re.search(rb'\+F(?:RM=|DR)', asked):
                    n = min(len(d), len(text) - m.end())          # what already belongs to the page
                    self.coming, self.dle, asked = True, False, b''
                    d = d[:len(d) - n] + self.fill(d[len(d) - n:])
                elif self.coming:
                    d = self.fill(d)
                text = text[-400:]
                down += d
            if master in w and down:
                try:
                    down = down[os.write(master, down[:1024]):]
                except BlockingIOError:
                    pass
            if logr in r:
                rest += os.read(logr, 8192)
                while b'\n' in rest:
                    line, rest = rest.split(b'\n', 1)
                    self.heard(line.decode('latin-1').strip())
        try:                                                      # what is left in the log
            rest += os.read(logr, 65536)
        except (BlockingIOError, OSError):
            pass
        for line in rest.decode('latin-1').splitlines():
            self.heard(line.strip())

    def fill(self, d):
        """a page that comes in, with some fill before its end: efax does not see a page's end that stops at the last bit, and then writes the
        next page into the same file"""
        out = bytearray()
        for c in d:
            if not self.coming:
                out.append(c)
            elif self.dle:
                self.dle = False
                if c == 3:
                    self.coming = False
                    out += bytes(4)
                out += bytes((16, c))
            elif c == 16:
                self.dle = True
            else:
                out.append(c)
        return bytes(out)

    def look(self, text):
        if self.connected:
            return
        t = text.decode('latin-1')
        if 'CONNECT' in t:
            self.connected = True
            self.said('connected')
            return
        for w, r in WORDS.items():
            if re.search(r'(?:^|[\r\n])%s\r?\n' % w, t):
                self.word = r

    def heard(self, line):
        if not line:
            return
        self.log.append(line)
        del self.log[:-400]
        m = re.search(r'ID\s*->\s*(.*)$', line)
        if m and m.group(1).strip(' "'):
            self.csid = re.sub(r'\s+', ' ', m.group(1)).strip(' "')[:20]
        m = re.search(r'sent (\d+)\+(\d+) lines', line)
        if m:
            self.pages += 1
            self.said('sent', self.pages)
        m = re.search(r'received (\d+) lines, (\d+) errors', line)
        if m:
            self.pages += 1
            self.lines.append(int(m.group(1)))
            self.said('received', self.pages)
        m = re.search(r'session (.*)', line)
        if m:
            self.speed = m.group(1)


def g3_pages(paths, counts):
    """the pages of what efax stored, one file each: an empty TIFF header, then T.4 data.  Every line ends with an end-of-line code, and efax
    says how many lines each page has (should two be in one file after all, they are told apart by that) -> [(T.4 data, lines)]"""
    out, counts = [], [n for n in counts if n > 1]
    for i, path in enumerate(paths):
        with open(path, 'rb') as f:
            raw = f.read()[234:]
        bits = ''.join('{:08b}'.format(b) for b in raw)
        ends, at = [m.end() for m in re.finditer('0{11,}1', bits)], 0
        while counts and at + counts[0] // 2 < len(ends) and (at == 0 or len(counts) >= len(paths) - i):
            n = counts.pop(0)
            stop = min(at + n, len(ends)) - 1
            part = bits[max(0, ends[at] - 12):ends[stop]]
            out.append((int(part.ljust((len(part) + 7) // 8 * 8, '0'), 2).to_bytes((len(part) + 7) // 8, 'big'), stop - at))
            at = stop + 1
    return out


def tiff_of(data, height, fine=True, width=1728):
    """a TIFF with one strip of T.4 data, for PIL to read"""
    tags = [(256, 3, 1, width), (257, 4, 1, height), (258, 3, 1, 1), (259, 3, 1, 3), (262, 3, 1, 0), (266, 3, 1, 1), (273, 4, 1, 0), (277, 3, 1, 1), (278, 4, 1, height),
            (279, 4, 1, len(data)), (282, 5, 1, 0), (283, 5, 1, 1), (292, 4, 1, 0), (296, 3, 1, 2)]
    head = 8 + 2 + 12 * len(tags) + 4
    res = head
    body = head + 16
    b = b'II*\0' + struct.pack('<IH', 8, len(tags))
    for t, kind, n, v in tags:
        v = body if t == 273 else res if t == 282 else res + 8 if t == 283 else v
        b += struct.pack('<HHI', t, kind, n) + (struct.pack('<HH', v, 0) if kind == 3 else struct.pack('<I', v))
    return b + struct.pack('<I', 0) + struct.pack('<IIII', 204, 1, 196 if fine else 98, 1) + data
