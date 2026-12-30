#!/usr/bin/env python3
"""Render the installer whitelabel (/usr/share/desktop-provision replacement).

Writes into <out>/:
  whitelabel.yaml                 app-name, Win2K colours, page images, accessibility page hidden
  images/paneless-wizard.png        the Win2K Setup Wizard97 watermark (164x313) at 4x = 656x1252
  slides/N/slide_en_US.html       one <img> per slide (flutter_html has limited CSS)
  slides/N/slide.png              1920x1200 page in the style of Win2K's GUI-mode Setup ("Installing Components"),
                                  shown at 960x600, so 1:1 on a 2x screen; the installer cuts it at about 556
Previews of every slide at 960/1920 px go to installer/screenshots/slides/.

Usage: render_provision.py <project root> <out dir>
Host needs python3-gi (Gdk 3, GdkPixbuf, Pango, PangoCairo) + pycairo and the Tahoma font
(FONTCONFIG_FILE may point at a config that adds /usr/share/wine/fonts).
"""
import importlib.util
import os
import struct
import sys

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Pango, PangoCairo  # noqa: E402

ROOT, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.join(ROOT, "installer")
SHARE = os.path.join(HERE, "rootfs/usr/share/paneless/installer")
PREVIEW = os.path.join(HERE, "screenshots/slides")

os.environ["PANELESS_SETUP_SHARE"] = SHARE
spec = importlib.util.spec_from_file_location(
    "welcome", os.path.join(HERE, "rootfs/usr/local/lib/paneless/installer/setup-welcome.py"))
welcome = importlib.util.module_from_spec(spec)
spec.loader.exec_module(welcome)

# ------------------------------------------------------------------ whitelabel.yaml
YAML = """\
# PANELESS: installer whitelabel (ubuntu-desktop-bootstrap / desktop-provision).
# Keys from canonical/ubuntu-desktop-provision README "Configuration".
# flavor only accepts Canonical's flavour enum (ubuntu, xubuntu, ...): the product name
# shown in the installer ("Install Xubuntu") can't be customised without rebuilding the snap.
flavor: xubuntu
app-name: Windows 2000 Professional Setup
theme:
  light:
    accent-color: "#0A246A"
    elevated-button-color: "#D4D0C8"
    elevated-button-text-color: "#000000"
  dark:
    accent-color: "#0A246A"
    elevated-button-color: "#D4D0C8"
    elevated-button-text-color: "#000000"
pages:
  # Win2K's Setup wizard picture instead of Canonical's drawings, on every page that has one
@PAGES@
  accessibility:
    visible: false
  # hide "An update is available for the installer" (Ubuntu raccoon mascot page)
  refresh:
    visible: false
"""
# pages with a picture in the snap's own whitelabel.yml (ubuntu-pro*, storage-icon and refresh left out)
PAGES = """locale try-or-install rst keyboard network autoinstall autoinstall-direct autoinstall-landscape-domain
autoinstall-landscape-error source-selection codecs-and-drivers not-enough-disk-space secure-boot bitlocker storage
guided-capabilities tpm-action guided-resize guided-reformat passphrase-type passphrase recovery-key confirm identity
active-directory telemetry done error""".split()
YAML = YAML.replace("@PAGES@", "\n".join(f'  {p}:\n    image: "paneless-wizard.png"' for p in PAGES))

# ------------------------------------------------------------------ slides
# Wizard97 interior page, measured on installer3/refs (guidebookgallery "Installing Components", Microsoft's
# "Copying Installation Files"): white header 58 px, bold title at (22,10), subtitle at (44,25), boxed flag 49x49
# 5 px from the corner, etched line, grey page, 32x32 icons at x=44, text at x=92.
# No progress bar or "copying" status here: slides are not tied to the real progress, which the installer
# shows itself right below. The last slide stays up until the end, so it says that Setup is still working.
SETUP = "installer/sources/syssetup.dll_14_81.ico"
ICON = "icons/theme/Win2K/32x32/"
SLIDES = [
    ("Installing Windows 2000", "Setup is installing Windows 2000 Professional on your computer.", [
        (SETUP, "Please wait while Setup installs Windows 2000.  This may take several minutes."),
        (ICON + "apps/preferences-system-power.png",
         "Keep your computer connected to its power adapter.  Do not close the lid or turn it off until Setup is complete."),
        (None, "The status of the installation is shown at the bottom of this window.")]),
    ("Finding Your Way Around", "Your programs, files and settings are only a few clicks away.", [
        (ICON + "places/computer.png",
         "My Computer shows the disks and drives in your computer, and Control Panel."),
        (ICON + "places/folder-documents.png",
         "My Documents is the place for your letters, pictures and other files."),
        (ICON + "apps/preferences-system.png",
         "Use Control Panel to change the display, sounds, power options and other settings.")]),
    ("Windows 2000 on Your Pixelbook", "Setup installs support for the features of this computer.", [
        (ICON + "devices/input-mouse.png",
         "You can use the touch screen or the pen wherever you would use the mouse.  "
         "Fold the screen back to use the computer as a tablet."),
        (ICON + "devices/input-keyboard.png",
         "Press the Search key to open the Start menu.  The keys in the top row change the brightness and the volume."),
        (ICON + "apps/preferences-system-power.png",
         "To make the battery last longer, open Power Options in Control Panel.")]),
    ("After Setup Is Complete", "Setup is still installing Windows 2000.  When it has finished:", [
        (SETUP, "Click Restart now, and remove the USB flash drive or CD while the computer restarts."),
        (ICON + "apps/system-users.png", "Log on with the user name and password that you chose during Setup."),
        (ICON + "apps/update-manager.png",
         "To keep your computer up to date, click Start, and then click Windows Update."),
        (ICON + "devices/input-gaming.png",
         "To add games, open a Command Prompt and type:  install-games")]),
]
W, H = 640, 400                     # design units = Win2K pixels, 1.5 logical px each
FACE = (0xD4 / 255, 0xD0 / 255, 0xC8 / 255)


def layout(cr, s, px, bold=False, width=None):
    lay = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription("Tahoma")
    fd.set_absolute_size(px * Pango.SCALE)
    if bold:
        fd.set_weight(Pango.Weight.BOLD)
    lay.set_font_description(fd)
    if width:
        lay.set_width(int(width * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD)
    lay.set_text(s, -1)
    return lay


def show(cr, lay, x, y):
    cr.set_source_rgb(0, 0, 0)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return lay.get_pixel_size()[1]


def icon(cr, path, x, y):
    """32x32 icon, whole pixels (nearest)."""
    path = os.path.join(ROOT, path)
    if path.endswith(".ico"):       # GdkPixbuf picks the biggest; take the 32x32, 16-colour one like real Setup
        loader = GdkPixbuf.PixbufLoader()
        data = open(path, "rb").read()
        n = struct.unpack("<H", data[4:6])[0]
        ent = [data[6 + 16 * i:22 + 16 * i] for i in range(n)]
        e = next(e for e in ent if e[0] == 32)
        size, off = struct.unpack("<II", e[8:16])
        loader.write(data[:4] + struct.pack("<H", 1) + e[:12] + struct.pack("<I", 22) + data[off:off + size])
        loader.close()
        pb = loader.get_pixbuf()
    else:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
    Gdk.cairo_set_source_pixbuf(cr, pb, x, y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.rectangle(x, y, pb.get_width(), pb.get_height())
    cr.fill()


def boxed_flag(cr, art, x, y, k):
    """The 49x49 header picture: the watermark's boxed flag with a 5 px frame."""
    w = welcome
    light = w.tile_pattern(["Bs", "st"], {"B": w.BLUE, "s": w.SILVER, "t": w.TEAL})
    dark = w.tile_pattern(["tg", "Bt"], {"t": w.TEAL, "g": w.GREY, "B": w.BLUE})
    w.rect(cr, x, y, 49, 49, dark)
    cr.save()
    cr.move_to(x, y); cr.line_to(x + 49, y); cr.line_to(x + 49, y + 49)
    cr.line_to(x + 44, y + 44); cr.line_to(x + 44, y + 5); cr.line_to(x + 5, y + 5)
    cr.close_path(); cr.clip()
    w.rect(cr, x, y, 49, 49, light)
    cr.restore()
    w.rect(cr, x + 5, y + 5, 39, 39, w.WHITE)
    surf, sk = art.get("flag", 4)
    cr.save()
    f = 31 / (surf.get_width() / sk)
    cr.translate(x + 8, y + 11)
    cr.scale(f / sk, f / sk)
    cr.set_source_surface(surf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BEST)
    cr.paint()
    cr.restore()


def render_slide(idx, width, path):
    title, sub, items = SLIDES[idx]
    k = width / W
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, int(W * k), int(H * k))
    cr = cairo.Context(surf)
    cr.scale(k, k)
    w = welcome
    cr.set_source_rgb(*FACE)
    cr.paint()
    w.rect(cr, 0, 0, W, 58, w.WHITE)
    w.rect(cr, 0, 58, W, 1, w.GREY)
    w.rect(cr, 0, 59, W, 1, w.WHITE)
    show(cr, layout(cr, title, 11, bold=True), 22, 10)
    show(cr, layout(cr, sub, 11), 44, 25)
    boxed_flag(cr, w.Art(), W - 54, 5, k)
    y = 86
    for ic, txt in items:
        if ic:
            icon(cr, ic, 44, y)
        lay = layout(cr, txt, 11, width=W - 92 - 60)
        h = lay.get_pixel_size()[1]
        show(cr, lay, 92, y + (0 if h > 20 or not ic else 9))
        y += max(h, 32 if ic else 0) + 22
    surf.write_to_png(path)


HTML = """<html>
  <head><style>body { margin: 0; padding: 0; height: 600px; } img { width: 960px; height: 600px; }</style></head>
  <body>
    <img src="slide.png" alt="{alt}" />
  </body>
</html>
"""


def wizard_image(path, k=4):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, 164 * k, 313 * k)
    cr = cairo.Context(surf)
    cr.scale(k, k)
    welcome.draw_watermark(cr, welcome.Art(), 0, 0, k)
    surf.write_to_png(path)


def main():
    os.makedirs(os.path.join(OUT, "images"), exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)
    open(os.path.join(OUT, "whitelabel.yaml"), "w").write(YAML)
    wizard_image(os.path.join(OUT, "images/paneless-wizard.png"))
    for i, (title, sub, items) in enumerate(SLIDES):
        d = os.path.join(OUT, "slides", str(i + 1))
        os.makedirs(d, exist_ok=True)
        render_slide(i, 1920, os.path.join(d, "slide.png"))
        alt = " ".join([title + ".", sub] + [t for _i, t in items]).replace("  ", " ").replace('"', "&quot;")
        open(os.path.join(d, "slide_en_US.html"), "w").write(HTML.replace("{alt}", alt))
        for wpx in (960, 1920):
            render_slide(i, wpx, os.path.join(PREVIEW, f"slide{i + 1}-{wpx}.png"))


if __name__ == "__main__":
    main()
