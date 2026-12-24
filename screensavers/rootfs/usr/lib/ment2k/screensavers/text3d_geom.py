"""Extruded 3-D text from font outlines (Pango/Cairo), drawn with fixed-function GL.
Sides: one quad strip per contour with smoothed normals. Caps: even-odd stencil fill (no
tessellator needed), so holes in letters (o, e, A...) are exact."""
import math
import cairo
from xgl import *
import textimg


def outlines(text, family, px, bold=False, italic=False, tolerance=0.5):
    surf = cairo.ImageSurface(cairo.FORMAT_A8, 4, 4)
    cr = cairo.Context(surf)
    cr.set_tolerance(tolerance)
    adv, ink = textimg.layout_path(cr, text, family, px, bold, italic)
    contours, cur = [], []
    for kind, pts in cr.copy_path_flat():
        if kind == cairo.PATH_MOVE_TO:
            if len(cur) > 2:
                contours.append(cur)
            cur = [(pts[0], -pts[1])]
        elif kind == cairo.PATH_LINE_TO:
            p = (pts[0], -pts[1])
            if not cur or abs(p[0] - cur[-1][0]) + abs(p[1] - cur[-1][1]) > 1e-4:
                cur.append(p)
        elif kind == cairo.PATH_CLOSE_PATH:
            if len(cur) > 2:
                if abs(cur[0][0] - cur[-1][0]) + abs(cur[0][1] - cur[-1][1]) < 1e-4:
                    cur.pop()
                contours.append(cur)
            cur = []
    if len(cur) > 2:
        contours.append(cur)
    return contours


def area(c):
    return 0.5 * sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c)))


class Text3D:
    def __init__(self, text, family="Arial", bold=False, italic=False, depth=0.28, quality=5):
        px = 100.0
        cons = outlines(text, family, px, bold, italic, tolerance=max(0.15, 1.6 - quality * 0.15))
        if not cons:
            cons = [[(0, 0), (1, 0), (1, 1)]]
        xs = [p[0] for c in cons for p in c]
        ys = [p[1] for c in cons for p in c]
        self.cx, self.cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        self.scale = 1.0 / px                        # 1 unit ~ font size
        s = self.scale
        self.cons = [[((x - self.cx) * s, (y - self.cy) * s) for x, y in c] for c in cons]
        self.width = (max(xs) - min(xs)) * s
        self.height = (max(ys) - min(ys)) * s
        self.d = depth / 2
        big = max(self.cons, key=lambda c: abs(area(c)))
        self.sign = 1 if area(big) > 0 else -1      # outer contours CCW -> outward normal (dy,-dx)
        self.list = None

    def compile(self):
        if self.list:
            gl.glDeleteLists(self.list, 1)
        self.list = gl.glGenLists(1)
        gl.glNewList(self.list, GL_COMPILE)
        self._sides()
        self._caps()
        gl.glEndList()
        return self.list

    def _sides(self):
        d, sg = self.d, self.sign
        for c in self.cons:
            n = len(c)
            en = []
            for i in range(n):
                (x0, y0), (x1, y1) = c[i], c[(i + 1) % n]
                dx, dy = x1 - x0, y1 - y0
                L = math.hypot(dx, dy) or 1
                en.append((sg * dy / L, -sg * dx / L))
            gl.glBegin(GL_QUADS)
            for i in range(n):
                p0, p1 = c[i], c[(i + 1) % n]
                ne = en[i]
                # smooth across gentle bends (< ~35 deg), hard edge at corners
                def vn(j_prev, j):
                    a, b = en[j_prev], en[j]
                    if a[0] * b[0] + a[1] * b[1] > 0.82:
                        x, y = a[0] + b[0], a[1] + b[1]
                        L = math.hypot(x, y) or 1
                        return (x / L, y / L)
                    return b
                n0 = vn(i - 1, i)
                n1b = vn(i, (i + 1) % n)
                n1 = n1b if n1b != en[(i + 1) % n] else ne
                if n1b == en[(i + 1) % n]:
                    n1 = ne
                gl.glNormal3f(n0[0], n0[1], 0)
                gl.glVertex3f(p0[0], p0[1], d)
                gl.glNormal3f(n0[0], n0[1], 0)
                gl.glVertex3f(p0[0], p0[1], -d)
                gl.glNormal3f(n1[0], n1[1], 0)
                gl.glVertex3f(p1[0], p1[1], -d)
                gl.glNormal3f(n1[0], n1[1], 0)
                gl.glVertex3f(p1[0], p1[1], d)
            gl.glEnd()

    def _caps(self):
        w2, h2 = self.width / 2 + 0.05, self.height / 2 + 0.05
        for z, nz in ((self.d, 1.0), (-self.d, -1.0)):
            # pass 1: parity of contour fans into the stencil buffer
            gl.glEnable(GL_STENCIL_TEST)
            gl.glColorMask(0, 0, 0, 0)
            gl.glDepthMask(0)
            gl.glStencilFunc(GL_ALWAYS, 0, 1)
            gl.glStencilOp(GL_KEEP, GL_KEEP, GL_INVERT)
            for c in self.cons:
                gl.glBegin(GL_TRIANGLE_FAN)
                for x, y in c:
                    gl.glVertex3f(x, y, z)
                gl.glEnd()
            # pass 2: fill where the parity is odd, clearing the stencil as it goes
            gl.glColorMask(1, 1, 1, 1)
            gl.glDepthMask(1)
            gl.glStencilFunc(GL_NOTEQUAL, 0, 1)
            gl.glStencilOp(GL_ZERO, GL_ZERO, GL_ZERO)
            gl.glNormal3f(0, 0, nz)
            gl.glBegin(GL_QUADS)
            for x, y in ((-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2)):
                gl.glVertex3f(x, y, z)
            gl.glEnd()
            gl.glDisable(GL_STENCIL_TEST)
