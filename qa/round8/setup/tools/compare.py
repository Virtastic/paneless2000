#!/usr/bin/env python3
"""compare.py SHOTS OUTDIR : compare-*.png from SHOTS/{before,after}-{1x,2x}/*.png, SHOTS/wel-{old,new}-{1,2}.png and the reference screens."""
import sys, os
from PIL import Image, ImageDraw, ImageFont
S, O = sys.argv[1:3]; P = os.path.normpath(os.path.dirname(os.path.abspath(__file__)) + "/../../../..")
REF = {"copy": "gbg-installation-copying-win2000pro", "finish": "gbg-installation-complete-win2000pro"}
F = ImageFont.load_default(16)



def win(name, when, k):
    im = Image.open("%s/%s-%dx/%s.png" % (S, when, k, name)).convert("RGB")
    x, y = {("before", 1): (391, 219), ("after", 1): (388, 207), ("before", 2): (702, 438), ("after", 2): (696, 414)}[when, k]
    return im.crop((x, y, x + 504 * k, y + 386 * k))


def ref(name, k=1):
    im = Image.open("%s/installer/refs/%s.png" % (P, REF[name])).convert("RGB").crop((68, 47, 68 + 504, 47 + 386))
    return im.resize((504 * k, 386 * k), Image.NEAREST)


def sheet(out, rows, heads):
    g = 14; cw = [max(r[i].width for r in rows if r[i]) for i in range(len(heads))]
    W, H = sum(cw) + g * (len(cw) + 1), 34 + sum(max(c.height for c in r if c) + g for r in rows)
    im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im); y = 34; x = g
    for h, w in zip(heads, cw):
        d.text((x, 8), h, "black", F); x += w + g
    for r in rows:
        x = g
        for c, w in zip(r, cw):
            if c:
                im.paste(c, (x, y))
            x += w + g
        y += max(c.height for c in r if c) + g
    im.save("%s/compare-%s.png" % (O, out)); print(out, im.size)


def zoom(im, box, f):
    return im.crop(box).resize(((box[2] - box[0]) * f, (box[3] - box[1]) * f), Image.NEAREST)


three = ["before", "after", "real Windows 2000"]
for n in ("copy", "finish"):
    a, b, c = win(n, "before", 1), win(n, "after", 1), ref(n)
    parts = [(0, 0, 130, 30), (400, 0, 504, 84), (240, 340, 504, 386)] + ([] if n == "copy" else [(40, 40, 170, 140)])
    sheet(n + "-1x", [[a, b, c]] + [[zoom(i, q, 3 if q[2] - q[0] > 150 else 4) for i in (a, b, c)] for q in parts] + ([[zoom(a, (40, 305, 220, 330), 3), zoom(b, (40, 305, 220, 330), 3), zoom(c, (40, 180, 220, 205), 3)]] if n == "copy" else []), three)
    sheet(n + "-2x", [[win(n, "before", 2), win(n, "after", 2), ref(n, 2)]], ["before, 2x", "after, 2x", "real Windows 2000, every pixel doubled"])
pages = ["regional", "network", "personalize-empty", "account", "datetime", "disks", "confirm", "final-tasks", "failed", "prepare", "slide2", "slide3", "slide4"]
for k in (1, 2):
    for i, part in enumerate((pages[:4], pages[4:8], pages[8:])):
        f = lambda im: im if k == 1 else im.resize((im.width * 3 // 4, im.height * 3 // 4), Image.LANCZOS)
        sheet("pages%d-%dx" % (i + 1, k), [[f(win(n, w, k)) for w in ("before", "after")] for n in part], ["before" + (", 2x (shown at 3/4)" if k == 2 else ""), "after"])
ms = Image.open(P + "/installer3/refs/ms-fig4.5-productkey.gif").convert("RGB")
sheet("fields-1x", [[win("account", "before", 1), win("account", "after", 1), ms]], ["before", "after", "real Windows 2000 (Microsoft's own figure: product key)"])
bx = lambda n, w, k: Image.open("%s/%s-%dx/%s.png" % (S, w, k, n)).convert("RGB")
for k in (1, 2):
    r = []
    for n in ("box-name", "box-quit", "box-locale", "datetime-list"):
        r.append([bx(n, w, k).crop((300, 195, 980, 620) if k == 1 else (520, 390, 1880, 1230)) for w in ("before", "after")])
    sheet("boxes-%dx" % k, r, ["before", "after"])
wel = [Image.open("%s/wel-%s-1.png" % (S, v)).convert("RGB") for v in ("old", "new")] + [Image.open("%s/installer/refs/%s.png" % (P, REF["finish"])).convert("RGB")]
sheet("welcome-1x", [wel, [zoom(i, (68 + 400, 47, 68 + 504, 47 + 30), 5) for i in wel], [zoom(i, (68 + 246, 47 + 340, 68 + 414, 47 + 380), 3) for i in wel]], ["before", "after", "real Windows 2000 (its last page)"])
sheet("welcome-2x", [[Image.open("%s/wel-%s-2.png" % (S, v)).convert("RGB") for v in ("old", "new")]], ["before, 2x", "after, 2x"])
