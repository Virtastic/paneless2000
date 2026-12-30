"""3D Pipes (sspipes.scr): shiny pipes growing through a 3-D grid with right-angle turns, several at once in
"Multiple" mode, a new material per pipe; when the space fills up the screen dissolves to black and a new set starts
from another viewpoint. Win2K "3D Pipes Setup": Pipes (Single/Multiple), Pipe Style (Traditional with Elbow, Ball, Mixed
or Cycle joints / Flex), Resolution, Surface Style (Solid/Textured)."""
import math
import random
from common import Saver, step10
from xgl import *
from gl3d import *

DIRS = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
PR = 1 / 7.0         # pipe radius (cell = 1; the original's cells are 7 wide, its pipes have radius 1)
BALL = PR * 1.5      # corner ball
BULGE = PR * 1.22    # ball on straight runs (Ball joint style)
BEND = PR * 1.3      # elbow bend radius
FLEX = PR * 1.55     # radius of flex pipes


def add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def section(kind, n):
    """Outline of a flex pipe: (x, y, normal x, normal y), n + 1 points."""
    out = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        if kind == 0:                                       # oval
            p, q = (1.25 * math.cos(a), 0.62 * math.sin(a)), (0.62 * math.cos(a), 1.25 * math.sin(a))
        else:                                               # two or four lobes
            k = 2 * kind
            r, d = 0.88 + 0.2 * math.cos(k * a), -0.2 * k * math.sin(k * a)
            p = (r * math.cos(a), r * math.sin(a))
            q = (d * math.sin(a) + r * math.cos(a), r * math.sin(a) - d * math.cos(a))
        m = math.hypot(*q)
        out.append((p[0], p[1], q[0] / m, q[1] / m))
    return out


class Pipes(Saver):
    ID, NAME = "pipes", "3D Pipes"
    # the original's defaults; Resolution is 0-200. Speed (0-100) has no control in the Setup dialog
    DEFAULTS = {"Multiple": False, "Joints": "Elbow", "Surface": "Solid", "PipeStyle": "Traditional",
                "Resolution": 0, "Speed": 50, "Textures": ""}
    FPS = 30

    def setup(self):
        res = step10(self.cfg["Resolution"], 200)
        self.slices = slices = round(6 + res * 2) if not self.preview else 8
        self.flex = self.cfg["PipeStyle"].lower().startswith("f")
        for lid in getattr(self, "prims", None) or []:
            gl.glDeleteLists(lid, 1)
        self.cyl = list_cylinder(slices)
        self.sph = list_sphere(slices)
        self.elb = list_elbow(slices, PR, BEND)
        self.prims = [self.cyl, self.sph, self.elb]
        if not hasattr(self, "texs"):
            self.texs = []
            if self.cfg["Surface"].lower().startswith("t"):
                self.texs = [t for t in (load_texture(f) for f in self.cfg["Textures"].split("|") if f) if t] or \
                            [t for t in [load_texture("sspipes-99")] if t]
        if getattr(self, "keep", None):
            self.keep.free()
        self.keep = Keep(self.w, self.h)
        gl.glClearColor(0, 0, 0, 1)
        self.cycle = 0
        self.lists = []                   # only for drivers without frame buffer objects: everything drawn so far
        self.reset()

    # ----------------------------------------------------------------- state
    def reset(self):
        for lid in self.lists:
            gl.glDeleteLists(lid, 1)
        self.lists = []
        self.ny = 15                      # 16 divisions, as the original
        self.nx = max(8, round(self.ny * self.w / max(1, self.h)))
        self.nz = 15
        self.used = set()
        self.pipes = []                   # the ones growing now
        self.npipes = 0
        self.turn = 0
        self.dissolve = None
        self.yaw = random.uniform(-15, 15)
        self.pitch = random.uniform(-8, 8)
        self.acc = 0.0
        self.fresh = True
        self.dirty = True

    def free(self, p):
        return (0 <= p[0] < self.nx and 0 <= p[1] < self.ny and 0 <= p[2] < self.nz) and p not in self.used

    def start_pipe(self):
        for _ in range(40):
            p = (random.randrange(self.nx), random.randrange(self.ny), random.randrange(self.nz))
            if self.free(p):
                break
        else:
            return False
        j = self.cfg["Joints"].lower()
        if j.startswith("e"):
            joint = "elbow"
        elif j.startswith("b"):
            joint = "ball"
        elif j.startswith("c"):
            joint = ("elbow", "ball")[self.cycle % 2]
            self.cycle += 1
        else:
            joint = random.choice(("elbow", "ball"))
        self.used.add(p)
        self.pipes.append({"pos": p, "dir": None, "mat": TEA[random.choice(GOOD)], "joint": joint, "len": 0,
                           "max": random.randint(200, 500), "tex": random.choice(self.texs) if self.texs else 0,
                           "sec": section(random.randrange(3), self.slices), "ang": 0.0, "v": 0.0,
                           "twist": random.choice((-1, 1)) * random.uniform(0.4, 1.6), "side": None})
        self.npipes += 1
        return True

    # ----------------------------------------------------------------- geometry
    def w2(self, p):
        return (p[0] - (self.nx - 1) / 2.0, p[1] - (self.ny - 1) / 2.0, p[2] - (self.nz - 1) / 2.0)

    def emit_cyl(self, a, d, length):
        """Tube from point a along unit axis d for length."""
        if length <= 0:
            return
        x = any_perp(d)
        y = cross(d, x)
        gl.glPushMatrix()
        gl.glMultMatrixf(basis_matrix(x, y, d, a))
        gl.glScalef(PR, PR, length)
        gl.glCallList(self.cyl)
        gl.glPopMatrix()

    def emit_ball(self, c, r):
        gl.glPushMatrix()
        gl.glTranslatef(*c)
        gl.glScalef(r, r, r)
        gl.glCallList(self.sph)
        gl.glPopMatrix()

    def emit_elbow(self, c, din, dout):
        gl.glPushMatrix()
        gl.glMultMatrixf(basis_matrix(dout, cross(din, dout), din, c))
        gl.glCallList(self.elb)
        gl.glPopMatrix()

    def emit_flex(self, pp, c, din, dout):
        """One cell of a flex pipe: straight on, a wide bend, or a rounded end; the outline twists along the way."""
        rings = []                                          # centre, tangent, side vector, size, length so far
        if din is None or dout is None:
            d = dout or din
            side = pp["side"] or any_perp(d)
            for k in range(7):
                f = k / 6.0
                if din is None:                             # a round start at the centre of the cell
                    rings.append((add(c, d, 0.5 * f), d, side, math.sin(min(1.0, f * 2) * math.pi / 2)))
                else:
                    rings.append((add(c, d, 0.5 * f - 0.5), d, side, math.sin(min(1.0, (1 - f) * 2) * math.pi / 2)))
            length = 0.5
        elif din == dout:
            side = pp["side"]
            rings = [(add(c, din, k / 4.0 - 0.5), din, side, 1.0) for k in range(5)]
            length = 1.0
        else:                                               # quarter circle round the corner of the cell
            axis = cross(din, dout)
            s0 = pp["side"]
            k_ax = sum(s0[i] * axis[i] for i in range(3))
            flat = add(s0, axis, -k_ax)
            k_in, k_out = (sum(flat[i] * d[i] for i in range(3)) for d in (din, dout))
            mid = add(add(c, din, -0.5), dout, 0.5)
            for k in range(9):
                a = math.pi / 2 * k / 8
                ca, sa = math.cos(a), math.sin(a)
                pos = add(add(mid, dout, -0.5 * ca), din, 0.5 * sa)
                t = add((din[0] * ca, din[1] * ca, din[2] * ca), dout, sa)
                o = add((dout[0] * ca, dout[1] * ca, dout[2] * ca), din, -sa)        # turns with the tangent
                side = add(add((axis[0] * k_ax, axis[1] * k_ax, axis[2] * k_ax), t, k_in), o, k_out)
                rings.append((pos, t, side, 1.0))
            length = math.pi / 4
        v, n, tc = [], [], []
        last = len(rings) - 1
        for k, (p, t, side, size) in enumerate(rings):
            f = k / last
            a = pp["ang"] + pp["twist"] * length * f
            b = cross(t, side)
            x = add((side[0] * math.cos(a), side[1] * math.cos(a), side[2] * math.cos(a)), b, math.sin(a))
            y = cross(t, x)
            r = FLEX * size
            for i, (px, py, qx, qy) in enumerate(pp["sec"]):
                px, py = px * r, py * r
                v += [p[0] + x[0] * px + y[0] * py, p[1] + x[1] * px + y[1] * py, p[2] + x[2] * px + y[2] * py]
                n += [x[0] * qx + y[0] * qy, x[1] * qx + y[1] * qy, x[2] * qx + y[2] * qy]
                tc += [i / self.slices, pp["v"] + length * f]
        pp["side"] = rings[-1][2]
        pp["ang"] += pp["twist"] * length
        pp["v"] += length
        Mesh(Mesh.grid(self.slices, last)).draw(v, n, tc if pp["tex"] else None)

    def emit_joints(self, pp, c, din, dout):
        if din is not None:
            trim = BEND if (pp["joint"] == "elbow" and dout is not None and dout != din) else 0.0
            # incoming half segment: from the previous mid-point to this node
            self.emit_cyl(add(c, din, -0.5), din, 0.5 - trim)
        if dout is None:
            self.emit_ball(c, BALL if din is not None else PR * 1.05)
            return
        if din is None:
            self.emit_ball(c, BALL)                         # pipe start
        elif dout != din:
            if pp["joint"] == "elbow":
                self.emit_elbow(c, din, dout)
            else:
                self.emit_ball(c, BALL)
        elif pp["joint"] == "ball":
            self.emit_ball(c, BULGE)
        trim = BEND if (pp["joint"] == "elbow" and din is not None and dout != din) else 0.0
        self.emit_cyl(add(c, dout, trim), dout, 0.5 - trim)

    def step(self):
        """Grow one pipe by one cell; the growing pipes take turns."""
        full = len(self.used) > 0.33 * self.nx * self.ny * self.nz
        many = self.cfg["Multiple"]
        while len(self.pipes) < (4 if many else 1):          # one after the other, or several at once
            if full or self.npipes >= (7 if many else 5) or not self.start_pipe():
                break
        if not self.pipes:
            self.dissolve = 0.0
            return
        self.turn = (self.turn + 1) % len(self.pipes)
        pp = self.pipes[self.turn]
        cur, din = pp["pos"], pp["dir"]
        options = [d for d in DIRS if self.free((cur[0] + d[0], cur[1] + d[1], cur[2] + d[2]))]
        if din in options and random.random() < 0.55:
            dout = din
        elif options:
            turns = [d for d in options if d != din]
            dout = random.choice(turns or options)
        else:
            dout = None
        if pp["len"] >= pp["max"]:
            dout = None
        if not self.keep.ok:
            self.lists.append(gl.glGenLists(1))
            gl.glNewList(self.lists[-1], GL_COMPILE)
        if pp["tex"]:
            gl.glEnable(GL_TEXTURE_2D)
            gl.glBindTexture(GL_TEXTURE_2D, pp["tex"])
            gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
        else:
            gl.glDisable(GL_TEXTURE_2D)
        tea(WHITE if pp["tex"] else pp["mat"])
        if self.flex:
            if din is not None or dout is not None:
                self.emit_flex(pp, self.w2(cur), din, dout)
        else:
            self.emit_joints(pp, self.w2(cur), din, dout)
        if not self.keep.ok:
            gl.glEndList()
        if dout is None:
            self.pipes.remove(pp)
        else:
            nxt = (cur[0] + dout[0], cur[1] + dout[1], cur[2] + dout[2])
            self.used.add(nxt)
            pp["pos"], pp["dir"] = nxt, dout
            pp["len"] += 1

    # ----------------------------------------------------------------- drawing
    def view(self):
        perspective(self.w, self.h, fovy=90.0, znear=0.5, zfar=60.0)
        std_lighting(pos=(-0.5, 0.7, 1.0, 0.0), ambient=0.9, diffuse=1.2, specular=1.0)
        gl.glTranslatef(0, 0, -75 / 7.0)
        gl.glRotatef(self.pitch, 1, 0, 0)
        gl.glRotatef(self.yaw, 0, 1, 0)

    def cover(self, tiles):
        """Win2K-style dissolve: black squares cover the picture in random order."""
        for cap in (GL_LIGHTING, GL_DEPTH_TEST, GL_TEXTURE_2D):
            gl.glDisable(cap)
        gl.glMatrixMode(GL_PROJECTION)
        gl.glLoadIdentity()
        gl.glOrtho(0, 1, 1, 0, -1, 1)
        gl.glMatrixMode(GL_MODELVIEW)
        gl.glLoadIdentity()
        gl.glColor3f(0, 0, 0)
        gl.glBegin(GL_QUADS)
        for (x, y) in tiles:
            gl.glVertex2f(x, y)
            gl.glVertex2f(x + self.ts[0], y)
            gl.glVertex2f(x + self.ts[0], y + self.ts[1])
            gl.glVertex2f(x, y + self.ts[1])
        gl.glEnd()

    def redraw(self):
        """Without frame buffer objects: the whole picture again."""
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self.view()
        for lid in self.lists:
            gl.glCallList(lid)

    def frame(self, t, dt):
        if self.dissolve is not None:
            if self.dissolve == 0.0:
                gx, gy = 16, max(4, round(16 * self.h / max(1, self.w)))
                self.ts = (1.0 / gx, 1.0 / gy)
                self.tiles = [(i / gx, j / gy) for i in range(gx) for j in range(gy)]
                random.shuffle(self.tiles)
            done = int(len(self.tiles) * self.dissolve)
            self.dissolve = min(1.0, self.dissolve + dt / 1.2)
            if not self.keep.ok:
                self.redraw()
                done = 0
            self.keep.begin()
            gl.glViewport(0, 0, self.w, self.h)
            self.cover(self.tiles[done:int(len(self.tiles) * self.dissolve)])
            self.keep.show()
            if self.dissolve >= 1.0:
                self.reset()
            return True
        rate = 4.0 + 4.0 * step10(self.cfg["Speed"])       # cells per second
        self.acc += dt * rate
        if self.acc < 1.0 and not self.dirty:
            return False
        self.dirty = False
        self.keep.begin()
        if self.fresh:
            gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            self.fresh = False
        self.view()
        while self.acc >= 1.0 and self.dissolve is None:
            self.acc -= 1.0
            self.step()
        self.keep.show()
        if not self.keep.ok:
            self.redraw()
        return True


SAVER = Pipes
