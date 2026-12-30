# PowerPoint 2000's printing: slides, handouts, notes pages and the outline as its Print box asks for them.  LibreOffice's own print command takes none of
# these choices from outside its own window, so a copy of the presentation that nobody sees is laid out, written as PDF and given to CUPS.
import os
import shutil
import subprocess
import tempfile

import uno
from com.sun.star.awt import Point, Size

from paneless_boxes import props
from paneless_options import log

PER = {2: (1, 2), 3: (1, 3), 4: (2, 2), 6: (2, 3), 9: (3, 3)}
NONE = lambda e: uno.Enum(e, "NONE")


def pt(x, y):
    p = Point()
    p.X, p.Y = round(x), round(y)
    return p


def sz(w, h):
    s = Size()
    s.Width, s.Height = round(w), round(h)
    return s


def rectangle(doc, page, x, y, w, h):
    r = doc.createInstance("com.sun.star.drawing.RectangleShape")
    page.add(r)
    r.setPosition(pt(x, y)); r.setSize(sz(w, h))
    r.FillStyle, r.LineStyle = NONE("com.sun.star.drawing.FillStyle"), uno.Enum("com.sun.star.drawing.LineStyle", "SOLID")
    r.LineColor, r.LineWidth = 0, 26
    return r


def rule(doc, page, x, y, w):
    r = doc.createInstance("com.sun.star.drawing.LineShape")
    page.add(r)
    r.setPosition(pt(x, y)); r.setSize(sz(w, 0))
    r.LineColor, r.LineWidth = 0, 18


def words(doc, page, x, y, w, t, right=False):
    s = doc.createInstance("com.sun.star.drawing.TextShape")
    page.add(s)
    s.setPosition(pt(x, y)); s.setSize(sz(w, 600))
    s.String = t
    s.CharHeight, s.CharFontName = 12, "Times New Roman"
    s.ParaAdjust = uno.Enum("com.sun.star.style.ParagraphAdjust", "RIGHT" if right else "LEFT")
    return s


def black_and_white(doc):
    """Pure black and white: text and lines black, everything else white, pictures in grey"""
    def one(sh):
        if sh.ShapeType.endswith("GroupShape"):
            for i in range(sh.Count):
                one(sh.getByIndex(i))
            return
        for k, v in (("CharColor", 0), ("LineColor", 0)):
            try:
                setattr(sh, k, v)
            except Exception:
                pass
        try:
            if sh.FillStyle.value != "NONE":
                sh.FillStyle, sh.FillColor = uno.Enum("com.sun.star.drawing.FillStyle", "SOLID"), 0xFFFFFF
        except Exception:
            pass
        try:
            sh.GraphicColorMode = uno.Enum("com.sun.star.drawing.ColorMode", "GREYS")
        except Exception:
            pass
    masters = [doc.MasterPages.getByIndex(i) for i in range(doc.MasterPages.Count)]
    for p in masters + [doc.DrawPages.getByIndex(i) for i in range(doc.DrawPages.Count)]:
        for i in range(p.Count):
            one(p.getByIndex(i))
        try:
            if p.Background is not None:
                b = doc.createInstance("com.sun.star.drawing.Background")
                b.FillStyle, b.FillColor = uno.Enum("com.sun.star.drawing.FillStyle", "SOLID"), 0xFFFFFF
                p.Background = b
        except Exception:
            pass


def handouts(doc, pages, per, across, frame, paper):
    """lays the slides out on the notes pages of the copy; gives the number of pages"""
    W, H = paper
    first = doc.DrawPages.getByIndex(0)
    k = first.Width / first.Height
    cols, rows_ = PER[per]
    left, top, gap = 1270, 2000, 800
    cw, ch = (W - 2 * left - (cols - 1) * gap) / (cols if per != 3 else 2), (H - 2 * top - (rows_ - 1) * gap) / rows_
    w, h = min(cw, ch * k), min(ch, cw / k)
    n = 0
    for start in range(0, len(pages), per):
        page = doc.DrawPages.getByIndex(n).NotesPage
        page.Width, page.Height = W, H
        while page.Count:
            page.remove(page.getByIndex(0))
        for i, num in enumerate(pages[start:start + per]):
            a, b = divmod(i, cols) if across or cols == 1 else divmod(i, rows_)[::-1]
            x, y = left + b * (cw + gap) + (cw - w) / 2, top + a * (ch + gap) + (ch - h) / 2
            s = doc.createInstance("com.sun.star.drawing.PageShape")
            page.add(s)
            s.PageNumber = num
            s.setSize(sz(w, h)); s.setPosition(pt(x, y))
            if frame:
                rectangle(doc, page, x, y, w, h)
            if per == 3:                                    # lines to write on
                for q in range(1, 9):
                    rule(doc, page, W / 2 + gap, y + h * q / 8, W / 2 - gap - left)
        n += 1
        words(doc, page, W - left - 4000, H - top + 500, 4000, str(n), True)
    return n


def outline(s, pages, slides, paper, path):
    """the titles with their numbers and the text below them"""
    d = s.new("com.sun.star.frame.Desktop").loadComponentFromURL("private:factory/swriter", "_blank", 0, props(Hidden=True))
    try:
        st = d.StyleFamilies.getByName("PageStyles").getByName("Standard")
        st.Width, st.Height = paper
        t = d.Text
        c = t.createTextCursor()
        begun = False

        def line(words_, level, bold, size):
            nonlocal begun
            if begun:
                t.insertControlCharacter(c, 0, False)
            begun = True
            c.CharFontName, c.CharHeight, c.CharWeight = "Times New Roman", size, 150.0 if bold else 100.0
            c.ParaLeftMargin, c.ParaFirstLineIndent = 900 + level * 700, -900 if bold else -400
            c.ParaTopMargin = 300 if bold else 0
            t.insertString(c, words_, False)
        for num in pages:
            p = slides[num - 1]
            title, body = "", []
            for i in range(p.Count):
                sh = p.getByIndex(i)
                if getattr(sh, "IsEmptyPresentationObject", False):
                    continue
                if sh.ShapeType == "com.sun.star.presentation.TitleTextShape":
                    title = " ".join(sh.String.split())
                elif sh.ShapeType in ("com.sun.star.presentation.OutlinerShape", "com.sun.star.presentation.SubtitleShape"):
                    e = sh.createEnumeration()
                    while e.hasMoreElements():
                        x = e.nextElement()
                        if x.String.strip():
                            body.append((max(0, getattr(x, 'NumberingLevel', 0) or 0), x.String))
            line("%d\t%s" % (num, title), 0, True, 14)
            for level, x in body:
                line("\u2022 " + x, level + 1, False, 12)
        d.storeToURL(uno.systemPathToFileUrl(path), props(FilterName="writer_pdf_Export"))
    finally:
        d.close(True)


def make(s, v, pages, folder):
    """the PDF with what the box asks for"""
    doc, out = s.doc, os.path.join(folder, "print.pdf")
    every = [doc.DrawPages.getByIndex(i) for i in range(doc.DrawPages.Count)]
    pages = [p for p in (pages or range(1, len(every) + 1)) if every[p - 1].Visible or v.get("hidden")]
    if not pages:
        raise RuntimeError("no slides")
    try:
        paper = {p.Name: p.Value for p in doc.getPrinter()}["PaperSize"]
        paper = min(paper.Width, paper.Height), max(paper.Width, paper.Height)
    except Exception:
        n = every[0].NotesPage
        paper = min(n.Width, n.Height), max(n.Width, n.Height)
    if v["what"] == "o":
        outline(s, pages, every, paper, out)
        return out
    f = uno.systemPathToFileUrl(os.path.join(folder, "copy.odp"))
    doc.storeToURL(f, props(FilterName="impress8"))
    d = s.new("com.sun.star.frame.Desktop").loadComponentFromURL(f, "_blank", 0, props(Hidden=True))
    try:
        mine = [d.DrawPages.getByIndex(i) for i in range(d.DrawPages.Count)]
        for p in mine:
            p.Visible = True
        if v["black"]:
            black_and_white(d)
        o = {"UseTransitionEffects": False, "ExportNotes": False, "ExportBookmarks": False}
        if v["what"] == "s":
            if v["frame"]:
                for n in set(pages):
                    rectangle(d, mine[n - 1], 0, 0, mine[n - 1].Width, mine[n - 1].Height)
            o["PageRange"] = ",".join(map(str, pages))
        else:
            if v["what"] == "h":
                n = handouts(d, pages, v["per"], v["order"], v["frame"], paper)
                o["PageRange"] = "1-%d" % n
            else:
                if v["frame"]:
                    for n in set(pages):
                        q = mine[n - 1].NotesPage
                        for i in range(q.Count):
                            sh = q.getByIndex(i)
                            if sh.ShapeType.endswith("PageShape"):
                                rectangle(d, q, sh.Position.X, sh.Position.Y, sh.Size.Width, sh.Size.Height)
                                break
                o["PageRange"] = ",".join(map(str, pages))
            o["ExportNotesPages"] = o["ExportOnlyNotesPages"] = True
        d.storeToURL(uno.systemPathToFileUrl(out), props(FilterName="impress_pdf_Export", FilterData=uno.Any("[]com.sun.star.beans.PropertyValue", props(**o))))
    finally:
        d.close(True)
    return out


def grey(path):
    new = path[:-4] + "-grey.pdf"
    r = subprocess.run(["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray", "-dAutoRotatePages=/None",
                        "-sOutputFile=" + new, path], stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    return new if r.returncode == 0 and os.path.isfile(new) else path


def out(s, v, pages):
    """prints, or writes the file"""
    folder = tempfile.mkdtemp(prefix="print", dir=os.environ.get("XDG_RUNTIME_DIR"))
    try:
        f = make(s, v, pages, folder)
        if v["grays"] or v["black"]:
            f = grey(f)
        if v.get("file"):
            shutil.copyfile(f, uno.fileUrlToSystemPath(v["file"]))
            return
        cmd = ["lp", "-d", v["printer"], "-n", str(v["copies"]), "-o", "collate=" + ("true" if v["collate"] else "false"), "-t", s.doc.getTitle(), "-o", "print-scaling=" + ("fit" if v["fit"] else "none")]
        if v["fit"]:
            cmd += ["-o", "fit-to-page"]
        r = subprocess.run(cmd + ["--", f], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        if r.returncode:
            log("print", r.stderr.strip())
            raise RuntimeError("the printer did not take it")
    finally:
        shutil.rmtree(folder, ignore_errors=True)
