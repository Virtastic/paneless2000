#!/usr/bin/env python3
"""Turn a Windows 2000 boot-screen capture into the theme's boot.png / block.png.

Input: a screenshot or video frame of the Win2K "Starting up..." screen, any size,
pillarboxed or not. Output (640x480, native Win2K geometry):
  boot.png  - the splash with the progress bar emptied (Plymouth animates it)
  block.png - one 8x8 progress segment, colour sampled from the capture
Usage: prepare-reference.py <capture.(jpg|png)> <outdir>

Geometry (native 640x480 frame, measured from captures):
  blue band y=417..427, grey panel below, progress trough x=271..437 y=436..446,
  segments 8x8 px every 9 px starting at (273,437).
"""
import sys
from PIL import Image, ImageFilter
import numpy as np

src, out = sys.argv[1:3]
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(int)

# 1. find the 4:3 card (drop black pillarbox/letterbox)
lum = a.sum(axis=2)
cols = np.where(lum.mean(axis=0) > 60)[0]
rows = np.where(lum.mean(axis=1) > 60)[0]
x0, x1, y0, y1 = cols[0], cols[-1] + 1, rows[0], rows[-1] + 1
card = im.crop((x0, y0, x1, y1))
scale = card.width / 640.0

# 2. sample segment colour from the capture's filled blocks before resizing
seg = np.asarray(card).reshape(-1, 3)
blue_mask = (seg[:, 2] > 110) & (seg[:, 0] < 40) & (seg[:, 1] < 60)
seg_rgb = tuple(int(v) for v in np.median(seg[blue_mask], axis=0)) if blue_mask.any() else (0, 24, 140)

# 3. resize to native 640x480 and clean JPEG ringing on flat areas
card = card.resize((640, 480), Image.LANCZOS)
c = np.asarray(card).astype(int)
panel = np.median(c[455:475, 20:200].reshape(-1, 3), axis=0).astype(int)
white = (c > 238).all(axis=2)
c[white] = 255
near_panel = (np.abs(c - panel).sum(axis=2) < 24)
near_panel[:428, :] = False                     # only below the band
c[near_panel] = panel
# 4. empty the progress trough (the capture has it part-filled)
c[436:447, 270:440] = panel
boot = Image.fromarray(c.astype("uint8"))
boot.save(f"{out}/boot.png")

Image.new("RGB", (8, 8), seg_rgb).save(f"{out}/block.png")
print(f"card {x0},{y0}-{x1},{y1} scale {scale:.2f}; panel {tuple(panel)}; segment {seg_rgb}")
