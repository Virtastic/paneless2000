"""sw/res/page-shadow-mask for the office2000 themes: Word 2000's page edge instead of
LibreOffice's soft shadow. LibreOffice cuts this 35x35 mask into corners and edges around the
page (the page's white starts at 9 on the top/left and ends at 26 on the bottom/right, measured
in the VM) and paints the ColorScheme "Shadow" colour (black, set in
paneless-office.xcd) through it: white = nothing, black = solid.
Word 2000 at 1x (refs/wikipedia-office2000-win2000.png, measured): 1 px black frame around the
page plus a 2 px black shadow right and bottom, starting 2 px in from the corner. At 2x LibreOffice draws this 35x35 mask scaled up (smoothly),
so the office2000_svg theme gets the same 1x geometry: 2 device px lines with soft edges.
(scale=2 doubles every line in the 35x35 mask; kept for reference, not used.)"""
from PIL import Image, ImageDraw

def mask(scale=1):
    im = Image.new("RGB", (35, 35), "white")
    d = ImageDraw.Draw(im)
    s = scale
    lo, hi = 9 - s, 26 + 1                    # frame just outside the page (9..26)
    for i in range(s):                        # frame, s px thick
        d.rectangle([lo + i, lo + i, hi + s - 1 - i, hi + s - 1 - i], outline="black")
    d.rectangle([9, 9, 26, 26], fill="white")
    e, w = hi + s, 2 * s                      # shadow, 2s px wide, 2s px in from the corners
    d.rectangle([e, lo + w, e + w - 1, e + w - 1], fill="black")
    d.rectangle([lo + w, e, e + w - 1, e + w - 1], fill="black")
    return im

if __name__ == "__main__":
    for sc in (1, 2):
        m = mask(sc)
        print("\n".join("".join("#" if m.getpixel((x, y))[0] < 128 else "." for x in range(35)) for y in range(4, 32)), "\n")
