"""The Windows 2000 "Font" dialog, laid out from comdlg32's template (or a program's own smaller one).

choose(parent, font, module="comdlg32", dlg_id=1543, sample="AaBbYyZz") -> the changed font dict, or None.
A font is {"Font": family, "Size": points, "Bold", "Italic", "Underline", "Strikeout": bools, "TextColor": (r, g, b)};
parts the dialog has no control for come back as they were. effects=False: without Strikeout, Underline and Color (Notepad).
"""
import cairo

from .common import Gtk, Gdk, Pango, message
from .res import dialog, surface

COLOURS = [("Black", (0, 0, 0)), ("Maroon", (128, 0, 0)), ("Green", (0, 128, 0)), ("Olive", (128, 128, 0)),
           ("Navy", (0, 0, 128)), ("Purple", (128, 0, 128)), ("Teal", (0, 128, 128)), ("Gray", (128, 128, 128)),
           ("Silver", (192, 192, 192)), ("Red", (255, 0, 0)), ("Lime", (0, 255, 0)), ("Yellow", (255, 255, 0)),
           ("Blue", (0, 0, 255)), ("Fuchsia", (255, 0, 255)), ("Aqua", (0, 255, 255)), ("White", (255, 255, 255))]
STYLES = [("Regular", False, False), ("Italic", False, True), ("Bold", True, False), ("Bold Italic", True, True)]
SIZES = "8 9 10 11 12 14 16 18 20 22 24 26 28 36 48 72".split()


# comdlg32's own texts
NOTE = "This is an OpenType font. This same font will be used on both your printer and your screen."
NOTE_SCREEN = "This is a screen font. The closest matching printer font will be used for printing."


def swatches(cb):
    """The Color list: a box of the colour before its name."""
    pic = Gtk.CellRendererPixbuf()
    pic.set_padding(0, 0)
    pic.set_fixed_size(24, 13)
    pic.set_alignment(0, 0)
    made = {}

    def data(_l, r, model, it, _d):
        i = model.get_path(it).get_indices()[0]
        if i not in made:
            s = made[i] = cairo.ImageSurface(cairo.FORMAT_ARGB32, 24, 13)
            cr = cairo.Context(s)
            cr.rectangle(0, 0, 21, 13)
            cr.fill()
            cr.set_source_rgb(*(v / 255 for v in COLOURS[i][1]))
            cr.rectangle(1, 1, 19, 11)
            cr.fill()
        r.set_property("surface", made[i])
    cb.pack_start(pic, False)
    cb.reorder(pic, 0)
    cb.set_cell_data_func(pic, data)
    ent = cb.get_child()                                        # the closed list is a read-only field: its box is painted on it
    ent.get_style_context().add_class("w2k-swatch")

    def box(w, cr):
        cr.set_source_rgb(0, 0, 0)
        cr.rectangle(4, 4, 24, 12)
        cr.fill()
        cr.set_source_rgb(*(v / 255 for v in COLOURS[max(0, cb.get_active())][1]))
        cr.rectangle(5, 5, 22, 10)
        cr.fill()
    ent.connect_after("draw", box)


def simple_combo_css():
    p = Gtk.CssProvider()
    p.load_from_data(b"""treeview.w2k-simplecombo { -GtkTreeView-vertical-separator: 0; -GtkTreeView-horizontal-separator: 2; -GtkTreeView-expander-size: 8; }
        entry.w2k-simplecombo { min-height: 15px; padding: 0 2px 2px 1px; }
        treeview.w2k-sizes { -GtkTreeView-horizontal-separator: 0; }
        .paneless-dlgpage combobox entry.w2k-ownerdraw { min-height: 14px; padding-bottom: 3px; }
        .paneless-dlgpage combobox entry.w2k-swatch { padding-left: 30px; }""")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


class SimpleCombo(Gtk.Box):
    """CBS_SIMPLE: an edit field with its list always open below; typing selects the first entry that begins that way."""

    def __init__(self, items, value, changed, icon=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.items, self.changed, self.busy = items, changed, True
        self.entry = Gtk.Entry()
        self.entry.set_width_chars(1)
        self.entry.set_activates_default(True)
        self.pack_start(self.entry, False, False, 0)
        self.view = Gtk.TreeView(model=Gtk.ListStore(str))
        self.view.set_headers_visible(False)
        self.view.set_enable_search(False)
        cell = Gtk.CellRendererText()
        cell.set_padding(0, 0)
        cell.set_fixed_size(-1, 13)                             # rows as high as the letters (tmHeight)
        col = Gtk.TreeViewColumn("")
        if icon:                                                # comdlg32 bitmap 38 (its 2 empty columns left out), another one in the selected row
            pic = Gtk.CellRendererPixbuf()
            pic.set_padding(0, 0)
            pic.set_fixed_size(17, 13)
            pic.set_alignment(0, 0)

            def data(_col, r, model, it, _d):
                on = self.view.get_selection().iter_is_selected(it)
                r.set_property("surface", surface("fontdlg/opentype%s.png" % ("-sel" if on else "")) if icon(model[it][0]) else None)
            col.pack_start(pic, False)
            col.set_cell_data_func(pic, data)
        col.pack_start(cell, True)
        col.add_attribute(cell, "text", 0)
        self.view.append_column(col)
        self.view.get_style_context().add_class("w2k-simplecombo")
        self.entry.get_style_context().add_class("w2k-simplecombo")
        for i in items:
            self.view.get_model().append((i,))
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(self.view)
        sw.set_size_request(-1, 95)                             # LBS: whole rows only, 7 of them and the edge
        self.scroll = sw
        self.pack_start(sw, False, False, 0)
        self.view.get_selection().connect("changed", self.picked)
        self.entry.connect("changed", self.typed)
        self.set_text(value)

    def text(self):
        return self.entry.get_text().strip()

    def set_text(self, value):
        self.busy = True
        self.entry.set_text(value)
        self.select(value, exact=True)
        self.busy = False

    def select(self, value, exact=False):
        low = value.lower()
        n = next((k for k, i in enumerate(self.items) if i.lower() == low), None)
        if n is None and not exact and low:
            n = next((k for k, i in enumerate(self.items) if i.lower().startswith(low)), None)
        sel = self.view.get_selection()
        if n is None:
            sel.unselect_all()
        else:
            sel.select_path(n)
            self.view.scroll_to_cell(n, None, True, 0.0, 0.0)

    def picked(self, sel):
        m, it = sel.get_selected()
        if it and not self.busy:
            self.busy = True
            self.entry.set_text(m[it][0])
            self.busy = False
            self.changed()

    def typed(self, _e):
        if not self.busy:
            self.busy = True
            self.select(self.text())
            self.busy = False
            self.changed()


def choose(parent, font, module="comdlg32", dlg_id=1543, sample="AaBbYyZz", effects=True):
    simple_combo_css()
    font = dict(font)
    fams = {f.get_name(): f for f in (parent or Gtk.Window()).get_pango_context().list_families()}
    names = sorted((n for n in fams if not n.startswith((".", "PANELESS "))), key=str.lower)
    boxes = {}
    ready, note = [False], None

    def show(*_):
        nonlocal note
        if not ready[0]:
            return
        b, i = next(((b, i) for n, b, i in STYLES if n.lower() == boxes[1137].text().lower()), (False, False))
        fam = next((n for n in names if n.lower() == boxes[1136].text().lower()), None)
        fd = Pango.FontDescription()
        fd.set_family(fam or font["Font"])
        fd.set_weight(Pango.Weight.BOLD if b else Pango.Weight.NORMAL)
        fd.set_style(Pango.Style.ITALIC if i else Pango.Style.NORMAL)
        try:
            pt = max(1, min(1638, int(boxes[1138].text())))
        except (KeyError, ValueError):
            pt = 14 if 1138 not in boxes else font.get("Size", 10)
        fd.set_absolute_size(min(pt, 72) * 96 / 72 * Pango.SCALE)
        al = Pango.AttrList()
        al.insert(Pango.attr_font_desc_new(fd))
        if 1041 in p.w and p.check(1041):
            al.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
        if 1040 in p.w and p.check(1040):
            al.insert(Pango.attr_strikethrough_new(True))
        if 1139 in p.w:
            r, g, bl = COLOURS[max(0, p.w[1139].get_active())][1]
            al.insert(Pango.attr_foreground_new(r * 257, g * 257, bl * 257))
        lab.set_attributes(al)
        if note is not None:
            note.set_text("" if not fam else NOTE if outline(fam) else NOTE_SCREEN)

    def outline(n):                                            # letters drawn from outlines: OpenType to Windows 2000
        faces = fams[n].list_faces() if n in fams else []
        return bool(faces) and not faces[0].list_sizes()

    def combo(items, value, icon=None):
        def make(c):
            boxes[c.id] = SimpleCombo(items, value, show, icon)
            if items is SIZES:
                boxes[c.id].view.get_style_context().add_class("w2k-sizes")
            return boxes[c.id]
        return make

    lab = Gtk.Label(label=sample)
    lab.set_margin_start(1)
    lab.set_margin_top(1)

    def frame(_c):
        clip = Gtk.ScrolledWindow()                        # a large sample is cut off, it does not stretch the dialog
        clip.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.EXTERNAL)
        clip.set_shadow_type(Gtk.ShadowType.IN)
        clip.add(lab)
        return clip
    style = next(n for n, b, i in STYLES if (b, i) == (bool(font.get("Bold")), bool(font.get("Italic"))))
    d = dialog(parent, module, dlg_id, custom={1136: combo(names, font["Font"], outline), 1137: combo([s[0] for s in STYLES], style),
                                               1138: combo(SIZES, str(font.get("Size", 10))), 1092: frame})
    p = d.page
    for label, cid in ((1088, 1136), (1089, 1137), (1090, 1138)):       # the letter of the label goes to the edit field of its list
        if label in p.w and cid in boxes:
            p.w[label].set_mnemonic_widget(boxes[cid].entry)
    if p.dw < 250:                                         # sstext3d's own template keeps the unused controls off its edge
        boxes.pop(1138, None)
        boxes[1137].scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)     # no room kept for a bar: all four fit
        for b in boxes.values():
            b.scroll.set_size_request(-1, 56)                   # 54 units instead of 76: 4 whole rows, above the Sample frame
        for cid in [c.id for c in p.ctrls if c.x > p.dw or c.y > p.dh]:
            if cid in p.outer:
                p.outer[cid].set_no_show_all(True)
                p.outer[cid].hide()
    for cid in (1026, 1038) + (() if effects else (1072, 1040, 1041, 1091, 1139)):     # Apply, Help and the effects exist
        if cid in p.outer:                                                          # only when the program asks for them
            p.outer[cid].set_no_show_all(True)
            p.outer[cid].hide()
    for cid in (1139, 1140):                                # drawn by comdlg32 itself: one pixel lower than other lists
        if cid in p.w:
            p.move_ctrl(cid, h=20)
            p.w[cid].get_child().get_style_context().add_class("w2k-ownerdraw")
    if 1139 in p.w:
        p.combo(1139, [n for n, _ in COLOURS])
        rgb = tuple(font.get("TextColor", (0, 0, 0)))
        p.w[1139].set_active(next((k for k, (_, c) in enumerate(COLOURS) if c == rgb), 0))
        p.w[1139].connect("changed", show)
        swatches(p.w[1139])
    for cid, key in ((1040, "Strikeout"), (1041, "Underline")):
        if cid in p.w:
            p.check(cid, bool(font.get(key)))
            p.w[cid].connect("toggled", show)
    if 1140 in p.w:
        p.combo(1140, ["Western"])
        p.w[1140].set_active(0)
    if 1093 in p.w and p.dw >= 250:
        note = p.w[1093]
        note.set_line_wrap(True)
        p.outer[1093].set_no_show_all(False)
        p.outer[1093].show()
    ready[0] = True
    show()
    d.show_all()
    out = None
    while d.run() == Gtk.ResponseType.OK:
        fam = next((n for n in names if n.lower() == boxes[1136].text().lower()), None)
        if fam is None:
            message(d, "Font", "There is no font with that name.\nChoose a font from the list of fonts.", "warning")
            continue
        b, i = next(((b, i) for n, b, i in STYLES if n.lower() == boxes[1137].text().lower()), (None, None))
        if b is None:
            message(d, "Font", "This font is not available in that style.\nChoose a style from the list of styles.", "warning")
            continue
        font.update(Font=fam, Bold=b, Italic=i)
        if 1138 in boxes:
            try:
                font["Size"] = max(1, min(1638, int(boxes[1138].text())))
            except ValueError:
                message(d, "Font", "Size must be a number.", "warning")
                continue
        if 1041 in p.w and p.outer[1041].get_visible():
            font["Underline"], font["Strikeout"] = p.check(1041), p.check(1040)
        if 1139 in p.w and p.outer[1139].get_visible():
            font["TextColor"] = COLOURS[p.w[1139].get_active()][1]
        out = font
        break
    d.destroy()
    return out
