"""3D FlowerBox (ssflwbox.scr): a spinning solid whose sides swell into petals and sink in again. Win2K "3D FlowerBox
Setup": Coloring (Checkerboard, Per Side, One Color; Smooth, Slanted, Cycle), Spin, Bloom, Two-sided, Shape, Complexity,
Size. The shapes are worked out once; a frame only blends two vertex lists."""
import math
from array import array
from common import Saver, step10
from xgl import *
from gl3d import *

COLOURS = [(1.0, 0.0, 1.0), (0.0, 0.55, 0.55), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 1.0, 0.0),
           (1.0, 0.5, 0.0), (0.7, 0.7, 0.7)]
SHAPES = ["Cube", "Tetrahedron", "Pyramids", "Cylinder", "Spring"]
sin, cos, pi, sqrt = math.sin, math.cos, math.pi, math.sqrt


def unit(v):
    m = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1
    return (v[0] / m, v[1] / m, v[2] / m)


def quad(n, a, b):
    """A flat side: centre n, half edges a and b; it grows along n."""
    return lambda u, v: (tuple(n[k] + a[k] * u + b[k] * v for k in range(3)), n)


def tri(p, q, r):
    """A flat triangle, u and v from -1 to 1 squeezed towards r."""
    n = unit(cross(tuple(q[k] - p[k] for k in range(3)), tuple(r[k] - p[k] for k in range(3))))

    def f(u, v):
        h = (v + 1) / 2
        s = (u + 1) / 2
        return tuple((p[k] * (1 - s) + q[k] * s) * (1 - h) + r[k] * h for k in range(3)), n
    return f


def sides(shape):
    if shape == "Tetrahedron":
        c = [(1.25 * x, 1.25 * y, 1.25 * z) for x, y, z in ((1, 1, 1), (-1, 1, -1), (1, -1, -1), (-1, -1, 1))]
        return [tri(c[a], c[b], c[d]) for a, b, d in ((0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3))]
    if shape == "Pyramids":                                  # two of them, base to base
        ring = [(1, 0, 1), (-1, 0, 1), (-1, 0, -1), (1, 0, -1)]
        return [tri(ring[(i + 1) % 4], ring[i], (0, 1.5, 0)) for i in range(4)] + \
               [tri(ring[i], ring[(i + 1) % 4], (0, -1.5, 0)) for i in range(4)]
    if shape == "Cylinder":
        def part(k):
            def f(u, v):
                a = pi / 2 * (k + (1 - u) / 2)
                return (cos(a), v * 1.1, sin(a)), (cos(a), 0, sin(a))
            return f

        def cap(s):
            return lambda u, v: ((cos(pi * u * s) * (v + 1) / 2, 1.1 * s, -sin(pi * u * s) * (v + 1) / 2 * s), (0, s, 0))
        return [part(k) for k in range(4)] + [cap(1), cap(-1)]
    if shape == "Spring":
        def coil(k):
            def f(u, v):
                a = 1.25 * pi * (k + (u + 1) / 2)            # two and a half turns in four coloured parts
                q = pi * v
                y = -1.05 + 2.1 * (k + (u + 1) / 2) / 4
                d = (cos(q) * cos(a), sin(q), cos(q) * sin(a))
                return (0.85 * cos(a) + 0.24 * d[0], y + 0.24 * d[1], 0.85 * sin(a) + 0.24 * d[2]), (d[0] * .4, d[1] * .4, d[2] * .4)
            return f
        return [coil(k) for k in range(4)]
    return [quad((0, 0, 1), (1, 0, 0), (0, 1, 0)), quad((0, 0, -1), (-1, 0, 0), (0, 1, 0)), quad((0, 1, 0), (1, 0, 0), (0, 0, -1)),
            quad((0, -1, 0), (1, 0, 0), (0, 0, 1)), quad((1, 0, 0), (0, 0, -1), (0, 1, 0)), quad((-1, 0, 0), (0, 0, 1), (0, 1, 0))]


class FlowerBox(Saver):
    ID, NAME = "flowerbox", "3D FlowerBox"
    DEFAULTS = {"Size": 55, "Speed": 50, "Resolution": 10, "Spin": True, "Bloom": True, "Geometry": "Cube", "Coloring": "Per Side",
                "Smooth": True, "Slanted": False, "Cycle": False, "TwoSided": False}
    FPS = 30
    LOW, HIGH = -0.35, 1.5

    def setup(self):
        gl.glClearColor(0, 0, 0, 1)
        n = self.n = 6 + max(2, min(10, self.cfg["Resolution"])) if not self.preview else 6
        mode = self.cfg["Coloring"].lower()[0]
        base, soft, spiky, self.colour, self.parts = [], [], [], [], []
        for s, f in enumerate(sides(self.cfg["Geometry"])):
            first = len(base) // 3
            (p, d), q, r = f(0, 0), f(0.1, 0)[0], f(0, 0.1)[0]
            c = cross([b - a for a, b in zip(p, q)], [b - a for a, b in zip(p, r)])
            if sum(a * b for a, b in zip(c, d)) < 0:         # every side is wound the same way, seen from outside
                f = lambda u, v, g=f: g(-u, v)
            for j in range(n + 1):
                for i in range(n + 1):
                    u, v = -1 + 2.0 * i / n, -1 + 2.0 * j / n
                    p, d = f(u, v)
                    g0, g1 = (1 - u * u) * (1 - v * v), ((1 - abs(u)) * (1 - abs(v))) ** 1.6
                    base += p
                    soft += (d[0] * g0, d[1] * g0, d[2] * g0)
                    spiky += (d[0] * g1, d[1] * g1, d[2] * g1)
                    self.colour.append((s + (i + j) % 2) % len(COLOURS) if mode == "c" else 0 if mode == "o" else s % len(COLOURS))
            if mode == "c" and not self.cfg["Smooth"]:       # squares (Slanted: triangles) in two colours
                sets = ([], [])
                for j in range(n):
                    for i in range(n):
                        a = first + j * (n + 1) + i
                        b = a + n + 1
                        t1, t2, k = [a, a + 1, b + 1], [a, b + 1, b], (i + j) % 2
                        sets[0 if self.cfg["Slanted"] else k].extend(t1)
                        sets[1 if self.cfg["Slanted"] else k].extend(t2)
                self.parts += [(s % len(COLOURS), Mesh(sets[0])), ((s + 1) % len(COLOURS), Mesh(sets[1]))]
            else:
                self.parts.append((0 if mode == "o" else s % len(COLOURS), Mesh(Mesh.grid(n, n, first))))
        self.base, self.soft, self.spiky = base, soft, spiky
        self.faces = len(sides(self.cfg["Geometry"]))
        self.nflat = self.normals(base)
        self.nlow = self.normals([b + self.LOW * d for b, d in zip(base, soft)])
        self.nhigh = self.normals([b + self.HIGH * d for b, d in zip(base, spiky)])
        self.all = Mesh([i for _, m in self.parts for i in m.idx])

    def normals(self, p):
        n, out = self.n, []
        for s in range(self.faces):
            o = s * (n + 1) * (n + 1)
            for j in range(n + 1):
                for i in range(n + 1):
                    def at(x, y):
                        k = 3 * (o + y * (n + 1) + x)
                        return p[k:k + 3]
                    l, r, d, u = at(max(0, i - 1), j), at(min(n, i + 1), j), at(i, max(0, j - 1)), at(i, min(n, j + 1))
                    c = cross([b - a for a, b in zip(l, r)], [b - a for a, b in zip(d, u)])
                    if max(map(abs, c)) < 1e-9:              # the point of a triangle: as the row next to it
                        k = min(max(j, 1), n - 1)
                        c = cross([b - a for a, b in zip(at(max(0, i - 1), k), at(min(n, i + 1), k))],
                                  [b - a for a, b in zip(at(i, k - 1), at(i, k + 1))])
                    out += unit(c)
        return out

    def frame(self, t, dt):
        sp = 0.4 + 0.12 * step10(self.cfg["Speed"])
        tt = t * sp
        f = (0.55 + 0.95 * sin(tt * 0.45)) if self.cfg["Bloom"] else -0.25
        f = max(self.LOW, min(self.HIGH, f))
        two = self.cfg["TwoSided"]
        perspective(self.w, self.h, fovy=40.0, znear=1.0, zfar=50.0)
        std_lighting(pos=(0.2, 0.4, 1.0, 0.0), ambient=0.2, diffuse=0.85, specular=0.5, two_side=two)
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        gl.glLoadIdentity()
        size = 0.35 + 0.1 * step10(self.cfg["Size"] - 10, 90)
        gl.glTranslatef(0, 0, -9.0)
        if self.cfg["Spin"]:
            gl.glRotatef(tt * 37, 1, 0, 0)
            gl.glRotatef(tt * 53, 0, 1, 0)
            gl.glRotatef(tt * 23, 0, 0, 1)
        s = size / (1 + max(0, f) * 0.45)
        gl.glScalef(s, s, s)
        (gl.glDisable if two else gl.glEnable)(GL_CULL_FACE)
        gl.glCullFace(GL_BACK)
        grow, to, q = (self.spiky, self.nhigh, f / self.HIGH) if f > 0 else (self.soft, self.nlow, f / self.LOW)
        v = array("f", [b + f * d for b, d in zip(self.base, grow)])
        nv = array("f", [a + q * (b - a) for a, b in zip(self.nflat, to)])
        shift = int(t * 2) if self.cfg["Cycle"] else 0
        if self.cfg["Smooth"]:
            material((1, 1, 1), shininess=30.0, spec=0.4)
            gl.glEnable(GL_COLOR_MATERIAL)
            gl.glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
            self.all.draw(v, nv, c=[x for k in self.colour for x in COLOURS[(k + shift) % len(COLOURS)]])
            gl.glDisable(GL_COLOR_MATERIAL)
        else:
            for col, mesh in self.parts:
                material(COLOURS[(col + shift) % len(COLOURS)], shininess=30.0, spec=0.4)
                mesh.draw(v, nv)
        gl.glDisable(GL_CULL_FACE)
        return True


SAVER = FlowerBox
