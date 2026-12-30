#!/usr/bin/env python3
"""Build the PANELESS network/Bluetooth icons and wizard art.

usage: python -I tools/make_icons.py <network dir>

Inputs : network/sources/icons_win2k_sp4_en/  (original Win2K SP4 .ico resources, copied
         unmodified from the archive.org dump documented in ../icons/SOURCES.md)
Outputs: network/rootfs/usr/share/icons/hicolor/<size>[@2]/<ctx>/paneless-*.png
         network/rootfs/usr/share/paneless/network/*.png
Rules  : Win2K art is never resampled except by integer nearest-neighbour (the @2 copies);
         22/24 px status icons are the 16 px art centred on a transparent canvas (same
         convention as the Win2K icon theme). Windows 2000 had no Bluetooth icon, so one is
         drawn here in the Win2K 16-colour palette (no anti-aliasing).
Needs Pillow.
"""
import os
import sys

from PIL import Image, ImageDraw, IcoImagePlugin

NET = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..'))
SRC = os.path.join(NET, 'sources/icons_win2k_sp4_en/WINNT/system32')
HI = os.path.join(NET, 'rootfs/usr/share/icons/hicolor')
ART = os.path.join(NET, 'rootfs/usr/share/paneless/network')

# Win2K 16-colour palette
BLACK, NAVY, BLUE, WHITE = (0, 0, 0, 255), (0, 0, 128, 255), (0, 0, 255, 255), (255, 255, 255, 255)
GREY, SILVER, TEAL, AQUA = (128, 128, 128, 255), (192, 192, 192, 255), (0, 128, 128, 255), (0, 255, 255, 255)


def frame(name, size):
    """The deepest <=8bpp frame of the given size from an original .ico."""
    ico = IcoImagePlugin.IcoFile(open(os.path.join(SRC, name), 'rb'))
    best = None
    for e in ico.entry:
        if e.width == size and e.height == size and (e.bpp or 0) <= 8:
            if best is None or (e.bpp or 0) > (best.bpp or 0):
                best = e
    if best is None:
        return None
    return ico.getimage((size, size), best.bpp).convert('RGBA')


def ns(n, size):
    return frame('netshell.dll_14_%d.ico' % n, size)


def pad(im, size):
    c = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    return c


def x2(im):
    return im.resize((im.width * 2, im.height * 2), Image.NEAREST)


def greyed(im):
    """Win2K 'disabled' rendering: every opaque pixel to grey, light pixels to silver."""
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a:
                lum = (r * 3 + g * 6 + b) / 10
                px[x, y] = SILVER if lum > 170 else GREY if lum > 40 else (128, 128, 128, 255)
    return out


def save(im, size, ctx, name, scale=1):
    d = os.path.join(HI, '%dx%d%s' % (size, size, '@2' if scale == 2 else ''), ctx)
    os.makedirs(d, exist_ok=True)
    im.save(os.path.join(d, name + '.png'))


def install(name, ctx, by_size, status_pad=False):
    """by_size: {16: img, 32: img, 48: img}. Writes base + @2 nearest copies (+22/24 pads)."""
    for size, im in by_size.items():
        if im is None:
            continue
        assert im.size == (size, size), (name, size, im.size)
        save(im, size, ctx, name)
        save(x2(im), size, ctx, name, 2)
    if status_pad and 16 in by_size:
        for s in (22, 24):
            save(pad(by_size[16], s), s, ctx, name)
            save(x2(pad(by_size[16], s)), s, ctx, name, 2)


# ----------------------------------------------------------------------------- Bluetooth
BT16 = [
    "................",
    ".....NNNNNN.....",
    "....NBBBBBBN....",
    "...NBBBWBBBBN...",
    "...NBBBWWBBBN...",
    "...NBWBWBWBBN...",
    "...NBBWWWBBBN...",
    "...NBBBWBBBBN...",
    "...NBBWWWBBBN...",
    "...NBWBWBWBBN...",
    "...NBBBWWBBBN...",
    "...NBBBWBBBBN...",
    "...NBBBBBBBBN...",
    "....NBBBBBBN....",
    ".....NNNNNN.....",
    "................",
]


def from_grid(grid, colours):
    h, w = len(grid), len(grid[0])
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in colours:
                im.putpixel((x, y), colours[ch])
    return im


def bt_drawn(size, off=False):
    """Bluetooth rune on a rounded badge, drawn without anti-aliasing for 32/48 px."""
    fill, edge = (GREY, BLACK) if off else (BLUE, NAVY)
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = size / 32.0
    bx0, by0, bx1, by1 = round(7 * k), round(1 * k), round(24 * k), round(30 * k)
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=round(8 * k), fill=fill, outline=edge,
                        width=max(1, round(k)))
    # Win2K 3D touch: 1px highlight on the upper-left inner edge (light blue is in the
    # 256-colour Win2K palette that the 8-bpp icons use)
    hl = (192, 192, 192, 255) if off else (0, 128, 255, 255)
    d.arc((bx0 + round(k), by0 + round(k), bx1 - round(k), by1 - round(k)), 180, 270, fill=hl,
          width=max(1, round(k)))
    w = max(2, round(2 * k))
    cx = round(15 * k)
    top, bot = round(6 * k), round(25 * k)
    rx = round(20 * k)
    ux, uy = round(10 * k), round(11 * k)
    lx, ly = round(10 * k), round(20 * k)
    p_up, p_lo = round(10.5 * k), round(20.5 * k)
    d.line((cx, top, cx, bot), fill=WHITE, width=w)
    d.line((cx, top, rx, p_up), fill=WHITE, width=w)
    d.line((rx, p_up, lx, ly), fill=WHITE, width=w)
    d.line((cx, bot, rx, p_lo), fill=WHITE, width=w)
    d.line((rx, p_lo, ux, uy), fill=WHITE, width=w)
    # remove any partial alpha (no AA), map to opaque
    px = im.load()
    for y in range(size):
        for x in range(size):
            if px[x, y][3] and px[x, y][3] < 255:
                px[x, y] = px[x, y][:3] + (255,)
    return im


def bt16(off=False):
    if off:
        return from_grid(BT16, {'N': BLACK, 'B': GREY, 'W': WHITE})
    return from_grid(BT16, {'N': NAVY, 'B': BLUE, 'W': WHITE})


# ----------------------------------------------------------------------------- wizard art
def gradient(w, h, top, bottom):
    im = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line((0, y, w, y), fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    return im


WZ_BG, WZ_GLOBE = (3, 2, 64, 255), (2, 1, 128, 255)


def rune(d, ox, oy, k, fill, width):
    """Bluetooth rune as white line art (Win2K wizard emblems are outline drawings)."""
    P = lambda x, y: (ox + x * k, oy + y * k)
    d.line([P(-6, -6), P(6, 6), P(0, 12), P(0, -12), P(6, -6), P(-6, 6)], fill=fill, width=width,
           joint='curve')


def emblem(size):
    """The wizard's subject emblem: white line art on navy in a white frame (cf. the RJ-45 plug of
    the Win2K Network Connection Wizard, refs/beatty-2000scr3-wizard-welcome.gif)."""
    im = Image.new('RGBA', (size, size), WZ_BG)
    d = ImageDraw.Draw(im)
    b = max(2, size // 20)
    d.rectangle((0, 0, size - 1, size - 1), outline=WHITE, width=b)
    k = size / 34.0
    rune(d, size / 2, size / 2, k, WHITE, max(2, round(size / 18)))
    # radio waves, like the curled cable of the original
    for r in (11, 14):
        rr = r * k
        d.arc((size / 2 - rr, size / 2 - rr, size / 2 + rr, size / 2 + rr), 300, 30, fill=WHITE,
              width=max(1, round(size / 30)))
    return im


def watermark():
    """Wizard97 'watermark' (164 x 314 at 96 dpi) drawn like Win2K's own wizard watermarks: very dark
    navy, a large globe in a slightly lighter navy at the lower left, the emblem in a white frame
    at the upper right (refs/beatty-2000scr3/scr7)."""
    w, h = 164, 314
    im = Image.new('RGBA', (w, h), WZ_BG)
    d = ImageDraw.Draw(im)
    cx, cy, R = 70, 250, 120
    d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=WZ_GLOBE, width=16)
    d.ellipse((cx - R // 2, cy - R, cx + R // 2, cy + R), outline=WZ_GLOBE, width=14)
    d.line((cx, cy - R, cx, cy + R), fill=WZ_GLOBE, width=14)
    d.arc((cx - R, cy - R // 2 - 60, cx + R, cy + R // 2 - 60), 180, 360, fill=WZ_GLOBE, width=14)
    d.line((cx - R, cy, cx + R, cy), fill=WZ_GLOBE, width=14)
    im.alpha_composite(emblem(60), (84, 38))
    return im


def main():
    os.makedirs(ART, exist_ok=True)
    # tray (Win2K netshell 190-195, 16 px native)
    tray = {'paneless-net-txrx': 190, 'paneless-net-tx': 191, 'paneless-net-rx': 192,
            'paneless-net-idle': 193, 'paneless-net-offline': 195}
    for name, n in tray.items():
        install(name, 'status', {16: ns(n, 16)}, status_pad=True)
    install('paneless-net-disabled', 'status', {16: greyed(ns(193, 16))}, status_pad=True)

    # connection objects (netshell 121-128, 32 px native; 16 px = the matching tray art)
    conn = {
        'paneless-conn-lan': (122, 193),
        'paneless-conn-lan-txrx': (122, 190),
        'paneless-conn-lan-tx': (124, 191),
        'paneless-conn-lan-rx': (125, 192),
        'paneless-conn-lan-idle': (126, 193),
        'paneless-conn-lan-connecting': (127, 193),
        'paneless-conn-lan-unplugged': (128, 195),
        'paneless-conn-lan-disconnected': (123, 195),
    }
    for name, (big, small) in conn.items():
        install(name, 'status', {32: ns(big, 32), 16: ns(small, 16)})
    install('paneless-conn-lan-disabled', 'status', {32: ns(121, 32), 16: greyed(ns(193, 16))})
    install('paneless-conn-new', 'apps', {16: ns(10010, 16), 32: ns(10010, 32), 48: ns(10010, 48)})
    install('paneless-ncpa-folder', 'apps', {16: ns(0, 16), 32: ns(0, 32), 48: ns(0, 48)})
    install('paneless-wireless-network', 'status',
            {16: frame('shell32.dll_14_19.ico', 16), 32: frame('shell32.dll_14_19.ico', 32)})

    # Bluetooth (drawn: Win2K had none)
    install('paneless-bluetooth', 'apps', {16: bt16(), 32: bt_drawn(32), 48: bt_drawn(48)})
    install('paneless-bluetooth-tray', 'status', {16: bt16()}, status_pad=True)
    install('paneless-bluetooth-tray-off', 'status', {16: bt16(True)}, status_pad=True)
    install('paneless-bluetooth-off', 'apps', {16: bt16(True), 32: bt_drawn(32, True)})

    # Win2K Web-view folder header (webvw 'circuit' art behind the folder icon), cut 1:1 from
    # Microsoft's Windows 2000 Resource Kit screenshot of this very folder (refs/SOURCES.md)
    ref = os.path.join(NET, 'refs/ms-cc977313.prcg_13.gif')
    if os.path.exists(ref):
        hdr = Image.open(ref).convert('RGBA').crop((2, 97, 108, 147))
        hdr.save(os.path.join(ART, 'webview-header.png'))
        x2(hdr).save(os.path.join(ART, 'webview-header@2.png'))
    em = emblem(48)
    em.save(os.path.join(ART, 'wizard-header.png'))
    emblem(96).save(os.path.join(ART, 'wizard-header@2.png'))
    wm = watermark()
    wm.save(os.path.join(ART, 'wizard-watermark.png'))
    x2(wm).save(os.path.join(ART, 'wizard-watermark@2.png'))
    print('icons written to', HI)


if __name__ == '__main__':
    main()
