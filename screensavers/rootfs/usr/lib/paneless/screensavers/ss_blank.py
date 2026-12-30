"""Default Screen Saver (scrnsave.scr): plain black. Draws once, then only on expose (no CPU/GPU load)."""
from common import Saver
from xgl import *


class Blank(Saver):
    ID, NAME = "blank", "Default Screen Saver"
    FPS = 2

    def setup(self):
        gl.glViewport(0, 0, self.w, self.h)
        gl.glClearColor(0, 0, 0, 1)

    def frame(self, t, dt):
        if not self.dirty:
            return False
        self.dirty = False
        gl.glClear(GL_COLOR_BUFFER_BIT)
        return True


SAVER = Blank
