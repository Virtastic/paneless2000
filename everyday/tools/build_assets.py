#!/usr/bin/env python3
"""Turn the original Windows 2000 files (see fetch_win2k_assets.sh) into the PNG/JPG
assets shipped in everyday/rootfs.

usage: <venv python> -I build_assets.py <workdir with dl/> <everyday/rootfs>

* welcome.exe  -> /usr/share/paneless/welcome/   banner, watermarks, tip pictures (+masks)
* hhctrl.ocx   -> /usr/share/paneless/help/       HTML Help toolbar + Contents-tree icons
* batmeter.dll -> /usr/share/paneless/tray/       Power Meter battery/plug pictures
* sndvol32.exe -> /usr/share/paneless/tray/       balance speakers, Volume Control icon
* *.bmp tiles + webvw.dll JPEGs -> /usr/share/backgrounds/win2k/ (Win2K long names)
                                   /usr/share/paneless/samples/Sample.jpg
Every picture keeps its original pixels; GTK draws them at 2x with nearest-neighbour
filtering on the Pixelbook.
"""
import io
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
W, ROOT = sys.argv[1], sys.argv[2]
DL = os.path.join(W, "dl")
RES = os.path.join(W, "res")
MAGENTA = (255, 0, 255)


def res(binary):
    out = os.path.join(RES, binary)
    if not os.path.isdir(out):
        subprocess.check_call([sys.executable, "-I", os.path.join(HERE, "peres.py"),
                               os.path.join(DL, binary), out])
    return out


def out(*p):
    path = os.path.join(ROOT, *p)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def keyed(im, key=MAGENTA):
    im = im.convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] == key:
                px[x, y] = (0, 0, 0, 0)
    return im


def strip(path, w, names, key=MAGENTA, dest=()):
    im = Image.open(path).convert("RGB")
    for i, n in enumerate(names):
        if n:
            keyed(im.crop((i * w, 0, i * w + w, im.height)), key).save(out(*dest, n + ".png"))


# --- Getting Started (welcome.exe) ---------------------------------------------------
r = res("welcome.exe")
WR = r
B = lambda n: Image.open(os.path.join(WR, "BITMAP_%d.bmp" % n)).convert("RGB")  # noqa: E731
B(1).save(out("usr/share/paneless/welcome", "banner.png"))
for n, name in ((3, "wm-register"), (4, "wm-discover"), (5, "wm-connect"), (6, "wm-start")):
    B(n).save(out("usr/share/paneless/welcome", name + ".png"))
for i, (pic, mask) in enumerate(((20, 30), (22, 32), (23, 33), (24, 34), (25, 35))):
    im = B(pic).convert("RGBA")
    m = B(mask).convert("L").resize(im.size)
    im.putalpha(m)
    im.save(out("usr/share/paneless/welcome", "tip%d.png" % i))

# --- HTML Help (hhctrl.ocx) ------------------------------------------------------------
r = res("hhctrl.ocx")
TB = ["back", "forward", "stop", "refresh", "home", "search", "favorites", "print",
      "jump", "locate", "options", "notes", "hide", "show", "up", "jump2", "font",
      "help", "webhelp", "history"]
strip(os.path.join(r, "BITMAP_512.bmp"), 20, TB, dest=("usr/share/paneless/help/tb",))
strip(os.path.join(r, "BITMAP_513.bmp"), 20, [t + "-hot" for t in TB], dest=("usr/share/paneless/help/tb",))
TREE = ["book", "book-open", "book-new", "book-open-new", "folder", "folder-open",
        "folder-new", "folder-open-new", "topic", "topic-new"]
strip(os.path.join(r, "BITMAP_108.bmp"), 16, TREE, dest=("usr/share/paneless/help/tree",))

# --- Power Meter (batmeter.dll) --------------------------------------------------------
r = res("batmeter.dll")
BAT = ["bat-high", "bat-charging-red", "bat-low", "bat-none", "bat-unknown", "bat-empty",
       "plug", "bolt", "plug-bat", "bat-full"]
im = Image.open(os.path.join(r, "BITMAP_300.bmp")).convert("RGB")
for i, n in enumerate(BAT):
    keyed(im.crop((i * 32, 0, i * 32 + 32, 32))).save(out("usr/share/paneless/tray", n + ".png"))
im = Image.open(os.path.join(r, "BITMAP_301.bmp")).convert("RGB")
for i, n in enumerate(BAT):
    keyed(im.crop((i * 16, 0, i * 16 + 16, 16))).save(out("usr/share/paneless/tray", n + "-16.png"))

# --- Volume Control (sndvol32.exe) ----------------------------------------------------
r = res("sndvol32.exe")
for n, name in ((300, "sndvol32"), (301, "speaker-left"), (302, "speaker-right"),
                (303, "speaker-muted"), (304, "speaker")):
    ico = Image.open(os.path.join(r, "GROUP_ICON_%d.ico" % n))
    for s in sorted(ico.info.get("sizes", [ico.size])):
        ico.size = s
        img = ico.convert("RGBA")
        suffix = "" if s[0] == 32 else "-%d" % s[0]
        if name.startswith("speaker-") and s[0] == 32:
            img = img.crop(img.getbbox())
        img.save(out("usr/share/paneless/tray", name + suffix + ".png"))

# --- Wallpapers + Sample.jpg -----------------------------------------------------------
TILES = {"blulac16": "Blue Lace 16", "coffeebn": "Coffee Bean", "feather": "FeatherTexture",
         "gonefish": "Gone Fishing", "grnstone": "Greenstone", "prairie": "Prairie Wind",
         "rhody": "Rhododendron", "rvrsumid": "River Sumida", "santafe": "Santa Fe Stucco",
         "bubbles": "Soap Bubbles", "zapotec": "Zapotec"}
for short, name in TILES.items():
    # original BMP bytes (xfdesktop/GdkPixbuf read BMP); Win2K long file names
    Image.open(os.path.join(DL, short + ".bmp")).save(out("usr/share/backgrounds/win2k", name + ".bmp"))
# %windir%\Web\Wallpaper\*.jpg: setup extracted them from webvw.dll (resource type
# "Wallpaper"); same order as the names table inside webvw.dll
JPG = ["Solar Eclipse", "Ocean Wave", "Snow Trees", "Boiling Point", "Chateau", "Fall Memories",
       "Fly Away", "Gold Petals", "Paradise", "Purple Sponge", "Water Color", "Windows 2000",
       "Sample"]
d = open(os.path.join(DL, "webvw.dll"), "rb").read()
found, i = [], 0
while True:
    i = d.find(b"\xff\xd8\xff\xe0", i)
    if i < 0:
        break
    k = i + 2
    while True:
        j = d.find(b"\xff\xd9", k)
        if j < 0:
            break
        try:
            Image.open(io.BytesIO(d[i:j + 2])).load()
            found.append(d[i:j + 2])
            break
        except Exception:
            k = j + 2
    i = (i + len(found[-1])) if found and d[i:i + len(found[-1])] == found[-1] else i + 4
assert len(found) == len(JPG), (len(found), "jpegs in webvw.dll")
for name, blob in zip(JPG, found):
    p = out("usr/share/paneless/samples", "Sample.jpg") if name == "Sample" else \
        out("usr/share/backgrounds/win2k", name + ".jpg")
    open(p, "wb").write(blob)
# Help "Start Here" wordmark: the welcome.exe banner without the flag box
logo = B(1).crop((133, 10, 372, 84))
logo = logo.point(lambda v: v)  # copy
px = logo.load()
for y in range(logo.height):          # drop the pale swoosh, keep the black wordmark
    for x in range(logo.width):
        r_, g_, b_ = px[x, y]
        if (r_ * 299 + g_ * 587 + b_ * 114) // 1000 > 150:
            px[x, y] = (255, 255, 255)
logo.save(out("usr/share/paneless/help/topics/images", "w2klogo.png"))
print("assets written to", ROOT)
