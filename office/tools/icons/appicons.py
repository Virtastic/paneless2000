#!/usr/bin/env python3
"""Redrawn Office 2000-style application + document icons (no authentic source on the Win2K CD).
Writes into <rootfs>/usr/share/icons/Win2K/<size>{,@2}/{apps,mimetypes}/. Usage: appicons.py <rootfs>"""
import os, sys
from PIL import Image, ImageDraw
R = sys.argv[1]
K, W, D, L = (0, 0, 0, 255), (255, 255, 255, 255), (128, 128, 128, 255), (192, 192, 192, 255)
APPS = {  # tile colour, dark edge, light edge
    "winword": ((0, 0, 255, 255), (0, 0, 128, 255), (96, 128, 255, 255)),
    "excel": ((0, 128, 0, 255), (0, 64, 0, 255), (64, 192, 64, 255)),
    "powerpnt": ((255, 96, 0, 255), (160, 32, 0, 255), (255, 176, 96, 255)),
}
# 16px glyphs inside a 9x9 tile interior
G16 = {
    "winword": ["W...W.W", "W...W.W", "W.W.W.W", "W.W.W.W", ".W.W.W.", ".W.W.W.", "......."],
    "excel":   ["W.....W", ".W...W.", "..W.W..", "...W...", "..W.W..", ".W...W.", "W.....W"],
    "powerpnt": ["..WWW..", ".WWW.W.", "WWWW..W", "WWWWWWW", "WWWWWWW", ".WWWWW.", "..WWW.."],
}

def page(dr, x0, y0, x1, y1, fold, lines=True):
    dr.polygon([(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)], fill=W, outline=K)
    dr.line([(x1 - fold, y0), (x1 - fold, y0 + fold), (x1, y0 + fold)], fill=K)
    if lines:
        for y in range(y0 + fold + 2, y1 - 1, 2):
            dr.line([(x0 + 2 + (x1 - x0) // 3, y), (x1 - 2, y)], fill=D)

def tile(dr, x0, y0, s, app):
    c, dk, lt = APPS[app]
    dr.rectangle([x0, y0, x0 + s - 1, y0 + s - 1], fill=c, outline=dk)
    dr.line([(x0, y0), (x0 + s - 1, y0)], fill=lt)
    dr.line([(x0, y0), (x0, y0 + s - 1)], fill=lt)

def glyph(im, dr, x0, y0, s, app):
    """letter/pie inside tile of size s at (x0,y0)."""
    if s <= 10:
        px = im.load()
        for j, row in enumerate(G16[app]):
            for i, ch in enumerate(row):
                if ch == "W":
                    px[x0 + 1 + i, y0 + 1 + j] = W
        return
    m = s // 5
    a, b = x0 + m, y0 + m
    e, f = x0 + s - 1 - m, y0 + s - 1 - m
    w = max(2, s // 8)
    if app == "winword":
        pts = [(a, b), (a + (e - a) // 4, f), ((a + e) // 2, b + (f - b) // 3), (e - (e - a) // 4, f), (e, b)]
        for p, q in zip(pts, pts[1:]):
            dr.line([p, q], fill=W, width=w)
    elif app == "excel":
        dr.line([(a, b), (e, f)], fill=W, width=w + 1)
        dr.line([(a, f), (e, b)], fill=W, width=w + 1)
    else:
        dr.pieslice([a, b, e, f], 300, 270 + 360, fill=W)
        dr.pieslice([a + w, b - w, e + w, f - w], 270, 300 + 0, fill=W)

def app_icon(app, n):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    if n == 16:
        page(dr, 5, 1, 14, 15, 3, lines=False)
        for y in (6, 8, 10, 12):
            dr.line([(11, y), (12, y)], fill=D)
        tile(dr, 0, 3, 10, app); glyph(im, dr, 0, 3, 10, app)
    else:
        u = n / 32
        page(dr, int(10 * u), int(1 * u), n - 2, n - 2, int(7 * u))
        s = int(20 * u)
        tile(dr, 0, int(6 * u), s, app); glyph(im, dr, 0, int(6 * u), s, app)
    return im

def doc_icon(app, n):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    u = n / 32
    page(dr, int(5 * u), 0, n - int(5 * u), n - 1, max(3, int(8 * u)))
    if n == 16:
        tile(dr, 1, 6, 10, app); glyph(im, dr, 1, 6, 10, app)
    else:
        s = int(18 * u)
        tile(dr, int(2 * u), n - s - int(2 * u), s, app); glyph(im, dr, int(2 * u), n - s - int(2 * u), s, app)
    return im

MIME = {
    "winword": ["application-msword", "application-vnd.ms-word", "application-rtf", "text-rtf",
                "application-vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application-vnd.openxmlformats-officedocument.wordprocessingml.template",
                "application-msword-template", "application-vnd.ms-word.document.macroenabled.12"],
    "excel": ["application-vnd.ms-excel", "application-msexcel", "text-csv",
              "application-vnd.openxmlformats-officedocument.spreadsheetml.sheet",
              "application-vnd.openxmlformats-officedocument.spreadsheetml.template",
              "application-vnd.ms-excel.sheet.macroenabled.12"],
    "powerpnt": ["application-vnd.ms-powerpoint", "application-mspowerpoint",
                 "application-vnd.openxmlformats-officedocument.presentationml.presentation",
                 "application-vnd.openxmlformats-officedocument.presentationml.slideshow",
                 "application-vnd.openxmlformats-officedocument.presentationml.template"],
}
LOAPP = {"winword": "libreoffice-writer", "excel": "libreoffice-calc", "powerpnt": "libreoffice-impress"}
base = f"{R}/usr/share/icons/Win2K"
sheet = Image.new("RGBA", (6 * 56 + 8, 2 * 56 + 8), (0, 128, 128, 255))
for i, app in enumerate(APPS):
    for n in (16, 22, 24, 32, 48):
        a = app_icon(app, n) if n in (16, 32, 48) else None
        if a is None:   # 22/24: 16px art centred (Win2K had no such sizes)
            a = Image.new("RGBA", (n, n), (0, 0, 0, 0)); a.paste(app_icon(app, 16), ((n - 16) // 2, (n - 16) // 2))
        d = doc_icon(app, n) if n in (16, 32, 48) else None
        if d is None:
            d = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d.paste(doc_icon(app, 16), ((n - 16) // 2, (n - 16) // 2))
        for sc in (1, 2):
            sub = f"{n}x{n}" + ("@2" if sc == 2 else "")
            A = a if sc == 1 else a.resize((n * 2, n * 2), Image.NEAREST)
            Dm = d if sc == 1 else d.resize((n * 2, n * 2), Image.NEAREST)
            os.makedirs(f"{base}/{sub}/apps", exist_ok=True); os.makedirs(f"{base}/{sub}/mimetypes", exist_ok=True)
            A.save(f"{base}/{sub}/apps/msoffice-{app}.png")
            for alias in (LOAPP[app],):
                p = f"{base}/{sub}/apps/{alias}.png"
                if os.path.lexists(p): os.remove(p)
                os.symlink(f"msoffice-{app}.png", p)
            Dm.save(f"{base}/{sub}/mimetypes/msoffice-{app}-doc.png")
            for m in MIME[app]:
                p = f"{base}/{sub}/mimetypes/{m}.png"
                if os.path.lexists(p): os.remove(p)
                os.symlink(f"msoffice-{app}-doc.png", p)
    for j, n in enumerate((16, 32, 48)):
        sheet.alpha_composite(app_icon(app, n), (8 + (i * 3 + j) * 37 // 1, 8))
        sheet.alpha_composite(doc_icon(app, n), (8 + (i * 3 + j) * 37 // 1, 64))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "screenshots", "appicons-preview.png")
sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(out)
print("ok", out)
