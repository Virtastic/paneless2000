# Paneless 2000: Windows 2000's small animation clips (the AVI resources of shell32.dll and shdocvw.dll) for GTK programs.
#
#   c = w2kclip.Clip('copy'); box.pack_start(c, False, False, 0)      moves as long as it is on the screen
#   c = w2kclip.Clip('find-files', play=False); c.start(); c.stop()   first frame while it does not run
#   c.set_clip('recycle')
# Clips: move copy recycle empty delete attributes download shortcut-search find-files find-computers
# Files: /usr/share/paneless/clips/NAME.<width>x<height>.<ms per frame>.png, frames below each other.
import glob
import os

import gi
gi.require_version('Gtk', '3.0')
import cairo
from gi.repository import GLib, Gtk

SHARE = os.environ.get('PANELESS_CLIPS', '/usr/share/paneless/clips')
_cache = {}


def _load(name):
    if name not in _cache:
        try:
            f = glob.glob('%s/%s.*.png' % (SHARE, name))[0]
            size, ms = f.rsplit('/', 1)[1].split('.')[1:3]
            w, h = map(int, size.split('x'))
            _cache[name] = (cairo.ImageSurface.create_from_png(f), w, h, int(ms))
        except Exception:                       # no file: an empty place, the program goes on
            _cache[name] = (None, 272, 60, 100)
    return _cache[name]


class Clip(Gtk.DrawingArea):
    def __init__(self, name, play=True):
        super().__init__()
        self.play, self.timer, self.n = play, 0, 0
        self.set_clip(name)
        self.connect('draw', self._draw)
        self.connect('map', lambda *_: self._run())
        self.connect('unmap', lambda *_: self._halt())

    def set_clip(self, name):
        self.strip, self.w, self.h, self.ms = _load(name)
        self.count = self.strip.get_height() // self.h if self.strip else 1
        self.n = 0
        self.set_size_request(self.w, self.h)
        if self.timer:
            self._halt()
            self._run()
        self.queue_draw()

    def start(self):
        self.play = True
        self._run()

    def stop(self):
        self.play = False
        self._halt()
        self.n = 0
        self.queue_draw()

    def _run(self):
        if self.play and not self.timer and self.count > 1 and self.get_mapped():
            self.timer = GLib.timeout_add(self.ms, self._tick)

    def _halt(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def _tick(self):
        self.n = (self.n + 1) % self.count
        self.queue_draw()
        return True

    def _draw(self, w, cr):
        if self.strip is None:
            return False
        a = self.get_allocation()
        cr.translate((a.width - self.w) // 2, (a.height - self.h) // 2)
        cr.rectangle(0, 0, self.w, self.h)
        cr.clip()
        cr.set_source_surface(self.strip, 0, -self.n * self.h)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)        # 2x: every pixel doubled, as all Windows 2000 art
        cr.paint()
        return False
