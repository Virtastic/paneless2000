"""compare.py ours.png ref.png out.png [--k N] [--label TEXT]
Auto-crops `ours` to the dialog (everything that isn't the desktop colour / black), scales the
reference to the same height when its size differs (scaled TechNet captures), and writes
ours | real Win2K side by side, both enlarged k times (nearest neighbour)."""
import sys
from PIL import Image, ImageChops, ImageDraw
a = sys.argv[1:]
k = int(a[a.index("--k") + 1]) if "--k" in a else 2
label = a[a.index("--label") + 1] if "--label" in a else None
ours = Image.open(a[0]).convert("RGB")
for bg in ((58, 110, 165), (0, 0, 0)):
    diff = ImageChops.difference(ours, Image.new("RGB", ours.size, bg)).convert("L").point(lambda v: 255 if v else 0)
    bb = diff.getbbox()
    if bb and (bb[2] - bb[0]) < ours.width - 2:
        ours = ours.crop(bb)
        break
ref = Image.open(a[1]).convert("RGB") if a[1] != "-" else None
if ref is not None and abs(ref.height - ours.height) > 3:
    ref = ref.resize((round(ref.width * ours.height / ref.height), ours.height), Image.LANCZOS)
rw = ref.width if ref is not None else 0
W, H = ours.width + 8 + rw, max(ours.height, ref.height if ref is not None else 0) + 16
out = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(out)
d.text((2, 2), "PANELESS (ours)", fill=(0, 0, 0))
d.text((ours.width + 10, 2), label or "real Windows 2000", fill=(160, 0, 0))
out.paste(ours, (0, 16))
if ref is not None:
    out.paste(ref, (ours.width + 8, 16))
out.resize((W * k, H * k), Image.NEAREST).save(a[2])
