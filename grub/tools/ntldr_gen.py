#!/usr/bin/env python3
"""Generate the PANELESS "NTLDR" GRUB theme (Windows 2000 boot menu look).

Outputs (relative to grub/):
  theme/ntldr/fonts/vga-<W>x<H>.pf2   VGA ROM font, integer-scaled, as GRUB PF2
  theme/ntldr/<res>/select_c.jpg      8x8 light-grey block = inverse-video bar
  theme/ntldr/<res>/res.cfg           loads the right font for that video mode
  theme/ntldr/<res>/boot.txt          "Please select the operating system to start:"
  theme/ntldr/<res>/boot-<mode>.txt   same, with the red mode footer (after F8)
  theme/ntldr/<res>/advanced.txt      "Windows 2000 Advanced Options Menu"
  screenshots/preview-*.png           (--preview) Pillow render of the layout

No grub-mkfont needed: PF2 is written directly (format: grub-core/font/font.c).
Font source: kbd's default8x16.psfu (IBM VGA 8x16 ROM glyphs, see SOURCES.md).
The 9th pixel column is rebuilt like real VGA text mode (blank, except the
line-graphics range 0xC0-0xDF where column 8 is copied), giving 720x400-style
9x16 cells.

Usage: ntldr_gen.py [--psf /usr/share/kbd/consolefonts/default8x16.psfu.gz] [--preview]
Preview needs Pillow; theme generation needs Pillow only for the JPEG.
"""
import argparse, gzip, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # grub/
THEME = os.path.join(ROOT, "theme", "ntldr")
SHOTS = os.path.join(ROOT, "screenshots")

GREY = "#aaaaaa"      # VGA attribute 7 (light grey)
BLACK = "#000000"
RED = "#aa0000"       # VGA attribute 4; TechNet: "Safe Mode" shown "in red at the bottom"

# ---------------------------------------------------------------- screen text
# Row/column positions on the 80x25 text grid (0-based).
OS_SCREEN = [  # (row, col, text)
    (1, 0, "Please select the operating system to start:"),
    (16, 0, "Use ↑ and ↓ to move the highlight to your choice."),
    (17, 0, "Press Enter to choose."),
    (22, 0, "For troubleshooting and advanced startup options for Windows 2000, press F8."),
]
OS_MENU = dict(row=3, col=4, cols=72, rows=12)          # boot.ini entries
OS_COUNTDOWN = (19, 0, "Seconds until highlighted choice will be started automatically: %d")
OS_FOOTER_ROW = 24

ADV_SCREEN = [
    (1, 0, "Windows 2000 Advanced Options Menu"),
    (2, 0, "Please select an option:"),
    (18, 0, "Use ↑ and ↓ to move the highlight to your choice."),
    (19, 0, "Press Enter to choose."),
]
ADV_MENU = dict(row=4, col=4, cols=72, rows=13)

# Advanced-options modes -> footer text (keys are the $paneless_mode values)
MODES = {
    "safe": "Safe Mode",
    "safenet": "Safe Mode with Networking",
    "safecmd": "Safe Mode with Command Prompt",
    "bootlog": "Enable Boot Logging",
    "vga": "Enable VGA Mode",
    "lkg": "Last Known Good Configuration",
    "dsrm": "Directory Services Restore Mode",
    "debug": "Debugging Mode",
}

# Menu entries used only for previews (real ones come from grub.cfg)
PREVIEW_OS = ["Microsoft Windows 2000 Professional",
              "Microsoft Windows 2000 Professional [VGA mode]"]
PREVIEW_ADV = ["Safe Mode", "Safe Mode with Networking", "Safe Mode with Command Prompt", "",
               "Enable Boot Logging", "Enable VGA Mode", "Last Known Good Configuration",
               "Directory Services Restore Mode (Windows 2000 domain controllers only)",
               "Debugging Mode", "", "Boot Normally", "Return to OS Choices Menu"]

# ---------------------------------------------------------------- video modes
# base = glyph width before scaling (8 = 8-dot, 9 = VGA 9-dot), sx/sy integer
# pixel scale, pitch = row height (H // 25). 2400x1600 -> 27x64 cells, i.e. a
# 720x400 VGA screen scaled 3x4 (pixel aspect 1.33, a CRT showed 1.35).
RES = {
    "640x480":   dict(base=8, sx=1, sy=1),
    "800x600":   dict(base=9, sx=1, sy=1),
    "1024x768":  dict(base=9, sx=1, sy=1),
    "1280x800":  dict(base=9, sx=1, sy=2),
    "1920x1080": dict(base=9, sx=2, sy=2),
    "1920x1200": dict(base=9, sx=2, sy=3),
    "1800x1200": dict(base=9, sx=2, sy=3),      # MrChromebox's firmware on the Pixelbook
    "2400x1600": dict(base=9, sx=3, sy=4),
    "2560x1600": dict(base=9, sx=3, sy=4),
    "3840x2160": dict(base=9, sx=4, sy=5),
}


def res_geom(res):
    W, H = map(int, res.split("x"))
    r = RES[res]
    cw, gh = r["base"] * r["sx"], 16 * r["sy"]
    pitch = H // 25
    x0 = (W - 80 * cw) // 2
    y0 = (H - 25 * pitch) // 2
    return dict(W=W, H=H, cw=cw, gh=gh, pitch=pitch, x0=x0, y0=y0, **r)


def font_name(g):
    return "Paneless VGA %dx%d" % (g["cw"], g["gh"])


def font_file(g):
    return "vga-%dx%d.pf2" % (g["cw"], g["gh"])

# ---------------------------------------------------------------- PSF -> glyphs


def load_psf(path):
    data = open(path, "rb").read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    magic, ver, hsize, flags, n, csize, h, w = struct.unpack("<8I", data[:32])
    assert magic == 0x864AB572, "only PSF2 supported"
    assert (w, h) == (8, 16), "need an 8x16 font"
    glyphs = [data[hsize + i * csize: hsize + (i + 1) * csize] for i in range(n)]
    cmap = {}
    if flags & 1:
        p = hsize + n * csize
        for gi in range(n):
            end = data.index(b"\xff", p)
            entry = data[p:end]
            p = end + 1
            seq_split = entry.split(b"\xfe")
            for ch in seq_split[0].decode("utf-8"):   # single code points only
                cmap.setdefault(ord(ch), gi)
    else:
        cmap = {i: i for i in range(n)}
    return glyphs, cmap


def cp437_linegraphic(cp):
    """True if code point lives in CP437 0xC0-0xDF (VGA copies column 8)."""
    try:
        b = chr(cp).encode("cp437")
    except (UnicodeEncodeError, ValueError):
        return False
    return len(b) == 1 and 0xC0 <= b[0] <= 0xDF


def glyph_rows(raw, cp, base):
    """Return list of 16 rows, each a list of 0/1 of length base (8 or 9)."""
    rows = []
    for y in range(16):
        byte = raw[y]
        row = [(byte >> (7 - x)) & 1 for x in range(8)]
        if base == 9:
            row.append(row[7] if cp437_linegraphic(cp) else 0)
        rows.append(row)
    return rows


def scale_rows(rows, sx, sy):
    out = []
    for r in rows:
        wide = [b for b in r for _ in range(sx)]
        for _ in range(sy):
            out.append(wide)
    return out

# ---------------------------------------------------------------- PF2 writer


def write_pf2(path, glyphs, cmap, g):
    cw, gh, sy = g["cw"], g["gh"], g["sy"]
    ascent, descent = 12 * sy, 4 * sy
    codes = sorted(set(c for c in cmap if c >= 0x20))

    def sec(name, payload):
        return name + struct.pack(">I", len(payload)) + payload

    name = font_name(g).encode() + b"\0"
    head = (sec(b"FILE", b"PFF2") + sec(b"NAME", name) + sec(b"FAMI", b"Paneless VGA\0") +
            sec(b"WEIG", b"normal\0") + sec(b"SLAN", b"normal\0") +
            sec(b"PTSZ", struct.pack(">H", gh)) + sec(b"MAXW", struct.pack(">H", cw)) +
            sec(b"MAXH", struct.pack(">H", gh)) + sec(b"ASCE", struct.pack(">H", ascent)) +
            sec(b"DESC", struct.pack(">H", descent)))
    chix_len = 9 * len(codes)
    data_start = len(head) + 8 + chix_len + 8
    blobs, chix, off = [], b"", data_start
    for cp in codes:
        rows = scale_rows(glyph_rows(glyphs[cmap[cp]], cp, g["base"]), g["sx"], sy)
        bits = [b for r in rows for b in r]
        bits += [0] * (-len(bits) % 8)
        bm = bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))
        blob = struct.pack(">HHhhh", cw, gh, 0, -descent, cw) + bm
        chix += struct.pack(">IBI", cp, 0, off)
        blobs.append(blob)
        off += len(blob)
    out = head + sec(b"CHIX", chix) + b"DATA" + struct.pack(">I", 0xFFFFFFFF) + b"".join(blobs)
    assert len(head) + 8 + chix_len + 8 == data_start
    with open(path, "wb") as f:
        f.write(out)
    return len(codes)

# ---------------------------------------------------------------- theme writer


def at(pos, full):
    """Position counted from the middle of the screen: GRUB may get another mode than the one asked for and cannot
    tell; the 80x25 text then still sits whole in the middle instead of running off the edge."""
    return '"50%%%+d"' % (pos - full // 2)


def label(g, row, col, text, color=GREY, ident=None, cols=None):
    cols = cols or (80 - col)
    s = "+ label {\n"
    if ident:
        s += '\tid = "%s"\n' % ident
    s += ('\tleft = %s\n\ttop = %s\n\twidth = %d\n\theight = %d\n'
          '\ttext = "%s"\n\tfont = "%s"\n\tcolor = "%s"\n\talign = "left"\n}\n') % (
        at(g["x0"] + col * g["cw"], g["W"]), at(g["y0"] + row * g["pitch"], g["H"]), cols * g["cw"], g["pitch"],
        text.replace('"', '\\"'), font_name(g), color)
    return s


def boot_menu(g, m):
    return ("+ boot_menu {\n"
            "\tleft = %s\n\ttop = %s\n\twidth = %d\n\theight = %d\n"
            '\titem_font = "%s"\n\tselected_item_font = "%s"\n'
            '\titem_color = "%s"\n\tselected_item_color = "%s"\n'
            "\titem_height = %d\n\titem_padding = 0\n\titem_spacing = 0\n"
            "\ticon_width = 0\n\ticon_height = 0\n\titem_icon_space = 0\n"
            '\tselected_item_pixmap_style = "select_*.jpg"\n'
            "\tscrollbar = false\n}\n") % (
        at(g["x0"] + m["col"] * g["cw"], g["W"]), at(g["y0"] + m["row"] * g["pitch"], g["H"]),
        m["cols"] * g["cw"], m["rows"] * g["pitch"],
        font_name(g), font_name(g), GREY, BLACK, g["pitch"])


def header(g, what):
    return ("# PANELESS: Windows 2000 NTLDR %s -- generated by grub/tools/ntldr_gen.py, do not edit\n"
            "# %s: %dx%d text cells, grid origin %d,%d\n"
            'title-text: ""\n'
            'desktop-color: "%s"\n'
            'terminal-font: "%s"\n'
            'terminal-left: "0"\nterminal-top: "0"\nterminal-width: "100%%"\nterminal-height: "100%%"\n'
            'terminal-border: "0"\n'
            'message-font: "%s"\nmessage-color: "%s"\nmessage-bg-color: "%s"\n\n') % (
        what, "x".join(map(str, (g["W"], g["H"]))), g["cw"], g["pitch"], g["x0"], g["y0"],
        BLACK, font_name(g), font_name(g), GREY, BLACK)


def os_theme(g, mode=None):
    s = header(g, "OS choices screen" + (" (%s)" % mode if mode else ""))
    for r, c, t in OS_SCREEN:
        s += label(g, r, c, t)
    r, c, t = OS_COUNTDOWN
    s += label(g, r, c, t, ident="__timeout__")
    if mode:
        s += label(g, OS_FOOTER_ROW, 0, MODES[mode], color=RED)
    s += boot_menu(g, OS_MENU)
    return s


def adv_theme(g):
    s = header(g, "F8 Advanced Options Menu")
    for r, c, t in ADV_SCREEN:
        s += label(g, r, c, t)
    s += boot_menu(g, ADV_MENU)
    return s


def write_select_jpg(path):
    from PIL import Image
    # 8x8 so the single JPEG block is exact; GRUB stretches it to the bar size.
    Image.new("L", (8, 8), 0xAA).save(path, "JPEG", quality=100, subsampling=0)
    # sanity: decodes back to exactly 170
    v = set(Image.open(path).getdata())
    assert v == {0xAA}, v

# ---------------------------------------------------------------- preview


def render(res, screen, glyphs, cmap, mode=None, selected=0, countdown=29, items=None):
    from PIL import Image
    g = res_geom(res)
    img = Image.new("RGB", (g["W"], g["H"]), (0, 0, 0))
    px = img.load()
    grey, red = (0xAA, 0xAA, 0xAA), (0xAA, 0, 0)

    def put_text(x, y, text, fg, bg=None, width_cells=None):
        if bg is not None:
            for yy in range(y, y + g["pitch"]):
                for xx in range(x, x + width_cells * g["cw"]):
                    px[xx, yy] = bg
        ty = y + (g["pitch"] - g["gh"]) // 2
        for i, ch in enumerate(text):
            cp = ord(ch)
            if cp not in cmap:
                cp = ord("?")
            rows = scale_rows(glyph_rows(glyphs[cmap[cp]], cp, g["base"]), g["sx"], g["sy"])
            for yy, row in enumerate(rows):
                for xx, b in enumerate(row):
                    if b:
                        px[x + i * g["cw"] + xx, ty + yy] = fg

    cell = lambda r, c: (g["x0"] + c * g["cw"], g["y0"] + r * g["pitch"])
    if screen == "boot":
        lines, menu = OS_SCREEN, OS_MENU
        items = items or PREVIEW_OS
        if countdown is not None:
            r, c, t = OS_COUNTDOWN
            lines = lines + [(r, c, t % countdown)]
    else:
        lines, menu = ADV_SCREEN, ADV_MENU
        items = items or PREVIEW_ADV
    for r, c, t in lines:
        put_text(*cell(r, c), t, grey)
    if mode:
        put_text(*cell(OS_FOOTER_ROW, 0), MODES[mode], red)
    for i, t in enumerate(items[:menu["rows"]]):
        x, y = cell(menu["row"] + i, menu["col"])
        if i == selected:
            put_text(x, y, t, (0, 0, 0), grey, menu["cols"])
        else:
            put_text(x, y, t, grey)
    return img

# ---------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--psf", default="/usr/share/kbd/consolefonts/default8x16.psfu.gz")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    glyphs, cmap = load_psf(a.psf)
    for need in "↑↓" + "".join(chr(c) for c in range(0x20, 0x7f)):
        assert ord(need) in cmap, "font lacks U+%04X" % ord(need)

    os.makedirs(os.path.join(THEME, "fonts"), exist_ok=True)
    done_fonts = set()
    for res in RES:
        g = res_geom(res)
        ff = font_file(g)
        if ff not in done_fonts:
            n = write_pf2(os.path.join(THEME, "fonts", ff), glyphs, cmap, g)
            done_fonts.add(ff)
            print("font %-16s %d glyphs" % (ff, n))
        d = os.path.join(THEME, res)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "res.cfg"), "w") as f:
            f.write("# generated by ntldr_gen.py\nloadfont \"$ntldr_dir/fonts/%s\"\n" % ff)
        with open(os.path.join(d, "boot.txt"), "w") as f:
            f.write(os_theme(g))
        for m in MODES:
            with open(os.path.join(d, "boot-%s.txt" % m), "w") as f:
                f.write(os_theme(g, m))
        with open(os.path.join(d, "advanced.txt"), "w") as f:
            f.write(adv_theme(g))
        # pixmap paths are resolved relative to the theme file; keep a copy per dir
        write_select_jpg(os.path.join(d, "select_c.jpg"))
    print("themes for:", " ".join(RES))

    if a.preview:
        os.makedirs(SHOTS, exist_ok=True)
        jobs = [("640x480", "boot", None), ("2400x1600", "boot", None),
                ("2400x1600", "advanced", None), ("2400x1600", "boot", "safe")]
        for res, scr, mode in jobs:
            img = render(res, scr, glyphs, cmap, mode=mode, selected=0)
            name = "preview-%s-%s%s.png" % (scr, res, "-" + mode if mode else "")
            img.save(os.path.join(SHOTS, name))
            print("preview", name)
        # Reference: what a real VGA 720x400 text screen looks like on a 4:3 CRT
        # (9x16 cells, stretched to 960x720). Built from the same ROM glyphs.
        RES["720x400"] = dict(base=9, sx=1, sy=1)
        ref = render("720x400", "boot", glyphs, cmap)
        ref.resize((960, 720), 0).save(os.path.join(SHOTS, "reference-ntldr-720x400-on-4x3.png"))
        ref = render("720x400", "advanced", glyphs, cmap)
        ref.resize((960, 720), 0).save(os.path.join(SHOTS, "reference-f8-720x400-on-4x3.png"))
        print("preview reference-*.png")


if __name__ == "__main__":
    main()
