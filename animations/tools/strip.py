# strip.py OUT.png DIR [n] [scale] [title]: film strip of n frames spread over the changed frames, each with its time
import sys, os, glob
from PIL import Image, ImageDraw
out, d = sys.argv[1:3]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 8; sc = float(sys.argv[4]) if len(sys.argv) > 4 else 1; title = sys.argv[5] if len(sys.argv) > 5 else ""
fs = sorted(glob.glob(d + "/*.ppm")); t0 = int(os.environ.get("T0", 0)); t1 = int(os.environ.get("T1", 1 << 30))
fs = [f for f in fs if t0 <= int(os.path.basename(f)[:-4]) <= t1]
if len(fs) > n: fs = [fs[round(i * (len(fs) - 1) / (n - 1))] for i in range(n)]
crop = os.environ.get("CROP"); ims = [Image.open(f).convert("RGB") for f in fs]
if crop: x, y, w, h = map(int, crop.split(",")); ims = [i.crop((x, y, x + w, y + h)) for i in ims]
if sc != 1: ims = [i.resize((round(i.width * sc), round(i.height * sc)), Image.LANCZOS if sc < 1 else Image.NEAREST) for i in ims]
w, h = ims[0].size; cols = int(os.environ.get("COLS", len(ims))); rows = -(-len(ims) // cols)
S = Image.new("RGB", (cols * (w + 6) + 6, rows * (h + 20) + 22), "white"); D = ImageDraw.Draw(S)
D.text((6, 4), title, fill="black"); base = int(os.environ.get("BASE", os.path.basename(fs[0])[:-4]))
for k, (f, i) in enumerate(zip(fs, ims)):
    x, y = 6 + (k % cols) * (w + 6), 20 + (k // cols) * (h + 20); S.paste(i, (x, y + 14)); D.text((x, y), "%d ms" % (int(os.path.basename(f)[:-4]) - base), fill="black")
S.save(out)
