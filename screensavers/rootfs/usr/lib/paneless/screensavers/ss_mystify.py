"""Mystify (ssmyst.scr): two 4-point polygons bouncing around a black screen, each drawn with a
trail of copies (7 and 12 lines by default) in slowly changing random colours.
Registry defaults (Control Panel\\Screen Saver.Mystify): Active1/2=1, Lines1=7, Lines2=12,
WalkRandom1/2=1, Clear Screen=1."""
import random
from common import Saver
from gfx2d import *


class Poly:
    def __init__(self, w, h, lines, k, two=None):
        self.lines = lines
        self.pts = [[random.uniform(0, w), random.uniform(0, h)] for _ in range(4)]
        self.vel = [[random.choice((-1, 1)) * random.uniform(2, 7) * k,
                     random.choice((-1, 1)) * random.uniform(2, 7) * k] for _ in range(4)]
        self.hist = []
        self.color = ColorWalk(3.0, two)

    def tick(self, w, h, k, dt):
        for p, v in zip(self.pts, self.vel):
            for a, lim in ((0, w), (1, h)):
                p[a] += v[a]
                if p[a] < 0 or p[a] >= lim:
                    p[a] = min(max(p[a], 0), lim - 1)
                    v[a] = -v[a] / abs(v[a]) * random.uniform(2, 7) * k
        self.hist.append(([tuple(p) for p in self.pts], self.color.step(dt)))
        del self.hist[:-self.lines]


class Mystify(Saver):
    ID, NAME = "mystify", "Mystify"
    DEFAULTS = {"Active1": True, "Active2": True, "Lines1": 7, "Lines2": 12, "ClearScreen": True, "Random1": True, "Random2": True,
                "ColorA1": (0, 0, 0), "ColorB1": (255, 255, 255), "ColorA2": (0, 0, 0), "ColorB2": (255, 255, 255)}
    FPS = 30
    TICK = 1 / 30.0

    def setup(self):
        self.k = pixel_scale(self.w, self.h, self.preview)
        ortho(self.w, self.h)
        gl.glLineWidth(max(1.0, self.k))
        lines = [self.cfg["Lines1"], self.cfg["Lines2"]]
        if not self.cfg["ClearScreen"]:
            lines = [min(15, n) * 12 for n in lines]          # no erase: long persistent trails
        act = [self.cfg["Active1"], self.cfg["Active2"]]
        two = [None if self.cfg["Random%d" % n] else (self.cfg["ColorA%d" % n], self.cfg["ColorB%d" % n]) for n in (1, 2)]
        self.polys = [Poly(self.w, self.h, max(1, min(600 if not self.cfg["ClearScreen"] else 15, n)), self.k, t)
                      for n, a, t in zip(lines, act, two) if a]
        self.acc = 0.0

    def frame(self, t, dt):
        self.acc += dt
        steps = 0
        while self.acc >= self.TICK and steps < 4:
            self.acc -= self.TICK
            steps += 1
            for p in self.polys:
                p.tick(self.w, self.h, self.k, self.TICK)
        if not steps and not self.dirty:
            return False
        self.dirty = False
        v, c = [], []
        for p in self.polys:
            for pts, col in p.hist:
                for i in range(4):
                    a, b = pts[i], pts[(i + 1) % 4]
                    v += [a[0], a[1], b[0], b[1]]
                    c += col + col
        gl.glClear(GL_COLOR_BUFFER_BIT)
        draw_lines(v, c)
        return True


SAVER = Mystify
