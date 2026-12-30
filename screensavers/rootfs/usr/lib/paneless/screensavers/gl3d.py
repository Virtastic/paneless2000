"""Shared 3-D helpers (fixed-function OpenGL 1.x): projection, lighting, primitive display lists."""
import math
import ctypes as C
from array import array
from xgl import *

# The 24 materials of the original OpenGL savers (sspipes.scr and sstext3d.scr hold the same table): ambient, diffuse,
# specular, shininess / 128. They only ever use the ones in GOOD.
TEA = [(.0215, .1745, .0215, .07568, .61424, .07568, .633, .7278, .633, .6), (.135, .2225, .1575, .54, .89, .63, .3162, .3162, .3162, .1),
       (.0538, .05, .0663, .1828, .17, .2253, .3327, .3286, .3464, .3), (.25, .2073, .2073, 1, .829, .829, .2966, .2966, .2966, .088),
       (.1745, .0118, .0118, .6142, .0414, .0414, .7278, .627, .627, .6), (.1, .1873, .1745, .396, .7415, .691, .2973, .3083, .3067, .1),
       (.3294, .2235, .0275, .7804, .5686, .1137, .9922, .9412, .8078, .2179), (.2125, .1275, .054, .714, .4284, .1814, .3935, .2719, .1667, .2),
       (.25, .25, .25, .4, .4, .4, .7746, .7746, .7746, .6), (.1913, .0735, .0225, .7038, .2705, .0828, .2568, .1376, .086, .1),
       (.2473, .1995, .0745, .7516, .6065, .2265, .6283, .5558, .3661, .4), (.1923, .1923, .1923, .5075, .5075, .5075, .5083, .5083, .5083, .4),
       (0, 0, 0, .01, .01, .01, .5, .5, .5, .25), (0, .1, .06, 0, .5098, .5098, .502, .502, .502, .25),
       (0, 0, 0, .1, .35, .1, .45, .55, .45, .25), (0, 0, 0, .5, 0, 0, .7, .6, .6, .25), (0, 0, 0, .55, .55, .55, .7, .7, .7, .25),
       (0, 0, 0, .5, .5, 0, .6, .6, .5, .25), (.02, .02, .02, .01, .01, .01, .4, .4, .4, .0781), (0, .05, .05, .4, .5, .5, .04, .7, .7, .0781),
       (0, .05, 0, .4, .5, .4, .04, .7, .04, .0781), (.05, 0, 0, .5, .4, .4, .7, .04, .04, .0781),
       (.05, .05, .05, .5, .5, .5, .7, .7, .7, .0781), (.05, .05, 0, .5, .5, .4, .7, .7, .04, .0781)]
GOOD = (0, 1, 3, 4, 5, 6, 7, 9, 10, 11, 13, 16, 17, 19, 20, 22)
WHITE = (.2, .2, .2, .9, .9, .9, .9, .9, .9, .5)           # under a texture


def tea(m):
    """Use a material of the table (ten numbers, so two of them can be blended)."""
    gl.glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT, fv(m[0], m[1], m[2], 1))
    gl.glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE, fv(m[3], m[4], m[5], 1))
    gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, fv(m[6], m[7], m[8], 1))
    gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, m[9] * 128)


def perspective(w, h, fovy=45.0, znear=0.5, zfar=200.0):
    gl.glViewport(0, 0, w, h)
    gl.glMatrixMode(GL_PROJECTION)
    gl.glLoadIdentity()
    top = znear * math.tan(math.radians(fovy) / 2)
    right = top * w / float(max(1, h))
    gl.glFrustum(-right, right, -top, top, znear, zfar)
    gl.glMatrixMode(GL_MODELVIEW)
    gl.glLoadIdentity()


def std_lighting(pos=(-0.4, 0.6, 1.0, 0.0), ambient=0.2, diffuse=0.85, specular=1.0, two_side=False):
    gl.glEnable(GL_LIGHTING)
    gl.glEnable(GL_LIGHT0)
    gl.glLightModelfv(GL_LIGHT_MODEL_AMBIENT, fv(ambient, ambient, ambient, 1))
    gl.glLightModeli(GL_LIGHT_MODEL_TWO_SIDE, 1 if two_side else 0)
    gl.glLightfv(GL_LIGHT0, GL_POSITION, fv(*pos))
    gl.glLightfv(GL_LIGHT0, GL_AMBIENT, fv(0, 0, 0, 1))
    gl.glLightfv(GL_LIGHT0, GL_DIFFUSE, fv(diffuse, diffuse, diffuse, 1))
    gl.glLightfv(GL_LIGHT0, GL_SPECULAR, fv(specular, specular, specular, 1))
    gl.glEnable(GL_DEPTH_TEST)
    gl.glDepthFunc(GL_LEQUAL)
    gl.glEnable(GL_NORMALIZE)
    gl.glShadeModel(GL_SMOOTH)


def material(rgb, shininess=60.0, spec=0.7, emission=None):
    r, g, b = rgb
    gl.glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE, fv(r, g, b, 1))
    gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, fv(spec, spec, spec, 1))
    gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, shininess)
    if emission is not None:
        gl.glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, fv(*emission, 1))


class Mesh:
    """Vertex arrays: v and n are flat lists of x, y, z, t of s, t; tris is a flat list of vertex numbers."""

    def __init__(self, tris):
        self.idx = array("H", tris)

    @staticmethod
    def grid(nu, nv, first=0):
        """Vertex numbers of an (nu+1) x (nv+1) grid stored row by row (v outside, u inside)."""
        out = []
        for j in range(nv):
            for i in range(nu):
                a = first + j * (nu + 1) + i
                b = a + nu + 1
                out += [a, a + 1, b + 1, a, b + 1, b]
        return out

    def draw(self, v, n=None, t=None, c=None, idx=None):
        idx = self.idx if idx is None else idx
        keep = []
        for name, state, size, data in (("glVertexPointer", GL_VERTEX_ARRAY, 3, v), ("glNormalPointer", GL_NORMAL_ARRAY, 0, n),
                                        ("glTexCoordPointer", GL_TEXTURE_COORD_ARRAY, 2, t),
                                        ("glColorPointer", GL_COLOR_ARRAY, 3, c)):
            if data is None:
                gl.glDisableClientState(state)
                continue
            data = data if isinstance(data, array) else array("f", data)
            keep.append(data)
            gl.glEnableClientState(state)
            args = (size, GL_FLOAT, 0, data.buffer_info()[0]) if size else (GL_FLOAT, 0, data.buffer_info()[0])
            getattr(gl, name)(*args)
        gl.glDrawElements(GL_TRIANGLES, len(idx), GL_UNSIGNED_SHORT, idx.buffer_info()[0])


class Keep:
    """An off-screen picture that stays between frames, so a saver only draws what is new (like the single-buffered
    originals) and the graphics chip has nothing to redo. ok is False when the driver has no frame buffer objects."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.fb, self.rb = C.c_uint(0), (C.c_uint * 2)()
        try:
            gl.glGenFramebuffers(1, C.byref(self.fb))
            gl.glGenRenderbuffers(2, self.rb)
            gl.glBindFramebuffer(GL_FRAMEBUFFER, self.fb.value)
            for rb, fmt, at in ((self.rb[0], GL_RGBA8, GL_COLOR_ATTACHMENT0), (self.rb[1], GL_DEPTH_COMPONENT24, GL_DEPTH_ATTACHMENT)):
                gl.glBindRenderbuffer(GL_RENDERBUFFER, rb)
                gl.glRenderbufferStorage(GL_RENDERBUFFER, fmt, w, h)
                gl.glFramebufferRenderbuffer(GL_FRAMEBUFFER, at, GL_RENDERBUFFER, rb)
            self.ok = gl.glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE
            gl.glBindFramebuffer(GL_FRAMEBUFFER, 0)
        except AttributeError:
            self.ok = False

    def begin(self):
        if self.ok:
            gl.glBindFramebuffer(GL_FRAMEBUFFER, self.fb.value)

    def show(self):
        """Copy the picture to the window's back buffer."""
        if self.ok:
            gl.glBindFramebuffer(GL_READ_FRAMEBUFFER, self.fb.value)
            gl.glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0)
            gl.glBlitFramebuffer(0, 0, self.w, self.h, 0, 0, self.w, self.h, GL_COLOR_BUFFER_BIT, GL_NEAREST)
            gl.glBindFramebuffer(GL_FRAMEBUFFER, 0)

    def free(self):
        if self.ok:
            gl.glDeleteFramebuffers(1, C.byref(self.fb))
            gl.glDeleteRenderbuffers(2, self.rb)
            self.ok = False


def load_texture(path, mipmap=False, wrap=True, linear=True, preview=False):
    """A picture file as a texture, or None. A bare name is one of the original textures."""
    import cairo
    import os
    from common import DATA
    if os.sep not in path:
        path = os.path.join(DATA, "textures", path + ".png")
    try:
        if path.lower().endswith(".png"):
            src = cairo.ImageSurface.create_from_png(path)
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, src.get_width(), src.get_height())
            cr = cairo.Context(s)
            cr.set_source_surface(src)
            cr.paint()
            s.flush()
            return texture_from_bgra(bytes(s.get_data()), s.get_width(), s.get_height(), linear, wrap, mipmap)
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        p = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 512, 512, False)
        p = p if p.get_has_alpha() else p.add_alpha(False, 0, 0, 0)
        w, h, st, px = p.get_width(), p.get_height(), p.get_rowstride(), p.get_pixels()
        rgba = b"".join(px[y * st:y * st + w * 4] for y in range(h))
        out = bytearray(rgba)
        out[0::4], out[2::4] = rgba[2::4], rgba[0::4]
        return texture_from_bgra(bytes(out), w, h, linear, wrap, mipmap)
    except Exception:                                # missing or damaged file: the saver runs without it
        return None


def list_cylinder(slices):
    """Open tube, radius 1, along +Z from z=0 to z=1."""
    lid = gl.glGenLists(1)
    gl.glNewList(lid, GL_COMPILE)
    gl.glBegin(GL_QUAD_STRIP)
    for i in range(slices + 1):
        a = 2 * math.pi * i / slices
        x, y = math.cos(a), math.sin(a)
        gl.glNormal3f(x, y, 0)
        gl.glTexCoord2f(i / slices, 0.5)
        gl.glVertex3f(x, y, 1)
        gl.glTexCoord2f(i / slices, 0)
        gl.glVertex3f(x, y, 0)
    gl.glEnd()
    gl.glEndList()
    return lid


def list_sphere(slices, stacks=None):
    stacks = stacks or max(4, slices // 2)
    lid = gl.glGenLists(1)
    gl.glNewList(lid, GL_COMPILE)
    for j in range(stacks):
        t0 = math.pi * j / stacks - math.pi / 2
        t1 = math.pi * (j + 1) / stacks - math.pi / 2
        gl.glBegin(GL_QUAD_STRIP)
        for i in range(slices + 1):
            a = 2 * math.pi * i / slices
            for t in (t1, t0):
                x, y, z = math.cos(t) * math.cos(a), math.cos(t) * math.sin(a), math.sin(t)
                gl.glNormal3f(x, y, z)
                gl.glTexCoord2f(i / slices, t / math.pi)
                gl.glVertex3f(x, y, z)
        gl.glEnd()
    gl.glEndList()
    return lid


def list_elbow(slices, tube_r, bend_r, steps=None):
    """Quarter torus: arrives travelling +Z at (0,0,-bend_r), leaves travelling +X at (bend_r,0,0)."""
    steps = steps or max(4, slices // 2)
    lid = gl.glGenLists(1)
    gl.glNewList(lid, GL_COMPILE)
    cx, cz = bend_r, -bend_r
    rings = []
    for k in range(steps + 1):
        th = (math.pi / 2) * k / steps
        # centre on the arc and the frame (tangent T, normal N toward arc centre, binormal Y)
        px, pz = cx - bend_r * math.cos(th), cz + bend_r * math.sin(th)
        nx, nz = -math.cos(th), math.sin(th)        # outward from arc centre
        ring = []
        for i in range(slices + 1):
            a = 2 * math.pi * i / slices
            ox, oy, oz = nx * math.cos(a), math.sin(a), nz * math.cos(a)
            ring.append(((px + tube_r * ox, tube_r * oy, pz + tube_r * oz), (ox, oy, oz)))
        rings.append(ring)
    for k, (r0, r1) in enumerate(zip(rings, rings[1:])):
        gl.glBegin(GL_QUAD_STRIP)
        for i, ((v0, n0), (v1, n1)) in enumerate(zip(r0, r1)):
            gl.glNormal3f(*n1)
            gl.glTexCoord2f(i / slices, (k + 1) / steps / 2)
            gl.glVertex3f(*v1)
            gl.glNormal3f(*n0)
            gl.glTexCoord2f(i / slices, k / steps / 2)
            gl.glVertex3f(*v0)
        gl.glEnd()
    gl.glEndList()
    return lid


def basis_matrix(x, y, z, origin=(0, 0, 0)):
    """Column-major 4x4 mapping canonical X,Y,Z axes to the given vectors, then translating."""
    return fv(x[0], x[1], x[2], 0, y[0], y[1], y[2], 0, z[0], z[1], z[2], 0, origin[0], origin[1], origin[2], 1)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def any_perp(d):
    """Unit vector perpendicular to axis-aligned or arbitrary d."""
    t = (1, 0, 0) if abs(d[0]) < 0.9 else (0, 1, 0)
    c = cross(d, t)
    n = math.sqrt(sum(v * v for v in c)) or 1
    return tuple(v / n for v in c)
