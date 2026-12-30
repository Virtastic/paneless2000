#!/usr/bin/env python3
"""PANELESS: the Windows 2000 GUI-mode Setup "Welcome" page, shown before the real installer.

Full-screen Setup background (the 16-colour dithered teal of GUI-mode Setup with the
yellow/cyan/blue frame lines) and the "Windows 2000 Professional Setup" Wizard97 window
with "Welcome to the Windows 2000 Setup Wizard". Everything is drawn with cairo at the
display's native resolution: dithers are 1 logical pixel per cell, so at 2x every cell is
2x2 device pixels, exactly like a 640x480 VGA screen scaled up; text and logos are vector.

Geometry/colours are measured from guidebookgallery.org's Win2K Pro "Completing the
Windows 2000 Setup Wizard" and "Installing Components" captures (installer/refs/).

Exit codes (read by paneless-setup): 0 = Next (start the installer), 10 = cancelled
(close box / Esc), anything else = failure (the caller starts the installer anyway).
Test hooks: PANELESS_SETUP_SCREENSHOT=<png> renders one frame to a file and exits;
PANELESS_SETUP_SIZE=WxH and PANELESS_SETUP_SCALE=N fake the screen for that render.
"""
import os
import sys

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402

SHARE = os.environ.get("PANELESS_SETUP_SHARE", "/usr/share/paneless/installer")

# VGA 16-colour palette entries used by GUI-mode Setup (#c0c0c0 and #808080 exactly: .75 and .5 come out as 191 and 127)
_H, _C = 128 / 255, 192 / 255
TEAL, BLUE, GREY, NAVY = (0, _H, _H), (0, 0, 1), (_H, _H, _H), (0, 0, _H)
BLACK, WHITE, SILVER = (0, 0, 0), (1, 1, 1), (_C, _C, _C)
RED, YELLOW, CYAN, MAROON, GREEN = (1, 0, 0), (1, 1, 0), (0, 1, 1), (_H, 0, 0), (0, _H, 0)

# Desktop: 4x4 ordered dither of the Setup background (period-4 diagonal hatch)
BG_TILE = ["tBtg", "Btgt", "tgtB", "gtBt"]
BG_COL = {"t": TEAL, "B": BLUE, "g": GREY}

# Window geometry in 1x pixels, relative to the window's top-left (measured: 504x386)
WIN_W, WIN_H = 504, 386
TITLE = (3, 3, 498, 18)            # x, y, w, h
CLIENT = (3, 22, 498, 362)
WATERMARK = (3, 22, 164, 313)
SEP_Y = 335                        # grey line; white at 336
BTN_BACK = (255, 349, 75, 23)
BTN_NEXT = (330, 349, 75, 23)
CLOSE_BTN = (483, 5, 16, 14)

TITLE_TEXT = "Windows 2000 Professional Setup"
WELCOME_TITLE = "Welcome to the Windows 2000\nSetup Wizard"
WELCOME_BODY = ("This wizard installs Windows 2000 Professional on your computer. "
                "The wizard needs to gather information about you and your computer "
                "to set up Windows 2000 properly.",
                "To continue, click Next.")


def font(desc, px, bold=False):
    fd = Pango.FontDescription(desc)
    fd.set_absolute_size(px * Pango.SCALE)
    if bold:
        fd.set_weight(Pango.Weight.BOLD)
    return fd


def text(cr, s, x, y, fd, rgb, width=None, spacing=0):
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(fd)
    if width:
        lay.set_width(int(width * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD)
    if spacing:
        lay.set_spacing(int(spacing * Pango.SCALE))
    lay.set_text(s, -1)
    cr.set_source_rgb(*rgb)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return lay.get_pixel_size()


def heading(cr, s, x, y):
    """The large heading: Verdana 12 pt, 18 pixels from line to line, without smoothing (at 2x with it); y is the first base line."""
    for i, line in enumerate(s.split("\n")):
        lay = PangoCairo.create_layout(cr)
        if cr.get_target().get_device_scale()[0] * cr.user_to_device_distance(1, 0)[0] < 1.5:
            fo = cairo.FontOptions()
            fo.set_antialias(cairo.ANTIALIAS_NONE)
            fo.set_hint_style(cairo.HINT_STYLE_FULL)
            fo.set_hint_metrics(cairo.HINT_METRICS_ON)
            PangoCairo.context_set_font_options(lay.get_context(), fo)
            lay.context_changed()
        lay.set_font_description(font("Verdana", 17))
        lay.set_text(line, -1)
        cr.set_source_rgb(*BLACK)
        cr.move_to(x, y + 18 * i - round(lay.get_baseline() / Pango.SCALE))
        PangoCairo.show_layout(cr, lay)


def text_mnemonic(cr, s, x, y, fd, rgb):
    """Draw "&Next >"-style text; returns (w, h). Underline drawn like Win2K (always shown)."""
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(fd)
    lay.set_markup_with_accel(GLib.markup_escape_text(s).replace("&amp;", "_"), -1, "_")
    attrs = lay.get_attributes()
    lay.set_attributes(attrs)
    cr.set_source_rgb(*rgb)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return lay.get_pixel_size()


def tile_pattern(rows, colours, cell=1.0):
    """Repeating dither pattern; one cell = `cell` user-space units (1 logical px)."""
    h, w = len(rows), len(rows[0])
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(surf)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            c.set_source_rgb(*colours[ch])
            c.rectangle(x, y, 1, 1)
            c.fill()
    pat = cairo.SurfacePattern(surf)
    pat.set_extend(cairo.EXTEND_REPEAT)
    pat.set_filter(cairo.FILTER_NEAREST)
    m = cairo.Matrix()
    m.scale(1 / cell, 1 / cell)
    pat.set_matrix(m)
    return pat


def checker(a, b):
    return tile_pattern(["ab", "ba"], {"a": a, "b": b})


def rect(cr, x, y, w, h, src):
    if isinstance(src, tuple):
        cr.set_source_rgb(*src)
    else:
        cr.set_source(src)
    cr.rectangle(x, y, w, h)
    cr.fill()


def bevel(cr, x, y, w, h, tl_out, br_out, tl_in, br_in, face=None):
    """Win2K 2-pixel 3D edge."""
    if face:
        rect(cr, x, y, w, h, face)
    rect(cr, x, y, w, 1, tl_out); rect(cr, x, y, 1, h, tl_out)
    rect(cr, x, y + h - 1, w, 1, br_out); rect(cr, x + w - 1, y, 1, h, br_out)
    rect(cr, x + 1, y + 1, w - 2, 1, tl_in); rect(cr, x + 1, y + 1, 1, h - 2, tl_in)
    rect(cr, x + 1, y + h - 2, w - 2, 1, br_in); rect(cr, x + w - 2, y + 1, 1, h - 2, br_in)


class Art:
    """Pre-rendered bitmaps (installer/tools/build-assets.sh) at 1x-4x, picked by device scale."""
    def __init__(self):
        self.cache = {}

    def get(self, name, k):
        k = max(1, min(4, int(round(k))))
        key = (name, k)
        if key not in self.cache:
            try:
                self.cache[key] = cairo.ImageSurface.create_from_png(os.path.join(SHARE, f"{name}-{k}x.png"))
            except Exception:  # missing asset: that element is just not drawn
                self.cache[key] = None
        return self.cache[key], k

    def paint(self, cr, name, k, x, y, w, h, mask_rgb=None):
        """Draw asset `name` centred in the 1x box (x, y, w, h)."""
        surf, k = self.get(name, k)
        if surf is None:
            return
        sw, sh = surf.get_width() / k, surf.get_height() / k
        cr.save()
        cr.translate(x + (w - sw) / 2, y + (h - sh) / 2)
        cr.scale(1 / k, 1 / k)
        if mask_rgb:
            cr.set_source_rgb(*mask_rgb)
            cr.mask_surface(surf, 0, 0)
        else:
            cr.set_source_surface(surf, 0, 0)
            cr.paint()
        cr.restore()


def draw_background(cr, sw, sh, wx, wy):
    rect(cr, 0, 0, sw, sh, tile_pattern(BG_TILE, BG_COL))
    orange, cyan, blue = checker(YELLOW, RED), checker(CYAN, MAROON), checker(BLUE, GREEN)
    # Frame lines, measured on 640x480 with the window at (68,47); kept relative to the window
    L = lambda x, y, w, h, p: rect(cr, wx + x - 68, wy + y - 47, w, h, p)
    L(63, 42, 71, 5, orange); L(63, 42, 5, 71, orange)                       # yellow/orange, top-left
    L(17, 148, 5, 151, cyan); L(17, 294, 51, 5, cyan)                         # cyan, left
    # On 640x480 the blue lines run into the screen edges; on bigger screens keep them
    # anchored to the window and extend them to the nearest screen edge the same way.
    ox, oy = wx - 68, wy - 47
    rect(cr, ox + 442, 0, 5, oy + 30, blue); L(442, 25, 131, 5, blue); rect(cr, ox + 568, 0, 5, oy + 30, blue)
    rect(cr, ox + 580, oy + 303, sw - (ox + 580), 5, blue)            # blue, right: top edge to the screen edge
    L(497, 380, 5, 90, blue); rect(cr, ox + 497, oy + 465, sw - (ox + 497), 5, blue)   # bottom-right


def draw_watermark(cr, art, x, y, dev_scale):
    w, h = WATERMARK[2], WATERMARK[3]
    if int(round(dev_scale)) == 1 and art.get("watermark16", 1)[0]:      # Setup's own picture, pixel for pixel
        art.paint(cr, "watermark16", 1, x, y, w, h)
        return
    rect(cr, x, y, w, h, checker(BLACK, NAVY))
    art.paint(cr, "gridmask", dev_scale, x, y, w, h, mask_rgb=NAVY)
    # boxed flag: 79x79 at (71,14), 7 px dithered frame, white inside
    bx, by = x + 71, y + 14
    light = tile_pattern(["Bs", "st"], {"B": BLUE, "s": SILVER, "t": TEAL})
    dark = tile_pattern(["tg", "Bt"], {"t": TEAL, "g": GREY, "B": BLUE})
    rect(cr, bx, by, 79, 79, dark)
    cr.save()  # top + right edges are the lit side
    cr.move_to(bx, by); cr.line_to(bx + 79, by); cr.line_to(bx + 79, by + 79)
    cr.line_to(bx + 72, by + 72); cr.line_to(bx + 72, by + 7); cr.line_to(bx + 7, by + 7)
    cr.close_path(); cr.clip()
    rect(cr, bx, by, 79, 79, light)
    cr.restore()
    rect(cr, bx + 7, by + 7, 65, 65, WHITE)
    art.paint(cr, "flag", dev_scale, bx + 13, by + 18, 50, 42)
    art.paint(cr, "wordmark", dev_scale, x + 9, y + 279, 146, 25)


def draw_button(cr, x, y, w, h, label, default=False, disabled=False, pressed=False):
    fd = font("Tahoma", 11)
    if default:
        rect(cr, x, y, w, h, BLACK)
        x, y, w, h = x + 1, y + 1, w - 2, h - 2
    if pressed:
        rect(cr, x, y, w, h, SILVER)
        cr.set_source_rgb(*GREY); cr.rectangle(x + .5, y + .5, w - 1, h - 1); cr.set_line_width(1); cr.stroke()
    else:
        bevel(cr, x, y, w, h, WHITE, BLACK, SILVER, GREY, face=SILVER)
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(fd)
    lay.set_markup_with_accel(GLib.markup_escape_text(label).replace("&amp;", "_"), -1, "_")
    tw, th = lay.get_pixel_size()
    tx, ty = x + (w - tw) // 2 + (1 if pressed else 0), y + (h - th) // 2 + (1 if pressed else 0)
    if disabled:
        cr.set_source_rgb(*WHITE); cr.move_to(tx + 1, ty + 1); PangoCairo.show_layout(cr, lay)
        cr.set_source_rgb(*GREY)
    else:
        cr.set_source_rgb(*BLACK)
    cr.move_to(tx, ty)
    PangoCairo.show_layout(cr, lay)
    if default:  # focus rectangle (dotted) 3 px inside
        cr.save()
        cr.set_source(checker(BLACK, SILVER))
        fx, fy, fw, fh = x + 3, y + 3, w - 6, h - 6
        for r in ((fx, fy, fw, 1), (fx, fy + fh - 1, fw, 1), (fx, fy, 1, fh), (fx + fw - 1, fy, 1, fh)):
            cr.rectangle(*r)
        cr.fill()
        cr.restore()


def draw_close(cr, x, y, enabled=True, pressed=False):
    w, h = CLOSE_BTN[2], CLOSE_BTN[3]
    if pressed:
        bevel(cr, x, y, w, h, BLACK, WHITE, GREY, SILVER, face=SILVER)
    else:
        bevel(cr, x, y, w, h, WHITE, BLACK, SILVER, GREY, face=SILVER)
    # the Marlett "r" cross, 8x7, drawn as 2-px diagonals
    ox, oy = x + 4 + (1 if pressed else 0), y + 3 + (1 if pressed else 0)
    for o, rgb in ((0, BLACK),) if enabled else ((1, WHITE), (0, GREY)):
        cr.set_source_rgb(*rgb)
        for i in range(7):
            cr.rectangle(ox + o + i, oy + o + i, 2, 1); cr.rectangle(ox + o + 6 - i, oy + o + i, 2, 1)
        cr.fill()


def draw_window(cr, art, wx, wy, dev_scale, state):
    # frame (fixed dialog): C0/white/C0 top-left, black/grey/C0 bottom-right
    bevel(cr, wx, wy, WIN_W, WIN_H, SILVER, BLACK, WHITE, GREY, face=SILVER)
    tx, ty, tw, th = TITLE
    rect(cr, wx + tx, wy + ty, tw, th, NAVY)   # 16-colour Setup: no title gradient
    text(cr, TITLE_TEXT, wx + tx + 2, wy + ty + 2, font("Tahoma", 11, bold=True), WHITE)
    draw_close(cr, wx + CLOSE_BTN[0], wy + CLOSE_BTN[1], enabled=True, pressed=state.get("close"))
    cx, cy, cw, ch = CLIENT
    rect(cr, wx + cx, wy + cy, cw, ch, SILVER)
    rect(cr, wx + cx, wy + cy, cw, SEP_Y - cy, WHITE)
    draw_watermark(cr, art, wx + WATERMARK[0], wy + WATERMARK[1], dev_scale)
    rect(cr, wx + cx, wy + SEP_Y, cw, 1, GREY)
    rect(cr, wx + cx, wy + SEP_Y + 1, cw, 1, WHITE)
    rect(cr, wx + cx + cw - 1, wy + SEP_Y, 1, 1, WHITE)
    # Wizard97 exterior page text
    heading(cr, WELCOME_TITLE, wx + 176, wy + 50)
    y = wy + 87
    for para in WELCOME_BODY:
        _, hh = text(cr, para, wx + 176, y, font("Tahoma", 11), BLACK, width=296)
        y += hh + 13
    draw_button(cr, wx + BTN_BACK[0], wy + BTN_BACK[1], BTN_BACK[2], BTN_BACK[3], "< &Back", disabled=True)
    draw_button(cr, wx + BTN_NEXT[0], wy + BTN_NEXT[1], BTN_NEXT[2], BTN_NEXT[3], "&Next >",
                default=True, pressed=state.get("next"))


def layout(sw, sh):
    """Logical scale u (extra integer zoom when the toolkit runs at 1x on a big panel) and window origin."""
    u = max(1, int(sh // 720))
    lw, lh = sw / u, sh / u
    return u, int((lw - WIN_W) // 2), int((lh - WIN_H) // 2), lw, lh


def render(cr, sw, sh, dev_scale, art, state):
    u, wx, wy, lw, lh = layout(sw, sh)
    cr.save()
    cr.scale(u, u)
    draw_background(cr, lw, lh, wx, wy)
    if not state.get("hidden"):
        draw_window(cr, art, wx, wy, dev_scale * u, state)
    cr.restore()
    return u, wx, wy


class Welcome(Gtk.Window):
    def __init__(self):
        super().__init__(title=TITLE_TEXT)
        self.art = Art()
        self.state = {}
        self.result = 10
        self.geom = (1, 0, 0)
        self.set_decorated(False)
        self.set_icon_name("paneless-setup")
        da = Gtk.DrawingArea()
        da.set_can_focus(True)
        da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        da.connect("draw", self.on_draw)
        da.connect("button-press-event", self.on_press)
        da.connect("button-release-event", self.on_release)
        self.connect("key-press-event", self.on_key)
        self.connect("delete-event", lambda *a: self.finish(10))
        self.add(da)
        self.da = da
        # cover the monitor even without a window manager (fullscreen() needs one)
        try:
            disp = Gdk.Display.get_default()
            mon = disp.get_primary_monitor() or disp.get_monitor(0)
            g = mon.get_geometry()
            self.set_default_size(g.width, g.height)
            self.move(g.x, g.y)
        except Exception:
            pass
        self.fullscreen()
        da.grab_focus()

    def on_draw(self, widget, cr):
        a = widget.get_allocation()
        self.geom = render(cr, a.width, a.height, widget.get_scale_factor(), self.art, self.state)
        return True

    def hit(self, ev, box):
        u, wx, wy = self.geom
        x, y = ev.x / u - wx, ev.y / u - wy
        bx, by, bw, bh = box
        return bx <= x < bx + bw and by <= y < by + bh

    def on_press(self, w, ev):
        if ev.button != 1:
            return
        for key, box in (("next", BTN_NEXT), ("close", CLOSE_BTN)):
            if self.hit(ev, box):
                self.state[key] = True
                self.da.queue_draw()

    def on_release(self, w, ev):
        if ev.button != 1:
            return
        if self.state.pop("next", False) and self.hit(ev, BTN_NEXT):
            return self.finish(0)
        if self.state.pop("close", False) and self.hit(ev, CLOSE_BTN):
            return self.finish(10)
        self.da.queue_draw()

    def on_key(self, w, ev):
        k = Gdk.keyval_name(ev.keyval) or ""
        alt = ev.state & Gdk.ModifierType.MOD1_MASK
        if k in ("Return", "KP_Enter", "space") or (alt and k.lower() == "n"):
            self.state["next"] = True
            self.da.queue_draw()
            GLib.timeout_add(120, self.finish, 0)
        elif k == "Escape" or (alt and k == "F4"):
            self.finish(10)
        return True

    def finish(self, code):
        self.result = code
        if code == 0:  # leave the Setup background up for a moment while the installer starts
            self.state["hidden"] = True
            self.da.queue_draw()
            GLib.timeout_add(400, Gtk.main_quit)
        else:
            Gtk.main_quit()
        return False


def screenshot(path):
    w, h = (int(v) for v in os.environ.get("PANELESS_SETUP_SIZE", "640x480").split("x"))
    s = int(os.environ.get("PANELESS_SETUP_SCALE", "1"))
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(surf)
    # emulate a toolkit at scale s: logical size w/s x h/s drawn at s device px per unit
    cr.scale(s, s)
    st = {"next": os.environ.get("PANELESS_SETUP_PRESSED") == "1"}
    render(cr, w / s, h / s, s, Art(), st)
    surf.write_to_png(path)


def main():
    GLib.set_prgname("paneless-setup")
    shot = os.environ.get("PANELESS_SETUP_SCREENSHOT")
    if shot:
        screenshot(shot)
        return 0
    win = Welcome()
    win.show_all()
    win.present()
    # never block the installer forever: give up after 30 minutes of nothing
    GLib.timeout_add_seconds(1800, lambda: win.finish(0))
    Gtk.main()
    return win.result


if __name__ == "__main__":
    sys.exit(main())
