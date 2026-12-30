# Win2K edit controls show passwords as asterisks; Firefox/Thunderbird draw U+25CF. A two-glyph font maps the bullets to the asterisk of
# PANELESS MS Sans Serif (cmd/ in the tree). usage: make_pwfont.py <PANELESS-MSSansSerif8.ttf> <out.ttf>
import sys
from fontTools.ttLib import TTFont
from fontTools import subset
f = TTFont(sys.argv[1]); o = subset.Options(); o.name_IDs = ["*"]; o.notdef_outline = True; o.layout_features = []; o.drop_tables += ["EBDT", "EBLC", "EBSC"] if "--nobitmap" in sys.argv else []
s = subset.Subsetter(o); s.populate(unicodes=[0x2a]); s.subset(f)
for t in f["cmap"].tables:
    if 0x2a in t.cmap: g = t.cmap[0x2a]; t.cmap.update({0x25CF: g, 0x2022: g}) if t.format != 0 else None
for n in f["name"].names:
    if n.nameID in (1, 3, 4, 6, 16): n.string = "PANELESSOEPassword" if n.nameID == 6 else "PANELESS OE Password"
f.save(sys.argv[2])
