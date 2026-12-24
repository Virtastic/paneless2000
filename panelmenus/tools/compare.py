#!/usr/bin/env python3
"""compare.py SHOTS_DIR: writes compare-*.png. Left the fault in the last image, middle ours (1x, 2x), right what is known
of the real menu: no screenshot was found, so the labels in the CD's own programs and a real context menu for its look."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
W = sys.argv[1]; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
op = lambda n: Image.open(os.path.join(W, n)).convert("RGB")
real = Image.open(os.path.join(H, "..", "deskmenu", "refs", "sams-win2k-desktop-contextmenu.gif")).convert("RGB").crop((215, 120, 335, 290))
def make(out, title, cols):
    h = max(c[1].height for c in cols) + 60; w = sum(max(c[1].width, 230) + 16 for c in cols)
    o = Image.new("RGB", (w, h), "white"); d = ImageDraw.Draw(o); d.text((8, 6), title, fill="black"); x = 8
    for t, im in cols:
        d.text((x, 26), t, fill="#a00000"); o.paste(im, (x, 44)); x += max(im.width, 230) + 16
    o.save(os.path.join(H, out))
def text(s):
    im = Image.new("RGB", (330, 200), "#f4f4f4"); ImageDraw.Draw(im).multiline_text((8, 8), s, fill="black", spacing=4); return im
make("compare-start-menu.png", "Right click on the Start button (no real screenshot of this menu was found)", [
    ("trial6 (fault B7)", op("before.png").crop((0, 590, 215, 800))),
    ("ours, 1x", op("q-f-start.png").crop((0, 590, 215, 800))), ("ours, 2x", op("q-x2a.png").crop((0, 520, 330, 800))),
    ("labels in explorer.exe of the Windows 2000 CD", text("string table, next to each other:\n   O&pen All Users\n   E&xplore All Users\n\nshell32.dll / registry verbs of a folder:\n   &Open   (default, bold)\n   E&xplore\n   S&earch...")),
    ("real Win2K context menu (desktop): look", real)])
make("compare-quicklaunch-menu.png", "Right click on a Quick Launch button (no real screenshot of this menu was found)", [
    ("trial6 (fault B8)", op("before-ql.png").crop((60, 590, 275, 800))),
    ("ours, 1x, Send To open", op("q-f-send.png").crop((60, 590, 400, 800))), ("ours, 2x", op("q-x2b.png").crop((150, 370, 480, 800))),
    ("labels in shell32.dll of the Windows 2000 CD", text("item menu:\n   Cu&t\n   &Copy\n   ----\n   Create &Shortcut\n   &Delete\n   Rena&me\n   ----\n   P&roperties\n\n&Open and Se&nd To: as in deskmenu/")),
    ("real Win2K context menu (desktop): look", real)])
