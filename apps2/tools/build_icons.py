#!/usr/bin/env python3
"""Build the apps2 Win2K icon overlay (original Windows 2000 SP4 icons).

usage: python -I build_icons.py <icons_win2k_sp4_en dir> <dir with extra .ico> <apps2/rootfs> [contact.png]

<icons_win2k_sp4_en dir>: the extracted archive.org dump (see ../icons/SOURCES.md).
<dir with extra .ico>: pinball.exe / iexplore.exe group icons extracted with
  ../everyday/tools/peres.py from PINBALL.EX_ / IEXPLORE.EX_ of the SP4 ISO (see refs/SOURCES.md):
  pinball.exe_ICON_1.ico, iexplore.exe_32528.ico
Frame selection follows ../icons/tools/build_theme.py: deepest frame <= 8 bpp per size.
Output: usr/share/icons/Win2K/{16,22,24,32,48}x{..}[@2]/apps/<name>.png; @2 = nearest-neighbour 2x.
"""
import io, os, struct, sys
from PIL import Image

dump, extra, root = sys.argv[1:4]
contact = sys.argv[4] if len(sys.argv) > 4 else None

# (source path relative to dump or "extra:<file>", Win2K name, [icon names])
MAP = [
    ("Program Files/Windows NT/Accessories/wordpad.exe_14_128.ico", "WordPad", ["wordpad", "paneless-wordpad"]),
    ("Program Files/Windows NT/Accessories/wordpad.exe_14_154.ico", "WordPad Document (window icon)", ["wordpad-document", "paneless-wordpad-document"]),
    ("WINNT/system32/sndrec32.exe_14_10.ico", "Sound Recorder", ["sndrec32", "paneless-sndrec32"]),
    ("Program Files/Windows NT/Accessories/ImageVue/kodakimg.exe_14_128.ico", "Imaging", ["kodakimg", "paneless-imaging"]),
    ("extra:iexplore.exe_32528.ico", "Internet Explorer", ["iexplore", "paneless-iexplore"]),
    ("Program Files/Outlook Express/msimn.exe_14_2.ico", "Outlook Express", ["msimn", "paneless-msimn", "paneless-outlook-express"]),
    ("extra:pinball.exe_ICON_1.ico", "Pinball", ["pinball", "paneless-pinball", "paneless-game-pinball"]),
    ("Program Files/Windows Media Player/mplayer2.exe_14_110.ico", "Windows Media Player", ["mplayer2", "paneless-mplayer2"]),
    ("WINNT/system32/charmap.exe_14_111.ico", "Character Map", ["charmap", "paneless-charmap"]),
]


def frames(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<H', b[4:6])[0]
    best = {}
    for i in range(n):
        ent = b[6 + 16 * i: 22 + 16 * i]
        w, h, cc, r, pl, bpp, sz, off = struct.unpack('<BBBBHHII', ent)
        w = w or 256
        data = b[off:off + sz]
        real = 32 if data[:4] == b'\x89PNG' else struct.unpack('<H', data[14:16])[0]
        score = (real <= 8, real)
        if w not in best or score > best[w][0]:
            one = struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', *struct.unpack('<BBBBHHI', ent[:12]), 22) + data
            best[w] = (score, one, real)
    res = {}
    for w, (score, one, real) in best.items():
        im = Image.open(io.BytesIO(one)); im.load()
        res[w] = (im.convert('RGBA'), real)
    return res


def nn(im, f):
    return im.resize((im.width * f, im.height * f), Image.NEAREST)


def pad(im, s):
    c = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    c.paste(im, ((s - im.width) // 2, (s - im.height) // 2))
    return c


log = []
sheet = []
for src, label, names in MAP:
    p = os.path.join(extra, src[6:]) if src.startswith("extra:") else os.path.join(dump, src)
    fr_raw = frames(p)
    fr = {w: v[0] for w, v in fr_raw.items()}
    r = {}
    r[16] = fr[16] if 16 in fr else fr[32].resize((16, 16), Image.LANCZOS)
    r[32] = fr[32] if 32 in fr else nn(r[16], 2)
    # 48: native if present, else crisp 32 centred? Windows 2000 itself shows 32 frames at 48 by
    # stretching; use nearest 1.5x would be uneven, so take the native 48 or a Lanczos of 32.
    r[48] = fr[48] if 48 in fr else fr[32].resize((48, 48), Image.LANCZOS)
    r[22] = pad(r[16], 22)
    r[24] = pad(r[16], 24)
    hi = {s: nn(r[s], 2) for s in (16, 22, 24, 32)}
    hi[48] = nn(fr[48], 2) if 48 in fr else nn(fr[32], 3)
    for scale, imgs in ((1, r), (2, hi)):
        for s, im in imgs.items():
            d = os.path.join(root, "usr/share/icons/Win2K", f"{s}x{s}" + ("" if scale == 1 else "@2"), "apps")
            os.makedirs(d, exist_ok=True)
            im.save(os.path.join(d, names[0] + ".png"), optimize=True)
            for n in names[1:]:
                l = os.path.join(d, n + ".png")
                if os.path.lexists(l):
                    os.remove(l)
                os.symlink(names[0] + ".png", l)
    log.append((src, label, ",".join(f"{w}px/{fr_raw[w][1]}bpp" for w in sorted(fr_raw)), " ".join(names)))
    sheet.append((label, r, hi))

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "refs", "ICONS-BUILD-LOG.tsv"), "w") as fh:
    fh.write("source\tWindows 2000 name\tnative frames\ticon names\n")
    for row in log:
        fh.write("\t".join(row) + "\n")

if contact:
    from PIL import ImageDraw
    W, H = 130 * len(sheet), 200
    c = Image.new("RGBA", (W, H), (0x3A, 0x6E, 0xA5, 255))
    dr = ImageDraw.Draw(c)
    for i, (label, r, hi) in enumerate(sheet):
        x = i * 130 + 6
        c.alpha_composite(r[16], (x, 8)); c.alpha_composite(r[32], (x + 20, 8)); c.alpha_composite(r[48], (x + 56, 8))
        c.alpha_composite(hi[32], (x, 64)); c.alpha_composite(hi[16], (x + 68, 64))
        dr.text((x, 180), label, fill=(255, 255, 255, 255))
    c.save(contact)
for row in log:
    print("\t".join(row))
