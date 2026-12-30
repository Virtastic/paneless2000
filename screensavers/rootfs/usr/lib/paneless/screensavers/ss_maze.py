"""3D Maze (ssmaze.scr): first-person walk through a random maze with ssmaze.scr's own textures (brick, wood, ceiling
tiles). The walker follows the right-hand wall from the translucent "Start" sign to the smiling face, past OpenGL signs, a
picture on some walls, a rat, and grey solids that turn the world upside down; then a new maze rises. Win2K "Maze Setup":
Textures, Maze Overlay (map), Full Screen or a smaller Size, Image Quality."""
import math
import random
from common import Saver, step10
from xgl import *
from gl3d import perspective, std_lighting, material, load_texture, cross

N, E, S, W = 0, 1, 2, 3
DX = [0, 1, 0, -1]
DY = [-1, 0, 1, 0]


def gen_maze(w, h):
    walls = [[[True] * 4 for _ in range(w)] for _ in range(h)]
    seen = [[False] * w for _ in range(h)]
    stack = [(0, 0)]
    seen[0][0] = True
    while stack:
        x, y = stack[-1]
        nb = [(d, x + DX[d], y + DY[d]) for d in range(4)
              if 0 <= x + DX[d] < w and 0 <= y + DY[d] < h and not seen[y + DY[d]][x + DX[d]]]
        if not nb:
            stack.pop()
            continue
        d, nx, ny = random.choice(nb)
        walls[y][x][d] = False
        walls[ny][nx][(d + 2) % 4] = False
        seen[ny][nx] = True
        stack.append((nx, ny))
    return walls


TEXTURES = ["ssmaze-100", "ssmaze-101", "ssmaze-102", "ssmaze-120", "ssmaze-121", "ssmaze-125", "ssmaze-127"]
_G = (1 + math.sqrt(5)) / 2


def solid(kind):
    """Display list of a small grey solid: tetrahedron, octahedron or icosahedron, one flat normal per side."""
    if kind == 0:
        pts, faces = [(1, 1, 1), (-1, 1, -1), (1, -1, -1), (-1, -1, 1)], [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]
    else:
        pts = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] if kind == 1 else \
              [q for i in (-1, 1) for j in (-_G, _G) for q in ((i, j, 0), (0, i, j), (j, 0, i))]
        d2 = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b))
        e = min(d2(a, b) for a in pts for b in pts if a != b) * 1.01
        n = len(pts)
        faces = [(i, j, k) for i in range(n) for j in range(i + 1, n) for k in range(j + 1, n)
                 if d2(pts[i], pts[j]) < e and d2(pts[j], pts[k]) < e and d2(pts[i], pts[k]) < e]
    r = math.sqrt(sum(v * v for v in pts[0]))
    pts = [tuple(v / r for v in q) for q in pts]
    lid = gl.glGenLists(1)
    gl.glNewList(lid, GL_COMPILE)
    gl.glBegin(GL_TRIANGLES)
    for f in faces:
        a, b, c = (pts[i] for i in f)
        n = cross([y - x for x, y in zip(a, b)], [y - x for x, y in zip(a, c)])
        if sum(x * y for x, y in zip(n, a)) < 0:
            n = [-x for x in n]
        gl.glNormal3f(*n)
        for q in (a, b, c):
            gl.glVertex3f(*q)
    gl.glEnd()
    gl.glEndList()
    return lid


class Maze(Saver):
    ID, NAME = "maze", "3D Maze"
    DEFAULTS = {"Size": 0, "Speed": 50, "ImageQuality": "Default", "FullScreen": True, "Overlay": False, "Rats": 1,
                "Walls": "ssmaze-100", "Floor": "ssmaze-101", "Ceiling": "ssmaze-102"}
    FPS = 30
    CELLS = 12

    def setup(self):
        if not getattr(self, "texs", None):
            hq = self.cfg["ImageQuality"].lower().startswith("h")
            self.texs = {}
            for key, name, std in (("wall", "Walls", "ssmaze-100"), ("floor", "Floor", "ssmaze-101"), ("ceil", "Ceiling", "ssmaze-102")):
                self.texs[key] = load_texture(self.cfg[name] or std, mipmap=hq) or load_texture(std, mipmap=hq) or 0
            for key, name in (("start", "103"), ("end", "104"), ("rat", "105"), ("sign", "106"), ("picture", "107")):
                self.texs[key] = load_texture("ssmaze-" + name, mipmap=True, wrap=False) or 0
            self.solids = [solid(k) for k in range(3)]
        gl.glClearColor(0, 0, 0, 1)
        if getattr(self, "walls", None) is None:             # a change of size keeps the walk going
            self.new_maze()

    def new_maze(self):
        n = self.CELLS
        self.mw = self.mh = n
        self.walls = gen_maze(n, n)
        self.exit = (n - 1, n - 1)
        cells = [(x, y) for x in range(n) for y in range(n) if (x, y) not in ((0, 0), self.exit)]
        random.shuffle(cells)
        self.signs = [cells.pop() for _ in range(3)]
        self.turners = [[cells.pop(), random.randrange(3)] for _ in range(3)]
        self.rats = [{"cell": cells.pop(), "dir": None, "f": 0.0} for _ in range(max(0, min(10, self.cfg["Rats"])))]
        inner = [(x, y, d) for x in range(n) for y in range(n) for d in (N, W) if self.walls[y][x][d]]
        self.pictures = set(random.sample(inner, 4))
        if getattr(self, "lst", None):
            gl.glDeleteLists(self.lst, 1)
        self.lst = gl.glGenLists(1)
        gl.glNewList(self.lst, GL_COMPILE)
        self.compile()
        gl.glEndList()
        self.cell = (0, 0)
        self.heading = E if not self.walls[0][0][E] else S
        self.anim = None
        self.angle = self.heading * 90.0
        self.px, self.py = 0.5 - DX[self.heading] * 0.4, 0.5 - DY[self.heading] * 0.4
        self.start_cell, self.start_heading = (0, 0), self.heading
        self.grow, self.leaving = 0.0, False
        self.roll, self.rolling = 0.0, 0.0

    def compile(self):
        gl.glEnable(GL_TEXTURE_2D)
        gl.glBindTexture(GL_TEXTURE_2D, self.texs["wall"])
        gl.glBegin(GL_QUADS)
        for y in range(self.mh):
            for x in range(self.mw):
                for d, (ax, ay, bx, by) in ((N, (x, y, x + 1, y)), (E, (x + 1, y, x + 1, y + 1)),
                                            (S, (x + 1, y + 1, x, y + 1)), (W, (x, y + 1, x, y))):
                    if not self.walls[y][x][d]:
                        continue
                    if d in (S, E) and 0 <= x + DX[d] < self.mw and 0 <= y + DY[d] < self.mh:
                        continue     # shared wall: drawn once (by the neighbour's N/W side), no z-fighting
                    if (x, y, d) in self.pictures:
                        continue
                    for (u, v, px, py, pz) in ((0, 1, ax, ay, 0), (1, 1, bx, by, 0), (1, 0, bx, by, 1), (0, 0, ax, ay, 1)):
                        gl.glTexCoord2f(u, v)
                        gl.glVertex3f(px, pz, py)
        gl.glEnd()
        gl.glBindTexture(GL_TEXTURE_2D, self.texs["picture"])
        gl.glBegin(GL_QUADS)
        for x, y, d in self.pictures:
            bx, by = (x + 1, y) if d == N else (x, y + 1)
            for (u, v, px, py, pz) in ((0, 1, x, y, 0), (1, 1, bx, by, 0), (1, 0, bx, by, 1), (0, 0, x, y, 1)):
                gl.glTexCoord2f(u, v)
                gl.glVertex3f(px, pz, py)
        gl.glEnd()
        for name, z, n in (("floor", 0.0, 4), ("ceil", 1.0, 3)):    # n pictures side by side in a cell
            gl.glBindTexture(GL_TEXTURE_2D, self.texs[name])
            gl.glBegin(GL_QUADS)
            for (u, v) in ((0, 0), (1, 0), (1, 1), (0, 1)):
                gl.glTexCoord2f(u * self.mw * n, v * self.mh * n)
                gl.glVertex3f(u * self.mw, z, v * self.mh)
            gl.glEnd()
        gl.glDisable(GL_TEXTURE_2D)

    def next_move(self):
        x, y = self.cell
        h = self.heading
        wl = self.walls[y][x]
        right = (h + 1) % 4
        if not wl[right]:
            return ("turn", 1)
        if not wl[h]:
            return ("move", None)
        return ("turn", -1)

    def walk_rats(self, dt):
        for r in self.rats:
            r["f"] += dt * 0.9
            if r["dir"] is None or r["f"] >= 1.0:
                x, y = r["cell"]
                if r["dir"] is not None:
                    x, y = r["cell"] = (x + DX[r["dir"]], y + DY[r["dir"]])
                ways = [d for d in range(4) if not self.walls[y][x][d]]
                on = [d for d in ways if r["dir"] is None or d != (r["dir"] + 2) % 4]
                r["dir"], r["f"] = random.choice(on or ways), 0.0

    def board(self, tex, x, y, low, high, half, u0=0.0, u1=1.0, v0=0.0, v1=1.0, see=1.0):
        """An upright picture at x, y that faces the walker."""
        a = math.radians(self.angle)
        rx, ry = math.cos(a) * half, math.sin(a) * half
        gl.glColor4f(see, see, see, see)
        gl.glBindTexture(GL_TEXTURE_2D, self.texs[tex])
        gl.glBegin(GL_QUADS)
        for u, v, k, z in ((u0, v1, -1, low), (u1, v1, 1, low), (u1, v0, 1, high), (u0, v0, -1, high)):
            gl.glTexCoord2f(u, v)
            gl.glVertex3f(x + rx * k, z, y + ry * k)
        gl.glEnd()

    def objects(self, t):
        """Everything that stands in the corridors; the far ones first, because the pictures are see-through."""
        seen = []
        x, y = self.start_cell
        h = self.start_heading
        seen.append((x + 0.5 + DX[h] * 0.5, y + 0.5 + DY[h] * 0.5, "start", None))
        seen.append((self.exit[0] + 0.5, self.exit[1] + 0.5, "end", None))
        seen += [(x + 0.5, y + 0.5, "sign", None) for x, y in self.signs]
        for r in self.rats:
            d = r["dir"] or 0
            seen.append((r["cell"][0] + 0.5 + DX[d] * r["f"], r["cell"][1] + 0.5 + DY[d] * r["f"], "rat", d))
        a = math.radians(self.angle)
        fx, fy = math.sin(a), -math.cos(a)
        near = []
        for x, y, what, arg in seen:
            depth = (x - self.px) * fx + (y - self.py) * fy
            if depth > 0.06:
                near.append((-depth, x, y, what, arg))
        gl.glEnable(GL_TEXTURE_2D)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA)
        gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
        gl.glDepthMask(0)
        for _, x, y, what, arg in sorted(near):
            if what == "start":
                self.board("start", x, y, 0.16, 0.84, 0.45, see=0.62)
            elif what == "end":
                self.board("end", x, y, 0.25, 0.75, 0.25)
            elif what == "sign":
                self.board("sign", x, y, 0.36, 0.64, 0.42, 0.12, 0.98, 0.33, 0.67)
            else:                                            # the picture shows the rat walking to the right
                left = math.cos(a) * DX[arg] + math.sin(a) * DY[arg] < 0
                self.board("rat", x, y, 0.0, 0.17, 0.17, *((1.0, 0.0) if left else (0.0, 1.0)))
        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)
        gl.glDisable(GL_TEXTURE_2D)
        gl.glPushMatrix()
        gl.glLoadIdentity()
        std_lighting(pos=(0.4, 0.7, 1.0, 0.0), ambient=0.3, diffuse=0.8, specular=0.6)
        gl.glPopMatrix()
        material((0.6, 0.6, 0.6), shininess=40.0, spec=0.6)
        for (x, y), kind in self.turners:
            gl.glPushMatrix()
            gl.glTranslatef(x + 0.5, 0.5, y + 0.5)
            gl.glRotatef(t * 70, 0.3, 1, 0.2)
            gl.glScalef(0.17, 0.17, 0.17)
            gl.glCallList(self.solids[kind])
            gl.glPopMatrix()
        gl.glDisable(GL_LIGHTING)

    def map(self, w, h):
        """Maze Overlay: the plan of the maze and the walker's arrow over the picture."""
        gl.glMatrixMode(GL_PROJECTION)
        gl.glLoadIdentity()
        a = w / float(h)
        m = self.mh * 0.56
        gl.glOrtho(self.mw / 2 - m * a, self.mw / 2 + m * a, self.mh / 2 + m, self.mh / 2 - m, -1, 1)
        gl.glMatrixMode(GL_MODELVIEW)
        gl.glLoadIdentity()
        gl.glDisable(GL_DEPTH_TEST)
        gl.glLineWidth(max(1.0, h / 700.0))
        gl.glColor3f(0.75, 0.75, 0.75)
        gl.glBegin(GL_LINES)
        for y in range(self.mh):
            for x in range(self.mw):
                wl = self.walls[y][x]
                for on, x0, y0, x1, y1 in ((wl[N], x, y, x + 1, y), (wl[W], x, y, x, y + 1),
                                           (wl[S] and y == self.mh - 1, x, y + 1, x + 1, y + 1),
                                           (wl[E] and x == self.mw - 1, x + 1, y, x + 1, y + 1)):
                    if on:
                        gl.glVertex2f(x0, y0)
                        gl.glVertex2f(x1, y1)
        gl.glEnd()
        gl.glBegin(GL_TRIANGLES)
        a = math.radians(self.angle)
        fx, fy = math.sin(a), -math.cos(a)
        marks = [(self.px, self.py, fx, fy, 0.38, (0, 0.6, 1)), (self.exit[0] + .5, self.exit[1] + .5, 0, -1, 0.3, (1, 1, 0))]
        marks += [(r["cell"][0] + .5 + DX[r["dir"] or 0] * r["f"], r["cell"][1] + .5 + DY[r["dir"] or 0] * r["f"], 0, -1, 0.2,
                   (0.6, 0.4, 0.2)) for r in self.rats]
        for x, y, ux, uy, k, col in marks:
            gl.glColor3f(*col)
            gl.glVertex2f(x + ux * k, y + uy * k)
            gl.glVertex2f(x - ux * k - uy * k * .7, y - uy * k + ux * k * .7)
            gl.glVertex2f(x - ux * k + uy * k * .7, y - uy * k - ux * k * .7)
        gl.glEnd()
        gl.glEnable(GL_DEPTH_TEST)

    def frame(self, t, dt):
        self.walk_rats(dt)
        if self.leaving:                                     # the maze sinks away and the next one rises
            self.grow -= dt / 1.2
            if self.grow <= 0:
                self.new_maze()
        elif self.grow < 1.0:
            self.grow = min(1.0, self.grow + dt / 1.2)
        else:
            self.walk(dt)
        if self.rolling:
            k = min(self.rolling, dt * 150.0)
            self.roll = (self.roll + k) % 360.0
            self.rolling -= k
        self.draw(t)
        return True

    def walk(self, dt):
        sp = 0.4 + 0.16 * step10(self.cfg["Speed"])
        if self.anim is None:
            kind, arg = self.next_move()
            if kind == "turn":
                self.anim = ["turn", 0.0, arg, self.angle]
            else:
                self.anim = ["move", 0.0, None, (self.px, self.py)]
            self.pending_move_after_turn = (kind == "turn" and arg == 1)
        kind, prog, arg, start = self.anim
        if kind == "turn":
            prog = min(1.0, prog + dt * sp * 1.6)
            self.angle = start + 90.0 * arg * (0.5 - 0.5 * math.cos(math.pi * prog))
            if prog >= 1.0:
                self.heading = (self.heading + arg) % 4
                self.angle = self.heading * 90.0
                if self.pending_move_after_turn:
                    self.anim = ["move", 0.0, None, (self.px, self.py)]
                    self.pending_move_after_turn = False
                else:
                    self.anim = None
            else:
                self.anim[1] = prog
        else:
            prog = min(1.0, prog + dt * sp * 1.2)
            sx, sy = start
            tx = self.cell[0] + DX[self.heading] + 0.5
            ty = self.cell[1] + DY[self.heading] + 0.5
            self.px = sx + (tx - sx) * prog
            self.py = sy + (ty - sy) * prog
            if prog >= 1.0:
                self.cell = (self.cell[0] + DX[self.heading], self.cell[1] + DY[self.heading])
                self.px, self.py = self.cell[0] + 0.5, self.cell[1] + 0.5
                self.anim = None
                for turner in self.turners:
                    if turner[0] == self.cell:               # touched: the view turns over, the solid goes elsewhere
                        self.rolling += 180.0
                        turner[:] = [(random.randrange(self.mw), random.randrange(self.mh)), random.randrange(3)]
                if self.cell == self.exit:
                    self.leaving = True
            else:
                self.anim[1] = prog

    def draw(self, t):
        w, h, x, y = self.w, self.h, 0, 0
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        if not self.cfg["FullScreen"] and not self.preview:
            k = 0.333 + 0.00667 * max(0, min(100, self.cfg["Size"]))
            w, h = max(8, int(w * k)), max(8, int(h * k))
            x, y = (self.w - w) // 2, (self.h - h) // 2
        perspective(w, h, fovy=72.0, znear=0.05, zfar=40.0)
        gl.glViewport(x, y, w, h)
        gl.glDisable(GL_LIGHTING)
        gl.glEnable(GL_DEPTH_TEST)
        gl.glDepthFunc(GL_LEQUAL)
        gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE)
        gl.glRotatef(self.roll, 0, 0, 1)
        # heading E (angle 90) looks toward +x; N (0) toward -z (our y axis maps to GL z)
        gl.glRotatef(self.angle, 0, 1, 0)
        gl.glTranslatef(-self.px, -0.5, -self.py)
        gl.glScalef(1, max(0.01, self.grow), 1)
        gl.glCallList(self.lst)
        self.objects(t)
        if self.cfg["Overlay"]:
            self.map(w, h)
        gl.glViewport(0, 0, self.w, self.h)


SAVER = Maze
