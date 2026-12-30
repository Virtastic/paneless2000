"""Marquee (ssmarque.scr): a line of text scrolling right to left across a solid background.
Defaults from the Win2K default user hive (Control Panel\\Screen Saver.Marquee): BackgroundColor=0 0 128,
TextColor=255 0 255, Font=Tahoma, Size=24, Speed=14, Text="Your text goes here.". Its Mode=1 is never read by
ssmarque.scr: the position is the 4th character of Attributes, "00000" when absent, so Centered."""
import random
from common import Saver
from gfx2d import ortho, pixel_scale
from xgl import *
import textimg


class Marquee(Saver):
    ID, NAME = "marquee", "Marquee"
    DEFAULTS = {"Text": "Your text goes here.", "Font": "Tahoma", "Size": 24,
                "Bold": False, "Italic": False, "Underline": False,
                "TextColor": (255, 0, 255), "BackgroundColor": (0, 0, 128),
                "Speed": 14, "Position": "Centered"}
    FPS = 50

    def setup(self):
        c = self.cfg
        ortho(self.w, self.h, c["BackgroundColor"])
        k = pixel_scale(self.w, self.h, self.preview)
        px = c["Size"] * 96 / 72.0 * k
        if getattr(self, "tex", None):
            delete_texture(self.tex)
        data, self.tw, self.th = textimg.render(c["Text"], c["Font"], px, c["TextColor"], c["Bold"], c["Italic"])
        self.tex = texture_from_bgra(data, self.tw, self.th, linear=False)
        gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA)     # cairo data is premultiplied
        self.k = k
        self.x = float(self.w)
        self.place_y()

    def place_y(self):
        if self.cfg["Position"].lower().startswith("r"):
            self.y = random.uniform(0, max(0, self.h - self.th))
        else:
            self.y = (self.h - self.th) / 2.0

    def frame(self, t, dt):
        sp = max(1, min(30, self.cfg["Speed"]))
        # speed 1..20 -> crossing a 640-px-wide screen in ~25 s .. ~2.5 s (scaled to this width)
        self.x -= dt * self.w / (25.0 / (1 + (sp - 1) * 0.47))
        if self.x < -self.tw:
            self.x = float(self.w)
            self.place_y()
        gl.glClear(GL_COLOR_BUFFER_BIT)
        x, y = round(self.x), round(self.y)
        gl.glEnable(GL_TEXTURE_2D)
        gl.glBindTexture(GL_TEXTURE_2D, self.tex)
        gl.glBegin(GL_QUADS)
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
            gl.glTexCoord2f(u, v)
            gl.glVertex2f(x + u * self.tw, y + v * self.th)
        gl.glEnd()
        gl.glDisable(GL_TEXTURE_2D)
        if self.cfg["Underline"]:
            gl.glColor3f(*[c / 255.0 for c in self.cfg["TextColor"]])
            uy, uh = y + self.th * 0.86, max(1, round(self.k))
            gl.glBegin(GL_QUADS)
            for vx, vy in ((x, uy), (x + self.tw, uy), (x + self.tw, uy + uh), (x, uy + uh)):
                gl.glVertex2f(vx, vy)
            gl.glEnd()
        return True


SAVER = Marquee
