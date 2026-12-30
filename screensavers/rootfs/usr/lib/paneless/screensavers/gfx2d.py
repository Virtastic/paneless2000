"""Helpers shared by the 2-D (GDI-style) savers: pixel-space ortho projection, scale, colour walk."""
import random
from xgl import *


def ortho(w, h, clear=(0, 0, 0)):
    gl.glViewport(0, 0, w, h)
    gl.glMatrixMode(GL_PROJECTION)
    gl.glLoadIdentity()
    gl.glOrtho(0, w, h, 0, -1, 1)
    gl.glMatrixMode(GL_MODELVIEW)
    gl.glLoadIdentity()
    gl.glClearColor(clear[0] / 255.0, clear[1] / 255.0, clear[2] / 255.0, 1)
    gl.glDisable(GL_DEPTH_TEST)
    gl.glDisable(GL_LIGHTING)


def pixel_scale(w, h, preview):
    """GDI pixel -> screen pixel. 1 at <=1024x768, 2 at 2400x1600 (2x HiDPI). Preview: proportional."""
    if preview:
        return max(0.25, h / 480.0)
    return max(1.0, round(h / 800.0 * 2) / 2)


class ColorWalk:
    """Smoothly drifting random colour (Mystify/Beziers "random colours")."""

    def __init__(self, period=2.5, two=None):
        self.period = period
        if two:                                        # back and forth between two chosen colours
            turn = [[v / 255.0 for v in c] for c in two]
            self.rand = lambda: turn.reverse() or turn[0]
        self.a = self.rand()
        self.b = self.rand()
        self.t = 0.0

    @staticmethod
    def rand():
        while True:
            c = [random.choice((0.0, 0.5, 0.75, 1.0)) for _ in range(3)]
            if max(c) >= 0.75 and c != [0.75, 0.75, 0.75]:
                return c

    def step(self, dt):
        self.t += dt / self.period
        if self.t >= 1:
            self.t -= 1
            self.a, self.b = self.b, self.rand()
        return [x + (y - x) * self.t for x, y in zip(self.a, self.b)]


def draw_lines(verts, cols, mode=GL_LINES):
    if not verts:
        return
    gl.glEnableClientState(GL_VERTEX_ARRAY)
    gl.glEnableClientState(GL_COLOR_ARRAY)
    va, ca = farray(verts), farray(cols)
    gl.glVertexPointer(2, GL_FLOAT, 0, va)
    gl.glColorPointer(3, GL_FLOAT, 0, ca)
    gl.glDrawArrays(mode, 0, len(verts) // 2)
