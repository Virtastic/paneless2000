# Extract the 16 Paint tool glyphs (16x16) from a real Win2K mspaint screenshot.
import sys
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert('RGB')
PAL = [(0,0,0),(128,0,0),(0,128,0),(128,128,0),(0,0,128),(128,0,128),(0,128,128),(192,192,192),
       (128,128,128),(255,0,0),(0,255,0),(255,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,255)]
FACE = (208, 208, 200)
def snap(p):
    return min(PAL, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, p)))
strip = Image.new('RGBA', (16 * 16, 16), (0, 0, 0, 0))
for i in range(16):
    bx, by = 8 + (i % 2) * 25, 42 + (i // 2) * 25
    pressed = i == 6
    ox = oy = 5 if pressed else 4
    for y in range(16):
        for x in range(16):
            p = im.getpixel((bx + ox + x, by + oy + y))
            if p == FACE:
                continue
            q = snap(p)
            if pressed and q == (255, 255, 255):
                continue
            strip.putpixel((i * 16 + x, y), q + (255,))
strip.save(out)
print(out)
