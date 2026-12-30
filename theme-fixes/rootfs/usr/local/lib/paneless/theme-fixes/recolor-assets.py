#!/usr/bin/env python3
"""PANELESS theme-fixes: recolour the PANELESS (Chicago95-derived) bevel PNGs from the Windows 95/98
palette to the Windows 2000 "Windows Standard" palette, in place. Based on qa/fix_assets.py.
usage: recolor-assets.py THEME_DIR   (e.g. /usr/share/themes/PANELESS)
  #c0c0c0 / #dfdfdf (Win95 ButtonFace / ButtonLight) -> #d4d0c8
  #94918c (Chicago95 grey)                             -> #808080
  #000080 (Win95 Hilight)                              -> #0a246a
  #000000 bevel rings (inner-dark line next to #808080, or the outer bottom/right edge) -> #404040
  glyphs (check marks, arrows, radio dots) stay #000000
Also writes frame_inset.png as an etched Win2K group box, and the spin-button arrow glyphs
(spin-{up,down}[-disabled][@2].png) used by paneless-fixes.css. Idempotent (marker file)."""
import sys, os, glob
from PIL import Image
theme = sys.argv[1]
mark = os.path.join(theme, ".paneless-theme-fixes-assets")
G, K, D, F, W = (128,128,128,255), (0,0,0,255), (64,64,64,255), (212,208,200,255), (255,255,255,255)
MAP = {(192,192,192): (212,208,200), (223,223,223): (212,208,200), (148,145,140): (128,128,128), (0,0,128): (10,36,106)}
SCROLL = {**MAP, (208,208,208): (212,208,200)}                   # the scroll boxes' own light grey (every GTK 3 scroll bar had a wrong outer line)
SKIP = ("branding", "paneless-sheet-", "status_badge", "hglass", "Wait", "folders", "test.png", "Untitled", "thumbnail", "expander",
        "arrow-", "combobox-arrow", "vcl-combobox-arrow", "icon-", "paneless-btn", "paneless-tab")   # the last two are finished: measured on real pictures

def fix(path):
    im = Image.open(path).convert("RGBA"); px = im.load(); w, h = im.size
    o = im.copy(); po = o.load(); changed = False
    table = SCROLL if os.path.basename(os.path.dirname(path)) == "scrollbar" else MAP
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            if p[3] == 0: continue
            if p[:3] in table:
                po[x, y] = table[p[:3]] + (p[3],); changed = True
            elif p == K:
                nb = [px[x-1, y] if x > 0 else None, px[x, y-1] if y > 0 else None]
                outer_br = x == w-1 or y == h-1 or (x+1 < w and px[x+1, y][3] == 0) or (y+1 < h and px[x, y+1][3] == 0)
                # a ring is a run: require a black neighbour along the edge direction too
                run = (x+1 < w and px[x+1, y] == K) or (y+1 < h and px[x, y+1] == K) or (x > 0 and px[x-1, y] == K) or (y > 0 and px[x, y-1] == K)
                if (G in nb or outer_br) and run:
                    po[x, y] = D; changed = True
    if changed: o.save(path)
    return changed

if os.path.exists(mark):
    print("assets already recoloured:", theme); sys.exit(0)
files = []
for sub in ("gtk-3.0/assets", "gtk-3.0/scrollbar", "gtk-3.0/buttons", "gtk-2.0"):
    files += glob.glob(os.path.join(theme, sub, "**", "*.png"), recursive=True)
n = 0
for f in sorted(set(files)):
    if any(s in os.path.basename(f) for s in SKIP): continue
    n += fix(f)

# etched group box (Win2K GroupBox: #808080 line with a #ffffff line below/right)
im = Image.new("RGBA", (16, 16), F); px = im.load()
for i in range(16):
    px[i, 0] = G; px[0, i] = G; px[i, 14] = G; px[14, i] = G
    if i >= 1: px[i, 1] = W; px[1, i] = W
    px[i, 15] = W; px[15, i] = W
px[14, 0] = G; px[0, 14] = G; px[15, 0] = W; px[0, 15] = W; px[15, 14] = W; px[14, 15] = W
im.save(os.path.join(theme, "gtk-3.0/assets/frame_inset.png"))

# sunken edge of lists and text boxes with scroll bars (WS_EX_CLIENTEDGE); see-through inside, so greyed boxes keep their colour
im = Image.new("RGBA", (8, 8), (0, 0, 0, 0)); px = im.load()
for a, b, tl, br in ((0, 7, G, W), (1, 6, D, F)):
    for i in range(a, b + 1): px[i, a] = tl; px[a, i] = tl
    for i in range(a, b + 1): px[i, b] = br; px[b, i] = br
im.save(os.path.join(theme, "gtk-3.0/assets/paneless-sunken.png"))
im.resize((16, 16), Image.NEAREST).save(os.path.join(theme, "gtk-3.0/assets/paneless-sunken@2.png"))

# spin buttons: Win2K up-down control halves, 16x8 each (raised bevel + 5x3 glyph), drawn as
# background images because GTK3 spin "buttons" are gadgets with a fixed 16px icon slot
def spin(scale, up, state):
    w, h = 16, 8
    im = Image.new("RGBA", (w * scale, h * scale), F); px = im.load()
    def put(x, y, c):
        for dy in range(scale):
            for dx in range(scale): px[x*scale+dx, y*scale+dy] = c
    if state == "pressed":
        for i in range(w): put(i, 0, G); put(i, h-1, G)
        for j in range(h): put(0, j, G); put(w-1, j, G)
    else:
        for i in range(w): put(i, 0, F); put(i, 1, W) if 1 <= i < w-1 else None; put(i, h-1, D); put(i, h-2, G) if 1 <= i < w-1 else None
        for j in range(h): put(0, j, F); put(1, j, W) if 1 <= j < h-1 else None; put(w-1, j, D); put(w-2, j, G) if 1 <= j < h-1 else None
        put(w-1, 0, D); put(0, h-1, D) if False else None
    rows = [(5, 9), (6, 8), (7, 7)]
    if up: rows = rows[::-1]
    off = 1 if state == "pressed" else 0
    y0 = 2 + off if up else 2 + off
    for r, (a, b) in enumerate(rows):
        for x in range(a, b + 1):
            if state == "disabled":
                put(x + 1, y0 + r + 1, W)
            put(x + off, y0 + r, (128, 128, 128, 255) if state == "disabled" else (0, 0, 0, 255))
    return im
a = os.path.join(theme, "gtk-3.0/assets")
for s_, suf in ((1, ""), (2, "@2")):
    for up, nm in ((True, "up"), (False, "down")):
        for st in ("normal", "pressed", "disabled"):
            spin(s_, up, st).save(os.path.join(a, "spin-%s%s%s.png" % (nm, "" if st == "normal" else "-" + st, suf)))
# sunken (pressed/checked) buttons: Win2K's outer top-left line is #404040, not black; the checked
# taskbar button's face starts right under the grey line (its dither shows through row 2)
for nm in ("button_pressed.png", "toggle_pressed.png"):
    fp = os.path.join(theme, "gtk-3.0/buttons", nm)
    if not os.path.exists(fp): continue
    im = Image.open(fp).convert("RGBA"); px = im.load(); w, h = im.size
    for y in range(h):
        for x in range(w):
            if (x == 0 or y == 0) and px[x, y][:3] == (0, 0, 0): px[x, y] = (64, 64, 64, 255)
    if nm == "toggle_pressed.png":
        for x in range(2, w - 2):
            if px[x, 2][:3] == (255, 255, 255): px[x, 2] = (0, 0, 0, 0)
    im.save(fp)
# active taskbar button: Win2K 1px white / #d4d0c8 checkerboard (+@2 with 2x2 device-pixel cells)
for sc, suf in ((1, ""), (2, "@2")):
    im = Image.new("RGBA", (2 * sc, 2 * sc)); px = im.load()
    for y in range(2 * sc):
        for x in range(2 * sc):
            px[x, y] = (255, 255, 255, 255) if ((x // sc) + (y // sc)) % 2 == 0 else (212, 208, 200, 255)
    im.save(os.path.join(a, "paneless-dither%s.png" % suf))
open(mark, "w").write("recoloured by theme-fixes/recolor-assets.py\n")
print("recoloured %d PNGs in %s" % (n, theme))
