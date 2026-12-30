#!/usr/bin/python3 -I
"""Calibration of game controllers: the range that the kernel gives a program for every axis (EVIOCSABS), and the same for the older
joystick device (JSIOCSCORR).  Kept per controller in ~/.config/paneless/controllers.json; the kernel forgets it when the controller is
unplugged, so popups/traywatch.py puts it back whenever one appears and at logon.  Programs that talk to a controller past the kernel
(Steam with some pads) do not see it.

  joycal.py apply|show"""
import fcntl
import glob
import json
import os
import struct
import sys

CONF = os.path.expanduser('~/.config/paneless/controllers.json')
ABS = struct.Struct('6i')                                       # value, minimum, maximum, fuzz, flat, resolution
CORR = struct.Struct('8ihH')                                    # coefficients, precision, type (0 none, 1 broken line)
GET, SET, SETCORR = 0x80184540, 0x401845C0, 0x40246A21
AXES, AXMAP = 0x80016A11, 0x80406A32


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ''


def stored():
    try:
        with open(CONF) as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _store(d):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF + '.new', 'w') as f:
        json.dump(d, f, indent=1)
    os.replace(CONF + '.new', CONF)


class Device:
    """js: 'js0'.  .kinds = the kernel's axis code for each axis of the joystick device"""

    def __init__(self, js):
        base = '/sys/class/input/%s/device/' % js
        self.key = ' '.join([_read(base + 'id/vendor'), _read(base + 'id/product'), _read(base + 'name')])
        ev = glob.glob(base + 'event*')
        if not ev:
            raise OSError('no event device')
        self.fd = os.open('/dev/input/' + os.path.basename(ev[0]), os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            self.js = os.open('/dev/input/' + js, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError:
            os.close(self.fd)
            raise
        n = fcntl.ioctl(self.js, AXES, b'\0')[0]
        self.kinds = list(fcntl.ioctl(self.js, AXMAP, bytes(64)))[:n]

    def close(self):
        for fd in (self.fd, self.js):
            os.close(fd)

    def info(self, code):
        return ABS.unpack(fcntl.ioctl(self.fd, GET + code, bytes(ABS.size)))

    def put(self, ranges):
        """{axis code: (minimum, maximum)}"""
        for code, (lo, hi) in ranges.items():
            if code in self.kinds and hi > lo:
                v, _lo, _hi, fuzz, flat, res = self.info(code)
                fcntl.ioctl(self.fd, SET + code, ABS.pack(v, lo, hi, fuzz, flat, res))
        rows = b''
        for code in self.kinds:                                 # as the kernel does it when the controller is plugged in (joydev.c)
            _v, lo, hi, fuzz, flat, _r = self.info(code)
            if lo == hi:
                rows += CORR.pack(*[0] * 10)
                continue
            mid, t = (lo + hi) // 2, (hi - lo) // 2 - 2 * flat
            k = (1 << 29) // t if t else 0
            rows += CORR.pack(mid - flat, mid + flat, k, k, 0, 0, 0, 0, fuzz, 1)
        fcntl.ioctl(self.js, SETCORR, rows)

    def save(self, ranges):
        d = stored()
        old = d.get(self.key, {})
        d[self.key] = {str(c): {'range': list(r), 'own': old.get(str(c), {}).get('own') or list(self.info(c)[1:3])} for c, r in ranges.items()}
        for c in old:                                           # an axis not looked at this time keeps what it had
            d[self.key].setdefault(c, old[c])
        self.put(ranges)
        _store(d)

    def reset(self):
        d = stored()
        self.put(_ranges(d.pop(self.key, {}), 'own'))
        _store(d)


def _ranges(entry, what):
    out = {}
    for c, e in entry.items() if isinstance(entry, dict) else ():
        try:
            lo, hi = e[what]
            if 0 <= int(c) < 64 and all(isinstance(v, int) and abs(v) < 1 << 30 for v in (lo, hi)) and hi > lo:
                out[int(c)] = (lo, hi)
        except (KeyError, TypeError, ValueError):
            pass
    return out


def span(rest, lo, hi):
    """The range to set for an axis that was at `rest` when let go and went from lo to hi: a handle that comes back to the middle gets the same
    way to both sides, so that programs see it in the middle when it is let go; pedals and sliders get what was measured"""
    if hi - lo < 4:
        return None
    if not lo + (hi - lo) / 4 < rest < hi - (hi - lo) / 4:
        return lo, hi
    half = int(min(rest - lo, hi - rest))
    return int(rest) - half, int(rest) + half


def apply():
    """All controllers that are there and were calibrated by this user"""
    d = stored()
    for js in sorted(os.path.basename(p) for p in glob.glob('/dev/input/js*')) if d else ():
        try:
            dev = Device(js)
        except OSError:
            continue
        try:
            if dev.key in d:
                dev.put(_ranges(d[dev.key], 'range'))
        except OSError as e:
            print('joycal: %s: %s' % (js, e), file=sys.stderr)
        finally:
            dev.close()


def main():
    if sys.argv[1:] == ['apply']:
        apply()
    elif sys.argv[1:] == ['show']:
        for p in sorted(glob.glob('/dev/input/js*')):
            try:
                dev = Device(os.path.basename(p))
            except OSError:                                     # another user's, or a pointer
                continue
            print(p, dev.key, {k: dev.info(k) for k in dev.kinds})
            dev.close()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
