#!/usr/bin/python3
"""Word's status bar against Writer's own movement: line and column at random places of a long document.
Start Word with --accept='pipe,name=probe;urp' and a document that may be overwritten, then run this as the same user."""
import random, sys, time
import uno
sys.path.insert(0, "/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath")
import paneless_status as ms
from com.sun.star.beans import PropertyValue

ctx = uno.getComponentContext()
x = ctx.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", ctx).resolve("uno:pipe,name=probe;urp;StarOffice.ComponentContext")
desk = x.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", x)
doc = desk.getCurrentComponent()
ctrl = doc.getCurrentController()
vc = ctrl.getViewCursor()
random.seed(5)
words = "the quick brown fox jumps over a lazy dog while many people watch it from their windows".split()
t = doc.Text
t.setString("")
cur = t.createTextCursor()
for i in range(120):
    cur.gotoEnd(False)
    cur.CharHeight = random.choice((10, 12, 12, 12, 18, 24))
    cur.ParaTopMargin = random.choice((0, 0, 300, 600))
    t.insertString(cur, " ".join(random.choice(words) for _ in range(random.choice((0, 3, 9, 30, 60)))), False)
    t.insertControlCharacter(cur, 0, False)
bar = ms.Bar(x)
bar.pending = True                              # no callbacks: this process asks by itself
p = PropertyValue(); p.Name, p.Value = "Frame", ctrl.getFrame()
bar.initialize((p,))
bar.ctrl, bar.doc, bar.app = ctrl, doc, "word"
print("pages", ctrl.PageCount)
bad = n = 0
slow = 0
for k in range(int(sys.argv[1]) if len(sys.argv) > 1 else 60):
    if random.random() < .5:
        vc.gotoRange(t.createTextCursorByRange(t.getStart()), False)
        vc.goRight(random.randrange(len(t.String)), False)
    else:
        getattr(vc, random.choice(("goDown", "goUp")))(random.randrange(1, 9), False)
    y = vc.getPosition().Y
    here = t.createTextCursorByRange(vc)
    page = vc.getPage()
    t0 = time.time()
    bar.place(vc, page)
    slow = max(slow, time.time() - t0)
    got = int(bar.texts["ln"]), int(bar.texts["col"]), bar.texts["at"]
    a = t.createTextCursorByRange(vc)
    vc.gotoStartOfLine(False)
    b = t.createTextCursorByRange(vc); b.gotoRange(here, True)
    col = len(b.String) + 1
    vc.jumpToStartOfPage()
    ln = 1
    while vc.getPosition().Y < y - 30 and vc.goDown(1, False):
        ln += 1
    vc.gotoRange(here, False)
    n += 1
    if (ln, col) != got[:2]:
        bad += 1
        print("page", page, "expected", ln, col, "got", got)
print(n, "places,", bad, "wrong; slowest", round(slow * 1000), "ms (over a pipe)")
