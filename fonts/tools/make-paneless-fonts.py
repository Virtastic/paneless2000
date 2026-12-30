#!/usr/bin/env python3
"""Build the "PANELESS Tahoma/MS Sans Serif <N>" pixel fonts from Wine's fonts (fonts-wine).

Why: Wine's tahoma.ttf carries hand-made 1-bit bitmap strikes (EBDT) that reproduce
Windows 2000's Tahoma rasterisation pixel-for-pixel (verified against a real Win2K
96-DPI screenshot), but
  * Pango/HarfBuzz position glyphs with the *design* advances (hmtx), not the strike's
    advances, so words drift by 1px here and there;
  * there is no strike for 2x HiDPI (Tahoma 8 = 11px -> 22 device px), so GTK at scale 2
    falls back to auto-hinted outlines, which look nothing like Win2K;
  * USE_TYPO_METRICS gives a 12px line instead of GDI's 13px.
For every strike size N this writes one font file whose
  * EBDT/EBLC holds strike N (unchanged) and strike 2N (nearest-neighbour doubled),
  * hmtx advances are the strike-N advances expressed in font units (exact at N and 2N),
  * line metrics equal GDI's tmAscent/tmDescent (from VDMX) at N,
  * GPOS kerning is dropped (GDI did not kern UI text),
  * family name is "PANELESS <Base> <N>" (fontconfig maps the real names onto these).
Outlines are kept so glyphs missing from the strike still render.

usage: make-paneless-fonts.py WINE_FONT_DIR OUT_DIR
requires: python3-fonttools
"""
import copy, io, os, sys
import xml.etree.ElementTree as ET
from fontTools.ttLib import TTFont

SPECS = [  # (source file, base family, style, strike ppems to export, em-is-cell)
    ("tahoma.ttf",        "Tahoma",        "Regular", [8, 9, 10, 11, 12, 13, 15, 16], False),
    ("tahomabd.ttf",      "Tahoma",        "Bold",    [9, 10, 11, 12, 13, 15, 16],    False),
    # Wine's ms_sans_serif/courier/fixedsys are bitmap-only (no outlines): fontconfig
    # marks them scalable=False and Ubuntu's 70-no-bitmaps-except-emoji.conf hides them,
    # so they are not used (MS Sans Serif is aliased to Tahoma instead).
]

# Glyphs where Wine's strike differs from real Win2K (checked against a genuine Win2K
# 96-DPI screenshot, research/win2k.png): (file, ppem, glyph) -> {row: new row}
PATCHES = {
    ("tahoma.ttf", 11, "one"): {0: ".@.", 1: "@@."},          # "1": flag one row lower
    ("tahomabd.ttf", 11, "S"): {3: "@@@@@.", 4: ".@@@@@"},    # Start button "S" spine
    ("tahomabd.ttf", 11, "r"): {0: "@@.@", 1: "@@@@"},        # Start button "r" shoulder
}


def gdi_metrics(font, n):
    """tmAscent/tmDescent as GDI computes them for TrueType: usWin* scaled and rounded
    (Tahoma 8 @96 DPI -> 11 + 2 = 13px line, as on Win2K)."""
    os2, upm = font["OS/2"], font["head"].unitsPerEm
    return round(os2.usWinAscent * n / upm), round(os2.usWinDescent * n / upm)


def strike_xml(font):
    buf = io.StringIO()
    font.saveXML(buf, tables=["EBLC", "EBDT"], bitmapGlyphDataFormat="bitwise")
    return ET.fromstring(buf.getvalue())


def scale_vals(elem, names, k):
    for e in elem.iter():
        if e.tag in names and "value" in e.attrib:
            e.set("value", str(int(e.get("value")) * k))


def glyph_metrics(g):
    m = g.find("SmallGlyphMetrics")
    return m if m is not None else g.find("BigGlyphMetrics")


def double_glyph(g):
    m = glyph_metrics(g)
    if m is not None:          # else: constant metrics live in the EBLC index subtable
        for e in m:
            e.set("value", str(int(e.get("value")) * 2))
    img = g.find("bitwiseimagedata")
    if img is None:
        raise SystemExit("unexpected bitmap format in %s" % g.get("name"))
    rows = [r.get("value") for r in img.findall("row")]
    for r in img.findall("row"):
        img.remove(r)
    for v in rows:
        dv = "".join(c * 2 for c in v)
        for _ in (0, 1):
            ET.SubElement(img, "row", value=dv)
    img.set("height", str(int(img.get("height")) * 2))
    img.set("width", str(int(img.get("width")) * 2))


def build(src, base, style, n, em_is_cell, outdir):
    font = TTFont(src)
    upm = font["head"].unitsPerEm
    root = strike_xml(font)
    eblc, ebdt = root.find("EBLC"), root.find("EBDT")
    strikes, datas = eblc.findall("strike"), ebdt.findall("strikedata")
    idx = [i for i, s in enumerate(strikes) if int(s.find("bitmapSizeTable/ppemY").get("value")) == n]
    if not idx:
        raise SystemExit("%s has no %dppem strike" % (src, n))
    i = idx[0]
    s1, d1 = strikes[i], datas[i]
    for s in strikes:
        eblc.remove(s)
    for d in datas:
        ebdt.remove(d)
    asc, desc = gdi_metrics(font, n)
    hori = s1.find("bitmapSizeTable/sbitLineMetrics[@direction='hori']")
    hori.find("ascender").set("value", str(asc))
    hori.find("descender").set("value", str(-desc))
    for g in d1:
        fix = PATCHES.get((os.path.basename(src), n, g.get("name")))
        if fix:
            rows = g.find("bitwiseimagedata").findall("row")
            for k, v in fix.items():
                assert len(v) == len(rows[k].get("value"))
                rows[k].set("value", v)
    s2, d2 = copy.deepcopy(s1), copy.deepcopy(d1)
    bst = s2.find("bitmapSizeTable")
    for tag in ("ppemX", "ppemY"):
        bst.find(tag).set("value", str(2 * n))
    scale_vals(bst, {"ascender", "descender", "widthMax", "minOriginSB", "minAdvanceSB",
                     "maxBeforeBL", "minAfterBL"}, 2)
    for g in d2:
        double_glyph(g)
    const = {}                 # glyph name -> constant metrics (index subtable format 2)
    for sub in s1.findall("eblc_index_sub_table_2"):
        for gl in sub.findall("glyphLoc"):
            const[gl.get("name")] = sub.find("BigGlyphMetrics")
    for sub in s2.findall("eblc_index_sub_table_2"):
        bm = sub.find("BigGlyphMetrics")
        for e in bm:
            e.set("value", str(int(e.get("value")) * 2))
        w, h = int(bm.find("width").get("value")), int(bm.find("height").get("value"))
        sub.find("imageSize").set("value", str((w * h + 7) // 8))
    s1.set("index", "0"); d1.set("index", "0"); s2.set("index", "1"); d2.set("index", "1")
    eblc.append(s1); eblc.append(s2); ebdt.append(d1); ebdt.append(d2)

    # advances: strike-N advance in font units, exact at N and 2N
    adv = {}
    for g in d1:
        m = glyph_metrics(g)
        if m is None:
            m = const[g.get("name")]
        a = m.find("Advance") if m.find("Advance") is not None else m.find("horiAdvance")
        adv[g.get("name")] = int(a.get("value"))
    hmtx = font["hmtx"].metrics
    for name, a in adv.items():
        if name in hmtx:
            du = round(a * upm / n)
            assert round(du * n / upm) == a and round(du * 2 * n / upm) == 2 * a, name
            hmtx[name] = (du, hmtx[name][1])

    for t in ("EBLC", "EBDT", "EBSC", "BDF ", "VDMX", "hdmx", "LTSH"):
        if t in font:
            del font[t]
    font.importXML(io.StringIO(ET.tostring(root, encoding="unicode")))

    # line metrics = GDI tmAscent/tmDescent at N (exact multiples at N and 2N), no line gap
    a_du, d_du = round(asc * upm / n), round(desc * upm / n)
    hh, os2 = font["hhea"], font["OS/2"]
    hh.ascent, hh.descent, hh.lineGap = a_du, -d_du, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = a_du, -d_du, 0
    os2.usWinAscent, os2.usWinDescent = a_du, d_du
    os2.fsSelection &= ~(1 << 7)          # drop USE_TYPO_METRICS (values are equal anyway)
    # Win2K's gasp for these: no smoothing at UI sizes
    if "gasp" in font:
        font["gasp"].gaspRange = {0xFFFF: 0x0001}

    # no kerning (GDI ExtTextOut without kerning, as Win2K UI did)
    if "GPOS" in font:
        gpos = font["GPOS"].table
        keep = [fr for fr in gpos.FeatureList.FeatureRecord if fr.FeatureTag != "kern"]
        kept_idx = [gpos.FeatureList.FeatureRecord.index(fr) for fr in keep]
        remap = {old: new for new, old in enumerate(kept_idx)}
        gpos.FeatureList.FeatureRecord = keep
        gpos.FeatureList.FeatureCount = len(keep)
        for sr in gpos.ScriptList.ScriptRecord:
            for ls in [sr.Script.DefaultLangSys] + [l.LangSys for l in sr.Script.LangSysRecord]:
                if ls is None:
                    continue
                ls.FeatureIndex = [remap[x] for x in ls.FeatureIndex if x in remap]
                ls.FeatureCount = len(ls.FeatureIndex)
                if ls.ReqFeatureIndex != 0xFFFF:
                    ls.ReqFeatureIndex = remap.get(ls.ReqFeatureIndex, 0xFFFF)
    if "kern" in font:
        del font["kern"]

    fam = "PANELESS %s %d" % (base, n)
    ps = ("PANELESS-%s%d-%s" % (base.replace(" ", ""), n, style)).replace(" ", "")
    name = font["name"]
    for rec in list(name.names):
        if rec.nameID in (16, 17, 21, 22):
            name.removeNames(nameID=rec.nameID)
    name.setName(fam, 1, 3, 1, 0x409); name.setName(fam, 1, 1, 0, 0)
    name.setName(style, 2, 3, 1, 0x409); name.setName(style, 2, 1, 0, 0)
    for pid, eid, lid in ((3, 1, 0x409), (1, 0, 0)):
        name.setName("%s %s" % (fam, style), 4, pid, eid, lid)
        name.setName(ps, 6, pid, eid, lid)
        name.setName("PANELESS: %s %dpx strike + 2x, Win2K/GDI metrics (from Wine)" % (base, n), 3, pid, eid, lid)
    name.names = [r for r in name.names if not (r.nameID == 2 and r.langID not in (0, 0x409))]
    out = os.path.join(outdir, "%s.ttf" % ps)
    font.save(out)
    return out, fam, style, asc, desc


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    for f, base, style, sizes, cell in SPECS:
        p = os.path.join(src, f)
        if not os.path.exists(p):
            print("skip (missing)", p); continue
        for n in sizes:
            out, fam, st, a, d = build(p, base, style, n, cell, outdir)
            print("%-48s %-24s %-7s asc %2d desc %d" % (os.path.basename(out), fam, st, a, d))


if __name__ == "__main__":
    main()
