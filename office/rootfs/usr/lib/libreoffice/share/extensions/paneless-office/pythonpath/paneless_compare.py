# Compare Documents and Merge Documents of Word 2000, Merge Workbooks of Excel 2000 (release 25): the file window has Office's title and Open; the work is LibreOffice's.
# LibreOffice opens its window Manage Changes afterwards; Office does not, the marks are in the text: Tools > Track Changes > Accept or Reject Changes goes through them.

import bisect

import uno

from paneless_options import log
from paneless_xlchanges import _real, wait

WORD = (("All Word Documents (*.doc; *.dot; *.docx; *.rtf; *.odt)", "*.doc;*.dot;*.docx;*.dotx;*.rtf;*.odt;*.ott"), ("All Files (*.*)", "*.*"))
EXCEL = (("Microsoft Excel Files (*.xl*; *.ods)", "*.xls;*.xlsx;*.xlsm;*.xlt;*.ods"), ("All Files (*.*)", "*.*"))


def manage_windows():
    """LibreOffice's windows Manage Changes"""
    from gi.repository import Gtk

    def walk(w):
        yield w
        if isinstance(w, Gtk.Container):
            for c in w.get_children():
                yield from walk(c)
    out = []
    for w in Gtk.Window.list_toplevels():
        if w.get_window_type() == Gtk.WindowType.TOPLEVEL:
            named = {Gtk.Buildable.get_name(x): x for x in walk(w) if isinstance(x, Gtk.Button)}
            if all(k in named for k in ("accept", "reject", "acceptall", "rejectall", "close")):
                out.append((w, named["close"]))
    return out


def say(s, text):
    box = s.new("com.sun.star.awt.Toolkit").createMessageBox(s.frame.getContainerWindow(), uno.Enum("com.sun.star.awt.MessageBoxType", "WARNINGBOX"), 1, "Microsoft Word", text)
    box.execute()


def paragraphs(doc):
    """every paragraph of the text, those in tables too, in the order of the text"""
    def walk(text):
        e = text.createEnumeration()
        while e.hasMoreElements():
            x = e.nextElement()
            if x.supportsService("com.sun.star.text.Paragraph"):
                yield x
            elif x.supportsService("com.sun.star.text.TextTable"):
                for n in x.getCellNames():
                    yield from walk(x.getCellByName(n))
    return list(walk(doc.getText()))


def additions(url, ctx):
    """[(text, author, date)] of what is marked as inserted in the other file. It gets no window, not even a hidden one: closing that leaves LibreOffice without an active window,
    and its window Manage Changes then ends the program."""
    from paneless_wordindex import token
    new = ctx.ServiceManager.createInstanceWithContext
    kind, _all = new("com.sun.star.document.TypeDetection", ctx).queryTypeByDescriptor(token(URL=url), True)
    name = [v.Value for v in new("com.sun.star.document.TypeDetection", ctx).getByName(kind) if v.Name == "PreferredFilter"][0]
    d = new("com.sun.star.text.TextDocument", ctx)
    try:
        d.load(token(URL=url, FilterName=name, ReadOnly=True))                  # macros never run
        out, e = [], d.getRedlines().createEnumeration()
        while e.hasMoreElements():
            x = e.nextElement()
            if x.RedlineType == "Insert":
                c = x.RedlineStart.getText().createTextCursorByRange(x.RedlineStart)
                c.gotoRange(x.RedlineEnd, True)
                if c.getString():
                    out.append((c.getString().replace("\r\n", "\n"), x.RedlineAuthor, x.RedlineDateTime))
        return out
    finally:
        d.close(True)


def places(old, new, added):
    """[(from, to, index in added)] in new, so that new without them is exactly old; None if that does not come out"""
    out, i, j, k = [], 0, 0, 0
    while i < len(new):
        if j < len(old) and new[i] == old[j]:
            i, j = i + 1, j + 1
            continue
        while k < len(added):
            t = added[k][0]
            if len(new) - i >= len(t) and new[i:i + len(t)] in t + t:           # turned round when the text before it begins the same
                break
            k += 1                                              # LibreOffice left this one out: it was there already
        else:
            return None
        last = out[-1][1] if out else 0
        back = next((n for n in range(min(len(t), i - last + 1)) if new[i - n:i - n + len(t)] == t), 0)      # exactly the place it has in the other copy
        out.append((i - back, i - back + len(t), k))
        i, k = i + len(t), k + 1
    return out if j == len(old) else None


def mark(doc, old, added):
    """LibreOffice merges what the other copy inserted as plain text without a mark: each gets its mark, with the name and the date of the other copy"""
    from paneless_wordindex import token
    paras = paragraphs(doc)
    new = "\n".join(p.getString() for p in paras)
    if new == old:
        return True
    found = places(old, new, added)
    if found is None:
        return False
    starts, n = [], 0
    for p in paras:
        starts.append(n)
        n += len(p.getString()) + 1

    def at(pos):
        i = bisect.bisect_right(starts, pos) - 1
        c = paras[i].getText().createTextCursorByRange(paras[i].getStart())
        c.goRight(pos - starts[i], False)
        return c
    todo = []
    for a, b, k in found:
        c, end = at(a), at(b)
        try:
            c.gotoRange(end, True)
        except Exception:
            return False                                        # from one cell into another
        if c.getString().replace("\r\n", "\n") != new[a:b]:
            return False
        todo.append((c, added[k]))
    for c, (_t, author, date) in todo:
        c.makeRedline("Insert", token(RedlineAuthor=author, RedlineDateTime=date))
    return True


class Files:
    """stands in the table of boxes; has no window of its own: show() of paneless_shared calls start()"""
    command = title = ""
    filters = WORD
    many = False

    @classmethod
    def start(cls, ctx, frame, app):
        from paneless_options import Settings
        s = Settings(ctx, frame, app)
        p = s.new("com.sun.star.ui.dialogs.FilePicker")
        p.setTitle(cls.title)
        for name, what in cls.filters:
            p.appendFilter(name, what)
        p.setCurrentFilter(cls.filters[0][0])
        p.setMultiSelectionMode(cls.many)
        if p.execute() != 1:
            return
        for url in p.getSelectedFiles():
            cls.work(s, url)

        def away(tries=0):
            found = manage_windows()
            for w, close in found:
                w.hide()
                close.clicked()
            if not found and tries < 10:
                wait(50, lambda: away(tries + 1))
        away()

    @classmethod
    def work(cls, s, url):
        _real.append(1)
        try:
            s.run(cls.command, URL=url)
        finally:
            _real.clear()


class Compare(Files):
    command, title = ".uno:CompareDocuments", "Select File to Compare With Current Document"


class Merge(Files):
    command, title = ".uno:MergeDocuments", "Select File to Merge Into Current Document"

    @classmethod
    def work(cls, s, url):
        doc = s.doc
        doc.ShowChanges = True                                  # what is deleted is counted too
        before = "\n".join(p.getString() for p in paragraphs(doc))
        super().work(s, url)
        if "\n".join(p.getString() for p in paragraphs(doc)) == before:
            return
        try:
            good = mark(doc, before, additions(url, s.ctx))
        except Exception as x:
            log("merge", type(x).__name__, x)
            good = False
        doc.getUndoManager().clear()                            # LibreOffice cannot take the merged text back, and older steps would hit the wrong place: Reject takes it out
        if not good:
            say(s, "The documents are merged, but the text added in the other document could not be marked as a change. Check the document before you save it.")


class MergeBooks(Files):
    command, title, filters, many = ".uno:MergeDocuments", "Select Files to Merge Into Current Workbook", EXCEL, True
