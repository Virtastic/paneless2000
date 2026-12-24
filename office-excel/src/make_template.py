#!/usr/bin/env python3
"""Build the Excel 2000 "Book" default template for Calc (run inside the image with LibreOffice).
   soffice --headless --invisible "--accept=pipe,name=mk;urp;" &  python3 make_template.py OUT.ots
Book: Sheet1..Sheet3, Normal (Default) style Arial 10, Excel 2000 page setup
(no header/footer, margins T/B 1" L/R 0.75", header/footer 0.5"), Excel column width 8.43 = 64 px."""
import sys, time, uno
from com.sun.star.beans import PropertyValue

def pv(n, v):
    p = PropertyValue(); p.Name = n; p.Value = v; return p

out = sys.argv[1]
ctx = uno.getComponentContext()
res = ctx.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", ctx)
for _ in range(60):
    try:
        rctx = res.resolve("uno:pipe,name=mk;urp;StarOffice.ComponentContext"); break
    except Exception:
        time.sleep(1)
desk = rctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", rctx)
doc = desk.loadComponentFromURL("private:factory/scalc", "_blank", 0, (pv("Hidden", True),))
sheets = doc.Sheets
while sheets.Count < 3:
    sheets.insertNewByName("Sheet%d" % (sheets.Count + 1), sheets.Count)
for i in range(3):
    sheets.getByIndex(i).Name = "Sheet%d" % (i + 1)
cs = doc.StyleFamilies.getByName("CellStyles").getByName("Default")
cs.CharFontName = "Arial"; cs.CharHeight = 10.0
cs.CharFontNameAsian = "Arial"; cs.CharFontNameComplex = "Arial"
ps = doc.StyleFamilies.getByName("PageStyles").getByName("Default")
ps.HeaderIsOn = False; ps.FooterIsOn = False
ps.TopMargin = 2540; ps.BottomMargin = 2540; ps.LeftMargin = 1905; ps.RightMargin = 1905
# Excel default width 8.43 chars of Arial 10 = 64 px = 0.6667" = 1693 (1/100 mm)
for i in range(3):
    sh = sheets.getByIndex(i)
    sh.Columns.Width = 1693          # 8.43 chars = 64 px (LibreOffice default is 0.889" = 85 px)
    sh.Rows.Height = 450             # 12.75 pt = 17 px
doc.CurrentController.setActiveSheet(sheets.getByIndex(0))
doc.DocumentProperties.Title = ""
try:
    doc.CurrentController.ShowPageBreaks = False   # Excel shows automatic breaks only after printing
except Exception as e:
    print("ShowPageBreaks:", e)
doc.storeToURL(uno.systemPathToFileUrl(out), (pv("FilterName", "calc8_template"),))
doc.close(True)
try:
    desk.terminate()
except Exception:
    pass
# belt and braces: force ShowPageBreaks=false in settings.xml
import zipfile, shutil, os
tmp = out + ".tmp"
with zipfile.ZipFile(out) as zi, zipfile.ZipFile(tmp, "w") as zo:
    for it in zi.infolist():
        data = zi.read(it.filename)
        if it.filename == "settings.xml":
            data = data.replace(b'"ShowPageBreaks" config:type="boolean">true<', b'"ShowPageBreaks" config:type="boolean">false<')
        zo.writestr(it, data, compress_type=zipfile.ZIP_STORED if it.filename == "mimetype" else zipfile.ZIP_DEFLATED)
shutil.move(tmp, out)
print("wrote", out)
