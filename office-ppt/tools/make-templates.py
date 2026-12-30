#!/usr/bin/python3
# Build-time generator (run inside the guest/chroot with LibreOffice + python3-uno):
# writes PowerPoint 2000 "Default Design" blank templates, one per AutoLayout:
#   OUT/blank.otp (Title Slide) and OUT/layout-<N>.otp
# usage: make-templates.py OUTDIR
import os, sys, time, subprocess, uno
from com.sun.star.beans import PropertyValue
from com.sun.star.awt import Size, Point

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
PIPE = "panelessppttpl"
prof = "file:///tmp/paneless-ppt-tplprofile"
proc = subprocess.Popen(["soffice", "--headless", "--invisible", "--norestore",
                         "-env:UserInstallation=" + prof,
                         "--accept=pipe,name=%s;urp;" % PIPE])
local = uno.getComponentContext()
res = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
for _ in range(120):
    try:
        ctx = res.resolve("uno:pipe,name=%s;urp;StarOffice.ComponentContext" % PIPE)
        break
    except Exception:
        time.sleep(0.5)
desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)

def pv(n, v):
    p = PropertyValue(); p.Name = n; p.Value = v; return p

IN = 2540  # 1/100 mm per inch
SERIF = "Times New Roman"

def build(layout):
    doc = desktop.loadComponentFromURL("private:factory/simpress", "_blank", 0, (pv("Hidden", True),))
    master = doc.MasterPages.getByIndex(0)
    master.Name = "Default Design"
    # PowerPoint 2000 "On-screen Show": 10 x 7.5 in
    for pg in (master, doc.DrawPages.getByIndex(0)):
        pg.Width = 10 * IN; pg.Height = int(7.5 * IN)
    fam = doc.StyleFamilies.getByName("Default Design")
    sizes = {"title": 44, "subtitle": 32, "outline1": 32, "outline2": 28, "outline3": 24,
             "outline4": 20, "outline5": 20, "outline6": 20, "outline7": 20, "outline8": 20,
             "outline9": 20, "notes": 12}
    for name, pt in sizes.items():
        try:
            st = fam.getByName(name)
        except Exception:
            continue
        st.CharFontName = SERIF
        st.CharFontNameAsian = SERIF
        st.CharFontNameComplex = SERIF
        st.CharHeight = pt
        st.CharColor = 0x000000
        if name == "subtitle":
            # PowerPoint 2000 anchors the sub-title text at the top of its placeholder
            st.TextVerticalAdjust = uno.Enum("com.sun.star.drawing.TextVerticalAdjust", "TOP")
    # default text (text boxes etc.): PowerPoint 2000 default design uses Times New Roman 24
    try:
        g = doc.StyleFamilies.getByName("graphics").getByName("standard")
        g.CharFontName = SERIF; g.CharFontNameAsian = SERIF; g.CharFontNameComplex = SERIF; g.CharHeight = 24
    except Exception as e:
        print("graphics/standard:", e)
    # master title / body areas like PowerPoint 2000's blank master
    for i in range(master.Count):
        sh = master.getByIndex(i)
        t = sh.ShapeType
        if t.endswith("TitleTextShape"):
            sh.Position = Point(int(0.5 * IN), int(0.3 * IN)); sh.Size = Size(9 * IN, int(1.25 * IN))
        elif t.endswith("OutlinerShape"):
            sh.Position = Point(int(0.5 * IN), int(1.75 * IN)); sh.Size = Size(9 * IN, int(4.95 * IN))
    page = doc.DrawPages.getByIndex(0)
    page.Layout = layout
    if layout == 0:
        # PowerPoint 2000 Title Slide: title centred at 0.75,2.33 in (8.5x1.61), sub-title 1.5,4.25 in (7x1.75)
        for i in range(page.Count):
            sh = page.getByIndex(i)
            if sh.ShapeType.endswith("TitleTextShape"):
                sh.Position = Point(int(0.75 * IN), int(2.33 * IN)); sh.Size = Size(int(8.5 * IN), int(1.61 * IN))
            elif sh.ShapeType.endswith("SubtitleShape"):
                sh.Position = Point(int(1.5 * IN), int(4.25 * IN)); sh.Size = Size(7 * IN, int(1.75 * IN))
    return doc

LAYOUTS = [0, 1, 3, 8, 4, 7, 5, 2, 6, 9, 19, 20]
for lay in LAYOUTS:
    d = build(lay)
    name = "blank.otp" if lay == 0 else "layout-%d.otp" % lay
    d.storeToURL(uno.systemPathToFileUrl(os.path.join(OUT, name)), (pv("FilterName", "impress8_template"),))
    if lay == 0:
        d.storeToURL(uno.systemPathToFileUrl(os.path.join(OUT, "layout-0.otp")), (pv("FilterName", "impress8_template"),))
    d.close(True)
    print("wrote", name)
try:
    desktop.terminate()
except Exception:
    pass
proc.wait(timeout=30)
