"""Minimal X11 + GLX + OpenGL 1.x bindings through ctypes (no compiled code, no pip packages).

Only libX11.so.6 and libGL.so.1 are needed: both are in every Xubuntu install.
Window modes:
  embed      draw into a foreign window (XSCREENSAVER_WINDOW, -window-id, --preview, /p):
             a child window with a GLX visual is created inside it and follows its size.
  fullscreen override-redirect window over the whole screen, keyboard+pointer grabbed,
             cursor hidden; any key, click or real mouse movement ends the program (/s).
  window     ordinary WxH window (testing).
"""
import ctypes as C
import os
import sys

X = C.CDLL("libX11.so.6")
GL = C.CDLL("libGL.so.1")

ulong = C.c_ulong
Window = ulong


class XVisualInfo(C.Structure):
    _fields_ = [("visual", C.c_void_p), ("visualid", ulong), ("screen", C.c_int), ("depth", C.c_int),
                ("c_class", C.c_int), ("red_mask", ulong), ("green_mask", ulong), ("blue_mask", ulong),
                ("colormap_size", C.c_int), ("bits_per_rgb", C.c_int)]


class XSetWindowAttributes(C.Structure):
    _fields_ = [("background_pixmap", ulong), ("background_pixel", ulong), ("border_pixmap", ulong),
                ("border_pixel", ulong), ("bit_gravity", C.c_int), ("win_gravity", C.c_int),
                ("backing_store", C.c_int), ("backing_planes", ulong), ("backing_pixel", ulong),
                ("save_under", C.c_int), ("event_mask", C.c_long), ("do_not_propagate_mask", C.c_long),
                ("override_redirect", C.c_int), ("colormap", ulong), ("cursor", ulong)]


class XWindowAttributes(C.Structure):
    _fields_ = [("x", C.c_int), ("y", C.c_int), ("width", C.c_int), ("height", C.c_int),
                ("border_width", C.c_int), ("depth", C.c_int), ("visual", C.c_void_p), ("root", ulong),
                ("c_class", C.c_int), ("bit_gravity", C.c_int), ("win_gravity", C.c_int),
                ("backing_store", C.c_int), ("backing_planes", ulong), ("backing_pixel", ulong),
                ("save_under", C.c_int), ("colormap", ulong), ("map_installed", C.c_int),
                ("map_state", C.c_int), ("all_event_masks", C.c_long), ("your_event_mask", C.c_long),
                ("do_not_propagate_mask", C.c_long), ("override_redirect", C.c_int), ("screen", C.c_void_p)]


class XAnyEvent(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", ulong), ("send_event", C.c_int), ("display", C.c_void_p),
                ("window", ulong)]


class XConfigureEvent(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", ulong), ("send_event", C.c_int), ("display", C.c_void_p),
                ("event", ulong), ("window", ulong), ("x", C.c_int), ("y", C.c_int),
                ("width", C.c_int), ("height", C.c_int)]


class XMotionEvent(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", ulong), ("send_event", C.c_int), ("display", C.c_void_p),
                ("window", ulong), ("root", ulong), ("subwindow", ulong), ("time", ulong),
                ("x", C.c_int), ("y", C.c_int), ("x_root", C.c_int), ("y_root", C.c_int)]


class XEvent(C.Union):
    _fields_ = [("type", C.c_int), ("xany", XAnyEvent), ("xconfigure", XConfigureEvent),
                ("xmotion", XMotionEvent), ("pad", C.c_long * 24)]


class XColor(C.Structure):
    _fields_ = [("pixel", ulong), ("red", C.c_ushort), ("green", C.c_ushort), ("blue", C.c_ushort),
                ("flags", C.c_char), ("pad", C.c_char)]


def _sig(lib, name, res, *args):
    f = getattr(lib, name)
    f.restype = res
    f.argtypes = list(args)
    return f


vp, i, u = C.c_void_p, C.c_int, C.c_uint
XOpenDisplay = _sig(X, "XOpenDisplay", vp, C.c_char_p)
XCloseDisplay = _sig(X, "XCloseDisplay", i, vp)
XDefaultScreen = _sig(X, "XDefaultScreen", i, vp)
XRootWindow = _sig(X, "XRootWindow", Window, vp, i)
XDisplayWidth = _sig(X, "XDisplayWidth", i, vp, i)
XDisplayHeight = _sig(X, "XDisplayHeight", i, vp, i)
XCreateColormap = _sig(X, "XCreateColormap", ulong, vp, Window, vp, i)
XCreateWindow = _sig(X, "XCreateWindow", Window, vp, Window, i, i, u, u, u, i, u, vp, ulong,
                     C.POINTER(XSetWindowAttributes))
XMapRaised = _sig(X, "XMapRaised", i, vp, Window)
XMapWindow = _sig(X, "XMapWindow", i, vp, Window)
XSelectInput = _sig(X, "XSelectInput", i, vp, Window, C.c_long)
XPending = _sig(X, "XPending", i, vp)
XNextEvent = _sig(X, "XNextEvent", i, vp, C.POINTER(XEvent))
XGetWindowAttributes = _sig(X, "XGetWindowAttributes", i, vp, Window, C.POINTER(XWindowAttributes))
XResizeWindow = _sig(X, "XResizeWindow", i, vp, Window, u, u)
XGrabKeyboard = _sig(X, "XGrabKeyboard", i, vp, Window, i, i, i, ulong)
XGrabPointer = _sig(X, "XGrabPointer", i, vp, Window, i, u, i, i, Window, ulong, ulong)
XStoreName = _sig(X, "XStoreName", i, vp, Window, C.c_char_p)
XFlush = _sig(X, "XFlush", i, vp)
XSync = _sig(X, "XSync", i, vp, i)
XCreatePixmap = _sig(X, "XCreatePixmap", ulong, vp, Window, u, u, u)
XCreatePixmapCursor = _sig(X, "XCreatePixmapCursor", ulong, vp, ulong, ulong, C.POINTER(XColor),
                           C.POINTER(XColor), u, u)
XDestroyWindow = _sig(X, "XDestroyWindow", i, vp, Window)
XConnectionNumber = _sig(X, "XConnectionNumber", i, vp)
XInternAtom = _sig(X, "XInternAtom", ulong, vp, C.c_char_p, i)
XSetWMProtocols = _sig(X, "XSetWMProtocols", i, vp, Window, C.POINTER(ulong), i)
XSetErrorHandler = _sig(X, "XSetErrorHandler", vp, vp)

glXChooseVisual = _sig(GL, "glXChooseVisual", C.POINTER(XVisualInfo), vp, i, C.POINTER(i))
glXCreateContext = _sig(GL, "glXCreateContext", vp, vp, C.POINTER(XVisualInfo), vp, i)
glXMakeCurrent = _sig(GL, "glXMakeCurrent", i, vp, Window, vp)
glXSwapBuffers = _sig(GL, "glXSwapBuffers", None, vp, Window)
glXGetProcAddress = _sig(GL, "glXGetProcAddressARB", vp, C.c_char_p)

KeyPress, ButtonPress, MotionNotify, Expose, ConfigureNotify, ClientMessage, DestroyNotify = 2, 4, 6, 12, 22, 33, 17
KeyPressMask, ButtonPressMask, PointerMotionMask = 1, 4, 64
ExposureMask, StructureNotifyMask = 1 << 15, 1 << 17
CWBackPixel, CWBorderPixel, CWOverrideRedirect, CWEventMask, CWColormap, CWCursor = 2, 8, 512, 2048, 8192, 16384

# ------------------------------------------------------------------ OpenGL 1.x subset
f, d = C.c_float, C.c_double
GLSIG = {
    "glClear": (None, u), "glClearColor": (None, f, f, f, f), "glViewport": (None, i, i, i, i),
    "glMatrixMode": (None, u), "glLoadIdentity": (None,), "glOrtho": (None, d, d, d, d, d, d),
    "glFrustum": (None, d, d, d, d, d, d), "glTranslatef": (None, f, f, f), "glRotatef": (None, f, f, f, f),
    "glScalef": (None, f, f, f), "glPushMatrix": (None,), "glPopMatrix": (None,), "glBegin": (None, u),
    "glEnd": (None,), "glVertex2f": (None, f, f), "glVertex3f": (None, f, f, f), "glColor3f": (None, f, f, f),
    "glColor4f": (None, f, f, f, f), "glColor3ub": (None, C.c_ubyte, C.c_ubyte, C.c_ubyte),
    "glNormal3f": (None, f, f, f), "glTexCoord2f": (None, f, f), "glLineWidth": (None, f),
    "glPointSize": (None, f), "glEnable": (None, u), "glDisable": (None, u), "glBlendFunc": (None, u, u),
    "glLightfv": (None, u, u, vp), "glLightModelfv": (None, u, vp), "glLightModeli": (None, u, i),
    "glMaterialfv": (None, u, u, vp), "glMaterialf": (None, u, u, f), "glShadeModel": (None, u),
    "glGenLists": (u, i), "glNewList": (None, u, u), "glEndList": (None,), "glCallList": (None, u),
    "glCallLists": (None, i, u, vp), "glDeleteLists": (None, u, i), "glGenTextures": (None, i, vp),
    "glBindTexture": (None, u, u), "glTexParameteri": (None, u, u, i), "glTexEnvi": (None, u, u, i),
    "glTexImage2D": (None, u, i, i, i, i, i, u, u, vp), "glDeleteTextures": (None, i, vp),
    "glPixelStorei": (None, u, i), "glHint": (None, u, u), "glFinish": (None,), "glFlush": (None,),
    "glColorMaterial": (None, u, u), "glDepthFunc": (None, u), "glDepthMask": (None, u),
    "glColorMask": (None, u, u, u, u), "glStencilFunc": (None, u, i, u), "glStencilOp": (None, u, u, u),
    "glClearStencil": (None, i), "glFrontFace": (None, u), "glCullFace": (None, u),
    "glEnableClientState": (None, u), "glDisableClientState": (None, u),
    "glVertexPointer": (None, i, u, i, vp), "glColorPointer": (None, i, u, i, vp),
    "glNormalPointer": (None, u, i, vp), "glTexCoordPointer": (None, i, u, i, vp),
    "glDrawArrays": (None, u, i, i), "glReadPixels": (None, i, i, i, i, u, u, vp),
    "glMultMatrixf": (None, vp), "glFogi": (None, u, i), "glFogf": (None, u, f), "glFogfv": (None, u, vp),
    "glTexGeni": (None, u, u, i), "glGetError": (u,), "glLineStipple": (None, i, C.c_ushort),
    "glRasterPos2f": (None, f, f), "glDrawElements": (None, u, i, u, vp), "glTexGenfv": (None, u, u, vp),
    # frame buffer objects (see gl3d.Keep)
    "glGenFramebuffers": (None, i, vp), "glDeleteFramebuffers": (None, i, vp), "glBindFramebuffer": (None, u, u),
    "glGenRenderbuffers": (None, i, vp), "glDeleteRenderbuffers": (None, i, vp), "glBindRenderbuffer": (None, u, u),
    "glRenderbufferStorage": (None, u, u, i, i), "glFramebufferRenderbuffer": (None, u, u, u, u),
    "glCheckFramebufferStatus": (u, u), "glBlitFramebuffer": (None, i, i, i, i, i, i, i, i, u, u), "glPolygonOffset": (None, f, f), "glNormal3fv": (None, vp),
}


class _GL:
    def __getattr__(self, name):
        sig = GLSIG[name]
        try:
            fn = getattr(GL, name)
            fn.restype = sig[0]
            fn.argtypes = list(sig[1:])
        except AttributeError:                       # newer than libGL's own exports
            adr = glXGetProcAddress(name.encode())
            if not adr:
                raise
            fn = C.CFUNCTYPE(sig[0], *sig[1:])(adr)
        setattr(self, name, fn)
        return fn


gl = _GL()

# constants
GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_STENCIL_BUFFER_BIT = 0x4000, 0x100, 0x400
GL_POINTS, GL_LINES, GL_LINE_LOOP, GL_LINE_STRIP, GL_TRIANGLES, GL_TRIANGLE_STRIP, GL_TRIANGLE_FAN, GL_QUADS, GL_QUAD_STRIP, GL_POLYGON = range(10)
GL_PROJECTION, GL_MODELVIEW = 0x1701, 0x1700
GL_DEPTH_TEST, GL_LIGHTING, GL_LIGHT0, GL_LIGHT1, GL_NORMALIZE, GL_BLEND, GL_TEXTURE_2D = 0x0B71, 0x0B50, 0x4000, 0x4001, 0x0BA1, 0x0BE2, 0x0DE1
GL_LINE_SMOOTH, GL_POINT_SMOOTH, GL_CULL_FACE, GL_COLOR_MATERIAL, GL_STENCIL_TEST, GL_FOG = 0x0B20, 0x0B10, 0x0B44, 0x0B57, 0x0B90, 0x0B60
GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE = 0x0302, 0x0303, 1
GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_POSITION, GL_SHININESS, GL_EMISSION, GL_AMBIENT_AND_DIFFUSE = 0x1200, 0x1201, 0x1202, 0x1203, 0x1601, 0x1600, 0x1602
GL_FRONT, GL_BACK, GL_FRONT_AND_BACK = 0x0404, 0x0405, 0x0408
GL_LIGHT_MODEL_AMBIENT, GL_LIGHT_MODEL_TWO_SIDE, GL_LIGHT_MODEL_LOCAL_VIEWER = 0x0B53, 0x0B52, 0x0B51
GL_SMOOTH, GL_FLAT, GL_COMPILE = 0x1D01, 0x1D00, 0x1300
GL_TEXTURE_MIN_FILTER, GL_TEXTURE_MAG_FILTER, GL_LINEAR, GL_NEAREST = 0x2801, 0x2800, 0x2601, 0x2600
GL_LINEAR_MIPMAP_LINEAR, GL_GENERATE_MIPMAP = 0x2703, 0x8191
GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_REPEAT, GL_CLAMP_TO_EDGE = 0x2802, 0x2803, 0x2901, 0x812F
GL_RGBA, GL_RGB, GL_BGRA, GL_UNSIGNED_BYTE, GL_FLOAT, GL_UNSIGNED_INT = 0x1908, 0x1907, 0x80E1, 0x1401, 0x1406, 0x1405
GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE, GL_REPLACE = 0x2300, 0x2200, 0x2100, 0x1E01
GL_UNPACK_ALIGNMENT, GL_PACK_ALIGNMENT = 0x0CF5, 0x0D05
GL_VERTEX_ARRAY, GL_COLOR_ARRAY, GL_NORMAL_ARRAY, GL_TEXTURE_COORD_ARRAY = 0x8074, 0x8076, 0x8075, 0x8078
GL_LEQUAL, GL_LESS, GL_ALWAYS, GL_NOTEQUAL, GL_EQUAL = 0x0203, 0x0201, 0x0207, 0x0205, 0x0202
GL_KEEP, GL_INVERT, GL_ZERO = 0x1E00, 0x150A, 0
GL_NICEST, GL_LINE_SMOOTH_HINT, GL_PERSPECTIVE_CORRECTION_HINT = 0x1102, 0x0C52, 0x0C50
GL_CCW, GL_CW = 0x0901, 0x0900
GL_FOG_MODE, GL_FOG_START, GL_FOG_END, GL_FOG_COLOR, GL_FOG_DENSITY, GL_EXP = 0x0B65, 0x0B63, 0x0B64, 0x0B66, 0x0B62, 0x0800
GL_S, GL_T, GL_TEXTURE_GEN_MODE, GL_SPHERE_MAP, GL_TEXTURE_GEN_S, GL_TEXTURE_GEN_T = 0x2000, 0x2001, 0x2500, 0x2402, 0x0C60, 0x0C61
GL_POLYGON_OFFSET_FILL = 0x8037
GL_FRAMEBUFFER, GL_READ_FRAMEBUFFER, GL_DRAW_FRAMEBUFFER, GL_RENDERBUFFER = 0x8D40, 0x8CA8, 0x8CA9, 0x8D41
GL_COLOR_ATTACHMENT0, GL_DEPTH_ATTACHMENT, GL_FRAMEBUFFER_COMPLETE = 0x8CE0, 0x8D00, 0x8CD5
GL_RGBA8, GL_DEPTH_COMPONENT24, GL_UNSIGNED_SHORT = 0x8058, 0x81A6, 0x1403
GL_OBJECT_LINEAR, GL_OBJECT_PLANE = 0x2401, 0x2501


def fv(*vals):
    return (C.c_float * len(vals))(*vals)


def farray(seq):
    return (C.c_float * len(seq))(*seq)


def texture_from_bgra(data, w, h, linear=True, wrap=False, mipmap=False):
    """Upload BGRA bytes (cairo ARGB32 little-endian) as a texture, return its id."""
    tid = C.c_uint(0)
    gl.glGenTextures(1, C.byref(tid))
    gl.glBindTexture(GL_TEXTURE_2D, tid.value)
    filt = GL_LINEAR if linear else GL_NEAREST
    if mipmap:
        gl.glTexParameteri(GL_TEXTURE_2D, GL_GENERATE_MIPMAP, 1)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
    else:
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filt)
    gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filt)
    wr = GL_REPEAT if wrap else GL_CLAMP_TO_EDGE
    gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wr)
    gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wr)
    gl.glPixelStorei(GL_UNPACK_ALIGNMENT, 4)
    buf = (C.c_ubyte * len(data)).from_buffer_copy(bytes(data))
    gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_BGRA, GL_UNSIGNED_BYTE, buf)
    return tid.value


def delete_texture(tid):
    t = C.c_uint(tid)
    gl.glDeleteTextures(1, C.byref(t))


_ERR = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda d, e: 0)  # ignore async X errors


class Surface:
    """A GL drawable: embed / fullscreen / window."""

    def __init__(self, mode, window_id=0, size=(800, 600), stencil=False, title="paneless-ssaver"):
        self.dpy = XOpenDisplay(None)
        if not self.dpy:
            sys.exit("paneless-ssaver: cannot open display")
        XSetErrorHandler(C.cast(_ERR, C.c_void_p))
        self.scr = XDefaultScreen(self.dpy)
        self.root = XRootWindow(self.dpy, self.scr)
        self.mode = mode
        att = [4, 5, 8, 1, 9, 1, 10, 1, 12, 16]          # RGBA, DOUBLEBUFFER, R/G/B>=1, DEPTH 16
        if stencil:
            att += [13, 1]
        att.append(0)
        vi = glXChooseVisual(self.dpy, self.scr, (C.c_int * len(att))(*att))
        if not vi and stencil:
            att = [4, 5, 8, 1, 9, 1, 10, 1, 12, 16, 0]
            vi = glXChooseVisual(self.dpy, self.scr, (C.c_int * len(att))(*att))
        if not vi:
            sys.exit("paneless-ssaver: no GLX visual")
        self.vi = vi
        swa = XSetWindowAttributes()
        swa.colormap = XCreateColormap(self.dpy, self.root, vi.contents.visual, 0)
        swa.background_pixel = 0
        swa.border_pixel = 0
        mask = CWColormap | CWBackPixel | CWBorderPixel | CWEventMask
        self.parent = None
        if mode == "embed":
            self.parent = window_id
            wa = XWindowAttributes()
            if not XGetWindowAttributes(self.dpy, window_id, C.byref(wa)):
                sys.exit("paneless-ssaver: bad window id")
            self.w, self.h = max(1, wa.width), max(1, wa.height)
            swa.event_mask = ExposureMask | StructureNotifyMask
            XSelectInput(self.dpy, window_id, StructureNotifyMask)
            parent = window_id
            x = y = 0
        elif mode == "fullscreen":
            self.w, self.h = XDisplayWidth(self.dpy, self.scr), XDisplayHeight(self.dpy, self.scr)
            swa.override_redirect = 1
            swa.event_mask = KeyPressMask | ButtonPressMask | PointerMotionMask | ExposureMask | StructureNotifyMask
            pm = XCreatePixmap(self.dpy, self.root, 1, 1, 1)
            col = XColor()
            swa.cursor = XCreatePixmapCursor(self.dpy, pm, pm, C.byref(col), C.byref(col), 0, 0)
            mask |= CWOverrideRedirect | CWCursor
            parent, x, y = self.root, 0, 0
        else:
            self.w, self.h = size
            swa.event_mask = KeyPressMask | ExposureMask | StructureNotifyMask
            parent, x, y = self.root, 0, 0
        self.win = XCreateWindow(self.dpy, parent, x, y, self.w, self.h, 0, vi.contents.depth, 1,
                                 vi.contents.visual, mask, C.byref(swa))
        XStoreName(self.dpy, self.win, title.encode())
        if mode == "window":
            self.wm_delete = XInternAtom(self.dpy, b"WM_DELETE_WINDOW", 0)
            XSetWMProtocols(self.dpy, self.win, C.byref(ulong(self.wm_delete)), 1)
        XMapRaised(self.dpy, self.win)
        XSync(self.dpy, 0)
        if mode == "fullscreen":
            for _ in range(50):   # the window must be viewable before grabbing
                if XGrabKeyboard(self.dpy, self.win, 1, 1, 1, 0) == 0:
                    break
                import time
                time.sleep(0.02)
            XGrabPointer(self.dpy, self.win, 1, ButtonPressMask | PointerMotionMask, 1, 1, self.win, 0, 0)
        self.ctx = glXCreateContext(self.dpy, vi, None, 1)
        if not self.ctx:
            sys.exit("paneless-ssaver: cannot create GL context")
        glXMakeCurrent(self.dpy, self.win, self.ctx)
        self.first_motion = None
        self.resized = True

    def swap(self):
        glXSwapBuffers(self.dpy, self.win)

    def poll(self):
        """Process X events. Returns False when the saver must exit."""
        ev = XEvent()
        while XPending(self.dpy):
            XNextEvent(self.dpy, C.byref(ev))
            t = ev.type
            if t == ConfigureNotify:
                ce = ev.xconfigure
                if self.parent and ce.window == self.parent:
                    if (ce.width, ce.height) != (self.w, self.h):
                        self.w, self.h = max(1, ce.width), max(1, ce.height)
                        XResizeWindow(self.dpy, self.win, self.w, self.h)
                        self.resized = True
                elif ce.window == self.win and (ce.width, ce.height) != (self.w, self.h):
                    self.w, self.h = max(1, ce.width), max(1, ce.height)
                    self.resized = True
            elif t == DestroyNotify and self.parent and ev.xany.window == self.parent:
                return False
            elif t == Expose:
                self.resized = True   # repaint everything
            elif self.mode == "fullscreen":
                if t in (KeyPress, ButtonPress):
                    return False
                if t == MotionNotify:
                    m = ev.xmotion
                    if self.first_motion is None:
                        self.first_motion = (m.x_root, m.y_root)
                    elif abs(m.x_root - self.first_motion[0]) + abs(m.y_root - self.first_motion[1]) > 6:
                        return False
            elif self.mode == "window":
                if t == ClientMessage or t == KeyPress:
                    return False
        return True

    def close(self):
        try:
            glXMakeCurrent(self.dpy, 0, None)
            XDestroyWindow(self.dpy, self.win)
            XCloseDisplay(self.dpy)
        except Exception:
            pass
