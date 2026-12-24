#!/usr/bin/python3
"""Test DirectDraw and Test Direct3D of dxdiag, in the steps and words of dxdiag.exe.

DirectDraw: rectangles on the whole screen, then a bouncing box in a window and on the full screen, drawn through the X server.
Direct3D: a lit, spinning cube drawn with OpenGL, once by the processor and once by the display chip.  The cube runs in a process of its
own (dxtest.py cube soft|hard), so a driver that dies takes nothing with it.  The screen mode is not changed.
"""
import ctypes as C
import math
import os
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkX11, GLib, Gtk  # noqa: E402

T = 'DirectX Diagnostic Tool'
OK, KEY, FAILED, NO_CHIP = 0, 3, 4, 5
CANCELLED = 'The tests were cancelled before completing.'
GOOD = 'All tests were successful.'


def ask(win, text, yes=True):
    import w2kui
    return w2kui.msgbox(win, text, T, 'question' if yes else 'info', ('Yes', 'No') if yes else ('OK',), 0) == 0


def failure(step, name, code='0x00000000'):
    return 'Failure at step %d (%s): HRESULT = %s (error code)' % (step, name, code)


# ---------------------------------------------------------------- the pictures
class Show:
    """a black test window; frame(cr, w, h, seconds) is drawn 60 times a second for some seconds; a key ends it"""

    def __init__(self, frame, seconds, full, parent=None):
        self.frame, self.key = frame, False
        self.win = w = Gtk.Window(title='DxDiag Test Window')
        w.set_app_paintable(True)
        w.add_events(Gdk.EventMask.KEY_PRESS_MASK)
        if full:
            w.set_decorated(False)
            w.fullscreen()
            w.set_keep_above(True)
        else:
            w.set_default_size(320, 240)
            w.set_resizable(False)
            w.set_size_request(320, 240)
            w.set_position(Gtk.WindowPosition.CENTER)
        self.loop, self.t0, self.len = GLib.MainLoop(), None, seconds
        w.connect('draw', self.draw)
        w.connect('key-press-event', self.pressed)
        w.connect('delete-event', self.pressed)
        w.add_tick_callback(self.tick)
        w.show_all()
        if full:
            w.get_window().set_cursor(Gdk.Cursor.new_for_display(w.get_display(), Gdk.CursorType.BLANK_CURSOR))
        w.present()
        self.loop.run()
        w.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration()

    def pressed(self, *_):
        self.key = True
        self.loop.quit()
        return True

    def tick(self, w, clock):
        now = clock.get_frame_time() / 1e6
        self.t0 = self.t0 or now
        self.t = now - self.t0
        if self.t > self.len:
            self.loop.quit()
            return False
        w.queue_draw()
        return True

    def draw(self, w, cr):
        cr.set_source_rgb(0, 0, 0)
        cr.paint()
        self.frame(cr, w.get_allocated_width(), w.get_allocated_height(), getattr(self, 't', 0))
        return True


def rectangles(cr, w, h, t):
    """black and white frames from the edge of the screen to its middle, one after the other"""
    step = max(8, min(w, h) // 40)
    for i in range(min(int(t * 20) + 1, min(w, h) // (2 * step) + 1)):
        cr.set_source_rgb(*([1 - i % 2] * 3))
        cr.rectangle(i * step, i * step, w - 2 * i * step, h - 2 * i * step)
        cr.fill()


def bouncing(cr, w, h, t):
    b = min(w, h) // 8

    def at(v, room):
        p = v * t % (2 * room)
        return int(p if p < room else 2 * room - p)
    cr.set_source_rgb(1, 1, 1)
    cr.rectangle(at(w * .45, w - b), at(h * .6, h - b), b, b)
    cr.fill()


def directdraw(win):
    """-> text for the notes, None when the user does not want the test"""
    if not ask(win, 'This will test DirectDraw on this device.  Okay to proceed?'):
        return None
    ask(win, 'This first test will use DirectDraw to draw on the primary surface in normal (not fullscreen) mode.  You should see some black and '
             'white rectangles on the screen.', False)
    if Show(rectangles, 3, True).key:
        return CANCELLED
    if not ask(win, 'Did you see alternating black and white rectangles around the screen?'):
        return failure(5, 'User verification of rectangles')
    ask(win, 'Now for some blitting from the back buffer.', False)
    if Show(bouncing, 5, False).key:
        return CANCELLED
    if not ask(win, 'Did you see a bouncing white box?'):
        return failure(6, 'User verification of windowed bouncing')
    ask(win, 'This will test DirectDraw in fullscreen mode.', False)
    if Show(bouncing, 5, True).key:
        return CANCELLED
    if not ask(win, 'Did you see a bouncing white box?'):
        return failure(7, 'User verification of fullscreen bouncing')
    ask(win, "That's the end of the DirectDraw tests.", False)
    return GOOD


def cube_process(kind):
    env = dict(os.environ)
    if kind == 'soft':
        env['LIBGL_ALWAYS_SOFTWARE'] = '1'
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), 'cube', kind], env=env, stdout=subprocess.PIPE, text=True)
    loop, res = GLib.MainLoop(), []
    GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda _pid, status: (res.append(status), loop.quit()))
    loop.run()
    said = p.stdout.read().strip()
    code = os.waitstatus_to_exitcode(res[0])
    print('dxtest', kind, code, said, file=sys.stderr)
    return code


def direct3d(win, accelerated):
    if not ask(win, 'This will test Direct3D on this device.  Okay to proceed?'):
        return None
    for step, kind, text in ((5, 'soft', 'software rendering'), (6, 'hard', 'hardware-accelerated rendering')):
        if kind == 'hard' and not accelerated:
            continue                         # as dxdiag does on a device without a hardware driver
        ask(win, 'This will test Direct3D using %s.' % text, False)
        code = cube_process(kind)
        if code == KEY:
            ask(win, 'You cancelled the test by pressing a key.', False)
            return CANCELLED
        if code != OK:
            return failure(17, 'CreateDevice', '0x8876024e')
        if not ask(win, 'Did you see a spinning cube?'):
            return failure(step, 'User verification of %s rendering' % ('software' if kind == 'soft' else 'hardware'))
    return GOOD


# ---------------------------------------------------------------- the cube, in its own process
VERTEX = b"""#version 150
in vec3 p; in vec3 n; uniform mat3 turn; uniform float wide; out float light;
void main() { vec3 q = turn * p; vec3 m = turn * n; light = 0.15 + 0.85 * max(0.0, dot(m, normalize(vec3(-0.4, 0.6, 1.0))));
  float d = 4.5 - q.z; gl_Position = vec4(q.x * 2.0 / wide, q.y * 2.0, (d - 4.0) * 0.4 * d / 4.0, d); }"""
PIXEL = b"""#version 150
in float light; out vec4 c; void main() { c = vec4(vec3(light), 1.0); }"""


class Cube:
    def __init__(self, hard):
        self.hard, self.code, self.t0, self.gl = hard, FAILED, None, C.CDLL('libGL.so.1')
        w = self.win = Gtk.Window(title='DxDiag D3D Test Window')
        w.set_decorated(False)
        w.fullscreen()
        w.set_keep_above(True)
        a = self.area = Gtk.GLArea()
        a.set_has_depth_buffer(True)
        a.connect('realize', self.start)
        a.connect('render', self.render)
        w.add(a)
        w.connect('key-press-event', lambda *_: self.end(KEY))
        w.connect('delete-event', lambda *_: self.end(KEY))
        w.realize()
        w.get_window().set_user_time(GdkX11.x11_get_server_time(w.get_window()))     # else the keyboard stays with dxdiag
        w.show_all()
        w.get_window().set_cursor(Gdk.Cursor.new_for_display(w.get_display(), Gdk.CursorType.BLANK_CURSOR))
        w.present()

    def end(self, code):
        self.code = code
        Gtk.main_quit()
        return True

    def start(self, a):
        a.make_current()
        if a.get_error():
            print(a.get_error().message)
            return GLib.idle_add(self.end, FAILED)
        gl = self.gl
        gl.glGetString.restype = C.c_char_p
        who = (gl.glGetString(0x1F01) or b'').decode()                     # GL_RENDERER: who really draws
        print(who)
        if ('llvmpipe' in who or 'softpipe' in who) == self.hard:
            return GLib.idle_add(self.end, NO_CHIP)
        prog = gl.glCreateProgram()
        for kind, text in ((0x8B31, VERTEX), (0x8B30, PIXEL)):
            s = gl.glCreateShader(kind)
            gl.glShaderSource(s, 1, C.byref(C.c_char_p(text)), None)
            gl.glCompileShader(s)
            gl.glAttachShader(prog, s)
        gl.glLinkProgram(prog)
        ok = C.c_int()
        gl.glGetProgramiv(prog, 0x8B82, C.byref(ok))
        if not ok.value:
            return GLib.idle_add(self.end, FAILED)
        data = []
        for ax in range(3):
            for s in (-1, 1):
                n = [0, 0, 0]
                n[ax] = s
                quad = []
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = [0, 0, 0]
                    p[ax], p[(ax + 1) % 3], p[(ax + 2) % 3] = s, u, v
                    quad.append(p + n)
                for i in (0, 1, 2, 0, 2, 3):
                    data += quad[i]
        arr, ids = (C.c_float * len(data))(*data), (C.c_uint * 2)()
        gl.glGenVertexArrays(1, C.byref(ids, 0))
        gl.glBindVertexArray(ids[0])
        gl.glGenBuffers(1, C.byref(ids, 4))
        gl.glBindBuffer(0x8892, ids[1])
        gl.glBufferData(0x8892, C.c_ssize_t(C.sizeof(arr)), arr, 0x88E4)
        for name, off in ((b'p', 0), (b'n', 12)):
            at = gl.glGetAttribLocation(prog, name)
            gl.glEnableVertexAttribArray(at)
            gl.glVertexAttribPointer(at, 3, 0x1406, 0, 24, C.c_void_p(off))
        self.prog, self.vao = prog, ids[0]
        self.turn, self.wide = gl.glGetUniformLocation(prog, b'turn'), gl.glGetUniformLocation(prog, b'wide')
        a.add_tick_callback(self.tick)
        return None

    def tick(self, a, clock):
        now = clock.get_frame_time() / 1e6
        self.t0 = self.t0 or now
        self.t = now - self.t0
        if self.t > 6:
            self.end(OK)
            return False
        a.queue_render()
        return True

    def render(self, a, _ctx):
        gl = self.gl
        gl.glClearColor.argtypes = [C.c_float] * 4
        gl.glUniform1f.argtypes = [C.c_int, C.c_float]
        gl.glClearColor(0, 0, 0, 1)
        gl.glClear(0x4100)
        if hasattr(self, 'prog'):
            t = getattr(self, 't', 0)
            (sa, ca), (sb, cb) = ((math.sin(x), math.cos(x)) for x in (t * 1.3, t * .9))
            m = (ca, sa * sb, -sa * cb, 0, cb, sb, sa, -ca * sb, ca * cb)          # column by column
            gl.glEnable(0x0B71)
            gl.glUseProgram(self.prog)
            gl.glUniformMatrix3fv(self.turn, 1, 0, (C.c_float * 9)(*m))
            gl.glUniform1f(self.wide, a.get_allocated_width() / max(1, a.get_allocated_height()))
            gl.glBindVertexArray(self.vao)
            gl.glDrawArrays(4, 0, 36)
        return True


if __name__ == '__main__':
    if sys.argv[1:2] == ['cube']:
        c = Cube(sys.argv[2:] == ['hard'])
        Gtk.main()
        sys.stdout.flush()
        os._exit(c.code)
