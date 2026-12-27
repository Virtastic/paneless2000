#!/usr/bin/env python3
"""Build images_office2000.zip (LibreOffice icon theme "office2000") + app icons.
Usage: build.py <win2k-res-dir> <colibre.zip> <out-rootfs>
  <win2k-res-dir>: bitmaps extracted (7z) from the user's own Win2K CD: comctl32.dll.r, browseui.dll.r, ...
Authentic: comctl32 standard/view bitmaps, browseui IE toolbar. Everything else: art.py (hand-drawn)."""
import io, os, sys, zipfile
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from art import ART, PAL

RES, COLIBRE, OUT = sys.argv[1:4]

def strip(path, n, size=16, key=None):
    im = Image.open(path).convert("RGB")
    key = key or im.getpixel((0, 0))
    out = []
    for i in range(n):
        c = im.crop((i * size, 0, (i + 1) * size, size)).convert("RGBA")
        px = c.load()
        for y in range(size):
            for x in range(size):
                if px[x, y][:3] == key:
                    px[x, y] = (0, 0, 0, 0)
        out.append(c)
    return out

def bmp(rel):
    for p in (f"{RES}/{rel.split('/')[0]}/.rsrc/1033/BITMAP/{rel.split('/')[1]}",
              f"{RES}/{rel.split('/')[0]}/.rsrc/BITMAP/{rel.split('/')[1]}"):
        if os.path.exists(p):
            return p
    raise FileNotFoundError(rel)

ICON, LARGE, SOURCE = {}, {}, {}
# comctl32 IDB_STD_SMALL_COLOR (120) / IDB_STD_LARGE_COLOR (121)
STD = ["cut", "copy", "paste", "undo", "redo", "delete", "new", "open", "save", "printpreview",
       "properties", "whatsthis", "find", "replace", "print"]
for n, im, lg in zip(STD, strip(bmp("comctl32.dll.r/120.bmp"), 15), strip(bmp("comctl32.dll.r/121.bmp"), 15, 24)):
    ICON[n], LARGE[n], SOURCE[n] = im, lg, "authentic: comctl32.dll bitmap 120/121"
VIEW = ["largeicons", "smallicons", "list", "details", "sortname", "sortsize", "sortdate", "sorttype",
        "parentfolder", "netconnect", "netdisconnect", "newfolder", "viewmenu"]
for n, im in zip(VIEW, strip(bmp("comctl32.dll.r/124.bmp"), 13)):
    ICON[n], SOURCE[n] = im, "authentic: comctl32.dll bitmap 124"
# browseui IE5 toolbar, 16x16 colour (264)
IE = ["back", "forward", "stop", "refresh", "home", "search", "favorites", "ieprint", "fonts", "edit",
      "ie10", "ie11", "history", "mail", "fullscreen", "ie15"]
for n, im in zip(IE, strip(bmp("browseui.dll.r/264.bmp"), 16, key=(255, 0, 255))):
    ICON[n], SOURCE[n] = im, "authentic: browseui.dll bitmap 264"

def draw(rows):
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = im.load()
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            c = PAL[ch]
            if c:
                px[x, y] = c + (255,)
    return im
for n, rows in ART.items():
    if n not in ICON:
        ICON[n], SOURCE[n] = draw(rows), "redrawn: hand-drawn 16x16 (art.py)"

# LibreOffice image names (cmd/sc_<name>.png) for each picture
MAP = {
    "new": "adddirect newdoc new closepreview? addfield? newhtmldoc? opentemplate?",
    "open": "open openremote openfromwriter openfromcalc openfromimpress",
    "save": "save savebasicas saveall",
    "email": "sendmail sendmailasattachment? editdoc? sendmaildocasms!",   # Word 2000 E-mail: envelope over a page
    "normalview": "normalmultipanegui", "outlineview": "outlinemode", "sorterview": "diamode",
    "grayscale": "outputqualitygrayscale",
    "print": "print printdefault",
    "printpreview": "printpreview previewprintoptions",
    "spelling": "spellingandgrammardialog spelldialog spelling spellonline? autospellcheck?",
    "cut": "cut", "copy": "copy", "paste": "paste pastespecial? pasteunformatted?",
    "formatpaint": "formatpaintbrush",
    "undo": "undo", "redo": "redo", "repeat": "repeat",
    "webpage": "exportto", "autoshapes": "basicshapes", "paragraph": "paragraphdialog",
    "macros": "macrodialog runmacro", "vbe": "basicideappear",
    "colsbefore": "insertcolumnsbefore", "colsafter": "insertcolumnsafter",
    "rowsbefore": "insertrowsbefore", "rowsafter": "insertrowsafter",
    "splitcell": "splitcell", "autoformat": "autoformat",
    "distrows": "distributerows", "distcols": "distributecolumns",
    "rehearse": "rehearsetimings", "hideslide": "hideslide",
    "hyperlink": "hyperlinkdialog inserthyperlink edithyperlink",
    "tablesborders": "drawtable? tabledialog? tableboundaries?",
    "table": "inserttable tabledesign? insertcalctable?",
    "worksheet": "insertobjectstarmath? insertspreadsheet?",
    "columns": "formatcolumns pagecolumntype? insertcolumnsection?",
    "drawing": "insertdraw showdraw? toolbardraw? trackchangesbar?",
    "docmap": "navigator",
    "showhide": "controlcodes formattingmarkmenu?",
    "help": "helpindex help? helpmenu?",
    "whatsthis": "extendedhelp",
    "autosum": "autosum",
    "function": "functiondialog insertfunction? functionbox?",
    "sortasc": "sortascending sortup?",
    "sortdesc": "sortdescending sortdown?",
    "chartwizard": "insertobjectchart insertchart? drawchart?",
    "map": "insertmap?",
    "bold": "bold", "italic": "italic", "underline": "underline underlinesimple underlinesingle",
    "strikeout": "strikeout", "textshadow": "shadowed", "superscript": "superscript", "subscript": "subscript",
    "alignleft": "leftpara alignleft commonalignleft",
    "aligncenter": "centerpara alignhorizontalcenter commonalignhorizontalcenter aligncenter",
    "alignright": "rightpara alignright commonalignright",
    "alignjustify": "justifypara alignblock commonalignjustified",
    "numbering": "defaultnumbering setoutline? numberingstart?",
    "bullets": "defaultbullet bulletsandnumberingdialog outlinebullet",
    "indentdec": "decrementindent",
    "indentinc": "incrementindent",
    "borders": "setborderstyle borderdialog? linestyle_?",
    "highlight": "charbackcolor backcolor",
    "fontcolor": "color fontcolor",
    "fillcolor": "backgroundcolor fillcolor",
    "merge": "togglemergecells mergecells",
    "currency": "numberformatcurrency",
    "percent": "numberformatpercent",
    "comma": "numberformatthousands",
    "incdec": "numberformatincdecimals",
    "decdec": "numberformatdecdecimals",
    "grow": "grow", "shrink": "shrink",
    "promote": "outlineleft", "demote": "outlineright",
    "moveup": "outlineup moveup", "movedown": "outlinedown movedown",
    "newslide": "insertpage insertslide newslide? duplicatepage?",
    "layout": "modifypage assignlayout? slidesetup? pagesetup",
    "design": "presentationlayout designerdialog? backgroundcolor_?",
    "slideshow": "presentation slideshow? presentationcurrentslide",
    "picture": "insertgraphic graphicdialog? insertimage?",
    "clipart": "gallery",
    "textbox": "text drawtext texttoolbox inserttextframe insertframe? insertframeinteract?",
    "wordart": "fontworkgalleryfloater",
    "line": "line", "arrow": "lineendstyle_? linearrowend",
    "rect": "rect basicshapes.rectangle", "ellipse": "ellipse basicshapes.ellipse",
    "select": "selectobject drawselect",
    "linecolor": "xlinecolor",
    "linestyle": "linewidth? linestyle", "dashstyle": "dashstyle",
    "arrowstyle": "lineendstyle arrowshapes?",
    "shadow": "fillshadow",
    "threed": "extrusiontoggle",
    "rotate": "togglerotate? toggleobjectrotatemode",
    "comment": "insertannotation shownote? deleteannotation?",
    "datetime": "insertdatefield? insertdatetime? inserttimefield? datefield? timefield? insertfieldctrl?",
    "symbol": "insertsymbol charmapcontrol",
    "pagenumber": "insertpagenumberfield",
    "insertfile": "insertdoc",
    "zoomin": "zoom zoomin? zoompage?",
    "find": "searchdialog findreplace? find?",
    "replace": "replace?",
    "properties": "setdocumentproperties",
    "delete": "delete deleterows? deletecolumns? delete_?",
    "closedoc": "closedoc closewin",
    "fonts": "", "font": "fontdialog",
    "newfolder": "newfolder?",
    "refresh": "refresh? reload",
    "stop": "stop? browsestop?",
    "back": "browsebackward", "forward": "browseforward", "home": "home?",
    "search": "searchdialog_?",
    "favorites": "",
    "edit": "editdoc",
    "history": "",
    "parentfolder": "",
    "details": "", "list": "", "largeicons": "", "smallicons": "", "sortname": "", "sortsize": "",
    "sortdate": "", "sorttype": "", "netconnect": "", "netdisconnect": "", "viewmenu": "",
}

colibre = set(zipfile.ZipFile(COLIBRE).namelist())
links = {}
for line in zipfile.ZipFile(COLIBRE).read("links.txt").decode().splitlines():
    p = line.split()
    if len(p) == 2:
        links[p[0]] = p[1]

files = {}   # zip path -> PIL image
used = []
def lc_of(name, im):
    if name in LARGE:
        return LARGE[name]
    big = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    big.paste(im, (4, 4))
    return big
for pic, names in MAP.items():
    if pic not in ICON:
        continue
    for nm in names.split():
        optional = nm.endswith("?")
        force = nm.endswith("!")   # a command LibreOffice looks up although colibre has no picture
        nm = nm.rstrip("?!")
        sc, lc = f"cmd/sc_{nm}.png", f"cmd/lc_{nm}.png"
        # only ship names LibreOffice actually knows (present in colibre or its links)
        if sc not in colibre and sc not in links and not force:
            if not optional:
                print("warning: unknown image name", sc, file=sys.stderr)
            continue
        files[sc] = ICON[pic]
        files[lc] = lc_of(pic, ICON[pic])
        used.append((nm, pic))

# New document dropdown (.uno:AddDirect) shows the module's factory picture
for r in ("res/odt_16_8.png", "res/ods_16_8.png", "res/odp_16_8.png", "res/odg_16_8.png"):
    if r in colibre:
        files[r] = ICON["new"]
        used.append((r, "new"))

# Word 2000 page edge (1 px black frame + 2 px shadow) instead of the soft shadow; see shadowmask.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shadowmask import mask as page_shadow_mask
files["sw/res/page-shadow-mask.png"] = page_shadow_mask(1)

def png(im):
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue()

zdir = os.path.join(OUT, "usr/share/libreoffice/share/config")
os.makedirs(zdir, exist_ok=True)
zpath = os.path.join(zdir, "images_office2000.zip")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(files):
        z.writestr(p, png(files[p]))
    # keep colibre aliases whose target we ship (and whose own name we don't)
    # right-click menus: lists' Decrease/Increase Indent and Edit Comment (tools/add-icon-links.py of qa/round20/officemenus)
    links.update({"cmd/sc_decrementlevel.png": "cmd/sc_incrementindent.png", "cmd/sc_incrementlevel.png": "cmd/sc_decrementindent.png", "cmd/sc_editannotation.png": "cmd/sc_insertannotation.png"})
    keep = [f"{s} {t}" for s, t in sorted(links.items()) if t in files and s not in files]
    z.writestr("links.txt", "\n".join(keep) + "\n")
print("zip:", zpath, len(files), "images,", len(keep), "links")

# report
rep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ICONS.md")
with open(rep, "w") as f:
    f.write("# office2000 icon theme: provenance and .uno: mapping\n\n"
            "Generated by `office/tools/icons/build.py`. 16x16 `cmd/sc_*` (24x24 `cmd/lc_*`: authentic large bitmap "
            "where Win2K has one, otherwise the 16x16 centred). Anything not listed falls back to Colibre.\n\n"
            "| .uno: command(s) | picture | source |\n|---|---|---|\n")
    bypic = {}
    for nm, pic in used:
        bypic.setdefault(pic, []).append(nm)
    for pic in sorted(bypic, key=lambda p: (SOURCE[p].startswith("redrawn"), p)):
        f.write(f"| {', '.join(n if '/' in n else '.uno:' + n for n in bypic[pic])} | {pic} | {SOURCE[pic]} |\n")
    f.write("| sw/res/page-shadow-mask | Word 2000 page edge | drawn by tools/icons/shadowmask.py (same geometry in office2000_svg) |\n")
print("report:", rep)

# preview sheet (1x and 2x nearest)
pics = sorted(bypic)
sheet = Image.new("RGBA", (len(pics) * 20 + 4, 64), (212, 208, 200, 255))
for i, p in enumerate(pics):
    sheet.alpha_composite(ICON[p], (4 + i * 20, 4))
    sheet.alpha_composite(ICON[p].resize((32, 32), Image.NEAREST), (4 + i * 20 // 1, 24)) if False else None
big = Image.new("RGBA", ((len(pics) + 9) // 10 * 0 + 10 * 40 + 8, ((len(pics) + 9) // 10) * 40 + 8), (212, 208, 200, 255))
for i, p in enumerate(pics):
    big.alpha_composite(ICON[p].resize((32, 32), Image.NEAREST), (8 + (i % 10) * 40, 8 + (i // 10) * 40))
big.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "screenshots", "icons-preview-2x.png"))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "screenshots", "icons-preview-order.txt"), "w") as f:
    f.write("\n".join(pics))
