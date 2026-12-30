#!/usr/bin/env python3
"""PANELESS (installer3/): the Windows 2000 GUI-mode Setup background, kept up behind the real
installer window for the whole installation. Purely cosmetic and strictly passive.

What it does
  * One full-screen window per monitor with the Setup background (same drawing code as the
    welcome page, setup-welcome.py); the frame lines are anchored to the installer's window.
  * Puts the taskbar into the window manager's "below" layer, so the background covers it.
  * Gives the installer window an ordinary Win2K caption bar (optional: --no-caption).

Why it can't get in the way
  * The window carries _NET_WM_STATE_BELOW: marco keeps it in META_LAYER_BOTTOM, i.e. above the
    desktop but under EVERY normal window, dialog, password prompt and pop-up, whatever has focus.
  * It accepts no input focus (WM_HINTS input = False, no WM_TAKE_FOCUS) and is not in Alt+Tab.
  * It leaves as soon as the watched process (paneless-setup, which execs the installer) is gone, the
    installer window has closed, or no installer window shows up in time. While the installer is
    minimised, or "show desktop" is on, it steps aside and the taskbar comes back.
  * setup-backdrop-run (its parent) removes it by force and restores the taskbar if it hangs or dies.
  * The installer does not know about it: if this fails to start, nothing else changes.

usage: setup-backdrop.py --watch PID [--no-caption]    run
       setup-backdrop.py --restore                     only put the taskbar back
Exit codes: 0 = left normally, anything else = failed (nobody cares; paneless-setup never waits).
"""
import ctypes
import ctypes.util
import importlib.util
import os
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER_CLASS = "bootstrap"      # WM_CLASS of the installer, as in paneless-setup
PANEL_CLASS = "xfce4-panel"
WINDOW_TIMEOUT = 180               # s without an installer window -> give the desktop back
GONE_AFTER = 3                     # s after the installer window closed -> leave


# ---------------------------------------------------------------- X11 (own connection, ctypes)
class X:
    """The few Xlib calls needed. On its own Display: GDK's error handler ignores errors on
    connections it did not open, and --restore installs its own, so a window that disappears
    between two calls is never fatal."""
    P, UL, L = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_long

    class ClientMessage(ctypes.Structure):
        _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                    ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                    ("format", ctypes.c_int), ("data", ctypes.c_long * 5), ("pad", ctypes.c_long * 24)]

    class WindowAttributes(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulong) for n in ("background_pixmap", "background_pixel", "border_pixmap", "border_pixel")] \
            + [(n, ctypes.c_int) for n in ("bit_gravity", "win_gravity", "backing_store")] \
            + [("backing_planes", ctypes.c_ulong), ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int),
               ("event_mask", ctypes.c_long), ("do_not_propagate_mask", ctypes.c_long),
               ("override_redirect", ctypes.c_int), ("colormap", ctypes.c_ulong), ("cursor", ctypes.c_ulong)]

    def __init__(self, own_handler=False):
        x = self.x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        P, UL, L, I = self.P, self.UL, self.L, ctypes.c_int
        x.XOpenDisplay.restype = P; x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.restype = UL; x.XDefaultRootWindow.argtypes = [P]
        x.XInternAtom.restype = UL; x.XInternAtom.argtypes = [P, ctypes.c_char_p, I]
        x.XGetWindowProperty.argtypes = [P, UL, UL, L, L, I, UL, ctypes.POINTER(UL), ctypes.POINTER(I),
                                         ctypes.POINTER(UL), ctypes.POINTER(UL), ctypes.POINTER(P)]
        x.XChangeProperty.argtypes = [P, UL, UL, UL, I, I, P, I]
        x.XSendEvent.argtypes = [P, UL, I, L, P]
        x.XFree.argtypes = [P]; x.XFlush.argtypes = [P]; x.XSync.argtypes = [P, I]
        x.XGetGeometry.argtypes = [P, UL, ctypes.POINTER(UL)] + [ctypes.POINTER(I)] * 2 + [ctypes.POINTER(ctypes.c_uint)] * 4
        x.XTranslateCoordinates.argtypes = [P, UL, UL, I, I, ctypes.POINTER(I), ctypes.POINTER(I), ctypes.POINTER(UL)]
        x.XMoveWindow.argtypes = [P, UL, I, I]
        x.XQueryTree.argtypes = [P, UL, ctypes.POINTER(UL), ctypes.POINTER(UL), ctypes.POINTER(P), ctypes.POINTER(ctypes.c_uint)]
        x.XCreateWindow.restype = UL
        x.XCreateWindow.argtypes = [P, UL, I, I, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, I, ctypes.c_uint, P, UL, P]
        x.XMapWindow.argtypes = [P, UL]; x.XRaiseWindow.argtypes = [P, UL]
        x.XCreatePixmap.restype = UL; x.XCreatePixmap.argtypes = [P, UL] + [ctypes.c_uint] * 3
        x.XCreateGC.restype = P; x.XCreateGC.argtypes = [P, UL, UL, P]; x.XFreeGC.argtypes = [P, P]
        x.XSetForeground.argtypes = [P, P, UL]
        x.XFillRectangle.argtypes = [P, UL, P, I, I, ctypes.c_uint, ctypes.c_uint]
        if own_handler:
            self._h = ctypes.CFUNCTYPE(I, P, P)(lambda d, e: 0)
            x.XSetErrorHandler(self._h)
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise RuntimeError("no X display")
        self.root = x.XDefaultRootWindow(self.d)
        self._atoms = {}

    def atom(self, name):
        if name not in self._atoms:
            self._atoms[name] = self.x.XInternAtom(self.d, name.encode(), 0)
        return self._atoms[name]

    def prop(self, win, name):
        """Property as list of ints (format 32) or bytes (format 8); None if it isn't there."""
        t, f, n, rest, data = self.UL(), ctypes.c_int(), self.UL(), self.UL(), self.P()
        if self.x.XGetWindowProperty(self.d, win, self.atom(name), 0, 4096, 0, 0, ctypes.byref(t), ctypes.byref(f),
                                     ctypes.byref(n), ctypes.byref(rest), ctypes.byref(data)) != 0 or not data.value:
            return None
        try:
            if f.value == 32:
                return list(ctypes.cast(data, ctypes.POINTER(self.UL))[:n.value])
            return ctypes.string_at(data, n.value) if f.value == 8 else None
        finally:
            self.x.XFree(data)

    def atoms(self, win, name, values):
        self.x.XChangeProperty(self.d, win, self.atom(name), 4, 32, 0,
                               ctypes.byref((self.UL * max(1, len(values)))(*values)), len(values))
        self.x.XSync(self.d, 0)

    def windows(self, cls):
        out = []
        for w in self.prop(self.root, "_NET_CLIENT_LIST") or []:
            c = self.prop(w, "WM_CLASS")
            if c and cls.encode() in c.lower():
                out.append(w)
        return out

    def states(self, win):
        return set(self.prop(win, "_NET_WM_STATE") or [])

    def message(self, win, name, *data):
        e = self.ClientMessage(type=33, send_event=1, display=self.d, window=win,
                               message_type=self.atom(name), format=32)
        for i, v in enumerate(data):
            e.data[i] = v
        self.x.XSendEvent(self.d, self.root, 0, (1 << 20) | (1 << 19), ctypes.byref(e))
        self.x.XFlush(self.d)

    def rect(self, win):
        """(x, y, w, h) of the window including its WM frame, root coordinates; None if it's gone."""
        r, c = self.UL(), self.UL()
        x, y = ctypes.c_int(), ctypes.c_int()
        u = [ctypes.c_uint() for _ in range(4)]
        if not self.x.XGetGeometry(self.d, win, ctypes.byref(r), ctypes.byref(x), ctypes.byref(y),
                                   *[ctypes.byref(v) for v in u]):
            return None
        if not self.x.XTranslateCoordinates(self.d, win, self.root, 0, 0, ctypes.byref(x), ctypes.byref(y), ctypes.byref(c)):
            return None
        l, rr, t, b = ((self.prop(win, "_NET_FRAME_EXTENTS") or []) + [0] * 4)[:4]
        return x.value - l, y.value - t, u[0].value + l + rr, u[1].value + t + b

    # --- taskbar in / out of the "below" layer
    def panel(self, below):
        a = self.atom("_NET_WM_STATE_BELOW")
        for w in self.windows(PANEL_CLASS):
            if self.atom("_NET_WM_WINDOW_TYPE_DOCK") in (self.prop(w, "_NET_WM_WINDOW_TYPE") or []) \
                    and (a in self.states(w)) != below:
                self.message(w, "_NET_WM_STATE", 1 if below else 0, a, 0, 2)

    def panel_above(self, wins):
        """Is a panel stacked over one of our windows? Same layer, so the one raised last wins, and
        marco raises the panel when it briefly gets the focus as the welcome page closes."""
        order = self.prop(self.root, "_NET_CLIENT_LIST_STACKING") or []
        ours = [order.index(w) for w in wins if w in order]
        return bool(ours) and any(order.index(p) > min(ours) for p in self.windows(PANEL_CLASS) if p in order)

    # --- Win2K caption on the installer window (window manager hint only)
    def hints(self, win):
        h = (self.prop(win, "_MOTIF_WM_HINTS") or [])[:5]
        return h + [0] * (5 - len(h))

    def set_hints(self, win, h):
        a = self.atom("_MOTIF_WM_HINTS")
        self.x.XChangeProperty(self.d, win, a, a, 32, 0, ctypes.byref((self.UL * 5)(*h)), 5)
        self.x.XFlush(self.d)

    def caption(self, win, on):
        """flags/functions/decorations. On: all decorations. The close box follows the installer:
        it turns "closable" off while it copies files (as GTK's ALL-except-CLOSE), and so do we.
        No minimize box, like real Setup. Off: exactly what GTK had there."""
        h = self.hints(win)
        fn, known = h[1], h[0] & 1
        closable = not known or ((fn & 32) == 0 if fn & 1 else bool(fn & 32))
        new = [h[0] | 3, (4 | 32 if closable else 4) if on else (1 if closable else 1 | 32), 1 if on else 0, h[3], h[4]]
        if new != h:
            self.set_hints(win, new)


    def frame_window(self, win):
        """marco's frame around the window, 0 if it has none."""
        r, p, kids, n = self.UL(), self.UL(), self.P(), ctypes.c_uint()
        if not self.x.XQueryTree(self.d, win, ctypes.byref(r), ctypes.byref(p), ctypes.byref(kids), ctypes.byref(n)):
            return 0
        if kids.value:
            self.x.XFree(kids)
        return p.value if p.value != r.value else 0

    def lock_caption(self, frame, w, top, k):
        """Make the caption inert, with the greyed-out close box of real Setup. The caption's
        right-click menu has a Close that marco honours even while the installer says it can't be
        closed (the X itself is refused then, but still looks live): it would end the installer in
        the middle of copying files. So a child window of the frame covers the caption and swallows
        its mouse buttons (it moves and dies with the frame), and a second one shows the disabled X.
        The installer's own close button is untouched."""
        x, u = self.x, ctypes.c_uint
        at = self.WindowAttributes(do_not_propagate_mask=0x4 | 0x8 | 0x40, override_redirect=1)
        shield = x.XCreateWindow(self.d, frame, 0, 0, w, top, 0, 0, 2, None, (1 << 9) | (1 << 12), ctypes.byref(at))
        x.XMapWindow(self.d, shield)
        r, i, d = self.UL(), ctypes.c_int(), u()
        if not x.XGetGeometry(self.d, frame, ctypes.byref(r), ctypes.byref(i), ctypes.byref(i), ctypes.byref(u()),
                              ctypes.byref(u()), ctypes.byref(u()), ctypes.byref(d)):
            return
        bw, bh = 16, 14                    # the theme's close button, 5 px from the frame's top and right
        pm = x.XCreatePixmap(self.d, frame, bw * k, bh * k, d.value)
        gc = x.XCreateGC(self.d, pm, 0, None)

        def fill(rgb, *rects):
            x.XSetForeground(self.d, gc, 0xFF000000 | rgb)
            for a, b, c, e in rects:
                x.XFillRectangle(self.d, pm, gc, a * k, b * k, c * k, e * k)
        fill(0x404040, (0, 0, bw, bh)); fill(0xFFFFFF, (0, 0, bw - 1, bh - 1)); fill(0x808080, (1, 1, bw - 2, bh - 2))
        fill(0xD4D0C8, (1, 1, bw - 3, bh - 3))
        for rgb, o in ((0xFFFFFF, 1), (0x808080, 0)):      # Win2K disabled glyph: white shadow, grey cross
            fill(rgb, *[(4 + o + j, 3 + o + i7, 2, 1) for i7 in range(7) for j in (i7, 6 - i7)])
        at = self.WindowAttributes(background_pixmap=pm, do_not_propagate_mask=0x4 | 0x8 | 0x40, override_redirect=1)
        b = x.XCreateWindow(self.d, frame, w - (5 + bw) * k, 5 * k, bw * k, bh * k, 0, 0, 0, None,
                            1 | (1 << 9) | (1 << 12), ctypes.byref(at))
        x.XMapWindow(self.d, b)
        x.XFreeGC(self.d, gc)
        x.XSync(self.d, 0)


def start_time(pid):
    """Kernel start time of a live process, None if it's gone or a zombie (survives exec)."""
    try:
        f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
        return None if f[0] in "ZX" else f[19]
    except (OSError, IndexError):
        return None


# ---------------------------------------------------------------- background
def load_welcome():
    spec = importlib.util.spec_from_file_location("setup_welcome", os.path.join(HERE, "setup-welcome.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def draw(W, cr, sw, sh, win=None):
    """The Setup background, sw x sh logical px. `win` = the installer's frame (logical px); without
    it the lines sit exactly where the welcome page draws them."""
    u, wx, wy, lw, lh = W.layout(sw, sh)
    cr.save()
    cr.scale(u, u)
    if win is None:
        W.draw_background(cr, lw, lh, wx, wy)
        cr.restore()
        return
    x, y, w, h = (v / u for v in win)
    x, y, w, h = round(x), round(y), round(w), round(h)
    r, b = x + w, y + h
    rect = lambda *a: W.rect(cr, *a)
    rect(0, 0, lw, lh, W.tile_pattern(W.BG_TILE, W.BG_COL))
    orange, cyan, blue = W.checker(W.YELLOW, W.RED), W.checker(W.CYAN, W.MAROON), W.checker(W.BLUE, W.GREEN)
    # Same artwork as the 640x480 captures (window 504x386 at 68,47), each line tied to the
    # window corner or edge it belongs to so that it still shows around a bigger window.
    rect(x - 5, y - 5, 71, 5, orange); rect(x - 5, y - 5, 5, 71, orange)
    fy = y + round(h * .262)
    rect(x - 51, fy, 5, 151, cyan); rect(x - 51, fy + 146, 51, 5, cyan)
    rect(r - 130, 0, 5, y - 17, blue); rect(r - 130, y - 22, 131, 5, blue); rect(r - 4, 0, 5, y - 17, blue)
    fy = y + round(h * .663)
    rect(r + 8, fy, lw - r - 8, 5, blue)
    rect(r - 75, b - 2, 5, 39, blue); rect(r - 75, b + 32, lw - r + 75, 5, blue)
    cr.restore()


def run(watch, want_caption):
    born = start_time(watch)
    if born is None:
        return 0
    W = load_welcome()
    import gi
    for n in ("Gdk", "Gtk", "GdkX11"):
        gi.require_version(n, "3.0")
    from gi.repository import Gdk, GdkX11, GLib, Gtk
    GLib.set_prgname("paneless-setup-backdrop"); Gdk.set_program_class("Paneless-setup-backdrop")
    x = X()

    class Backdrop(Gtk.Window):
        def __init__(self, idx, g):
            super().__init__(title="Windows 2000 Setup")
            self.g, self.anchor, self.cache = g, None, None
            self.set_decorated(False)
            self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True)
            self.set_accept_focus(False); self.set_focus_on_map(False)
            self.set_keep_below(True); self.stick()
            self.set_default_size(g.width, g.height); self.move(g.x, g.y)
            self.fullscreen_on_monitor(self.get_screen(), idx)
            self.set_app_paintable(True)
            self.connect("draw", self.on_draw)
            self.connect("delete-event", lambda *a: True)
            self.connect("realize", self.on_realize)

        def on_realize(self, _w):
            """GTK always lists WM_TAKE_FOCUS; without it (and with input = False) the window
            manager has no way at all to give this window the focus, not even on a click."""
            self.get_display().sync()
            xid = GdkX11.X11Window.get_xid(self.get_window())
            x.atoms(xid, "WM_PROTOCOLS", [a for a in x.prop(xid, "WM_PROTOCOLS") or []
                                          if a != x.atom("WM_TAKE_FOCUS")])
            self.cursor(True)

        def over_panel(self):
            """Raise within the bottom layer (never above a normal window). marco ignores the request
            unless our user time is the newest, so set that first."""
            gw = self.get_window()
            gw.set_user_time(GdkX11.x11_get_server_time(gw))
            self.get_display().sync()
            x.x.XRaiseWindow(x.d, GdkX11.X11Window.get_xid(gw)); x.x.XFlush(x.d)

        def cursor(self, wait):
            self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "watch" if wait else "default"))

        def set_anchor(self, rect):
            """rect: installer frame in this monitor's logical px, or None."""
            if rect != self.anchor:
                self.anchor, self.cache = rect, None
                self.queue_draw()

        def on_draw(self, _w, cr):
            a = self.get_allocation()
            if self.cache is None or self.cache[0] != (a.width, a.height):
                s = self.get_window().create_similar_surface(W.cairo.CONTENT_COLOR, a.width, a.height)
                draw(W, W.cairo.Context(s), a.width, a.height, self.anchor)
                self.cache = ((a.width, a.height), s)      # server side: repaints are a plain copy
            cr.set_source_surface(self.cache[1], 0, 0)
            cr.paint()
            return True

    st = {"wins": [], "seen": 0.0, "first": time.monotonic(), "aside": False, "waiting": True,
          "caption": want_caption, "cap_at": 0.0, "named": 0.0, "framed": 0, "frame": 0}

    def build(*_a):
        for w in st["wins"]:
            w.destroy()
        disp = Gdk.Display.get_default()
        st["wins"] = [Backdrop(i, disp.get_monitor(i).get_geometry()) for i in range(disp.get_n_monitors())]
        if not st["aside"]:
            for w in st["wins"]:
                w.show_all()

    def leave(*_a):
        Gtk.main_quit()
        return False

    def aside(on):
        if on != st["aside"]:
            st["aside"] = on
            for w in st["wins"]:
                w.hide() if on else w.show_all()
        x.panel(below=not on)
        if not on and x.panel_above([GdkX11.X11Window.get_xid(w.get_window()) for w in st["wins"] if w.get_window()]):
            for w in st["wins"]:
                w.over_panel()

    def lock(win, frame, ext):
        fw = x.frame_window(win)           # changes if the window manager is restarted
        if fw and fw != st["frame"] and ext[2] > 0:
            st["frame"] = fw
            x.lock_caption(fw, frame[2], ext[2], st["wins"][0].get_scale_factor())

    def do_caption(win, frame):
        """Ask marco for a normal Win2K caption; undo it if that doesn't work out."""
        now = time.monotonic()
        ext = x.prop(win, "_NET_FRAME_EXTENTS") or [0] * 4
        if st["framed"] == win:
            x.caption(win, True)           # GTK rewrites the functions field when closable changes
            lock(win, frame, ext)
        elif st["cap_at"] == 0.0:
            # until it has drawn its first page the installer is called "ubuntu_bootstrap" and its
            # window is empty: a caption now would show that name and move the empty window
            if (x.prop(win, "_NET_WM_NAME") or b"").startswith(b"ubuntu") and now - st["named"] < 10:
                return
            h = x.hints(win)
            mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
            room = mon.get_geometry().height * mon.get_scale_factor() - frame[3]
            if x.atom("_NET_WM_STATE_FULLSCREEN") in x.states(win) or any(ext) or not h[0] & 2 or h[2] != 0 \
                    or room < 30 * mon.get_scale_factor():
                st["caption"] = False      # not the window we know, or no room: leave it alone
                return
            st["cap_at"] = now
            x.caption(win, True)
        elif ext[2] > 0:                   # framed: centre it again and give the focus back
            st["framed"] = win
            f = x.rect(win)
            lock(win, f or frame, ext)
            g = max((w.g for w in st["wins"]), key=lambda g: g.width * g.height)
            k = st["wins"][0].get_scale_factor()
            if f:
                x.x.XMoveWindow(x.d, win, g.x * k + (g.width * k - f[2]) // 2, g.y * k + (g.height * k - f[3]) // 2)
            x.message(win, "_NET_ACTIVE_WINDOW", 2, 0, 0)
        elif now - st["cap_at"] > 2:
            st["caption"] = False
            x.caption(win, False)

    def tick():
        try:
            return step()
        except Exception as e:             # anything unexpected: get out of the way
            print(f"setup-backdrop: {e!r}", file=sys.stderr)
            return leave()

    def step():
        if start_time(watch) != born:
            return leave()
        now = time.monotonic()
        win = next(iter(x.windows(INSTALLER_CLASS)), None)
        frame = x.rect(win) if win else None
        if frame is None:
            if welcome_up():
                st["first"] = now          # still on the welcome page, or between our pages and the installer
                st["seen"] = 0.0
            elif st["seen"]:
                if now - st["seen"] > GONE_AFTER:
                    return leave()
            elif now - st["first"] > WINDOW_TIMEOUT:
                return leave()
            aside(False)
            GLib.timeout_add(250, tick)
            return False
        if welcome_up():
            st["seen"], st["first"] = 0.0, now     # our own page, not the installer yet: that one may need a while to open
        else:
            st["seen"] = now
        hidden = x.atom("_NET_WM_STATE_HIDDEN") in x.states(win) or (x.prop(x.root, "_NET_SHOWING_DESKTOP") or [0])[0]
        aside(bool(hidden))
        if st["waiting"]:
            st["waiting"] = False
            st["named"] = now
            for w in st["wins"]:
                w.cursor(False)
        if welcome_up():                   # our own pages have a normal caption already
            h = x.hints(win)
            if h[0] & 1 and not h[1] & (1 | 32):   # not closable while the files are copied: grey the X
                lock(win, frame, x.prop(win, "_NET_FRAME_EXTENTS") or [0] * 4)
        elif st["caption"] and not hidden:
            do_caption(win, frame)
        for w in st["wins"]:
            k = w.get_scale_factor()
            fx, fy, fw, fh = (v / k for v in frame)
            g = w.g
            inside = g.x <= fx + fw / 2 < g.x + g.width and g.y <= fy + fh / 2 < g.y + g.height
            w.set_anchor((fx - g.x, fy - g.y, fw, fh) if inside else None)
        GLib.timeout_add(50 if st["caption"] and st["framed"] != win and not welcome_up() else 500, tick)
        return False

    def welcome_up():
        """The watched process is still paneless-setup itself (it execs the installer after Next)."""
        try:
            return b"/paneless-setup" in open(f"/proc/{watch}/cmdline", "rb").read()
        except OSError:
            return False

    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, s, leave)
    scr = Gdk.Screen.get_default()
    scr.connect("monitors-changed", build); scr.connect("size-changed", build)
    try:
        x.panel(below=True)
        build()
        GLib.timeout_add(250, tick)
        Gtk.main()
    finally:
        x.panel(below=False)
        x.x.XSync(x.d, 0)
    return 0


def main(argv):
    if "--restore" in argv:
        x = X(own_handler=True)
        x.panel(below=False)
        for w in x.windows(INSTALLER_CLASS):   # still there: the background died before the installer, so
            if x.hints(w)[2] == 1:             # nothing guards the caption's menu any more: drop the caption
                x.caption(w, False)
        x.x.XSync(x.d, 0)
        return 0
    if "--watch" not in argv:
        print(__doc__, file=sys.stderr)
        return 2
    return run(int(argv[argv.index("--watch") + 1]), "--no-caption" not in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
