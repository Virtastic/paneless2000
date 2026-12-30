# Paneless 2000: the picture in the corner of Explorer, Search and Windows Update that moves while the program works.
#
# One picture file holds all of it: FOLDER/throbber-busy-1x.png and -2x.png, an animated PNG (frames and frame time are
# read from the file) or a plain strip (frames side by side or below each other, 38x22 each, STRIP_MS per frame).
# Replacing the files is all a new artwork needs. Without them the still picture stays.
#
# Windows 2000: browseui.dll, bitmap 306, one frame every 30 ms (SetTimer 5678), back to frame 0 at the end.
# Nothing runs while the program is idle or the window cannot be seen.
import io
import struct
import zlib

import cairo
from gi.repository import GLib

W, H = 38, 22
STRIP_MS = 60                                   # a plain strip has no time of its own
_cache = {}


def _chunks(data):
    i = 8
    while i + 12 <= len(data):
        n = struct.unpack('>I', data[i:i + 4])[0]
        yield data[i + 4:i + 8], data[i + 8:i + 8 + n]
        i += 12 + n


def _png(ihdr, w, h, extra, idat):
    def c(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    head = struct.pack('>II', w, h) + ihdr[8:]
    raw = b'\x89PNG\r\n\x1a\n' + c(b'IHDR', head) + b''.join(c(t, d) for t, d in extra) + c(b'IDAT', idat) + c(b'IEND', b'')
    return cairo.ImageSurface.create_from_png(io.BytesIO(raw))


def _load(path, k):
    """[(surface, ms)] of an animated PNG or a strip; k = 1 or 2 (picture pixels per screen unit)"""
    data = open(path, 'rb').read()
    ihdr, extra, frames, cur = None, [], [], None
    for t, d in _chunks(data):
        if t == b'IHDR':
            ihdr = d
        elif t in (b'PLTE', b'tRNS'):
            extra.append((t, d))
        elif t == b'fcTL':
            w, h, x, y, num, den, dispose, blend = struct.unpack('>IIIIHHBB', d[4:26])
            cur = [w, h, x, y, round(1000 * num / (den or 100)), dispose, blend, b'']
            frames.append(cur)
        elif t == b'IDAT' and cur is not None:
            cur[7] += d
        elif t == b'fdAT' and cur is not None:
            cur[7] += d[4:]
    out = []
    if len(frames) > 1:
        cw, ch = struct.unpack('>II', ihdr[:8])
        canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, cw, ch)
        for w, h, x, y, ms, dispose, blend, idat in frames:
            before = _copy(canvas) if dispose == 2 else None
            cr = cairo.Context(canvas)
            cr.rectangle(x, y, w, h); cr.clip()
            cr.set_operator(cairo.OPERATOR_OVER if blend else cairo.OPERATOR_SOURCE)
            cr.set_source_surface(_png(ihdr, w, h, extra, idat), x, y); cr.paint()
            out.append((_copy(canvas), max(10, ms)))
            if dispose == 1:
                cr.set_operator(cairo.OPERATOR_CLEAR); cr.paint()
            elif dispose == 2:
                canvas = before
    else:
        s = cairo.ImageSurface.create_from_png(path)
        w, h = W * k, H * k
        for y in range(s.get_height() // h):
            for x in range(s.get_width() // w):
                f = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
                cr = cairo.Context(f); cr.set_source_surface(s, -x * w, -y * h); cr.paint()
                out.append((f, STRIP_MS))
    for s, ms in out:
        s.set_device_scale(k, k)
    return out


def _copy(s):
    c = cairo.ImageSurface(cairo.FORMAT_ARGB32, s.get_width(), s.get_height())
    cr = cairo.Context(c); cr.set_source_surface(s, 0, 0); cr.paint()
    return c


def frames(folder, scale):
    k = 2 if scale >= 2 else 1
    path = '%s/throbber-busy-%dx.png' % (folder, k)
    if path not in _cache:
        try:
            _cache[path] = _load(path, k)
        except Exception:                       # no file or not a picture: the still picture stays
            _cache[path] = []
    return _cache[path]


class Throbber:
    """start(), stop(); draw(cr) returns False when there is nothing to draw (idle, or no frames)"""

    def __init__(self, widget, folder):
        self.widget, self.folder, self.n, self.timer = widget, folder, 0, 0
        widget.connect('destroy', lambda *_: self.stop())

    def _frames(self):
        return frames(self.folder, self.widget.get_scale_factor())

    def _next(self):
        fr = self._frames()
        self.timer = GLib.timeout_add(fr[self.n % len(fr)][1], self._tick) if fr else 0

    def _tick(self):
        if self.widget.get_mapped():
            self.n = (self.n + 1) % max(1, len(self._frames()))
            self.widget.queue_draw()
        self._next()
        return False

    def start(self):
        if not self.timer:
            self.n = 0
            self._next()

    def stop(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
            self.widget.queue_draw()
        self.n = 0

    def draw(self, cr):
        fr = self._frames() if self.timer else None
        if not fr:
            return False
        cr.set_source_surface(fr[self.n % len(fr)][0], 0, 0)
        cr.paint()
        return True
