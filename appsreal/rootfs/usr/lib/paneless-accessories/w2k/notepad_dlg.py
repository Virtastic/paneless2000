"""Notepad's own dialogs, laid out from notepad.exe's and comdlg32's templates, and its printing. Loaded on first use."""
import sys
import time

import paneless_region as region

from .common import Gtk, Pango, PangoCairo, message, fill, edge, BLACK, WHITE, SHADOW
from .res import dialog, w2kdlg

INCH = Gtk.Unit.INCH


def S(n, *args):
    t = w2kdlg().S("notepad", n)
    for a in args:
        t = t.replace("%%", a, 1)
    return t


def printers():
    """The print dialog module of the Win2K common dialogs (paper sizes, printer list)."""
    p = "/usr/local/lib/paneless/filedlg"
    if p not in sys.path:
        sys.path.insert(0, p)
    from paneless_filedlg import printdlg
    return printdlg


# ---------------------------------------------------------------- Page Setup (dialog 12)
def page_setup(parent, page, header, footer):
    """Returns (Gtk.PageSetup, header, footer, printer or None), or None after Cancel."""
    try:
        pd = printers()
        papers = [(n, g) for n, g, _w, _h in pd.PAPERS]
    except Exception:                                      # noqa: BLE001 - without filedlg: the sizes GTK knows
        pd, papers = None, [(s.get_display_name(), s.get_name()) for s in Gtk.PaperSize.get_paper_sizes(False)]
    cur = page.get_paper_size().get_name()
    if cur not in [g for _, g in papers]:
        papers.insert(0, (page.get_paper_size().get_display_name(), cur))
    d = dialog(parent, "notepad", 12, custom={1080: lambda c: Gtk.DrawingArea()})
    p = d.page
    for cid in (1081, 1082):                               # the sheet's shadow is drawn with the sheet
        p.hide(cid)
    p.text(1075, "Margins (inches)")
    p.combo(1137, [n for n, _ in papers])
    p.w[1137].set_active([g for _, g in papers].index(cur))
    p.combo(1138, ["Automatically Select"], "Automatically Select")
    p.check(1057 if page.get_orientation() == Gtk.PageOrientation.LANDSCAPE else 1056, True)
    get = {1155: page.get_left_margin, 1157: page.get_right_margin, 1156: page.get_top_margin, 1158: page.get_bottom_margin}
    for cid, f in get.items():
        p.text(cid, ("%.3f" % f(INCH)).rstrip("0").rstrip("."))
    p.text(30, header)
    p.text(31, footer)
    d.printer = None

    def read():
        s = Gtk.PageSetup()
        s.set_paper_size(Gtk.PaperSize.new(papers[max(0, p.w[1137].get_active())][1]))
        s.set_orientation(Gtk.PageOrientation.LANDSCAPE if p.check(1057) else Gtk.PageOrientation.PORTRAIT)
        try:
            m = {c: float(p.text(c).replace('"', "").replace(",", ".")) for c in get}
        except ValueError:
            return None
        if min(m.values()) < 0 or m[1155] + m[1157] >= s.get_paper_width(INCH) or m[1156] + m[1158] >= s.get_paper_height(INCH):
            return None
        s.set_left_margin(m[1155], INCH)
        s.set_right_margin(m[1157], INCH)
        s.set_top_margin(m[1156], INCH)
        s.set_bottom_margin(m[1158], INCH)
        return s

    # the preview area spans the three template boxes 1080-1082, so sheet and shadow fit in portrait and landscape
    p.move_ctrl(1080, x=p.outer[1080]._w2k_rect[0] - 6, y=p.outer[1080]._w2k_rect[1] - 22, w=134, h=178)

    def draw(w, cr):
        s = read()
        if s is None:
            return True
        W, H = w.get_allocated_width(), w.get_allocated_height()
        pw, ph = s.get_paper_width(INCH), s.get_paper_height(INCH)
        k = min((W - 8) / pw, (H - 8) / ph)
        w_, h_ = int(pw * k), int(ph * k)
        x, y = (W - w_ - 5) // 2, (H - h_ - 5) // 2
        fill(cr, x + 5, y + 5, w_, h_, SHADOW)
        fill(cr, x, y, w_, h_, WHITE)
        edge(cr, x, y, w_, h_, BLACK, BLACK)
        l, t = x + int(s.get_left_margin(INCH) * k), y + int(s.get_top_margin(INCH) * k)
        r, b = x + w_ - int(s.get_right_margin(INCH) * k), y + h_ - int(s.get_bottom_margin(INCH) * k)
        cr.set_source_rgb(*BLACK)
        seed = 7
        for yy in range(t + 2, b - 1, 4):                   # greeked text, like comdlg32's sample
            xx, end = l + 2, r - 2 - (yy * 5 % 11 if (yy // 4) % 6 != 5 else (r - l) // 2)
            while xx < end:
                seed = (seed * 1103515245 + 12345) & 0x7fffffff
                n = min(2 + seed % 7, end - xx)
                cr.rectangle(xx, yy, n, 1)
                xx += n + 2
        cr.fill()
        return True
    p.w[1080].connect("draw", draw)
    p.watch(lambda: p.w[1080].queue_draw(), ids=(1137, 1056, 1057, 1155, 1156, 1157, 1158))
    if pd is not None:
        p.click(1026, lambda: pd.PageSetupDialog._printer(d))
    d.show_all()
    out = None
    while d.run() == Gtk.ResponseType.OK:
        s = read()
        if s is None:
            message(d, "Notepad", S(35), "warning")
            continue
        out = (s, p.text(30), p.text(31), d.printer)
        break
    d.destroy()
    return out


# ---------------------------------------------------------------- printing
def codes(text, name, page, when):
    """"&f" and friends -> [left, centre, right] parts of a header or footer line."""
    part, out, i = 1, ["", "", ""], 0
    while i < len(text):
        c = text[i]
        if c == "&" and i + 1 < len(text):
            k = text[i + 1].lower()
            i += 2
            if k in "lcr":
                part = "lcr".index(k)
            else:
                out[part] += {"f": name, "p": str(page), "d": region.short_date(when),
                              "t": region.clock(when), "&": "&"}.get(k, "")
            continue
        out[part] += c
        i += 1
    return out


def print_operation(text, font, page, header, footer, name, title):
    op = Gtk.PrintOperation()
    op.set_default_page_setup(page)
    op.set_job_name(title)
    op.set_unit(Gtk.Unit.POINTS)
    when, st, lines = time.localtime(), {}, text.expandtabs(8).split("\n")
    if len(lines) > 1 and not lines[-1]:
        lines.pop()
    fd = Pango.FontDescription.from_string(font)

    def begin(op, ctx):
        lay = ctx.create_pango_layout()
        lay.set_font_description(fd)
        lay.set_text("X", -1)
        lh = lay.get_extents()[1].height / Pango.SCALE or 12
        extra = (2 if header else 0) + (2 if footer else 0)
        per = max(1, int(ctx.get_height() / lh) - extra)
        lay.set_width(int(ctx.get_width() * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.CHAR)
        lay.set_text("M" * 400, -1)
        fits = max(1, lay.get_line_readonly(0).length)       # shorter lines cannot need a second row
        rows = []
        for ln in lines:
            ln = ln.rstrip("\r")
            if len(ln) <= fits and ln.isascii():
                rows.append(ln)
                continue
            lay.set_text(ln, -1)
            raw = ln.encode("utf-8")
            for k in range(lay.get_line_count()):
                li = lay.get_line_readonly(k)
                rows.append(raw[li.start_index:li.start_index + li.length].decode("utf-8", "replace"))
        st.update(lh=lh, per=per, rows=rows)
        op.set_n_pages(max(1, (len(rows) + per - 1) // per))

    def draw(op, ctx, n):
        cr = ctx.get_cairo_context()
        lay = ctx.create_pango_layout()
        lay.set_font_description(fd)
        W, H, lh = ctx.get_width(), ctx.get_height(), st["lh"]

        def band(t, y):
            for k, s in enumerate(codes(t, name, n + 1, when)):
                if s:
                    lay.set_text(s, -1)
                    w = lay.get_extents()[1].width / Pango.SCALE
                    cr.move_to((0, (W - w) / 2, W - w)[k], y)
                    PangoCairo.show_layout(cr, lay)
        if header:
            band(header, 0)
        if footer:
            band(footer, H - lh)
        y = 2 * lh if header else 0
        for ln in st["rows"][n * st["per"]:(n + 1) * st["per"]]:
            if ln:
                lay.set_text(ln, -1)
                cr.move_to(0, y)
                PangoCairo.show_layout(cr, lay)
            y += lh
    op.connect("begin-print", begin)
    op.connect("draw-page", draw)
    return op


# ---------------------------------------------------------------- Find, Replace (modeless, comdlg32 1540 and 1541), Goto (14)
def find_dialog(parent, replace, state, find, replace_one, replace_all):
    """state: dict with text, repl, case, down; the three functions are called with it."""
    d = dialog(parent, "comdlg32", 1541 if replace else 1540)
    p = d.page
    d.set_modal(False)
    for cid in (1040, 1038):                               # Notepad asks comdlg32 to leave these two out
        p.hide(cid)
    p.text(1152, state["text"])
    p.check(1041, state["case"])
    if replace:
        p.text(1153, state["repl"])
    else:
        p.check(1057 if state["down"] else 1056, True)

    def sync(cb):
        state.update(text=p.text(1152), case=p.check(1041))
        if replace:
            state.update(repl=p.text(1153), down=True)
        else:
            state["down"] = p.check(1057)
        cb(d)
    p.click(1024, lambda: sync(replace_one))
    p.click(1025, lambda: sync(replace_all))

    def able(*_):
        for cid in (1, 1024, 1025):
            if cid in p.w:
                p.w[cid].set_sensitive(bool(p.text(1152)))
    p.w[1152].connect("changed", able)
    d.connect("response", lambda _d, r: sync(find) if r == Gtk.ResponseType.OK else d.destroy())
    d.show_all()
    able()
    p.w[1152].grab_focus()
    return d


def goto(parent, line, lines):
    d = dialog(parent, "notepad", 14)
    e = d.page.w[258]
    e.set_text(str(line))
    d.show_all()
    e.grab_focus()
    out = None
    while d.run() == Gtk.ResponseType.OK:
        t = e.get_text().strip()
        if t.isdigit() and 1 <= int(t) <= lines:
            out = int(t)
            break
        message(d, S(70), S(71), "warning")
        e.grab_focus()
    d.destroy()
    return out


__all__ = ["page_setup", "print_operation", "find_dialog", "goto", "S"]
