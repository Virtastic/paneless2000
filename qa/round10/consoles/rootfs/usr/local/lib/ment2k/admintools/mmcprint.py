"""Printing from the consoles: a report as text, with a title above and "Page 1" below, as System Information of Windows 2000 does."""
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import GLib, Gtk, Pango, PangoCairo  # noqa: E402

import w2kui  # noqa: E402

FONT = 'Courier New 10'


def table(head, rows, gap=2):
    """Columns under each other, for a font with letters of one width"""
    rows = [[str(x or '').replace('\n', ' ') for x in r] for r in rows]
    wide = [max([len(str(h))] + [len(r[i]) for r in rows if i < len(r)]) for i, h in enumerate(head)]

    def line(r):
        return (' ' * gap).join(x.ljust(w) for x, w in zip(r, wide)).rstrip()
    return '\n'.join([line(head), line(['-' * w for w in wide])] + [line(r) for r in rows])


def print_text(parent, title, everything, selection=None):
    """The Print dialog, then the pages. `everything` and `selection` are functions that give the text; with a selection its
    choice "Selection" can be used."""
    op = Gtk.PrintOperation()
    op.set_job_name(title)
    op.set_unit(Gtk.Unit.POINTS)
    op.set_embed_page_setup(False)
    if selection:
        op.set_support_selection(True)
        op.set_has_selection(True)
    page = Gtk.PageSetup()
    for k in ('top', 'bottom', 'left', 'right'):
        getattr(page, 'set_%s_margin' % k)(0.75, Gtk.Unit.INCH)
    op.set_default_page_setup(page)
    font, st = Pango.FontDescription.from_string(FONT), {}

    def begin(o, ctx):
        only = selection and o.get_print_settings().get_print_pages() == Gtk.PrintPages.SELECTION
        lay = ctx.create_pango_layout()
        lay.set_font_description(font)
        lay.set_text('M' * 100, -1)
        w, h = (v / Pango.SCALE for v in (lay.get_extents()[1].width / 100, lay.get_extents()[1].height))
        fit, per = max(20, int(ctx.get_width() / w)), max(5, int(ctx.get_height() / h) - 4)
        rows = []
        for l in (selection if only else everything)().expandtabs(4).split('\n'):
            rows += [l[i:i + fit] for i in range(0, len(l), fit)] or ['']
        while rows and not rows[-1].strip():
            rows.pop()
        st.update(h=h, per=per, rows=rows)
        o.set_n_pages(max(1, -(-len(rows) // per)))

    def draw(_o, ctx, n):
        cr = ctx.get_cairo_context()
        lay = ctx.create_pango_layout()
        lay.set_font_description(font)

        def put(t, y, middle=False):
            lay.set_text(t, -1)
            cr.move_to((ctx.get_width() - lay.get_extents()[1].width / Pango.SCALE) / 2 if middle else 0, y)
            PangoCairo.show_layout(cr, lay)
        put(title, 0, True)
        for i, l in enumerate(st['rows'][n * st['per']:(n + 1) * st['per']]):
            put(l, (i + 2) * st['h'])
        put('Page %d' % (n + 1), ctx.get_height() - st['h'], True)
    op.connect('begin-print', begin)
    op.connect('draw-page', draw)
    try:
        return op.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent) == Gtk.PrintOperationResult.APPLY
    except GLib.Error as e:
        w2kui.msgbox(parent, 'The document could not be printed.\n\n%s' % e.message, title, 'error')
        return False
