"""QA proposal: recolor PANELESS bevel assets to the Win2K 'Windows Standard' palette.
usage: fix_assets.py SRC_ASSETS_DIR OUT_DIR
- #000000 pixels that sit directly inside a #808080 edge (sunken inner-dark line) -> #404040 (ButtonDkShadow)
- #000000 pixels on the outer bottom/right edge of raised bevels -> #404040
- #dfdfdf -> #d4d0c8 (Win2K ButtonLight == ButtonFace)
- frame_inset.png -> etched group-box border (808080 + ffffff), as Win2K GroupBox
Glyphs (check marks, arrows, radio dots) stay #000000.
"""
import sys, os, glob
from PIL import Image
src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
G, K, D, L, F, W = (128,128,128,255), (0,0,0,255), (64,64,64,255), (223,223,223,255), (212,208,200,255), (255,255,255,255)
C = (192,192,192,255)
names = ['entry.png', 'frame_outset.png', 'notebook_bottom.png', 'notebook_bottom_checked.png', 'notebook_left.png',
         'notebook_left_checked.png', 'notebook_right.png', 'notebook_right_checked.png', 'notebook_top.png',
         'notebook_top_checked.png', 'scale.png', 'window_decoration.png'] + \
        [os.path.basename(p) for p in glob.glob(os.path.join(src, 'checkbox-*.png')) + glob.glob(os.path.join(src, 'radio-*.png'))]
for n in names:
    im = Image.open(os.path.join(src, n)).convert('RGBA'); px = im.load(); w, h = im.size
    o = im.copy(); po = o.load()
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            if p == L or (p == C and n != "frame_inset.png"): po[x, y] = F
            elif p == K:
                nb = [px[x-1, y] if x > 0 else None, px[x, y-1] if y > 0 else None]
                outer_br = x == w - 1 or y == h - 1 or (x+1 < w and px[x+1, y][3] == 0) or (y+1 < h and px[x, y+1][3] == 0)
                if G in nb or outer_br: po[x, y] = D
    o.save(os.path.join(out, n))
# etched group box
im = Image.new('RGBA', (16, 16), F); px = im.load()
for i in range(16):
    px[i, 0] = G; px[0, i] = G; px[i, 14] = G; px[14, i] = G
    if i >= 1: px[i, 1] = W; px[1, i] = W
    px[i, 15] = W; px[15, i] = W
px[14, 0] = G; px[0, 14] = G; px[15, 0] = W; px[0, 15] = W
im.save(os.path.join(out, 'frame_inset.png'))
print('wrote', len(names) + 1, 'files to', out)
