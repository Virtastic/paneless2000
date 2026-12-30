#!/usr/bin/python3 -I
"""The part of program sharing that talks to the X server: takes pictures of the shared windows and carries out what somebody in control does.

A process of its own (an X error cannot take NetMeeting down), started by share.py, spoken to through its standard input and output with frames of
4 bytes length, 2 bytes length of a JSON head, head, data.

Programs are taken from the contents of their own windows (XComposite), so that nothing that lies over them is ever in the picture. What somebody in control
does reaches a shared window only: whether it is one is looked up again for each click and key, with the X server held still meanwhile."""
import ctypes as C
import ctypes.util
import io
import json
import os
import select
import signal
import struct
import sys
import time

import cairo


def lib(n):
    return C.CDLL(ctypes.util.find_library(n) or {"X11": "libX11.so.6", "Xext": "libXext.so.6", "Xcomposite": "libXcomposite.so.1", "Xfixes": "libXfixes.so.3", "Xtst": "libXtst.so.6", "Xi": "libXi.so.6"}[n])


X, XE, XC, XF, XT, XI, LC = lib("X11"), lib("Xext"), lib("Xcomposite"), lib("Xfixes"), lib("Xtst"), lib("Xi"), C.CDLL(None)
W, P, UL, I, UI = C.c_ulong, C.c_void_p, C.c_ulong, C.c_int, C.c_uint
TILE = 64


class Attr(C.Structure):
    _fields_ = [("x", I), ("y", I), ("w", I), ("h", I), ("bw", I), ("depth", I), ("visual", P), ("root", W), ("cls", I), ("bg", I), ("wg", I), ("bs", I), ("bp", UL), ("bpx", UL), ("su", I), ("cm", UL),
                ("mi", I), ("map_state", I), ("aem", C.c_long), ("yem", C.c_long), ("dnp", C.c_long), ("override", I), ("screen", P)]


class Image(C.Structure):
    _fields_ = [("w", I), ("h", I), ("xoff", I), ("fmt", I), ("data", P), ("border", I), ("unit", I), ("bbo", I), ("pad", I), ("depth", I), ("bpl", I), ("bpp", I)]


class Shm(C.Structure):
    _fields_ = [("seg", UL), ("id", I), ("addr", P), ("ro", I)]


class Cursor(C.Structure):
    _fields_ = [("x", C.c_short), ("y", C.c_short), ("w", C.c_ushort), ("h", C.c_ushort), ("xhot", C.c_ushort), ("yhot", C.c_ushort), ("serial", UL), ("pixels", C.POINTER(UL)), ("atom", UL), ("name", C.c_char_p)]


class Event(C.Union):
    class Cookie(C.Structure):
        _fields_ = [("type", I), ("serial", UL), ("send", I), ("dpy", P), ("extension", I), ("evtype", I), ("cookie", UI), ("data", P)]
    _fields_ = [("type", I), ("cookie", Cookie), ("pad", C.c_long * 24)]


class Rect(C.Structure):
    _fields_ = [("x", C.c_short), ("y", C.c_short), ("w", C.c_ushort), ("h", C.c_ushort)]


class Raw(C.Structure):
    _fields_ = [("type", I), ("serial", UL), ("send", I), ("dpy", P), ("extension", I), ("evtype", I), ("time", UL), ("deviceid", I), ("sourceid", I), ("detail", I)]


class XIMask(C.Structure):
    _fields_ = [("deviceid", I), ("len", I), ("mask", P)]


class Device(C.Structure):
    _fields_ = [("deviceid", I), ("name", C.c_char_p), ("use", I), ("attachment", I), ("enabled", I), ("n", I), ("classes", P)]


HANDLER = C.CFUNCTYPE(I, P, P)
errors = [0]


@HANDLER
def on_error(_d, _e):
    errors[0] += 1
    return 0


for f, r in ((X.XOpenDisplay, P), (X.XDefaultRootWindow, W), (X.XGetImage, P), (X.XInternAtom, UL), (XC.XCompositeNameWindowPixmap, UL), (XF.XFixesGetCursorImage, C.POINTER(Cursor)), (XE.XShmCreateImage, P),
             (X.XKeysymToKeycode, C.c_ubyte), (X.XkbKeycodeToKeysym, UL), (LC.shmat, P), (X.XDefaultVisual, P), (XI.XIQueryDevice, C.POINTER(Device)), (X.XGetKeyboardMapping, C.POINTER(UL)), (XE.XShapeGetRectangles, C.POINTER(Rect)), (X.XCreateGC, P)):
    f.restype = r
for f, a in ((X.XQueryTree, [P, W, P, P, P, P]), (X.XGetWindowAttributes, [P, W, P]), (X.XGetWindowProperty, [P, W, UL, C.c_long, C.c_long, I, UL, P, P, P, P, P]), (X.XFree, [P]), (X.XSync, [P, I]),
             (X.XFreePixmap, [P, UL]), (X.XDestroyImage, [P]), (XE.XShapeGetRectangles, [P, W, I, P, P]), (X.XCreateGC, [P, UL, UL, P]), (X.XFreeGC, [P, P]), (X.XFillRectangle, [P, UL, P, I, I, UI, UI]),
             (X.XClearArea, [P, W, I, I, UI, UI, I]), (X.XQueryExtension, [P, C.c_char_p, P, P, P]), (X.XGetImage, [P, UL, I, I, UI, UI, UL, I]), (XC.XCompositeRedirectWindow, [P, W, I]), (XC.XCompositeUnredirectWindow, [P, W, I]), (XC.XCompositeNameWindowPixmap, [P, W]), (XF.XFixesGetCursorImage, [P]),
             (XE.XShmCreateImage, [P, P, UI, I, P, P, UI, UI]), (XE.XShmAttach, [P, P]), (XE.XShmDetach, [P, P]), (XE.XShmGetImage, [P, UL, P, I, I, UL]), (X.XGetInputFocus, [P, P, P]), (X.XGrabServer, [P]),
             (X.XUngrabServer, [P]), (X.XFlush, [P]), (XT.XTestFakeMotionEvent, [P, I, I, I, UL]), (XT.XTestFakeButtonEvent, [P, UI, I, UL]), (XT.XTestFakeKeyEvent, [P, UI, I, UL]), (X.XKeysymToKeycode, [P, UL]),
             (X.XkbKeycodeToKeysym, [P, C.c_ubyte, UI, UI]), (X.XRaiseWindow, [P, W]), (X.XSendEvent, [P, W, I, C.c_long, P]), (X.XPending, [P]), (X.XNextEvent, [P, P]), (X.XGetEventData, [P, P]),
             (X.XFreeEventData, [P, P]), (X.XConnectionNumber, [P]), (XI.XISelectEvents, [P, W, P, I]), (XI.XIQueryDevice, [P, I, P]), (X.XSelectInput, [P, W, C.c_long]), (X.XDefaultRootWindow, [P]),
             (X.XInternAtom, [P, C.c_char_p, I]), (X.XDefaultVisual, [P, I]), (LC.shmget, [I, C.c_size_t, I]), (LC.shmat, [I, P, I]), (LC.shmdt, [P]), (LC.shmctl, [I, I, P]), (LC.memcmp, [P, P, C.c_size_t]),
             (X.XChangeKeyboardMapping, [P, I, I, P, I]), (X.XDisplayKeycodes, [P, P, P]), (X.XGetKeyboardMapping, [P, C.c_ubyte, I, P]), (X.XTranslateCoordinates, [P, W, W, I, I, P, P, P])):
    f.argtypes = a


class Screen:
    def __init__(self):
        X.XInitThreads()
        self.d = X.XOpenDisplay(None)
        if not self.d:
            sys.exit("no display")
        X.XSetErrorHandler(on_error)
        self.root = X.XDefaultRootWindow(self.d)
        self.atoms = {}
        a = self.attr(self.root)
        self.w, self.h, self.depth, self.visual = a.w, a.h, a.depth, a.visual
        self.mask = 0x1FFFFF                                             # the part of a window's number that is counted by its own client
        self.shm, self.img, self.size = Shm(), None, (0, 0)
        self.xtest = set()
        n = I()
        dv = XI.XIQueryDevice(self.d, 0, C.byref(n))
        for i in range(n.value):
            if b"XTEST" in (dv[i].name or b""):
                self.xtest.add(dv[i].deviceid)
        a_, b_, op = I(), I(), I()
        self.xi = op.value if X.XQueryExtension(self.d, b"XInputExtension", C.byref(op), C.byref(a_), C.byref(b_)) else 0

    def atom(self, n):
        if n not in self.atoms:
            self.atoms[n] = X.XInternAtom(self.d, n.encode(), 0)
        return self.atoms[n]

    def attr(self, w):
        a = Attr()
        return a if X.XGetWindowAttributes(self.d, w, C.byref(a)) else None

    def tree(self, w):
        r, p, k, n = W(), W(), C.POINTER(W)(), UI()
        if not X.XQueryTree(self.d, w, C.byref(r), C.byref(p), C.byref(k), C.byref(n)):
            return 0, []
        out = [k[i] for i in range(n.value)]
        if k:
            X.XFree(k)
        return p.value or 0, out

    def prop(self, w, name, longs=False, n=1024):
        t, f, c, rest, d = UL(), I(), UL(), UL(), P()
        if X.XGetWindowProperty(self.d, w, self.atom(name), 0, n, 0, 0, C.byref(t), C.byref(f), C.byref(c), C.byref(rest), C.byref(d)) or not d:
            return [] if longs else b""
        v = [C.cast(d, C.POINTER(UL))[i] for i in range(c.value)] if longs and f.value == 32 else C.string_at(d, c.value) if f.value == 8 else b""
        X.XFree(d)
        return v if longs or isinstance(v, bytes) else b""

    # -- windows. A row: what is a child of the root window, the program's own window in it, its X client, its title
    def client_of(self, w, depth=0):
        """the program's window inside the frame of the window manager"""
        if self.prop(w, "WM_STATE", True):
            return w
        if depth < 3:
            for k in reversed(self.tree(w)[1]):
                c = self.client_of(k, depth + 1)
                if c:
                    return c
        return 0

    def rows(self):
        out = []
        for w in self.tree(self.root)[1]:
            a = self.attr(w)
            if not a or a.map_state != 2 or a.cls != 1 or a.w < 2 or a.h < 2:
                continue
            c = w if a.override and not self.prop(w, "WM_STATE", True) else self.client_of(w)
            c = c or w
            out.append((w, c, c & ~self.mask, a))
        return out

    def shape(self, w, a, kind=0):
        """the parts of a window that are really there: frames have an unpainted edge around them. In screen points"""
        n, o = I(), I()
        r = XE.XShapeGetRectangles(self.d, w, kind, C.byref(n), C.byref(o))
        if not r:
            return []
        x, y = a.x + a.bw, a.y + a.bw
        out = [(x + r[i].x, y + r[i].y, r[i].w, r[i].h) for i in range(n.value)]
        X.XFree(r)
        return out

    def covers(self, w, a, x, y):
        return a.x <= x < a.x + a.w + 2 * a.bw and a.y <= y < a.y + a.h + 2 * a.bw and all(any(q <= x < q + ww and r <= y < r + h for q, r, ww, h in self.shape(w, a, k)) for k in (0, 2))

    def repaint(self, w):
        """a window and all in it paint themselves anew"""
        X.XClearArea(self.d, w, 0, 0, 0, 0, 1)
        for k in self.tree(w)[1]:
            self.repaint(k)

    def kind(self, c):
        return {x for x in ("DESKTOP", "DOCK") if self.atom("_NET_WM_WINDOW_TYPE_" + x) in self.prop(c, "_NET_WM_WINDOW_TYPE", True)}

    def title(self, c):
        return (self.prop(c, "_NET_WM_NAME") or self.prop(c, "WM_NAME")).decode("utf-8", "replace")[:200]

    def programs(self):
        """[(client, title, window)]: what can be shared, minimized windows too"""
        out = []
        for c in self.prop(self.root, "_NET_CLIENT_LIST", True):
            if not self.kind(c) and self.atom("_NET_WM_STATE_SKIP_TASKBAR") not in self.prop(c, "_NET_WM_STATE", True):
                out.append((c & ~self.mask, self.title(c), c, (self.prop(c, "_NET_WM_PID", True) or [0])[0]))
        return out

    # -- pictures
    def image(self, w, h):
        """a shared-memory picture of that size"""
        if self.size != (w, h):
            if self.img:
                XE.XShmDetach(self.d, C.byref(self.shm))
                X.XSync(self.d, 0)
                LC.shmdt(self.shm.addr)
            self.img = XE.XShmCreateImage(self.d, self.visual, self.depth, 2, None, C.byref(self.shm), w, h)
            i = C.cast(self.img, C.POINTER(Image))[0]
            self.shm.id = LC.shmget(0, i.bpl * h, 0o1600)
            self.shm.addr = LC.shmat(self.shm.id, None, 0)
            C.cast(self.img, C.POINTER(Image))[0].data = self.shm.addr
            self.shm.ro = 0
            XE.XShmAttach(self.d, C.byref(self.shm))
            X.XSync(self.d, 0)
            LC.shmctl(self.shm.id, 0, None)                             # goes away with us
            self.size = (w, h)
        return C.cast(self.img, C.POINTER(Image))[0]

    def grab_root(self):
        i = self.image(self.w, self.h)
        n = errors[0]
        ok = XE.XShmGetImage(self.d, self.root, self.img, 0, 0, 0xFFFFFFFF)
        X.XSync(self.d, 0)
        return i if ok and errors[0] == n else None


def png(ptr, stride, x, y, w, h, true):
    """a part of a BGRx picture as PNG; with fewer colours when that was not asked for"""
    buf = (C.c_ubyte * (stride * h)).from_address(ptr + y * stride)
    s = cairo.ImageSurface.create_for_data(memoryview(buf).cast("B"), cairo.FORMAT_RGB24, stride // 4, h, stride)
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    if not true:
        m = cairo.ImageSurface(cairo.FORMAT_RGB16_565, w, h)
        c = cairo.Context(m)
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_surface(s, -x, 0)
        c.paint()
        s, x = m, 0
    c = cairo.Context(out)
    c.set_operator(cairo.OPERATOR_SOURCE)
    c.set_source_surface(s, -x, 0)
    c.paint()
    b = io.BytesIO()
    out.write_to_png(b)
    return b.getvalue()


class Share:
    def __init__(self):
        self.s = Screen()
        self.clients, self.desktop, self.true, self.on = set(), False, False, False
        self.pix, self.old, self.frame, self.stride = {}, None, None, 0
        self.keys, self.buttons, self.control, self.serial, self.last, self.wins = {}, set(), False, 0, None, None
        self.good, self.spare = (0, 0), None
        self.want, self.tap = set(), None                               # modifiers that are held over there; Alt, as long as nothing follows it

    # ---------------------------------------------------------------- output
    def say(self, h, blob=b""):
        j = json.dumps(h).encode()
        b = struct.pack(">IH", 2 + len(j) + len(blob), len(j)) + j + blob
        while b:
            b = b[os.write(1, b):]

    # ---------------------------------------------------------------- what is shared
    def mine(self, rows):
        return [r for r in rows if r[2] in self.clients and not self.s.kind(r[1])]

    def release_pixmaps(self, keep=()):
        for w in [w for w in self.pix if w not in keep]:
            p = self.pix.pop(w)
            X.XFreePixmap(self.s.d, p[0])
            XC.XCompositeUnredirectWindow(self.s.d, w, 0)

    def compose(self):
        """-> address and stride of the picture as the others see it, and the windows in it"""
        s = self.s
        a = s.attr(s.root)
        if (a.w, a.h) != (s.w, s.h):
            s.w, s.h, self.old = a.w, a.h, None
        if self.desktop:
            i = s.grab_root()
            return (i.data, i.bpl, [[0, 0, s.w, s.h, "", 0]]) if i else None
        size = s.w * s.h * 4
        if self.frame is None or len(self.frame) != size:
            self.frame = C.create_string_buffer(size)
        base, stride = C.addressof(self.frame), s.w * 4
        C.memset(base, 0, size)
        rows, wins = self.mine(s.rows()), []
        self.release_pixmaps({r[0] for r in rows})
        now = time.monotonic()
        for w, c, _k, a in rows:
            p = self.pix.get(w)
            if not p or p[1:3] != (a.w, a.h):
                # The X server fills the new memory of a window with what the screen showed at its place: windows that are not shared. It is made black
                # before anything is read from it, and only what the program itself then paints gets into the picture.
                if p:
                    X.XFreePixmap(s.d, p[0])
                else:
                    XC.XCompositeRedirectWindow(s.d, w, 0)
                    X.XSync(s.d, 0)
                n = errors[0]
                q = XC.XCompositeNameWindowPixmap(s.d, w)
                X.XSync(s.d, 0)
                if errors[0] != n:
                    self.pix.pop(w, None)
                    continue
                gc = X.XCreateGC(s.d, q, 0, None)
                X.XFillRectangle(s.d, q, gc, 0, 0, a.w + 2 * a.bw, a.h + 2 * a.bw)
                X.XFreeGC(s.d, gc)
                s.repaint(w)
                X.XSync(s.d, 0)
                if errors[0] != n and not s.attr(w):
                    self.pix.pop(w, None)
                    continue
                p = self.pix[w] = (q, a.w, a.h, now + .15)
            if now < p[3]:
                continue                                                # it is still painting
            bw, bh = a.w + 2 * a.bw, a.h + 2 * a.bw
            parts = s.shape(w, a)
            if not parts:
                continue
            x0, y0 = min(r[0] for r in parts), min(r[1] for r in parts)
            wins.append([x0, y0, max(r[0] + r[2] for r in parts) - x0, max(r[1] + r[3] for r in parts) - y0, s.title(c), w])
            img = C.cast(X.XGetImage(s.d, p[0], 0, 0, bw, bh, 0xFFFFFFFF, 2) or None, C.POINTER(Image))
            if not img:
                continue
            i = img[0]
            for x, y, ww, h in parts:
                x0, y0, x1, y1 = max(0, a.x, x), max(0, a.y, y), min(s.w, a.x + bw, x + ww), min(s.h, a.y + bh, y + h)
                if i.bpp == 32 and x1 > x0:
                    n = (x1 - x0) * 4
                    for q in range(y0, y1):
                        C.memmove(base + q * stride + x0 * 4, i.data + (q - a.y) * i.bpl + (x0 - a.x) * 4, n)
            X.XDestroyImage(img)
        return base, stride, wins

    def look(self):
        """one picture: what has changed since the last one goes out"""
        s, r = self.s, self.compose()
        if not r:
            return False
        base, stride, wins = r
        size = stride * s.h
        fresh = self.old is None or len(self.old) != size
        if fresh:
            self.old = C.create_string_buffer(size)
            self.wins = None
        shown = [w[:6] for w in wins]
        if shown != self.wins:
            self.wins = shown
            self.say({"k": "wins", "w": s.w, "h": s.h, "desktop": self.desktop, "wins": shown[-60:]})
        old, any_ = C.addressof(self.old), False
        for y in range(0, s.h, TILE):
            h = min(TILE, s.h - y)
            if not fresh and not LC.memcmp(base + y * stride, old + y * stride, stride * h):
                continue
            run = None
            for x in range(0, s.w + TILE, TILE):
                w = min(TILE, s.w - x)
                if run and x - run[0] >= 2048:                          # a picture of a shared screen is never wider than what the others accept
                    self.say({"k": "tile", "x": run[0], "y": y}, png(base, stride, run[0], y, run[1] - run[0], h, self.true))
                    run, any_ = None, True
                diff = w > 0 and (fresh or any(LC.memcmp(base + (y + j) * stride + x * 4, old + (y + j) * stride + x * 4, w * 4) for j in range(h)))
                if diff:
                    run = (run[0] if run else x, x + w)
                elif run:
                    self.say({"k": "tile", "x": run[0], "y": y}, png(base, stride, run[0], y, run[1] - run[0], h, self.true))
                    run, any_ = None, True
            C.memmove(old + y * stride, base + y * stride, stride * h)
        self.pointer(wins)
        return any_

    def pointer(self, wins):
        c = XF.XFixesGetCursorImage(self.s.d)
        if not c:
            return
        q = c[0]
        inside = self.desktop or any(x <= q.x < x + w and y <= q.y < y + h for x, y, w, h, *_ in wins)
        now = (q.x, q.y) if inside else None
        if q.serial != self.serial and inside and q.w <= 128 and q.h <= 128:
            self.serial = q.serial
            im = cairo.ImageSurface(cairo.FORMAT_ARGB32, q.w, q.h)
            d = im.get_data()
            st = im.get_stride()
            for y in range(q.h):
                struct.pack_into("<%dI" % q.w, d, y * st, *[q.pixels[y * q.w + x] & 0xFFFFFFFF for x in range(q.w)])
            im.mark_dirty()
            b = io.BytesIO()
            im.write_to_png(b)
            self.say({"k": "shape", "hx": q.xhot, "hy": q.yhot}, b.getvalue())
        X.XFree(c)
        if now != self.last:
            self.last = now
            self.say({"k": "ptr", "x": now[0] if now else -1, "y": now[1] if now else -1})

    # ---------------------------------------------------------------- somebody in control
    def on_top(self, x, y):
        """the row of the window that really is under this point"""
        for r in reversed(self.s.rows()):
            if self.s.covers(r[0], r[3], x, y):
                return r
        return None

    def allowed(self, x, y):
        if self.desktop:
            return True
        r = self.on_top(x, y)
        return bool(r) and r[2] in self.clients and not self.s.kind(r[1])

    def activate(self, frame, client):
        ev = Event()

        class Msg(C.Structure):
            _fields_ = [("type", I), ("serial", UL), ("send", I), ("dpy", P), ("window", W), ("mtype", UL), ("format", I), ("l", C.c_long * 5)]
        m = C.cast(C.byref(ev), C.POINTER(Msg))[0]
        m.type, m.send, m.dpy, m.window, m.mtype, m.format = 33, 1, self.s.d, client, self.s.atom("_NET_ACTIVE_WINDOW"), 32
        m.l[0] = 2
        X.XSendEvent(self.s.d, self.s.root, 0, (1 << 19) | (1 << 20), C.byref(ev))
        X.XSync(self.s.d, 0)

    def held(self, f):
        """f() while nobody else can change the windows"""
        X.XGrabServer(self.s.d)
        X.XSync(self.s.d, 0)
        try:
            return f()
        finally:
            X.XUngrabServer(self.s.d)
            X.XSync(self.s.d, 0)

    def mouse(self, k, x, y, b=0):
        s = self.s
        x, y = min(s.w - 1, max(0, x)), min(s.h - 1, max(0, y))

        def move():
            if self.allowed(x, y) or self.buttons and k == "move":
                XT.XTestFakeMotionEvent(s.d, -1, x, y, 0)
                return True
            return False
        if k == "move":
            return self.held(move)
        if k == "down":
            def down():
                if self.allowed(x, y) and not (not self.desktop and self.held_mods() & (self.ALT | self.WIN)):
                    if not self.desktop:
                        self.modifiers(self.want)                       # Ctrl and Shift choose several things in a list
                    XT.XTestFakeMotionEvent(s.d, -1, x, y, 0)
                    XT.XTestFakeButtonEvent(s.d, b, 1, 0)
                    if b > 3:
                        XT.XTestFakeButtonEvent(s.d, b, 0, 0)
                    else:
                        self.buttons.add(b)
                        self.good = (x, y)
                    return True
                return False
            if not self.held(down):                                     # something that is not shared lies over it: bring the shared one up
                for r in reversed(self.mine(s.rows())):
                    if s.covers(r[0], r[3], x, y):
                        self.activate(r[0], r[1])
                        time.sleep(.12)
                        return self.held(down)
            return None
        if k == "up" and b in self.buttons:
            def up():
                if self.allowed(x, y):
                    XT.XTestFakeMotionEvent(s.d, -1, x, y, 0)
                else:                                                   # never drop anything on a window that is not shared
                    XT.XTestFakeMotionEvent(s.d, -1, *self.good, 0)
                XT.XTestFakeButtonEvent(s.d, b, 0, 0)
                self.buttons.discard(b)
                if not self.desktop and not self.buttons:
                    self.modifiers(set())
            self.held(up)
        return None

    def focus_ok(self):
        """does the keyboard go to a shared window?"""
        if self.desktop:
            return True
        w, r = W(), I()
        X.XGetInputFocus(self.s.d, C.byref(w), C.byref(r))
        return w.value > 1 and (w.value & ~self.s.mask) in self.clients

    SHIFT, CTRL, ALT, WIN, ALTGR = 1, 4, 8, 64, 128
    MODS = {0xFFE1: 1, 0xFFE2: 1, 0xFFE3: 4, 0xFFE4: 4, 0xFFE9: 8, 0xFFEA: 8, 0xFFE7: 64, 0xFFE8: 64, 0xFFEB: 64, 0xFFEC: 64, 0xFFED: 64, 0xFFEE: 64, 0xFE03: 128}
    KEYPAD = {0xFF8D, 0xFFAA, 0xFFAB, 0xFFAC, 0xFFAD, 0xFFAE, 0xFFAF, 0xFFBD, *range(0xFFB0, 0xFFBA)}                # Enter, * + , - . / = 0-9
    MOVE = {*range(0xFF50, 0xFF58), *range(0xFF95, 0xFF9D)}             # Home, arrows, Page Up, Page Down, End; the same on the keypad
    EDIT = {0xFF08, 0xFF0D, 0xFFFF, 0xFF63, 0xFF9E, 0xFF9F}             # Backspace, Enter, Delete, Insert
    TAB, ESC, MENU = (0xFF09, 0xFE20), 0xFF1B, 0xFF67

    @classmethod
    def fits(cls, sym, m):
        """May this key go to a single shared program while these modifiers are held? Only what is named here may. Everything else can belong to the
        desktop: the Windows key, Print, the keys with pictures, Ctrl+Esc, Ctrl+Shift+Esc, Alt+Tab, Alt+F4, Alt+Space, everything with Ctrl+Alt,
        and the keys that switch the language (Alt+Shift, Ctrl+Shift+0 to 9, Ctrl+Space)."""
        text = 0x20 <= sym <= 0x7E or 0xA0 <= sym < 0xFE00 or 0x01000100 <= sym <= 0x0110FFFF or 0xFE50 <= sym <= 0xFE8F
        letter, digit = 0x41 <= sym <= 0x5A or 0x61 <= sym <= 0x7A, 0x30 <= sym <= 0x39
        if m in (0, cls.SHIFT):
            return text or sym in cls.KEYPAD | cls.MOVE | cls.EDIT or sym in cls.TAB or 0xFFBE <= sym <= 0xFFC9 or sym in (cls.ESC, cls.MENU) and not m
        if m & cls.WIN:
            return False                                                # nothing goes with it, so it is never pressed here (see one_program)
        if m & cls.ALTGR:
            return text                                                 # a third sign on a key: only the sign arrives, no modifier (see modifiers)
        if m == cls.CTRL:
            return letter or digit or sym in (0x2B, 0x2D, 0x3D, 0x2F, 0x5B, 0x5C, 0x5D) or sym in cls.KEYPAD | cls.MOVE | cls.EDIT or sym in cls.TAB or 0xFFBE <= sym <= 0xFFC9
        if m == cls.CTRL | cls.SHIFT:
            return letter or sym in cls.MOVE or sym in cls.TAB
        if m == cls.ALT:
            return letter or digit or sym in (0xFF51, 0xFF52, 0xFF53, 0xFF54)     # an underlined letter, a list that opens, back and forward
        return False

    def held_mods(self):
        m = 0
        for k in self.want:
            m |= self.MODS[k]
        return m

    def fake(self, sym, down):
        kc = X.XKeysymToKeycode(self.s.d, sym) if down else self.keys.pop(sym, None)
        if kc:
            XT.XTestFakeKeyEvent(self.s.d, kc, int(down), 0)
            if down:
                self.keys[sym] = kc

    def modifiers(self, want):
        """really pressed are just these. No other key is down meanwhile: a repeating Esc and then Ctrl would be Ctrl+Esc"""
        want = set() if any(self.MODS[k] == self.ALTGR for k in want) else set(want)
        have = {k for k in self.keys if k in self.MODS}
        if have != want:
            for k in [k for k in self.keys if k not in self.MODS] + sorted(have - want):
                self.fake(k, False)
            for k in sorted(want - have):
                self.fake(k, True)

    def one_program(self, sym, down):
        """A key for the only thing that is shared. A modifier is pressed together with a key that may go there, never alone: so nobody taps Shift five
        times (StickyKeys) or switches the keyboard layout. True: the key itself is to be pressed now"""
        if sym in self.MODS:
            if down:
                self.tap = sym if self.MODS[sym] == self.ALT and not self.want else None
                self.want.add(sym)
                return False
            self.want.discard(sym)

            def up():
                if self.tap == sym and self.focus_ok():                 # Alt alone goes to the menu bar
                    self.modifiers(set())
                    self.fake(sym, True)
                self.fake(sym, False)
            self.held(up)
            self.tap = None
            return False
        self.tap = None
        if down:
            return self.fits(sym, self.held_mods())

        def loose():
            self.fake(sym, False)
            if not self.buttons and not any(k not in self.MODS for k in self.keys):
                self.modifiers(set())
        self.held(loose)
        return False

    def key(self, sym, down):
        s = self.s
        if not 0x20 <= sym <= 0x1FFFFFFF or not self.desktop and not self.one_program(sym, down):
            return

        def press():
            if not down:
                kc = self.keys.pop(sym, None)
                if kc:
                    XT.XTestFakeKeyEvent(s.d, kc, 0, 0)
                return
            if not self.focus_ok() or len(self.keys) > 12:
                return
            if not self.desktop:
                self.modifiers(self.want)
            kc = X.XKeysymToKeycode(s.d, sym)
            level = next((v for v in (0, 1) if kc and X.XkbKeycodeToKeysym(s.d, kc, 0, v) == sym), None)
            if level is None and sym not in self.MODS and not (kc and sym >= 0xFE00 and sym < 0x10000):
                kc, level = self.lend(sym), 0
            if not kc:
                return
            shift = next((v for k, v in self.keys.items() if k in (0xFFE1, 0xFFE2)), None)
            lone = sym not in self.MODS and sym < 0xFE00 or sym > 0x1000000
            fix = lone and level is not None and bool(shift) != bool(level) and not any(self.MODS.get(k, 0) & 12 for k in self.keys)
            sh = shift or X.XKeysymToKeycode(s.d, 0xFFE1)
            if fix:
                XT.XTestFakeKeyEvent(s.d, sh, 0 if shift else 1, 0)
            XT.XTestFakeKeyEvent(s.d, kc, 1, 0)
            if fix:
                XT.XTestFakeKeyEvent(s.d, kc, 0, 0)
                XT.XTestFakeKeyEvent(s.d, sh, 1 if shift else 0, 0)
            else:
                self.keys[sym] = kc
        self.held(press)

    def lend(self, sym):
        """a letter that is on no key here gets a free one for a moment"""
        s = self.s
        if self.spare is None:
            lo, hi, n = I(), I(), I()
            X.XDisplayKeycodes(s.d, C.byref(lo), C.byref(hi))
            m = X.XGetKeyboardMapping(s.d, lo.value, hi.value - lo.value + 1, C.byref(n))
            free = [k for k in range(hi.value, lo.value, -1) if not any(m[(k - lo.value) * n.value + j] for j in range(n.value))]
            X.XFree(m)
            self.spare = [free[0] if free else 0, 0]
        k = self.spare[0]
        if k and self.spare[1] != sym:
            v = (UL * 2)(sym, sym)
            X.XChangeKeyboardMapping(s.d, k, 2, v, 1)
            X.XSync(s.d, 0)
            self.spare[1] = sym
        return k

    def let_go(self):
        """no key and no button stays down when control ends"""
        for kc in list(self.keys.values()):
            XT.XTestFakeKeyEvent(self.s.d, kc, 0, 0)
        for b in list(self.buttons):
            XT.XTestFakeButtonEvent(self.s.d, b, 0, 0)
        self.keys, self.buttons, self.want, self.tap = {}, set(), set(), None
        if self.spare and self.spare[1]:
            X.XChangeKeyboardMapping(self.s.d, self.spare[0], 2, (UL * 2)(0, 0), 1)
            self.spare[1] = 0
        X.XSync(self.s.d, 0)

    def watch(self, on):
        """keys and clicks of the person who sits here end the control: raw events that are not our own"""
        bits = (C.c_ubyte * 4)()
        if on:
            for e in (13, 15):                                          # XI_RawKeyPress, XI_RawButtonPress
                bits[e >> 3] |= 1 << (e & 7)
        m = XIMask(1, 4, C.cast(bits, P))                               # XIAllMasterDevices
        XI.XISelectEvents(self.s.d, self.s.root, C.byref(m), 1)
        X.XSync(self.s.d, 0)

    def events(self):
        ev = Event()
        while X.XPending(self.s.d):
            X.XNextEvent(self.s.d, C.byref(ev))
            if ev.type == 35 and X.XGetEventData(self.s.d, C.byref(ev.cookie)):
                if ev.cookie.evtype in (13, 15):
                    r = C.cast(ev.cookie.data, C.POINTER(Raw))[0]
                    if self.control and r.sourceid not in self.s.xtest:
                        self.let_go()
                        self.control = False
                        self.say({"k": "local"})
                X.XFreeEventData(self.s.d, C.byref(ev.cookie))

    # ---------------------------------------------------------------- orders
    def order(self, h):
        c = h["c"]
        if c == "list":
            own = h.get("pid", 0)
            self.say({"k": "list", "rows": [[k, t, w] for k, t, w, p in self.s.programs() if p != own]})
        elif c == "share":
            self.release_pixmaps()
            self.clients, self.desktop, self.true, self.on = set(h["clients"]), h["desktop"], h["true"], bool(h["clients"] or h["desktop"])
            self.old, self.wins, self.serial, self.last = None, None, 0, None
        elif c == "full":
            self.old, self.serial, self.last = None, 0, None
        elif c == "control":
            self.let_go()
            self.control = h["on"]
            self.watch(self.control)
        elif c == "mouse" and self.control:
            self.mouse(h["e"], h["x"], h["y"], h.get("b", 0))
        elif c == "key" and self.control:
            self.key(h["s"], h["d"])
        elif c == "raise" and self.control:
            for w, cl, k, _a in self.mine(self.s.rows()):
                if w == h["w"]:
                    self.activate(w, cl)

    def run(self):
        buf, ready, t, quiet = b"", True, 0, 0
        fd = X.XConnectionNumber(self.s.d)
        os.set_blocking(0, False)
        while True:
            pause = max(0, t - time.monotonic()) if self.on and ready else 1
            r, _w, _x = select.select([0, fd], [], [], pause if not X.XPending(self.s.d) else 0)
            if 0 in r:
                try:
                    d = os.read(0, 65536)
                except BlockingIOError:
                    d = None
                if d == b"":
                    break                                               # NetMeeting has gone
                buf += d or b""
                while len(buf) >= 6:
                    n, j = struct.unpack(">IH", buf[:6])
                    if len(buf) < n + 4:
                        break
                    h, buf = json.loads(buf[6:6 + j]), buf[n + 4:]
                    if h["c"] == "ack":
                        ready = True
                    else:
                        self.order(h)
                        if h["c"] in ("share", "full"):
                            ready, t, quiet = True, 0, 0
            self.events()
            if self.on and ready and time.monotonic() >= t:
                any_ = self.look()
                self.say({"k": "end"})
                ready = False                                           # the next one when the others have this one
                quiet = 0 if any_ or self.control else quiet + 1
                t = time.monotonic() + (.07 if quiet < 20 else .25)
        self.let_go()
        self.release_pixmaps()
        X.XSync(self.s.d, 0)


def release():
    """Keys and buttons that a helper left pressed when it was killed: the X server keeps them down. Only those of its own (XTEST) keyboard and mouse,
    never one that the person here holds"""
    s = Screen()

    class State(C.Structure):
        _fields_ = [("id", W), ("n", I), ("data", P)]
    XI.XOpenDevice.restype, XI.XQueryDeviceState.restype = P, C.POINTER(State)
    XI.XOpenDevice.argtypes, XI.XQueryDeviceState.argtypes = [P, W], [P, P]
    for i in s.xtest:
        dev = XI.XOpenDevice(s.d, i)
        st = XI.XQueryDeviceState(s.d, dev) if dev else None
        if not st:
            continue
        at = st[0].data
        for _ in range(st[0].n):
            kind, size = C.string_at(at, 2)
            if kind in (0, 1):                                          # KeyClass, ButtonClass: 32 bytes with one bit for each
                bits = C.string_at(at + 4, 32)
                for n in range(256):
                    if bits[n >> 3] >> (n & 7) & 1:
                        (XT.XTestFakeButtonEvent if kind else XT.XTestFakeKeyEvent)(s.d, n, 0, 0)
            at += size
    X.XSync(s.d, 0)


def main():
    for n in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(n, lambda *_: sys.exit(1))
    if "--release" in sys.argv:
        return release()
    h = Share()
    try:
        h.run()
    finally:
        h.let_go()


if __name__ == "__main__":
    main()
