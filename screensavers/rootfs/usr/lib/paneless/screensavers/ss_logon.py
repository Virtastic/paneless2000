"""Logon Screen Saver (logon.scr): the white "Microsoft Windows 2000 Professional" panel on black,
jumping to a new random position every few seconds (no smooth motion).
Panel art: /usr/share/paneless/screensavers/logon-panel-{1,2,3}x.png (native 413x88 bitmap at 1x)."""
import os
import random
import cairo
from common import Saver, DATA
from gfx2d import ortho, pixel_scale
from xgl import *


class Logon(Saver):
    ID, NAME = "logon", "Logon Screen Saver"
    DEFAULTS = {"Interval": 6}
    FPS = 4              # it only jumps; nothing moves in between

    def setup(self):
        ortho(self.w, self.h)
        # logon.scr's 413x88 bitmap covered ~40% of a 1024x768 screen; keep that proportion on
        # big panels (2400x1600 -> 2.34x, rendered from the 3x vector art), true 1x/2x below that
        k = pixel_scale(self.w, self.h, self.preview)
        if not self.preview:
            k = max(k, self.w / 1024.0)
        else:
            k = max(0.02, self.w * 0.10 / 413.0)     # Win2K's monitor preview shows a tiny panel (~10% wide)
        best = 3 if k > 2 else 2 if k > 1 else 1
        if getattr(self, "loaded", None) != best:
            src = cairo.ImageSurface.create_from_png(os.path.join(DATA, f"logon-panel-{best}x.png"))
            if getattr(self, "tex", None):
                delete_texture(self.tex)
            self.tex = texture_from_bgra(bytes(src.get_data()), src.get_width(), src.get_height(), mipmap=True)
            self.loaded = best
        self.pw, self.ph = round(413 * k), round(88 * k)
        self.next = 0.0
        gl.glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE)

    def frame(self, t, dt):
        if t >= self.next:
            self.next = t + max(1, self.cfg["Interval"])
            self.x = random.randint(0, max(0, self.w - self.pw))
            self.y = random.randint(0, max(0, self.h - self.ph))
        elif not self.dirty:
            return False
        self.dirty = False
        gl.glClear(GL_COLOR_BUFFER_BIT)
        gl.glEnable(GL_TEXTURE_2D)
        gl.glBindTexture(GL_TEXTURE_2D, self.tex)
        gl.glBegin(GL_QUADS)
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
            gl.glTexCoord2f(u, v)
            gl.glVertex2f(self.x + u * self.pw, self.y + v * self.ph)
        gl.glEnd()
        gl.glDisable(GL_TEXTURE_2D)
        return True


SAVER = Logon
