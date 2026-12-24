"""3D Text (sstext3d.scr): extruded, lit text drifting around a black screen while it see-saws, wobbles or tumbles.
Win2K "3D Text Setup": Display (Text / Time), Surface Style (Solid Color, Textured), Size, Speed, Resolution, Spin Style
(None, See-Saw, Wobble, Random), Choose Font. The default text "OpenGL" and font Tahoma are the ones in sstext3d.scr; the
colours are its material table."""
import locale
import math
import random
import time
from common import Saver, step10
from xgl import *
from gl3d import *
from text3d_geom import Text3D


try:
    CLOCK = locale.setlocale(locale.LC_TIME, "") not in ("C", "POSIX", "C.UTF-8")
except locale.Error:
    CLOCK = False


class Text3DSaver(Saver):
    ID, NAME = "text3d", "3D Text"
    DEFAULTS = {"Display": "Text", "Text": "OpenGL", "Font": "Tahoma", "Bold": False, "Italic": False,
                "Rotation": "Random", "Surface": "Solid", "Size": 50, "Resolution": 10, "Speed": 50, "Texture": ""}
    FPS = 30
    STENCIL = True

    def setup(self):
        self.build()
        self.pos = getattr(self, "pos", [0.0, 0.0])
        self.vel = getattr(self, "vel", [random.choice((-1, 1)) * 0.11, random.choice((-1, 1)) * 0.08])
        self.ang = getattr(self, "ang", [0.0, 0.0, 0.0])
        if not hasattr(self, "mat"):
            self.mat, self.next, self.mix = TEA[random.choice(GOOD)], TEA[random.choice(GOOD)], 0.0
            self.tex = None
            if self.cfg["Surface"].lower().startswith("t"):
                f = self.cfg["Texture"]
                self.tex = (load_texture(f, mipmap=True) if f else None) or load_texture("sstext3d-7000", mipmap=True)
        self.phase = random.random() * 10

    def text(self):
        if self.cfg["Display"].lower().startswith("time"):
            return time.strftime("%X").lstrip("0") if CLOCK else time.strftime("%H:%M:%S")      # the user's time format
        return self.cfg["Text"] or " "

    def build(self):
        self.shown = self.text()
        if getattr(self, "geom", None) and self.geom.list:
            gl.glDeleteLists(self.geom.list, 1)
        q = round(step10(self.cfg["Resolution"])) if not self.preview else 3
        self.geom = Text3D(self.shown, self.cfg["Font"], self.cfg["Bold"], self.cfg["Italic"], depth=0.45, quality=q)
        self.geom.compile()

    def frame(self, t, dt):
        if self.cfg["Display"].lower().startswith("time") and self.text() != self.shown:
            self.build()
        sp = 0.3 + 0.14 * step10(self.cfg["Speed"])
        size = 0.06 + 0.012 * step10(self.cfg["Size"])    # letter height as a fraction of the view
        aspect = self.w / float(max(1, self.h))
        dist = 10.0
        perspective(self.w, self.h, fovy=40.0, znear=1.0, zfar=50.0)
        half_h = dist * math.tan(math.radians(20))
        half_w = half_h * aspect
        s = size * half_h * 2 / max(0.3, self.geom.height)
        s = min(s, 2 * half_w * 0.8 / max(0.5, self.geom.width))        # long texts still fit
        # drift around inside the screen, bouncing at the edges
        lim = (max(0.0, half_w - self.geom.width * s * 0.35), max(0.0, half_h - self.geom.height * s * 1.2))
        for a in (0, 1):
            self.pos[a] += self.vel[a] * sp * dt * half_h
            if abs(self.pos[a]) > lim[a]:
                self.pos[a] = math.copysign(lim[a], self.pos[a])
                self.vel[a] = -self.vel[a]
        rot = self.cfg["Rotation"].lower()
        tt = t * sp + self.phase
        if rot.startswith("n"):
            rx, ry, rz = 0, 0, 0
        elif rot.startswith("sp"):
            rx, ry, rz = 0, (tt * 60) % 360, 0
        elif rot.startswith("se"):
            rx, ry, rz = 0, 50 * math.sin(tt * 1.3), 0
        elif rot.startswith("w"):
            rx, ry, rz = 25 * math.sin(tt * 1.1), 30 * math.sin(tt * 0.9 + 1), 0
        else:   # Random: wandering tumble around all axes
            rx = 40 * math.sin(tt * 0.53) + 15 * math.sin(tt * 1.7)
            ry = 55 * math.sin(tt * 0.41 + 2) + 20 * math.sin(tt * 1.3)
            rz = 35 * math.sin(tt * 0.29 + 4)
        self.mix += dt / 5.0                         # five seconds in a colour, one second to the next
        if self.mix >= 1.2:
            self.mat, self.next, self.mix = self.next, TEA[random.choice(GOOD)], 0.0
        gl.glClearColor(0, 0, 0, 1)
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT)
        std_lighting(pos=(0.3, 0.5, 1.0, 0.0), ambient=1.2, diffuse=1.7, specular=0.7, two_side=True)
        if self.tex:
            tea(WHITE)
            gl.glEnable(GL_TEXTURE_2D)
            gl.glBindTexture(GL_TEXTURE_2D, self.tex)
            gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
            for axis, mode, plane in ((GL_S, GL_TEXTURE_GEN_S, (1.4, 0, 0.3, 0)), (GL_T, GL_TEXTURE_GEN_T, (0, 1.4, 0.3, 0))):
                gl.glTexGeni(axis, GL_TEXTURE_GEN_MODE, GL_OBJECT_LINEAR)
                gl.glTexGenfv(axis, GL_OBJECT_PLANE, fv(*plane))
                gl.glEnable(mode)
        else:
            k = max(0.0, self.mix - 1.0) * 5
            tea([a + (b - a) * k for a, b in zip(self.mat, self.next)])
        gl.glLoadIdentity()
        gl.glTranslatef(self.pos[0], self.pos[1], -dist)
        gl.glRotatef(rz, 0, 0, 1)
        gl.glRotatef(ry, 0, 1, 0)
        gl.glRotatef(rx, 1, 0, 0)
        gl.glScalef(s, s, s)
        gl.glCallList(self.geom.list)
        return True


SAVER = Text3DSaver
