#!/usr/bin/env python3
"""smallpair.py OUT OURS REF : both side by side in the size of ours; the reference exists only reduced and is enlarged"""
import sys, numpy as np
from PIL import Image
a = Image.open(sys.argv[2]).convert("RGB"); r = Image.open(sys.argv[3]).convert("RGB")
p = np.asarray(r.convert("L")).astype(int); ys, xs = np.nonzero(p < 250); r = r.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
small = a.resize(r.size, Image.LANCZOS).resize(a.size, Image.BICUBIC)
W = Image.new("RGB", (3 * a.width + 16, a.height), "white"); W.paste(a, (0, 0)); W.paste(small, (a.width + 8, 0)); W.paste(r.resize(a.size, Image.BICUBIC), (2 * a.width + 16, 0)); W.save(sys.argv[1])
