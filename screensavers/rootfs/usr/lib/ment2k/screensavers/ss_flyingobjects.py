"""3D Flying Objects (ss3dfo.scr). The default "Windows Logo" is the waving four-pane flag with its trail of little
rounded squares; the other styles are Explode, Ribbon, Two Ribbons, Splash, Twist and Textured Flag. Every object floats
about, tumbles and, with Color-cycling, changes colour."""
import colorsys
import math
import random
from array import array
from common import Saver, step10
from xgl import *
from gl3d import *

# ss3dfo.scr's own logo colours
RED, BLUE, GREEN, YELLOW = (0.94, 0.37, 0.13), (0.22, 0.42, 0.78), (0.35, 0.71, 0.35), (0.95, 0.82, 0.12)
PANES = [(RED, 0, 1), (GREEN, 1, 1), (BLUE, 0, 0), (YELLOW, 1, 0)]
TILE_COLOURS = [(0.85, 0.85, 0.85), (0.85, 0.15, 0.05), (0.2, 0.7, 0.2), (0.95, 0.75, 0.1), (0.55, 0.55, 0.6)]
STYLES = ["Windows Logo", "Explode", "Ribbon", "Two Ribbons", "Splash", "Twist", "Textured Flag"]
sin, cos, pi = math.sin, math.cos, math.pi


def hue(h):
    return colorsys.hsv_to_rgb(h % 1.0, 0.85, 1.0)


class FlyingObjects(Saver):
    ID, NAME = "flyingobjects", "3D Flying Objects"
    DEFAULTS = {"Style": "Windows Logo", "Resolution": 100, "Size": 50, "Speed": 50, "Color": False, "Smooth": True, "Texture": ""}
    FPS = 30

    def setup(self):
        gl.glClearColor(0, 0, 0, 1)
        low = [s.lower() for s in STYLES]
        self.style = low.index(self.cfg["Style"].lower()) if self.cfg["Style"].lower() in low else 0
        self.pos = getattr(self, "pos", [0.0, 0.0])
        self.vel = getattr(self, "vel", [random.choice((-1, 1)) * 0.5, random.choice((-1, 1)) * 0.35])
        self.ph = random.random() * 10
        self.ci = 0
        self.ctime = 0.0
        self.res = 5 if self.preview else 3 + round(step10(self.cfg["Resolution"], 200))
        if self.style == 6 and not hasattr(self, "tex"):
            f = self.cfg["Texture"]
            self.tex = (load_texture(f, mipmap=True) if f else None) or load_texture("ss3dfo-3000", mipmap=True)
        getattr(self, "make_" + ("logo", "explode", "ribbon", "ribbon", "splash", "twist", "flag")[self.style])()

    # ------------------------------------------------------------ the waving surface of the two flags
    def wave(self, pts, t, dz=0.0, tilt=None):
        """Points (x, y) of the flat flag -> vertices and normals on the wave; tilt leans the normals outwards."""
        v, n = [], []
        a1, a2, b2 = 3.2 * t, 2.0 * t, 0.04
        for k, (x, y) in enumerate(pts):
            amp = 0.10 + 0.08 * (1.0 - x) / 2.4         # travels from the trail to the tile, higher towards the left
            p, q = 2.4 * x - a1, 1.7 * y + 1.3 * x - a2
            cq = b2 * cos(q)
            v += (x, y, amp * sin(p) + b2 * sin(q) + dz)
            nx, ny = -(2.4 * amp * cos(p) - 0.0333 * sin(p) + 1.3 * cq), -1.7 * cq
            if tilt:
                nx, ny = nx + tilt[k][0], ny + tilt[k][1]
            n += (nx, ny, 1.0)
        return v, n

    @staticmethod
    def pillow(x0, y0, x1, y1, ring=12, lean=0.75):
        """A square with round corners: rim, inner ring and centre; the leaning normals shade it like a cushion."""
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        pts, tilt = [(cx, cy)], [(0, 0)]
        for k, m in ((0.72, 0.15), (1.0, lean)):
            for i in range(ring):
                a = 2 * pi * (i + 0.5) / ring
                c, s = cos(a), sin(a)
                e = k * (abs(c) ** 5 + abs(s) ** 5) ** (-1 / 5.0)
                pts.append((cx + rx * e * c, cy + ry * e * s))
                tilt.append((c * m, s * m))
        tris = []
        for i in range(ring):
            j = (i + 1) % ring
            tris += [0, 1 + i, 1 + j, 1 + i, 1 + ring + i, 1 + ring + j, 1 + i, 1 + ring + j, 1 + j]
        return pts, tilt, tris

    # ------------------------------------------------------------ Windows Logo
    def make_logo(self):
        n = self.res
        self.tile = [(1.3 * i / n, -0.65 + 1.3 * j / n) for j in range(n + 1) for i in range(n + 1)]
        self.tile_mesh = Mesh(Mesh.grid(n, n))
        groups = {c: ([], [], []) for c in (RED, GREEN, BLUE, YELLOW)}

        def put(col, x0, y0, x1, y1, ring, lean):
            pts, tilt, tris = groups[col]
            p, q, r = self.pillow(x0, y0, x1, y1, ring, lean)
            tris += [i + len(pts) for i in r]
            pts += p
            tilt += q
        m, g = 0.13, 0.08
        pw = (1.3 - 2 * m - g) / 2
        for col, cx, cy in PANES:
            x0, y0 = m + cx * (pw + g), -0.65 + m + cy * (pw + g)
            put(col, x0, y0, x0 + pw, y0 + pw, 24 if self.res > 5 else 12, 0.35)
        for c in range(7):                                  # the trail: columns get smaller towards the left
            size = 0.16 * (1 - c / 8.5)
            x1 = -0.08 - c * 0.2
            for r in range(6):
                col = (RED if c % 2 == 0 else GREEN) if r < 3 else (BLUE if c % 2 == 0 else YELLOW)
                yc = 0.65 - 0.11 - r * 0.215
                put(col, x1 - size, yc - size / 2, x1, yc + size / 2, 12 if self.res > 5 else 8, 0.8)
        self.groups = [(c, p, q, Mesh(r)) for c, (p, q, r) in groups.items()]
        self.half = (1.4, 1.0)

    def draw_logo(self, t):
        material(TILE_COLOURS[self.ci], shininess=50.0, spec=0.6)
        self.tile_mesh.draw(*self.wave(self.tile, t))
        for col, pts, tilt, mesh in self.groups:
            material(col, shininess=50.0, spec=0.6)
            mesh.draw(*self.wave(pts, t, 0.014, tilt))

    # ------------------------------------------------------------ Textured Flag
    def make_flag(self):
        nx, ny = self.res * 2, self.res
        self.tile = [(-1.2 + 2.4 * i / nx, -0.8 + 1.6 * j / ny) for j in range(ny + 1) for i in range(nx + 1)]
        self.tc = array("f", [c for j in range(ny + 1) for i in range(nx + 1) for c in (i / nx, 1 - j / ny)])
        self.tile_mesh = Mesh(Mesh.grid(nx, ny))
        self.half = (1.3, 0.9)

    def draw_flag(self, t):
        if self.tex:
            gl.glEnable(GL_TEXTURE_2D)
            gl.glBindTexture(GL_TEXTURE_2D, self.tex)
            gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
        material((1, 1, 1), shininess=30.0, spec=0.2)
        v, n = self.wave(self.tile, t)
        for k in range(2, len(v), 3):
            v[k] *= 1.6
        self.tile_mesh.draw(v, n, self.tc)
        gl.glDisable(GL_TEXTURE_2D)

    # ------------------------------------------------------------ Explode: a faceted ball that bursts and closes
    def make_explode(self):
        nv = max(4, self.res)
        nu = nv * 2
        self.parts = []
        for j in range(nv):
            for i in range(nu):
                c = [(cos(pi * (y / nv - 0.5)) * cos(2 * pi * x / nu), sin(pi * (y / nv - 0.5)),
                      cos(pi * (y / nv - 0.5)) * sin(2 * pi * x / nu)) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                mid = [sum(p[k] for p in c) / 4 for k in range(3)]
                m = math.sqrt(sum(a * a for a in mid)) or 1
                self.parts.append((c, [a / m for a in mid], random.uniform(0.6, 1.4), i / nu))
        self.mesh = Mesh([4 * k + q for k in range(len(self.parts)) for q in (0, 2, 1, 0, 3, 2)])
        self.half = (1.3, 1.1)

    def draw_explode(self, t):
        burst = max(0.0, sin(t * 0.9)) ** 2 * 1.3
        v, n, c = [], [], []
        base = t * 0.05
        for corners, d, k, h in self.parts:
            o = burst * k
            for p in corners:
                v += (p[0] * 0.8 + d[0] * o, p[1] * 0.8 + d[1] * o, p[2] * 0.8 + d[2] * o)
            n += d * 4
            c += (hue(h + base) if self.cfg["Color"] else (0.22, 0.42, 0.78)) * 4
        self.coloured(self.mesh, v, n, c)

    # ------------------------------------------------------------ Ribbon, Two Ribbons
    def make_ribbon(self):
        self.seg = 12 + 6 * self.res
        self.mesh = Mesh(Mesh.grid(1, self.seg)[::-1])
        self.half = (1.5, 1.1)

    def path(self, s, turn):
        return (1.15 * sin(1.3 * s + turn), 0.75 * sin(1.7 * s + 0.8 + turn), 0.75 * sin(2.1 * s + 2.0 * turn))

    def draw_ribbon(self, t):
        for turn in ((0.0, pi) if self.style == 3 else (0.0,)):
            v, n, c = [], [], []
            for k in range(self.seg + 1):
                s = t * 0.9 + 3.6 * k / self.seg
                p, q = self.path(s, turn), self.path(s + 0.02, turn)
                a = s * 1.4 + turn
                w = (0.16 * cos(a), 0.16 * sin(a), 0.16 * sin(a * 0.7))
                for f in (-1, 1):
                    v += (p[0] + f * w[0], p[1] + f * w[1], p[2] + f * w[2])
                n += cross((q[0] - p[0], q[1] - p[1], q[2] - p[2]), w) * 2
                c += (hue(k / self.seg * 0.6 + t * 0.08 + turn / 9) if self.cfg["Color"] else
                      ((0.94, 0.37, 0.13) if not turn else (0.22, 0.42, 0.78))) * 2
            self.coloured(self.mesh, v, n, c)

    # ------------------------------------------------------------ Splash: rings running over a round sheet
    def make_splash(self):
        self.nr, self.na = 6 + self.res, 12 + 2 * self.res
        self.cs = [(cos(2 * pi * i / self.na), sin(2 * pi * i / self.na)) for i in range(self.na + 1)]
        self.mesh = Mesh(Mesh.grid(self.na, self.nr)[::-1])
        self.half = (1.3, 1.0)

    def draw_splash(self, t):
        v, n, c = [], [], []
        for j in range(self.nr + 1):
            r = 1.25 * j / self.nr
            fade = 0.32 / (1 + 2.2 * r)
            p = 9.0 * r - 5.0 * t
            z = fade * cos(p)
            sl = -9.0 * fade * sin(p)
            col = (hue(r * 0.45 - t * 0.12) if self.cfg["Color"] else (0.22, 0.42, 0.78))
            for ca, sa in self.cs:
                v += (r * ca, r * sa, z)
                n += (-sl * ca, -sl * sa, 1.0)
            c += col * (self.na + 1)
        gl.glRotatef(-50, 1, 0, 0)
        self.coloured(self.mesh, v, n, c)

    # ------------------------------------------------------------ Twist: a closed square band that winds itself up
    def make_twist(self):
        self.seg = 16 + 4 * self.res
        self.mesh = Mesh([i + 2 * (self.seg + 1) * f for f in range(4) for i in Mesh.grid(1, self.seg)[::-1]])
        self.half = (1.3, 1.1)

    def draw_twist(self, t):
        v, n, c = [], [], []
        wind = 4 * pi * sin(t * 0.5)
        rows = []
        for k in range(self.seg + 1):
            a = 2 * pi * k / self.seg
            tw = wind * (0.5 - 0.5 * cos(a)) + t
            rows.append((cos(a), sin(a), tw))
        for f in range(4):
            for k, (ca, sa, tw) in enumerate(rows):
                for e in (-1, 1):
                    q = tw + pi / 2 * f + e * pi / 4
                    r = 0.95 + 0.34 * cos(q)
                    v += (r * ca, r * sa, 0.34 * sin(q))
                q = tw + pi / 2 * f
                n += (cos(q) * ca, cos(q) * sa, sin(q)) * 2
                c += (hue(f / 4 + t * 0.05) if self.cfg["Color"] else (GREEN, BLUE, RED, YELLOW)[f]) * 2
        self.coloured(self.mesh, v, n, c)

    def coloured(self, mesh, v, n, c):
        material((1, 1, 1), shininess=40.0, spec=0.6)
        gl.glEnable(GL_COLOR_MATERIAL)
        gl.glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        mesh.draw(v, n, c=c)
        gl.glDisable(GL_COLOR_MATERIAL)

    def frame(self, t, dt):
        sp = 0.5 + 0.1 * step10(self.cfg["Speed"])
        tt = t * sp + self.ph
        aspect = self.w / float(max(1, self.h))
        perspective(self.w, self.h, fovy=40.0, znear=1.0, zfar=50.0)
        std_lighting(pos=(0.3, 0.6, 1.0, 0.0), ambient=0.3, diffuse=0.8, specular=0.5, two_side=True)
        gl.glShadeModel(GL_SMOOTH if self.cfg["Smooth"] else GL_FLAT)
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        lim = (3.6 * aspect * 0.8 - self.half[0], 3.6 * 0.8 - self.half[1])
        for a in (0, 1):
            self.pos[a] += self.vel[a] * sp * dt
            if abs(self.pos[a]) > lim[a]:
                self.pos[a] = math.copysign(lim[a], self.pos[a])
                self.vel[a] = -self.vel[a]
        self.ctime += dt
        if self.ctime > 6.0 and self.cfg["Color"]:
            self.ctime = 0.0
            self.ci = (self.ci + 1) % len(TILE_COLOURS)
        gl.glLoadIdentity()
        gl.glTranslatef(self.pos[0], self.pos[1], -10.0)
        gl.glRotatef(30 * sin(tt * 0.37), 0, 1, 0)
        gl.glRotatef(18 * sin(tt * 0.29 + 1), 1, 0, 0)
        gl.glRotatef(12 * sin(tt * 0.23 + 2), 0, 0, 1)
        s = 0.55 + 0.08 * step10(self.cfg["Size"])
        gl.glScalef(s, s, s)
        getattr(self, "draw_" + ("logo", "explode", "ribbon", "ribbon", "splash", "twist", "flag")[self.style])(tt)
        return True


SAVER = FlyingObjects
