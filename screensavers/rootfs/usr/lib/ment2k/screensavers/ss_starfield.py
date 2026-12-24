"""Starfield (ssstars.scr): white/grey square stars flying out of the centre of a black screen.
Settings (Win2K "Starfield Setup"): Warp speed 0..10 (default 10: the default user hive), Starfield density 10..200 (default 50)."""
import random
import ctypes as C
from common import Saver
from xgl import *


class Starfield(Saver):
    ID, NAME = "starfield", "Starfield"
    DEFAULTS = {"WarpSpeed": 10, "Density": 50}
    FPS = 30

    def setup(self):
        n = max(10, min(200, self.cfg["Density"])) * 2
        if not hasattr(self, "stars") or len(self.stars) != n:
            self.stars = [self.new_star(random.uniform(0.05, 1.0)) for _ in range(n)]
        self.k = max(1.0, self.h / 800.0)          # 1 px at 640x480 -> 2 px at 2400x1600 (2x)
        gl.glViewport(0, 0, self.w, self.h)
        gl.glMatrixMode(GL_PROJECTION)
        gl.glLoadIdentity()
        gl.glOrtho(0, self.w, self.h, 0, -1, 1)
        gl.glMatrixMode(GL_MODELVIEW)
        gl.glLoadIdentity()
        gl.glClearColor(0, 0, 0, 1)
        gl.glDisable(GL_DEPTH_TEST)
        gl.glEnableClientState(GL_VERTEX_ARRAY)
        gl.glEnableClientState(GL_COLOR_ARRAY)

    @staticmethod
    def new_star(z=1.0):
        return [random.uniform(-1, 1), random.uniform(-1, 1), z]

    def frame(self, t, dt):
        speed = 0.08 + 0.045 * max(0, min(10, self.cfg["WarpSpeed"]))   # depth units per second
        cx, cy = self.w / 2.0, self.h / 2.0
        sc = max(self.w, self.h) * 0.5
        verts, cols = [], []
        for st in self.stars:
            st[2] -= speed * dt
            if st[2] <= 0.02:
                st[:] = self.new_star(1.0)
            x = cx + st[0] / st[2] * sc * 0.5
            y = cy + st[1] / st[2] * sc * 0.5
            if not (0 <= x < self.w and 0 <= y < self.h):
                st[:] = self.new_star(1.0)
                continue
            z = st[2]
            size = (4 if z < 0.25 else 2.5 if z < 0.55 else 1.5) * self.k
            if self.preview:
                size = max(1.0, size * self.h / 480.0)
            g = 1.0 if z < 0.35 else 0.75 if z < 0.7 else 0.5     # VGA white / light grey / grey
            x, y = int(x), int(y)
            verts += [x, y, x + size, y, x + size, y + size, x, y + size]
            cols += [g, g, g] * 4
        gl.glClear(GL_COLOR_BUFFER_BIT)
        if verts:
            va, ca = farray(verts), farray(cols)
            gl.glVertexPointer(2, GL_FLOAT, 0, va)
            gl.glColorPointer(3, GL_FLOAT, 0, ca)
            gl.glDrawArrays(GL_QUADS, 0, len(verts) // 2)
        return True


SAVER = Starfield
