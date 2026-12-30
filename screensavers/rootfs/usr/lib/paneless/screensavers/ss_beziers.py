"""Beziers (ssbezier.scr): a closed loop of Bezier curves twisting around the screen, drawn as a
dense ribbon of trailing copies whose colour slowly cycles."""
import random
from common import Saver
from gfx2d import *


def bez(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


class Beziers(Saver):
    ID, NAME = "beziers", "Beziers"
    # the original's settings, limits and defaults: beziers in each loop 1-10 (4), repeat each loop 1-100 (30), speed 2-20 (10)
    DEFAULTS = {"Curves": 4, "Repeat": 30, "Velocity": 10}
    FPS = 30
    TICK = 1 / 30.0

    def setup(self):
        self.k = pixel_scale(self.w, self.h, self.preview)
        ortho(self.w, self.h)
        gl.glLineWidth(max(1.0, self.k * 0.5) if self.k >= 2 else 1.0)
        # two free handles for each curve; neighbouring curves meet halfway between their handles, so the loop stays smooth
        n = 2 * max(1, min(10, self.cfg["Curves"]))
        self.pts = [[random.uniform(0.15, 0.85) * self.w, random.uniform(0.15, 0.85) * self.h] for _ in range(n)]
        self.vel = [[random.choice((-1, 1)) * random.uniform(0.5, 1), random.choice((-1, 1)) * random.uniform(0.5, 1)] for _ in range(n)]
        self.hist, self.col = [], ColorWalk(6.0)
        self.acc = 0.0

    def tick(self):
        sp = max(2, min(20, self.cfg["Velocity"])) * self.k
        for p, v in zip(self.pts, self.vel):
            for a, lim in ((0, self.w), (1, self.h)):
                p[a] += v[a] * sp
                if p[a] < 0 or p[a] >= lim:
                    p[a] = min(max(p[a], 0), lim - 1)
                    v[a] = -v[a] / abs(v[a]) * random.uniform(0.5, 1)
        P, n = self.pts, len(self.pts)
        mid = [((P[i - 1][0] + P[i][0]) / 2, (P[i - 1][1] + P[i][1]) / 2) for i in range(0, n, 2)]
        curve = []
        for i in range(0, n, 2):
            curve += bez(mid[i // 2], P[i], P[i + 1], mid[(i // 2 + 1) % len(mid)], 8 if self.preview else 16)
        self.hist.append((curve, self.col.step(self.TICK)))
        del self.hist[:-max(1, min(100, self.cfg["Repeat"]))]

    def frame(self, t, dt):
        self.acc += dt
        steps = 0
        while self.acc >= self.TICK and steps < 4:
            self.acc -= self.TICK
            steps += 1
            self.tick()
        if not steps and not self.dirty:
            return False
        self.dirty = False
        gl.glClear(GL_COLOR_BUFFER_BIT)
        v, c = [], []
        for curve, col in self.hist:
            for a, b in zip(curve, curve[1:]):
                v += [a[0], a[1], b[0], b[1]]
            c += col * (2 * (len(curve) - 1))
        draw_lines(v, c)
        return True


SAVER = Beziers
