"""What is on the screen? Small pixel tests on PIL images, all independent of resolution and icon grid."""
from PIL import Image, ImageChops

DESKTOP = (58, 110, 165)      # Win2K desktop blue
FACE = (212, 208, 200)        # Win2K 3D face


def _share(im, colour, tol=8, step=None):
    """Share of pixels that have this colour (on a coarse sample)."""
    w, h = im.size
    s = im.resize((max(1, w // 8), max(1, h // 8)), Image.NEAREST) if step is None and w * h > 40000 else im
    d = ImageChops.difference(s, Image.new("RGB", s.size, colour))
    r, g, b = d.split()
    m = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v <= tol else 0)
    return m.histogram()[255] / (s.size[0] * s.size[1])


def is_boot_menu(im):
    """NTLDR look: black screen, light-grey text, one light-grey bar (the selected line) over most of the width."""
    w, h = im.size
    if _share(im, (0, 0, 0), 24) < 0.75:
        return False
    g = im.convert("L").crop((0, 0, w, h // 2))
    run = best = 0
    for y in range(g.size[1]):
        row = g.crop((0, y, w, y + 1)).histogram()
        run = run + 1 if sum(row[140:200]) > 0.62 * w else 0
        best = max(best, run)
    return 0.015 * h < best < 0.08 * h


def is_text_console(im):
    return _share(im, (0, 0, 0), 24) > 0.8 and not is_boot_menu(im)


def is_blank(im):
    lo, hi = im.convert("L").getextrema()
    return hi - lo < 8


def has_taskbar(im):
    w, h = im.size
    return _share(im.crop((w // 3, h - max(4, h // 60), w, h - 1)), FACE, 14, step=1) > 0.5


def is_desktop(im):
    return _share(im, DESKTOP) > 0.3 and has_taskbar(im)


def is_please_wait(im):
    return _share(im, DESKTOP) > 0.6 and not has_taskbar(im)


def changed(a, b, tol=24):
    """Share of the screen that differs between two images."""
    if a.size != b.size:
        return 1.0
    r, g, b2 = ImageChops.difference(a, b).split()
    m = ImageChops.lighter(ImageChops.lighter(r, g), b2).point(lambda v: 255 if v > tol else 0)
    return m.histogram()[255] / (a.size[0] * a.size[1])


def _mask(im):
    d = ImageChops.difference(im, Image.new("RGB", im.size, DESKTOP))
    r, g, b = d.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 24 else 0)


def find_icons(im, scale=1, count=None):
    """Click points of the desktop icons in the left column, top to bottom.

    A picture and its label are at most 8 px apart (1x), two icons at least 11 px, whatever the icon grid is.
    `count` is the number of icons the guest says it has: used only when the gap rule finds another number."""
    w, h = im.size
    col = _mask(im.crop((0, 0, min(w, 112 * scale), h - 30 * scale)))
    ys = [y for y in range(col.size[1]) if col.crop((0, y, col.size[0], y + 1)).getbbox() is not None]
    if not ys:
        return []
    gaps = [(b - a - 1, b) for a, b in zip(ys, ys[1:])]
    tops = [ys[0]] + [b for g, b in gaps if g > 9 * scale]
    if count and len(tops) != count and len(gaps) >= count - 1:
        tops = [ys[0]] + sorted(b for g, b in sorted(gaps, reverse=True)[:count - 1])
    out = []
    for t in tops:
        box = col.crop((0, t, col.size[0], min(t + 32 * scale, col.size[1]))).getbbox()
        out.append(((box[0] + box[2]) // 2, t + 16 * scale))
    return out


def empty_spot(im, scale=1):
    """A point on the free desktop with plain blue around it, away from icons and windows."""
    w, h = im.size
    for fy in (0.25, 0.4, 0.15, 0.55, 0.7):
        for fx in (0.6, 0.75, 0.45, 0.85, 0.3):
            x, y, r = int(w * fx), int(h * fy), 24 * scale
            if _mask(im.crop((x - r, y - r, x + r, y + r))).getbbox() is None:
                return x, y
    return int(w * 0.6), int(h * 0.3)
