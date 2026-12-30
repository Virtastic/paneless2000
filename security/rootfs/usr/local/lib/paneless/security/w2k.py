"""Shared Windows 2000 drawing/layout kit for the PANELESS security UI
(Windows Security, Change Password, Task Manager message boxes, lock screens).

Everything is placed in Win2K logical pixels (96 dpi, Tahoma 8 = MS Shell Dlg 2) measured
from real Windows 2000 captures. GDK's integer window scale doubles it on HiDPI panels;
bitmap art is loaded at 1x or 2x accordingly.
"""
import os
import re

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

DATA = os.environ.get("PANELESS_SECURITY_DATA", "/usr/share/paneless/security")


from paneless_scheme import color  # noqa: E402


def rgb(r, g, b):
    return (r / 255, g / 255, b / 255)


# the colours of the scheme in use (Display Properties > Appearance); at the logon box always Windows Standard
FACE = color("ButtonFace")
WHITE = color("ButtonHilight")
LIGHT = color("ButtonLight")
SHADOW = color("ButtonShadow")
DKSHADOW = color("ButtonDkShadow")
BLACK = rgb(0, 0, 0)
INK = color("ButtonText")
SELECT = color("Hilight")
CAPTION_A = color("ActiveTitle")
CAPTION_B = color("GradientActiveTitle")
GRAY_TEXT = color("GrayText")
DESKTOP = rgb(58, 110, 165)     # Win2K Professional default (also the Winlogon desktop)

CSS = b"""
.paneless-sec button { min-height: 0; min-width: 0; padding: 0; margin: 0; }
.paneless-sec button label { padding: 0 0 1px 0; margin: 0; }
.paneless-sec button.w2k-low { margin-bottom: 1px; }
.paneless-sec button.w2k-low label { padding-bottom: 2px; }
.paneless-sec entry { min-height: 0; padding-top: 0; padding-bottom: 0; }
.paneless-sec menubar { padding: 0; min-height: 0; }
.paneless-sec menubar > menuitem { padding-top: 2px; padding-bottom: 4px; min-height: 0; }
.paneless-sec treeview.view header button { padding: 1px 2px 1px 5px; min-height: 0; margin: 0; }
/* Win2K: the first process stands 2 px below the headings */
.paneless-sec treeview.view.w2k-line header button:last-child { border: none; border-image: none; box-shadow: none; background-image: none; background-color: #ffffff; padding: 0; }
.paneless-sec treeview.view.w2k-gap header { background-color: #ffffff; }
.paneless-sec treeview.view.w2k-gap header button { margin-bottom: 2px; }
.paneless-sec treeview { -GtkTreeView-vertical-separator: 0; -GtkTreeView-horizontal-separator: 0; -GtkWidget-focus-line-width: 0; -GtkTreeView-expander-size: 8; }
"""
_css_done = False


def install_css():
    global _css_done
    if _css_done:
        return
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done = True


# ------------------------------------------------------------------ assets
_surf_cache = {}


def surface(name, scale=1):
    """Load DATA/<name>-<scale>x.png (or <name>.png) as a cairo surface with device scale."""
    key = (name, scale)
    if key in _surf_cache:
        return _surf_cache[key]
    cands = [(f"{name}-{scale}x.png", scale), (f"{name}-1x.png", 1), (f"{name}.png", 1)]
    s = None
    for fn, k in cands:
        path = os.path.join(DATA, fn)
        if os.path.exists(path):
            s = cairo.ImageSurface.create_from_png(path)
            s.set_device_scale(k, k)
            break
    _surf_cache[key] = s
    return s


def icon_surface(widget, names, size, file_name=None):
    """Return a cairo surface for an icon: an exact Win2K PNG from DATA if given, else theme."""
    scale = max(1, widget.get_scale_factor()) if widget is not None else 1
    if file_name:
        for k in ([2, 1] if scale >= 2 else [1]):
            p = os.path.join(DATA, f"{file_name}-{size * k}.png")
            if os.path.exists(p):
                s = cairo.ImageSurface.create_from_png(p)
                s.set_device_scale(k, k)
                return s
        p = os.path.join(DATA, f"{file_name}-{size}.png")
    theme = Gtk.IconTheme.get_default()
    for n in ([names] if isinstance(names, str) else names):
        try:
            pb = theme.load_icon_for_scale(n, size, scale, Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            pb = None
        if pb is not None:
            return Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
    return None


def pixbuf(file_name, size):
    p = os.path.join(DATA, f"{file_name}-{size}.png")
    try:
        return GdkPixbuf.Pixbuf.new_from_file(p)
    except GLib.Error:
        return None


# ------------------------------------------------------------------ text
def font(bold=False):
    return Pango.FontDescription("Tahoma Bold 8" if bold else "Tahoma 8")


def mnemonic_markup(s, show=True):
    """'Loc&k Computer' -> Pango markup with the mnemonic underlined ('&&' = literal &)."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "&" and i + 1 < len(s):
            nxt = s[i + 1]
            if nxt == "&":
                out.append("&amp;")
            else:
                t = GLib.markup_escape_text(nxt)
                out.append(f"<u>{t}</u>" if show else t)
            i += 2
            continue
        out.append(GLib.markup_escape_text(c))
        i += 1
    return "".join(out)


def layout(widget, s, bold=False, width=None, mnemonic=False, show_mnemonic=True):
    lay = widget.create_pango_layout(None)
    lay.set_font_description(font(bold))
    if width:
        lay.set_width(int(width * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD)
    if mnemonic:
        lay.set_markup(mnemonic_markup(s, show_mnemonic), -1)
    else:
        lay.set_text(s, -1)
    return lay


def text(cr, widget, x, y, s, bold=False, color=INK, width=None, mnemonic=False,
         show_mnemonic=True, align=None):
    """Draw text with its line box top-left at (x, y) (= Win32 DrawText rect top)."""
    lay = layout(widget, s, bold, width, mnemonic, show_mnemonic)
    if align == "center" and width:
        lay.set_alignment(Pango.Alignment.CENTER)
    elif align == "right" and width:
        lay.set_alignment(Pango.Alignment.RIGHT)
    cr.set_source_rgb(*color)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    w, h = lay.get_pixel_size()
    return w, h


def text_size(widget, s, bold=False, width=None):
    return layout(widget, s, bold, width).get_pixel_size()


# ------------------------------------------------------------------ 3D edges
def fill(cr, x, y, w, h, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y, w, h)
    cr.fill()


def hline(cr, x, y, w, c):
    fill(cr, x, y, w, 1, c)


def vline(cr, x, y, h, c):
    fill(cr, x, y, 1, h, c)


def frame(cr, x, y, w, h, tl, br):
    hline(cr, x, y, w - 1, tl)
    vline(cr, x, y, h - 1, tl)
    hline(cr, x, y + h - 1, w, br)
    vline(cr, x + w - 1, y, h, br)


def sunken(cr, x, y, w, h):
    """WS_EX_CLIENTEDGE (list views, entries, meters)."""
    frame(cr, x, y, w, h, SHADOW, WHITE)
    frame(cr, x + 1, y + 1, w - 2, h - 2, DKSHADOW, LIGHT)


def raised(cr, x, y, w, h):
    frame(cr, x, y, w, h, LIGHT, DKSHADOW)
    frame(cr, x + 1, y + 1, w - 2, h - 2, WHITE, SHADOW)


def thin_sunken(cr, x, y, w, h):
    """Status bar panes / static frames (BDR_SUNKENOUTER)."""
    frame(cr, x, y, w, h, SHADOW, WHITE)


def etched_rect(cr, x, y, w, h):
    frame(cr, x + 1, y + 1, w - 1, h - 1, WHITE, WHITE)
    fill(cr, x + w - 1, y, 1, 1, WHITE)                     # the white line runs on round both corners, the grey one lies on top
    fill(cr, x, y + h - 1, 1, 1, WHITE)
    frame(cr, x, y, w - 1, h - 1, SHADOW, SHADOW)


def groupbox(cr, widget, x, y, w, h, label, bg=FACE):
    """BS_GROUPBOX: etched frame whose top line runs through the middle of the caption."""
    lay = layout(widget, label, mnemonic="&" in label)
    tw, th = lay.get_pixel_size()
    top = y + th // 2
    etched_rect(cr, x, top, w, h - (top - y))
    fill(cr, x + 7, y, tw + 4, th, bg)                      # measured: real captions start 9 px from the frame
    cr.set_source_rgb(*BLACK)
    cr.move_to(x + 9, y)
    PangoCairo.show_layout(cr, lay)


def caption(cr, widget, x, y, w, title, active=True, icon=None, close=False):
    """Win2K gradient caption bar (used where no window manager draws one: the greeter). With a close button the gradient ends before it."""
    h = 18
    a, b = (CAPTION_A, CAPTION_B) if active else (rgb(128, 128, 128), rgb(192, 192, 192))
    g = cairo.LinearGradient(x, 0, x + w - (20 if close else 0), 0)
    g.add_color_stop_rgb(0, *a)
    g.add_color_stop_rgb(1, *b)
    cr.set_source(g)
    cr.rectangle(x, y, w, h)
    cr.fill()
    tx = x + 2
    if icon is not None:
        cr.set_source_surface(icon, x + 2, y + 1)
        cr.paint()
        tx = x + 21
    text(cr, widget, tx, y + 2, title, bold=True, color=WHITE if active else rgb(212, 208, 200))


def window_frame(cr, w, h):
    """Non-resizable dialog frame (3 px): the outer part of a Win2K dialog window."""
    frame(cr, 0, 0, w, h, LIGHT, DKSHADOW)
    frame(cr, 1, 1, w - 2, h - 2, WHITE, SHADOW)
    fill(cr, 2, 2, w - 4, h - 4, FACE)


def caption_button(cr, x, y, kind="close"):
    """16x14 caption button (close)."""
    raised(cr, x, y, 16, 14)
    fill(cr, x + 2, y + 2, 12, 10, FACE)
    for dx, colour in {"close": ((0, BLACK),), "grey": ((1, WHITE), (0, SHADOW))}.get(kind, ()):
        cr.set_source_rgb(*colour)
        for i in range(7):                      # 8 x 7, as in the real Logon Message
            k = min(i, 6 - i)
            cr.rectangle(x + 4 + k + dx, y + 3 + i + dx, 2, 1)
            cr.rectangle(x + 10 - k + dx, y + 3 + i + dx, 2, 1)
        cr.fill()


def banner(cr, widget, x=0, y=0, stripe=True, offset=0, width=411):
    """msgina banner (411x72) + the 5 px stripe under it. Dialogs wider than the bitmap
    (Windows Security is 416 px) continue its white background and tile the stripe."""
    scale = max(1, widget.get_scale_factor())
    b = surface("banner-small", scale)
    if width > 411:
        fill(cr, x + 411, y, width - 411, 72, rgb(252, 252, 250))
    if b is not None:
        cr.set_source_surface(b, x, y)
        cr.paint()
    else:
        fill(cr, x, y, 411, 72, rgb(255, 255, 255))
    if stripe:
        s = surface("stripe", scale)
        if s is not None:
            cr.save()
            cr.rectangle(x, y + 72, width, 5)
            cr.clip()
            sw = s.get_width() / s.get_device_scale()[0]
            ox = -(offset % sw) if offset else 0
            while ox < width:
                cr.set_source_surface(s, x + ox, y + 72)
                cr.paint()
                ox += sw
            cr.restore()
        else:
            fill(cr, x, y + 72, width, 5, SELECT)
    return 77


# ------------------------------------------------------------------ dialogs
class FixedDialog(Gtk.Window):
    """A fixed-size Win2K dialog: the client area is a Gtk.Fixed in Win2K pixels whose
    background (face colour, banner, static text, group boxes) is painted by `paint` ops,
    with real (PANELESS-themed) GTK buttons and entries placed on top.

    The window manager (marco) draws caption + frame, so the client area is exactly
    what a Win2K dialog template would describe."""

    def __init__(self, title, w, h, icon_name=None, icon_file=None, parent=None, modal=False,
                 winlogon=False):
        super().__init__(title=title)
        # winlogon=True: msgina dialogs (Windows Security, Change Password) have no system
        # menu: no caption icon and no Close button, only the title text.
        self.winlogon = winlogon
        self.chrome_close = False
        install_css()
        self.get_style_context().add_class("paneless-sec")
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT if parent else Gtk.WindowPosition.CENTER)
        if parent is not None:
            self.set_transient_for(parent)
        self.set_modal(modal)
        if winlogon:
            # The WM theme (marco Redmond97) always reserves a system-menu slot and draws a
            # 16 px caption, so msgina dialogs draw their own exact 3 px frame + 18 px caption
            # (title only, no icon, no buttons) and are moved by dragging the caption.
            self.set_deletable(False)
            self.set_decorated(False)
            self.set_skip_taskbar_hint(True)
            self.connect("delete-event", lambda *_: True)
            self.connect("notify::is-active", lambda *_: self.queue_draw())
        elif icon_file:
            pb = pixbuf(icon_file, 16)
            if pb is not None:
                self.set_icon(pb)
        elif icon_name:
            self.set_icon_name(icon_name)
        self.cw, self.ch = w, h
        self.fixed = Gtk.Fixed()
        self.fixed.set_size_request(w, h)
        self.fixed.set_has_window(False)
        self.fixed.connect("draw", self._draw)
        if winlogon:
            self.chrome = Gtk.EventBox()
            self.chrome.set_visible_window(True)
            self.chrome.set_app_paintable(True)
            self.chrome.connect("draw", self._draw_chrome)
            self.chrome.connect("button-press-event", self._chrome_press)
            inner = Gtk.Fixed()
            inner.put(self.fixed, 3, 22)
            inner.set_size_request(w + 6, h + 25)
            self.chrome.add(inner)
            self.add(self.chrome)
        else:
            self.add(self.fixed)
        self.ops = []
        self.show_mnemonics = True
        self.buttons = []
        self.cancel_cb = None
        self.connect("key-press-event", self._key)
        self.connect("realize", self._realized)

    def _realized(self, *_):
        # Win2K dialogs: caption has only the Close button (no minimize/maximize)
        gw = self.get_window()
        if gw is None or self.winlogon:
            return
        gw.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)

    def _draw_chrome(self, w, cr):
        W, H = self.cw + 6, self.ch + 25
        window_frame(cr, W, H)
        caption(cr, w, 3, 3, W - 6, self.get_title(), active=self.is_active(), close=self.chrome_close)
        fill(cr, 3, 21, W - 6, 1, FACE)
        if self.chrome_close:
            caption_button(cr, W - 21, 5, "close" if self.cancel_cb else "grey")
        return False

    def _chrome_press(self, _w, ev):
        W = self.cw + 6
        if self.chrome_close and ev.button == 1 and W - 21 <= ev.x < W - 5 and 5 <= ev.y < 19:
            if self.cancel_cb:
                self.cancel_cb()
            return True
        if ev.button == 1 and 3 <= ev.y < 21:
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
            return True
        return False

    def resize_client(self, w, h):
        self.cw, self.ch = w, h
        self.fixed.set_size_request(w, h)
        if self.winlogon:
            self.fixed.get_parent().set_size_request(w + 6, h + 25)
            w, h = w + 6, h + 25
        self.resize(w, h)
        self.fixed.queue_draw()

    # painting
    def _draw(self, widget, cr):
        fill(cr, 0, 0, self.cw, self.ch, FACE)
        for op in self.ops:
            op(cr, widget)
        return False

    def paint(self, fn):
        self.ops.append(fn)
        return fn

    def label(self, s, x, y, width=None, bold=False, mnemonic=False, color=INK):
        self._said = getattr(self, "_said", []) + [(x, y, s)]
        def op(cr, w):
            text(cr, w, x, y, s if not callable(s) else s(), bold=bold, width=width,
                 mnemonic=mnemonic, show_mnemonic=self.show_mnemonics, color=color)
        return self.paint(op)

    def group(self, x, y, w, h, s):
        return self.paint(lambda cr, wd: groupbox(cr, wd, x, y, w, h, s))

    def banner(self):
        return self.paint(lambda cr, w: banner(cr, w, 0, 0, width=self.cw))

    # controls
    def button(self, s, x, y, cb, w=75, h=23, default=False):
        b = Gtk.Button.new_with_mnemonic(s)
        b.set_size_request(w, h)
        b.set_can_default(True)
        b.connect("clicked", lambda *_: cb())
        self.fixed.put(b, x, y)
        self.buttons.append(b)
        if default:
            b.set_receives_default(True)
            self.set_default(b)
            b.grab_default()
        return b

    def entry(self, x, y, w, h=21, password=False, text_=""):
        e = Gtk.Entry()
        e.set_size_request(w, h)
        e.set_has_frame(True)
        if password:
            e.set_visibility(False)
            e.set_invisible_char("*")
        e.set_text(text_)
        e.set_activates_default(True)
        self.fixed.put(e, x, y)
        by = next((s for lx, ly, s in reversed(getattr(self, "_said", [])) if lx < x and abs(ly - y) < 10 and isinstance(s, str)), "")
        if by and e.get_accessible() is not None:                  # the painted text in front of it, never what is typed
            e.get_accessible().set_name(by.replace("&", "").replace("_", "").rstrip(":"))
        return e

    def combo(self, x, y, w, items, active=0):
        c = Gtk.ComboBoxText()
        for it in items:
            c.append_text(it)
        c.set_active(active)
        c.set_size_request(w, 21)
        self.fixed.put(c, x, y)
        return c

    def _key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape and self.cancel_cb:
            self.cancel_cb()
            return True
        return False

    def present_keyboard(self):
        """Opened from the keyboard (Ctrl+Alt+Del): Win2K shows focus rectangle + mnemonics."""
        self.show_all()
        self.set_focus_visible(True)
        self.set_mnemonics_visible(True)
        self.present()


def message_box(parent, title, msg, icon="warning", buttons=("OK",), default=0, on_done=None,
                text_width=None, winlogon=False):
    """Win32 MessageBox. On the desktop it is a GtkMessageDialog, laid out by libpaneless-msgbox.so like every other one. Boxes that belong
    to a Winlogon dialog (no window manager's frame there) and dialogs of a fixed width (End Program) are painted here with user32's
    measures: icon at (11,11), text at x=62 (no icon: 15), buttons 75x23 with 6 px gaps, 11 px below them.
    Calls on_done(index) (Escape/close = last button for multi-button boxes)."""
    if not (text_width or winlogon or getattr(parent, "winlogon", False)):
        kind = {"warning": "WARNING", "error": "ERROR", "info": "INFO", "question": "QUESTION"}.get(icon, "OTHER")
        d = Gtk.MessageDialog(transient_for=parent, modal=parent is not None, text=msg, message_type=getattr(Gtk.MessageType, kind))
        d.set_title(title or "")
        d.set_position(Gtk.WindowPosition.CENTER_ON_PARENT if parent is not None else Gtk.WindowPosition.CENTER)
        d.set_skip_taskbar_hint(parent is not None)
        d.set_keep_above(True)
        if len(buttons) > 1:
            d.get_style_context().add_class("paneless-no-letter-keys")
        for i, b in reversed(list(enumerate(buttons))):          # GTK's order: the module turns it round
            d.add_button(b, i)

        def answer(d, r):
            d.destroy()
            if on_done:
                on_done(r if 0 <= r < len(buttons) else len(buttons) - 1)
        d.set_default_response(default)
        d.connect("response", answer)
        d.show_all()
        d.get_widget_for_response(default).grab_focus()
        d.present()
        return d
    icons = {"warning": ["dialog-warning"], "error": ["dialog-error"],
             "info": ["dialog-information"], "question": ["dialog-question"], None: None}
    probe = Gtk.Label()
    display = Gdk.Display.get_default()
    screen = (display.get_primary_monitor() or display.get_monitor(0)).get_workarea()
    tw_max = text_width or (screen.width * 5 + 4) // 8 - 6 - (47 if icon else 0) - 22        # user32: 5/8 of the screen
    tw, th = text_size(probe, msg)
    wrap = tw > tw_max                           # a wrapped text can be a little narrower than tw_max
    if wrap:
        tw, th = text_size(probe, msg, width=tw_max)
    tx = 62 if icon else 15
    nb = len(buttons)
    bw = nb * 75 + (nb - 1) * 6
    cw = max(tx + tw + 7 + (4 if wrap else 0), bw + 22)
    ch = 62 + max(th, 32 if icon else 0)
    by = ch - 34
    # Message boxes owned by a Winlogon (msgina) dialog: guidebookgallery "Logon Message"
    # shows no caption icon but a Close button, so they use the self-drawn chrome + close box.
    wl = winlogon or bool(getattr(parent, "winlogon", False))
    d = FixedDialog(title, cw, ch, parent=parent, modal=parent is not None, winlogon=wl)
    d.chrome_close = wl
    d.set_skip_taskbar_hint(parent is not None)
    d.set_keep_above(True)
    if icon:
        names = icons.get(icon)

        def paint_icon(cr, w, names=names):
            s = icon_surface(w, names, 32)
            if s is not None:
                cr.set_source_surface(s, 11, 11)
                cr.paint()
        d.paint(paint_icon)
    ty = 11 + (max(0, (32 - th) // 2) if icon else 0)
    d.label(msg, tx, ty, width=tw_max if wrap else None)
    result = {"i": len(buttons) - 1 if nb > 1 else 0}

    def finish(i):
        result["i"] = i
        d.destroy()

    x0 = (cw - bw) // 2
    for i, b in enumerate(buttons):
        btn = d.button(b, x0 + i * 81, by, (lambda i=i: finish(i)), default=(i == default))
        if i == default:
            btn.grab_focus()
    if [strip_mnemonic(b).replace("_", "") for b in buttons] != ["Yes", "No"]:       # such a box waits for one of its two answers, its X is grey
        d.cancel_cb = lambda: finish(len(buttons) - 1 if nb > 1 else 0)
    d.connect("destroy", lambda *_: on_done and on_done(result["i"]))
    d.connect("delete-event", lambda *_: (finish(result["i"]), True)[1])
    d.present_keyboard()
    return d


def us_datetime(t):
    """Win2K (English, US) short date + long time: 5/22/2001 1:10:59 PM."""
    h = t.hour % 12 or 12
    return f"{t.month}/{t.day}/{t.year} {h}:{t.minute:02d}:{t.second:02d} {'AM' if t.hour < 12 else 'PM'}"


def computer_name():
    import socket
    return socket.gethostname().split(".")[0].upper()[:15]


def domain_and_name(user):
    """KESTREL\\ann -> ("KESTREL", "ann"), test -> (this computer, "test"): a user of this computer has no backslash in the name"""
    dom, back, name = user.rpartition("\\")
    return (dom, name) if back else (computer_name(), user)


def full_name(user):
    import pwd
    try:
        g = pwd.getpwnam(user).pw_gecos.split(",")[0].strip()
    except KeyError:
        return ""
    return g if g and g != user else ""


def strip_mnemonic(s):
    return re.sub(r"&(.)", r"\1", s)
