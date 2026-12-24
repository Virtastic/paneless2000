# montage.py out.png a.png b.png c.png d.png : 2x2 grid at half size
import sys
from PIL import Image
out, fs = sys.argv[1], sys.argv[2:]
ims = [Image.open(f).convert('RGB') for f in fs]
w, h = ims[0].width // 2, ims[0].height // 2
W = Image.new('RGB', (w * 2, h * ((len(ims) + 1) // 2)), 'white')
for i, im in enumerate(ims):
    W.paste(im.resize((w, h), Image.LANCZOS), ((i % 2) * w, (i // 2) * h))
W.save(out)
