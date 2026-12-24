#!/usr/bin/env python3
"""compare.py OUT.png REAL.gif OURS.png x0 y0 x1 y1: real Office 2000 at the left, ours at the right (needs PIL)"""
import sys
from PIL import Image
a = Image.open(sys.argv[2]).convert("RGB"); b = Image.open(sys.argv[3]).convert("RGB").crop(tuple(map(int, sys.argv[4:8])))
w = Image.new("RGB", (a.width + b.width + 30, max(a.height, b.height) + 20), "white")
w.paste(a, (10, 10)); w.paste(b, (a.width + 20, 10)); w.save(sys.argv[1])
