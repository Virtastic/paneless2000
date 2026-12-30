#!/usr/bin/env python3
"""PANELESS iefonts: authentic Internet Explorer 5.01 toolbar art from the Windows 2000 SP4 CD.

Usage: python3 -I make-ie5-art.py <win2k.iso> <out ie5 dir> [contact-sheet.png] [icon theme dir]
  e.g. ... rootfs/usr/share/paneless/firefox/chrome/ie5 shots/ie5-authentic-art-sheet.png rootfs/usr/share/icons/Win2K

Reads I386/BROWSEUI.DL_ from the CD (7z + cabextract; the DLL is only parsed as data), takes
its RT_BITMAP resources and writes the files userChrome.css already references:
  tb-<name>-cold-{1x,2x}.png   bitmap 265: 256-colour "cold" (grey) Standard Buttons strip, 20x20 cells
  tb-<name>-hot-{1x,2x}.png    bitmap 266: 256-colour "hot" (colour) strip
  tb-<name>-disabled-{1x,2x}.png  comctl32-style embossed disabled image made from the cold cell
  go-{1x,2x}.png, go-hot-{1x,2x}.png   bitmaps 290/291: the Address bar "Go" arrow (16x16)
  throbber-idle-{1x,2x}.png, throbber-busy-{1x,2x}.png   bitmap 306: the 22x22 Windows flag
      animation (41 frames on black), centred in IE's 38x22 brand box; busy = APNG of all frames
Round 2 (IE 5.01's default layout uses the small icons, text only on some buttons):
  sm-<name>-{cold,hot,disabled}-{1x,2x}.png   bitmaps 267/268: 16x16 cold/hot strips
  ddarrow-{1x,2x}.png, ddarrow-disabled-{1x,2x}.png   the toolbar drop-down arrow (5x3, comctl32)
  chevron-{1x,2x}.png      the rebar band chevron (8x5), as drawn on the Links band
  page-{1x,2x}.png         Address/status bar page icon: iexplore.exe icon group 32529, 16x16 16-colour
  zone-internet-{1x,2x}.png   status bar "Internet" zone icon: inetcpl.cpl icon group 1313, 16x16
  sizegrip-{1x,2x}.png     the status bar size grip (13x13, comctl32 DFCS_SCROLLSIZEGRIP pattern)
  <icon theme dir>/{16x16,32x32,48x48}{,@2}/apps/main-window.png   window (title bar / taskbar)
      icon: iexplore.exe group 32529's 256-colour images; paneless.cfg sets icon="main-window" on
      the browser window (Firefox otherwise asks the theme for "firefox", the desktop "e")
2x is always an exact nearest-neighbour double (Win2K pixels, crisp at GDK scale 2).
Magenta (255,0,255) is the transparency key of IE's image lists.
"""
import os, subprocess, sys, tempfile, glob
from PIL import Image

ISO, OUT = sys.argv[1], sys.argv[2]
SHEET = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else None
THEME = sys.argv[4] if len(sys.argv) > 4 else None
KEY = (255, 0, 255)
# order of the 20x20 cells in browseui's IE toolbar strips (Win2K SP4, IE 5.01)
CELLS = {"back": 0, "forward": 1, "stop": 2, "refresh": 3, "home": 4, "search": 5, "favorites": 6,
         "print": 7, "history": 12, "mail": 13}

work = tempfile.mkdtemp(prefix="ie5art.")
subprocess.run(["7z", "e", "-y", f"-o{work}", ISO, "I386/BROWSEUI.DL_"], check=True, stdout=subprocess.DEVNULL)
subprocess.run(["cabextract", "-q", "-d", work, f"{work}/BROWSEUI.DL_"], check=True)
dll = glob.glob(f"{work}/[bB][rR][oO][wW][sS][eE][uU][iI].[dD][lL][lL]")[0]
subprocess.run(["7z", "x", "-y", f"-o{work}/r", dll, ".rsrc/BITMAP/*"], check=True, stdout=subprocess.DEVNULL)
subprocess.run(["7z", "e", "-y", f"-o{work}", ISO, "I386/IEXPLORE.EX_"], check=True, stdout=subprocess.DEVNULL)
subprocess.run(["cabextract", "-q", "-d", work, f"{work}/IEXPLORE.EX_"], check=True)
exe = glob.glob(f"{work}/[iI][eE][xX][pP][lL][oO][rR][eE].[eE][xX][eE]")[0]
subprocess.run(["7z", "x", "-y", f"-o{work}/x", exe, ".rsrc/ICON/*"], check=True, stdout=subprocess.DEVNULL)
subprocess.run(["7z", "e", "-y", f"-o{work}", ISO, "I386/INETCPL.CP_"], check=True, stdout=subprocess.DEVNULL)
subprocess.run(["cabextract", "-q", "-d", work, f"{work}/INETCPL.CP_"], check=True)
cpl = glob.glob(f"{work}/[iI][nN][eE][tT][cC][pP][lL].[cC][pP][lL]")[0]
subprocess.run(["7z", "x", "-y", f"-o{work}/z", cpl, ".rsrc/ICON/*", ".rsrc/GROUP_ICON/*"], check=True,
               stdout=subprocess.DEVNULL)
def bmp(n):
    """7z's synthesized BITMAPFILEHEADER points bfOffBits 2 bytes too far (it counts the 2 padding
    bytes the resource carries after the pixels), which shifts every image 2 px left and wraps rows.
    Recompute it as 14 + header + palette."""
    import io, struct
    d = bytearray(open(f"{work}/r/.rsrc/BITMAP/{n}.bmp", "rb").read())
    hs, bpp, used = struct.unpack_from("<I", d, 14)[0], struct.unpack_from("<H", d, 28)[0], struct.unpack_from("<I", d, 46)[0]
    pal = (used or (1 << bpp if bpp <= 8 else 0)) * 4
    struct.pack_into("<I", d, 10, 14 + hs + pal)
    return Image.open(io.BytesIO(bytes(d))).convert("RGB")


def keyed(im):
    """RGB with magenta key -> RGBA"""
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    px, po = im.load(), out.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y] != KEY:
                po[x, y] = px[x, y] + (255,)
    return out


def emboss(im):
    """comctl32 disabled look: every opaque pixel that is not white -> grey (128) shape, a white
    copy of the shape offset by (1,1) under it. (Checked against IE 5.01's disabled Forward
    button on Win2K: 0 pixels differ. Round 1 used "darker than 192", which left light fills out.)"""
    w, h = im.size
    mask = [[False] * w for _ in range(h)]
    px = im.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            mask[y][x] = bool(a) and (r, g, b) != (255, 255, 255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    po = out.load()
    for y in range(h):
        for x in range(w):
            if mask[y][x] and x + 1 < w and y + 1 < h:
                po[x + 1, y + 1] = (255, 255, 255, 255)
    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                po[x, y] = (128, 128, 128, 255)
    return out


def ico(path):
    """one RT_ICON resource (BITMAPINFOHEADER + XOR + AND mask, 1/4/8 bpp) -> RGBA"""
    import struct
    d = open(path, "rb").read()
    if d[:4] == b"\x00\x00\x01\x00":                      # 7z may wrap it as a .ico
        d = d[struct.unpack_from("<I", d, 18)[0]:]
    hs, w, h2, _, bpp = struct.unpack_from("<IiiHH", d, 0)
    h, used = h2 // 2, struct.unpack_from("<I", d, 32)[0]
    n = used or (1 << bpp)
    pal = [tuple(d[hs + 4 * i:hs + 4 * i + 3][::-1]) for i in range(n)]
    p = hs + 4 * n
    st, ms = ((w * bpp + 31) // 32) * 4, ((w + 31) // 32) * 4
    xor, msk = d[p:p + st * h], d[p + st * h:p + st * h + ms * h]
    im = Image.new("RGBA", (w, h))
    for y in range(h):
        row, mrow = xor[(h - 1 - y) * st:], msk[(h - 1 - y) * ms:]
        for x in range(w):
            if bpp == 8: i = row[x]
            elif bpp == 4: i = (row[x // 2] >> (4 * (1 - x % 2))) & 15
            else: i = (row[x // 8] >> (7 - x % 8)) & 1
            im.putpixel((x, y), pal[i] + ((0,) if (mrow[x // 8] >> (7 - x % 8)) & 1 else (255,)))
    return im


def pattern(rows, colours):
    im = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in colours:
                im.putpixel((x, y), colours[ch])
    return im


def save2(name, im):
    im.save(f"{OUT}/{name}-1x.png", optimize=True)
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(f"{OUT}/{name}-2x.png", optimize=True)


os.makedirs(OUT, exist_ok=True)
cold, hot = keyed(bmp(265)), keyed(bmp(266))
made = []
for name, i in CELLS.items():
    c = cold.crop((i * 20, 0, i * 20 + 20, 20))
    h = hot.crop((i * 20, 0, i * 20 + 20, 20))
    save2(f"tb-{name}-cold", c)
    save2(f"tb-{name}-hot", h)
    save2(f"tb-{name}-disabled", emboss(c))
    made.append((c, h, emboss(c)))
save2("go", keyed(bmp(290)).crop((0, 0, 16, 16)))
save2("go-hot", keyed(bmp(291)).crop((0, 0, 16, 16)))

# ---- round 2: small icons (IE 5.01 default), drop-down arrow, chevron, page + window icons
scold, shot = keyed(bmp(267)), keyed(bmp(268))
for name, i in CELLS.items():
    c = scold.crop((i * 16, 0, i * 16 + 16, 16))
    save2(f"sm-{name}-cold", c)
    save2(f"sm-{name}-hot", shot.crop((i * 16, 0, i * 16 + 16, 16)))
    save2(f"sm-{name}-disabled", emboss(c))
arrow = pattern(["#####", ".###.", "..#.."], {"#": (0, 0, 0, 255)})
save2("ddarrow", arrow)
padded = Image.new("RGBA", (6, 4), (0, 0, 0, 0))
padded.paste(arrow, (0, 0))
save2("ddarrow-disabled", emboss(padded))
save2("chevron", pattern(["##..##..", ".##..##.", "..##..##", ".##..##.", "##..##.."], {"#": (0, 0, 0, 255)}))
X = f"{work}/x/.rsrc/ICON"
save2("page", ico(f"{X}/7.ico" if os.path.exists(f"{X}/7.ico") else f"{X}/7"))
if THEME:
    for n, sz in ((11, 16), (10, 32), (12, 48)):
        im = ico(f"{X}/{n}.ico" if os.path.exists(f"{X}/{n}.ico") else f"{X}/{n}")
        for suf, k in (("", 1), ("@2", 2)):
            d = f"{THEME}/{sz}x{sz}{suf}/apps"
            os.makedirs(d, exist_ok=True)
            im.resize((sz * k, sz * k), Image.NEAREST).save(f"{d}/main-window.png", optimize=True)


def group_icon(base, gid, size):
    """RT_GROUP_ICON gid -> RT_ICON id of the first size x size entry"""
    import struct
    g = open(glob.glob(f"{base}/.rsrc/GROUP_ICON/{gid}*")[0], "rb").read()
    for i in range(struct.unpack_from("<H", g, 4)[0]):
        w, h = g[6 + 14 * i], g[7 + 14 * i]
        if (w or 256) == size and (h or 256) == size:
            return struct.unpack_from("<H", g, 6 + 14 * i + 12)[0]
    raise SystemExit(f"no {size}px image in icon group {gid}")


zid = group_icon(f"{work}/z", 1313, 16)  # Zones\3 (Internet): Icon = inetcpl.cpl#001313
Z = f"{work}/z/.rsrc/ICON"
save2("zone-internet", ico(f"{Z}/{zid}.ico" if os.path.exists(f"{Z}/{zid}.ico") else f"{Z}/{zid}"))
# status bar size grip, bottom-right aligned in the last pane (hilite/shadow diagonals on face)
save2("sizegrip", pattern([
    "...........W.", "..........Wg.", ".........Wgg.", "........Wgg..", ".......Wgg.W.", "......Wgg.Wg.",
    ".....Wgg.Wgg.", "....Wgg.Wgg..", "...Wgg.Wgg.W.", "..Wgg.Wgg.Wg.", ".Wgg.Wgg.Wgg.", "Wgg.Wgg.Wgg..",
    "............."], {"W": (255, 255, 255, 255), "g": (128, 128, 128, 255), ".": (212, 208, 200, 255)}))

strip = bmp(306)  # 22 x (22*41)
frames = []
for k in range(strip.height // 22):
    box = Image.new("RGB", (38, 22), (0, 0, 0))
    box.paste(strip.crop((0, k * 22, 22, k * 22 + 22)), (8, 0))
    frames.append(box)
save2("throbber-idle", frames[0])
for sc in (1, 2):
    fr = [f.resize((38 * sc, 22 * sc), Image.NEAREST) for f in frames[1:] + frames[:1]]
    fr[0].save(f"{OUT}/throbber-busy-{sc}x.png", save_all=True, append_images=fr[1:], duration=60, loop=0)

if SHEET:
    n = len(made)
    s = Image.new("RGBA", (n * 44 + 4, 3 * 44 + 4), (212, 208, 200, 255))
    for j, trio in enumerate(made):
        for r, im in enumerate(trio):
            s.alpha_composite(im.resize((40, 40), Image.NEAREST), (j * 44 + 2, r * 44 + 2))
    s.save(SHEET)
print(f"ok: {len(CELLS)} buttons x3 states, go, throbber ({len(frames)} frames) -> {OUT}")
