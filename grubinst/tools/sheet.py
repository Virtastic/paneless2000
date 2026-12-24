"""sheet.py OUT.png TITLE IMG [IMG...] [--cols N] [--w W] : labelled contact sheet / side-by-side compare."""
import sys, os
from PIL import Image, ImageDraw
args = sys.argv[1:]
cols = 4; w = 320
if "--cols" in args: i = args.index("--cols"); cols = int(args[i+1]); del args[i:i+2]
if "--w" in args: i = args.index("--w"); w = int(args[i+1]); del args[i:i+2]
out, title, imgs = args[0], args[1], args[2:]
ims = []
for p in imgs:
    lab = os.path.basename(p)
    if "=" in p: lab, p = p.split("=", 1)
    im = Image.open(p).convert("RGB"); h = int(im.height * w / im.width)
    ims.append((lab, im.resize((w, h), Image.LANCZOS)))
cell_h = max(im.height for _, im in ims) + 18
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (w + 6) + 6, rows * cell_h + 26), (40, 40, 40))
d = ImageDraw.Draw(sheet); d.text((6, 6), title, fill=(255, 255, 0))
for k, (lab, im) in enumerate(ims):
    x = 6 + (k % cols) * (w + 6); y = 26 + (k // cols) * cell_h
    d.text((x, y), lab, fill=(255, 255, 255)); sheet.paste(im, (x, y + 14))
sheet.save(out); print(out)
