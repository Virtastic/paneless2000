#!/usr/bin/env python3
# Build office-ppt/compare-*.png: real PowerPoint 2000 reference (left) vs PANELESS Impress (right)
import sys, os
from PIL import Image, ImageDraw, ImageFont
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R, S = P + "/refs/", P + "/shots/"
try:
    F = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans.ttf", 16)
except Exception:
    F = ImageFont.load_default()

def comp(name, ref, mine, crop=None, h=None, refscale=None):
    a = Image.open(R + ref).convert("RGB")
    b = Image.open(S + mine).convert("RGB")
    if crop: b = b.crop(crop)
    if refscale: a = a.resize((int(a.width * refscale), int(a.height * refscale)), Image.LANCZOS)
    H = h or max(a.height, b.height)
    def fit(im):
        return im if im.height == H else im.resize((int(im.width * H / im.height), H), Image.LANCZOS)
    a2, b2 = fit(a), fit(b)
    W = a2.width + b2.width + 30
    c = Image.new("RGB", (W, H + 40), "white")
    c.paste(a2, (10, 34)); c.paste(b2, (a2.width + 20, 34))
    d = ImageDraw.Draw(c)
    d.text((10, 8), "Real PowerPoint 2000 / Win2K", fill="black", font=F)
    d.text((a2.width + 20, 8), "PANELESS (%s)" % mine.replace(".png", ""), fill="black", font=F)
    c.save(P + "/compare-%s.png" % name)
    print("compare-%s.png" % name, c.size)

comp("startup-dialog-1x", "csun-startup-dialog.gif", "st1-1x.png", (331, 184, 698, 581))
comp("startup-dialog-2x", "csun-startup-dialog.gif", "st-mru-2x.png", (846, 412, 1566, 1180))
comp("new-slide-1x", "csun-new-slide.gif", "ns1-1x.png", (265, 243, 766, 521))
comp("new-slide-2x", "csun-new-slide.gif", "ns-2x.png", (700, 512, 1712, 1076))
comp("normal-view-1x", "csun-normal-view-blank.gif", "new-1x.png", h=600)
comp("normal-view-2x", "csun-normal-view-blank.gif", "imp-2x.png", h=800)
comp("outline-view-2x", "csun-outline-view.gif", "outline-2x.png", h=700)
