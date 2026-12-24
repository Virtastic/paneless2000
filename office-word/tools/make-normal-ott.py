# Build office-word's Normal.ott (Word 2000 Normal.dot equivalent) with LibreOffice itself.
# usage: soffice --headless --invisible "--accept=pipe,name=mk;urp;" &  python3 make-normal-ott.py OUT.ott
import sys, time, uno
from com.sun.star.beans import PropertyValue
def pv(n, v):
    p = PropertyValue(); p.Name = n; p.Value = v; return p
out = sys.argv[1]
local = uno.getComponentContext()
res = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
for _ in range(60):
    try:
        ctx = res.resolve("uno:pipe,name=mk;urp;StarOffice.ComponentContext"); break
    except Exception: time.sleep(1)
desk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
doc = desk.loadComponentFromURL("private:factory/swriter", "_blank", 0, (pv("Hidden", True),))
fam = doc.StyleFamilies
# Page: US Letter, Word 2000 margins (1" top/bottom, 1.25" left/right), 1/100 mm
pg = fam.getByName("PageStyles").getByName("Standard")
pg.IsLandscape = False; pg.Width = 21590; pg.Height = 27940
pg.LeftMargin = 3175; pg.RightMargin = 3175; pg.TopMargin = 2540; pg.BottomMargin = 2540
ps = fam.getByName("ParagraphStyles")
std = ps.getByName("Standard")
std.CharFontName = "Times New Roman"; std.CharHeight = 12.0
std.ParaTopMargin = 0; std.ParaBottomMargin = 0
# Word's "Normal" style, so the Style box reads "Normal" like Word 2000
if not ps.hasByName("Normal"):
    n = doc.createInstance("com.sun.star.style.ParagraphStyle"); ps.insertByName("Normal", n)
n = ps.getByName("Normal"); n.ParentStyle = "Standard"; n.FollowStyle = "Normal"
# Word 2000 Normal.dot headings: Arial 16 bold / 14 bold italic / 13 bold, 12pt before, 3pt after
for name, size, italic in (("Heading 1", 16.0, False), ("Heading 2", 14.0, True), ("Heading 3", 13.0, False)):
    h = ps.getByName(name)
    h.CharFontName = "Arial"; h.CharHeight = size; h.CharWeight = 150.0
    h.CharPosture = uno.Enum("com.sun.star.awt.FontSlant", "ITALIC" if italic else "NONE")
    h.ParaTopMargin = 423; h.ParaBottomMargin = 106; h.FollowStyle = "Normal"
# default tab stops every 0.5"
try:
    d = doc.createInstance("com.sun.star.text.Defaults"); d.TabStopDistance = 1270
except Exception as e:
    print("tabstop:", e)
txt = doc.Text; cur = txt.createTextCursor(); cur.ParaStyleName = "Normal"
doc.DocumentProperties.Title = ""; doc.DocumentProperties.Author = ""
doc.storeToURL(uno.systemPathToFileUrl(out), (pv("FilterName", "writer8_template"),))
doc.close(True)
print("wrote", out)
try: desk.terminate()
except Exception: pass
