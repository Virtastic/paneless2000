"""PANELESS: Windows 2000 context help ("?") caption button + "What's This?" mode for GTK3 windows.

    import paneless_helpbtn
    paneless_helpbtn.enable(window)                 # any Gtk.Window, before or after realize
    paneless_helpbtn.set_help(widget, "text")       # optional; else the original Win2K text (whatsthis/),
                                                  # else the widget's tooltip

enable() lists _NET_WM_CONTEXT_HELP in the window's WM_PROTOCOLS (the KDE/xfwm4 convention).
The PANELESS-patched marco then draws "?" left of Close, for windows without Minimize/Maximize
(Windows' WS_EX_CONTEXTHELP rule). Clicking it makes marco send the WM_PROTOCOLS ClientMessage
and set _PANELESS_CONTEXT_HELP (CARDINAL timestamp) on the window; GTK3 drops unknown WM_PROTOCOLS
messages, so this module watches that property. Then, as in Win2K: the pointer becomes the
help cursor, the next click on a control pops up a yellow help window with its description
(or "No Help topic is associated with this item."), any click or key closes it, Esc or a click
outside the window cancels. Shift+F1 also enters the mode (Win2K's What's This? key).
With a stock marco nothing is drawn and nothing else changes.
"""
import ctypes
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

NO_TOPIC = "No Help topic is associated with this item."
try:
    import paneless_whatsthis   # original Win2K popup texts (whatsthis/)
except ImportError:
    paneless_whatsthis = None
_PROP = "_PANELESS_CONTEXT_HELP"
_DEBUG = bool(os.environ.get("PANELESS_HELPBTN_DEBUG"))


def _dbg(*a):
    if _DEBUG:
        print("paneless_helpbtn:", *a, file=sys.stderr, flush=True)
_x11 = None


def _xlib():
    global _x11
    if _x11 is None:
        lib = ctypes.CDLL("libX11.so.6")        # not find_library(): it runs ldconfig in every program
        lib.XOpenDisplay.restype = ctypes.c_void_p
        lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        lib.XInternAtom.restype = ctypes.c_ulong
        lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        lib.XGetWMProtocols.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                        ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                                        ctypes.POINTER(ctypes.c_int)]
        lib.XSetWMProtocols.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                        ctypes.POINTER(ctypes.c_ulong), ctypes.c_int]
        lib.XFree.argtypes = [ctypes.c_void_p]
        lib.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
        _x11 = lib
    return _x11


def _add_protocol(gdkwin):
    """Append _NET_WM_CONTEXT_HELP to WM_PROTOCOLS (GDK has set its own ones at realize)."""
    try:
        from gi.repository import GdkX11
    except Exception:
        return False
    if not isinstance(gdkwin, GdkX11.X11Window):
        return False                     # Wayland etc.: no caption button, nothing to do
    xid = gdkwin.get_xid()
    disp = gdkwin.get_display()
    disp.sync()                          # GDK's own XSetWMProtocols must land first
    x = _xlib()
    dpy = x.XOpenDisplay(disp.get_name().encode())
    if not dpy:
        return False
    try:
        atom = x.XInternAtom(dpy, b"_NET_WM_CONTEXT_HELP", 0)
        p = ctypes.POINTER(ctypes.c_ulong)()
        n = ctypes.c_int(0)
        cur = []
        if x.XGetWMProtocols(dpy, xid, ctypes.byref(p), ctypes.byref(n)) and p:
            cur = [p[i] for i in range(n.value)]
            x.XFree(p)
        if atom not in cur:
            cur.append(atom)
            arr = (ctypes.c_ulong * len(cur))(*cur)
            x.XSetWMProtocols(dpy, xid, arr, len(cur))
        x.XSync(dpy, 0)
    finally:
        x.XCloseDisplay(dpy)
    return True


def set_help(widget, text):
    """Give a widget its "What's This?" text (else its tooltip, else its ancestors' are used)."""
    widget._paneless_help = text


def set_topics(win, topics):
    """Original texts of Win2K's common dialogs: {topic name: widget or list of widgets}."""
    for name, ws in topics.items():
        t = paneless_whatsthis.topic(name) if hasattr(paneless_whatsthis, 'topic') else None
        for w in (ws if isinstance(ws, (list, tuple)) else [ws]) if t else ():
            set_help(w, t)


def _help_for(widget, pos=None):
    """set_help() text, else the original Win2K text, else a tooltip. May return
    paneless_whatsthis.NO_HELP (Win2K maps the control to "no help": no popup) or [text, image...].
    pos: click point in widget coordinates (list/tree items have their own Win2K text)."""
    w = widget
    while w is not None:
        t = getattr(w, "_paneless_help", None)
        if t:
            return t
        if isinstance(w, Gtk.Window):
            break
        w = w.get_parent()
    if paneless_whatsthis:
        try:
            t = paneless_whatsthis.lookup(widget, pos)
        except TypeError:                # older paneless_whatsthis without item support
            t = paneless_whatsthis.lookup(widget)
        if t is not None:
            return t
    w = widget
    while w is not None:
        t = w.get_tooltip_text() if w.get_has_tooltip() else None
        if t:
            return t
        if isinstance(w, Gtk.Window):
            break
        w = w.get_parent()
    return None


def _widget_at(win, x, y):
    """Deepest visible, mapped child of toplevel win at window coords (x, y)."""
    best = win
    stack = [win]
    while stack:
        w = stack.pop()
        if not isinstance(w, Gtk.Container):
            continue
        kids = []
        w.forall(kids.append)            # forall: includes internal children (notebook tabs...)
        for c in kids:
            if not c.get_mapped() or not c.get_visible():
                continue
            r = c.translate_coordinates(win, 0, 0)
            if not r:
                continue
            a = c.get_allocation()
            cx, cy = r[0], r[1]
            if cx <= x < cx + a.width and cy <= y < cy + a.height:
                best = c
                stack.append(c)
    return best


class _Popup(Gtk.Window):
    """Win2K WinHelp context popup (measured on Microsoft's Win2K Mouse Properties capture):
    #ffffe1 box, 1px black border + 1px #c0c0c0 inner line, text inset 18/8/9/8 px, and a 6px
    50% checkerboard shadow right and bottom, offset 6px: drawn over a copy of the
    screen below, so the desktop shows through exactly like Win2K's dithered shadow. Never as holes in the window shape:
    X hands more than 256 pieces to the display driver one by one, each waits for a refresh, and the whole screen,
    mouse and keyboard stood still for 15 seconds (seen in a virtual machine at 2x).
    Colour: #ffffe1 (COLOR_INFOBK) is right, not white: the MS Win2K capture is a 23-level greyscale GIF
    (#ffffe1 and white both quantize to 255), while the Sams Win2K book scan (whatsthis2/refs) shows the popup
    at 241 next to a white field at 254, which is #ffffe1 run through the same greyscale conversion."""
    SH = 6                               # shadow size and offset
    PAD = (18, 5, 9, 7)                  # left, top, right, bottom inside the 2px border (top/bottom
                                         # re-measured with 15 px lines on the 2-line Mouse capture: box 44 px)
    WRAP = 245                           # max text width: Win2K wraps "...moves on | your screen." (refs: 232 <= w < 256)
    PARA = 5                             # WinHelp popup paragraphs are \\sb75 (75 twips = 5 px) apart

    def __init__(self, parent, text):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_transient_for(parent)
        self.set_app_paintable(True)
        images = []
        if isinstance(text, (list, tuple)):          # [text, bitmap...]: WinHelp {bmc} inline bitmaps
            text, images = text[0], list(text[1:])
        # one Pango layout per WinHelp paragraph (\\par), stacked PARA px apart (Pango has no space-before)
        self.paras = []                              # (layout, [(byte index, pixbuf)], y)
        images = list(images)
        y = 0
        for para in text.split("\n"):
            lay = self.create_pango_layout(para)
            lay.set_font_description(Pango.FontDescription("Tahoma 8"))
            lay.set_wrap(Pango.WrapMode.WORD)
            lay.set_width(self.WRAP * Pango.SCALE)
            inline = []
            attrs = Pango.AttrList()
            # WinHelp popup topics use exact line spacing \\sl-235; Win2K's capture shows a 15 px line pitch
            attrs.insert(Pango.attr_line_height_new_absolute(15 * Pango.SCALE))
            b = para.encode()
            for i in [i for i in range(len(b)) if b[i:i + 3] == "\ufffc".encode()]:
                name = images.pop(0) if images else None
                pb = paneless_whatsthis.image(name) if (name and paneless_whatsthis) else None
                if pb is None:
                    continue
                r = Pango.Rectangle()
                r.x, r.y = 0, -pb.get_height() * Pango.SCALE
                r.width, r.height = pb.get_width() * Pango.SCALE, pb.get_height() * Pango.SCALE
                a = Pango.attr_shape_new(r, r)
                a.start_index, a.end_index = i, i + 3
                attrs.insert(a)
                inline.append((i, pb))
            lay.set_attributes(attrs)
            self.paras.append((lay, inline, y))
            y += lay.get_pixel_size()[1] + self.PARA
        self.layout = self.paras[0][0]
        tw = max(lay.get_pixel_size()[0] for lay, _, _ in self.paras)
        th = y - self.PARA
        l, t, r, b = self.PAD
        self.bw, self.bh = 2 + l + tw + r + 2, 2 + t + th + b + 2
        self.set_size_request(self.bw + self.SH, self.bh + self.SH)
        self.below = None
        self.connect("draw", self._draw)
        self.connect("realize", self._copy_below)

    def _shadow_px(self):
        sh, bw, bh = self.SH, self.bw, self.bh
        for y in range(sh, bh + sh):           # right strip
            for x in range(bw, bw + sh):
                if (x + y) % 2 == 0:
                    yield x, y
        for y in range(bh, bh + sh):           # bottom strip
            for x in range(sh, bw):
                if (x + y) % 2 == 0:
                    yield x, y

    def _copy_below(self, w):
        x, y = w.get_position()
        self.below = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), x, y, self.bw + self.SH, self.bh + self.SH)

    def _draw(self, w, cr):
        bw, bh = self.bw, self.bh
        if self.below:
            import cairo
            cr.save()
            cr.scale((bw + self.SH) / self.below.get_width(), (bh + self.SH) / self.below.get_height())
            Gdk.cairo_set_source_pixbuf(cr, self.below, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
            cr.restore()
        cr.set_source_rgb(0, 0, 0)
        for x, y in self._shadow_px():
            cr.rectangle(x, y, 1, 1)
        cr.rectangle(0, 0, bw, bh)
        cr.fill()
        cr.rectangle(1, 1, bw - 2, bh - 2)
        cr.set_source_rgb(0xc0 / 255, 0xc0 / 255, 0xc0 / 255)
        cr.fill()
        cr.rectangle(2, 2, bw - 4, bh - 4)
        cr.set_source_rgb(1, 1, 0xe1 / 255)
        cr.fill()
        cr.set_source_rgb(0, 0, 0)
        for lay, inline, py in self.paras:
            cr.move_to(2 + self.PAD[0], 2 + self.PAD[1] + py)
            PangoCairo.show_layout(cr, lay)
            for i, pb in inline:                    # bitmaps at 1:1, pixel-doubled (crisp) at 2x
                import cairo
                pos = lay.index_to_pos(i)
                base = lay.get_iter()
                for _ in range(lay.index_to_line_x(i, False)[0]):
                    base.next_line()
                x = 2 + self.PAD[0] + pos.x // Pango.SCALE
                y = 2 + self.PAD[1] + py + base.get_baseline() // Pango.SCALE - pb.get_height()
                cr.save()
                Gdk.cairo_set_source_pixbuf(cr, pb, x, y)
                cr.get_source().set_filter(cairo.FILTER_NEAREST)
                cr.rectangle(x, y, pb.get_width(), pb.get_height())
                cr.fill()
                cr.restore()
        return True


class _WhatsThis:
    def __init__(self, win):
        self.win = win
        self.active = False
        self.popup = None
        self.seat = None

    def start(self, *_):
        if self.active or not self.win.get_mapped():
            return
        gw = self.win.get_window()
        disp = gw.get_display()
        self.seat = disp.get_default_seat()
        cur = Gdk.Cursor.new_from_name(disp, "help") or Gdk.Cursor.new_for_display(disp, Gdk.CursorType.QUESTION_ARROW)
        st = self.seat.grab(gw, Gdk.SeatCapabilities.ALL_POINTING | Gdk.SeatCapabilities.KEYBOARD,
                            False, cur, None, None, None)   # owner_events off: every click comes to us
        _dbg("grab", st)
        if st != Gdk.GrabStatus.SUCCESS:
            # marco may not have released its frame grab yet: retry once shortly
            GLib.timeout_add(60, lambda: (self.start(), False)[1])
            return
        self.active = True
        # "event" runs before the per-type signals, so the dialog's own Esc/click handlers
        # never see what belongs to What's This? mode
        self.hid = [self.win.connect("event", self._event),
                    self.win.connect("grab-broken-event", lambda *a: self.stop())]
        self.win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)

    def stop(self):
        if not self.active:
            return
        self.active = False
        for h in self.hid:
            self.win.disconnect(h)
        if self.seat:
            self.seat.ungrab()

    def _event(self, w, ev):
        t = ev.get_event_type()
        if t == Gdk.EventType.BUTTON_PRESS:
            return self._press(w, ev)
        if t == Gdk.EventType.KEY_PRESS:
            if ev.keyval == Gdk.KEY_Escape:
                self.stop()
            return True
        if t in (Gdk.EventType.BUTTON_RELEASE, Gdk.EventType.KEY_RELEASE,
                 Gdk.EventType._2BUTTON_PRESS, Gdk.EventType._3BUTTON_PRESS):
            return True
        return False

    def _press(self, w, ev):
        self.stop()
        if ev.window is None:
            return True
        # coords via root, so they are right whatever GdkWindow reported the click
        rx, ry = ev.get_root_coords()[-2:]
        ox, oy = self.win.get_window().get_origin()[-2:]
        x, y = int(rx - ox), int(ry - oy)
        a = self.win.get_allocation()
        if not (0 <= x < a.width and 0 <= y < a.height):
            return True                  # click outside: just leave the mode (Win2K)
        target = _widget_at(self.win, x, y)
        r = self.win.translate_coordinates(target, x, y)
        text = _help_for(target, (r[0], r[1]) if r else None)
        if paneless_whatsthis and text is paneless_whatsthis.NO_HELP:
            _dbg("no help for", target)
            return True                  # Win2K: control mapped to NO_HELP -> no popup at all
        self.show_popup(text or NO_TOPIC, int(rx), int(ry))
        return True

    def help_focus(self):
        """F1: the What's This? text of the focused control, under that control."""
        target = self.win.get_focus() or self.win
        text = _help_for(target)
        if paneless_whatsthis and text is paneless_whatsthis.NO_HELP:
            return
        a = target.get_allocation()
        r = target.translate_coordinates(self.win, a.width // 2, a.height)
        o = self.win.get_window().get_origin()
        x, y = r if r else (a.width // 2, a.height)
        self.show_popup(text or NO_TOPIC, o[-2] + x, o[-1] + y)

    def show_popup(self, text, rx, ry):
        p = _Popup(self.win, text)
        self.popup = p
        w, h = p.bw + p.SH, p.bh + p.SH
        mon = self.win.get_display().get_monitor_at_point(rx, ry).get_workarea()
        # Win2K (MS Mouse > Motion capture, Sams Win2K book fig. 5.3): centred on the pointer with its
        # top edge just below the click point; above it only if there is no room below
        x = min(max(rx - w // 2, mon.x), mon.x + mon.width - w)
        y = ry + 4
        if y + h > mon.y + mon.height:
            y = ry - 4 - h
        p.move(x, y)
        p.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.STRUCTURE_MASK)

        def grab(*_):                    # once it is on the screen: earlier, the X server gives us the keys but not the clicks
            seat = p.get_display().get_default_seat()
            if seat.grab(p.get_window(), Gdk.SeatCapabilities.ALL_POINTING | Gdk.SeatCapabilities.KEYBOARD,
                         False, None, None, None, None) == Gdk.GrabStatus.SUCCESS:
                p._seat = seat
            return False
        p.connect('map-event', grab)
        p.show()
        p.grab_add()                     # over a modal dialog GTK would hand our click and key to the dialog: the box could never be closed

        def close(*_):
            s = getattr(p, "_seat", None)
            if s:
                s.ungrab()
            p._seat = None
            p.grab_remove()
            p.destroy()
            if self.popup is p:
                self.popup = None
            return True
        p.connect("button-press-event", close)
        p.connect("key-press-event", close)
        p.connect("grab-broken-event", close)


def _prop_notify(win, ev, wt):
    _dbg("property", ev.atom.name(), ev.state)
    if ev.atom.name() == _PROP and ev.state == Gdk.PropertyState.NEW_VALUE:
        GLib.idle_add(lambda: (wt.start(), False)[1])
    return False


def enable(win):
    """Show Win2K's "?" caption button on this Gtk.Window and handle What's This? mode."""
    if getattr(win, "_paneless_helpbtn", None):
        return win._paneless_helpbtn
    wt = _WhatsThis(win)
    win._paneless_helpbtn = wt
    win.add_events(Gdk.EventMask.PROPERTY_CHANGE_MASK)
    win.connect("property-notify-event", _prop_notify, wt)

    def on_key(w, ev):
        if ev.keyval == Gdk.KEY_F1 and ev.state & Gdk.ModifierType.SHIFT_MASK and not wt.active:
            GLib.idle_add(lambda: (wt.start(), False)[1])
            return True
        if ev.keyval == Gdk.KEY_F1 and not ev.state & Gtk.accelerator_get_default_mod_mask() and not wt.active:
            wt.help_focus()              # Win2K: F1 explains the control that has the focus
            return True
        return False
    win.connect("key-press-event", on_key)

    def on_realize(w):
        gw = w.get_window()
        gw.set_events(gw.get_events() | Gdk.EventMask.PROPERTY_CHANGE_MASK)
        try:
            _add_protocol(gw)
        except Exception:
            pass                         # never break the dialog over a missing "?"
    if win.get_realized():
        on_realize(win)
    else:
        win.connect("realize", on_realize)
    return wt
