#!/usr/bin/env python3
"""images_office2000.zip -> images_office2000_svg.zip: every PNG as pixel-exact SVG (one rect per
horizontal run, crispEdges), so LibreOffice renders the 16x16 art crisp at 2x (it smooth-scales PNGs).
The last rect lies outside the picture on purpose: LibreOffice draws a picture that stays inside its area half a dot off on
a canvas one dot too big (17x17, every edge soft), and one that sticks out exactly in place, with the rest cut off.
Usage: png2svgzip.py <in.zip> <out.zip>"""
import io, sys, zipfile
from PIL import Image
zi = zipfile.ZipFile(sys.argv[1])
with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as zo:
    for n in zi.namelist():
        if n == "links.txt":
            zo.writestr(n, zi.read(n).decode().replace(".png", ".svg"))
            continue
        im = Image.open(io.BytesIO(zi.read(n))).convert("RGBA")
        w, h = im.size; px = im.load(); rects = []
        for y in range(h):
            x = 0
            while x < w:
                c = px[x, y]
                if c[3] == 0:
                    x += 1; continue
                x2 = x
                while x2 + 1 < w and px[x2 + 1, y] == c:
                    x2 += 1
                op = "" if c[3] == 255 else f' fill-opacity="{c[3]/255:.3f}"'
                rects.append(f'<rect x="{x}" y="{y}" width="{x2-x+1}" height="1" fill="#{c[0]:02x}{c[1]:02x}{c[2]:02x}"{op}/>')
                x = x2 + 1
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
               f'shape-rendering="crispEdges">' + "".join(rects) +
               ("" if n.startswith("sw/") else f'<rect x="{w}" y="{h}" width="1" height="1" fill="#000000"/>') + "</svg>")
        zo.writestr(n[:-4] + ".svg", svg)
print("ok", sys.argv[2])
