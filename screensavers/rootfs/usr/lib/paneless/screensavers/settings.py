"""The savers' Setup dialogs, laid out from the templates in the original .scr files (accessories2/ ships the templates and
the code that draws them). Savers without options show the original message box."""
import os
import sys

import common

sys.path.insert(0, os.environ.get("PANELESS_ACC_LIB", "/usr/lib/paneless-accessories"))
from w2k import res                                                                    # noqa: E402
from w2k.common import Gtk, Gdk, GLib, message                                         # noqa: E402
from w2k.fontdlg import COLOURS, choose as choose_font                                 # noqa: E402
import cairo                                                                           # noqa: E402

RGB = [c for _, c in COLOURS]


def swatches(value, changed=lambda *_: None):
    """An owner-drawn colour list: the entries are only blocks of colour."""
    def make(c):
        w = max(12, c.px()[2] - 27)
        store = Gtk.ListStore(cairo.Surface.__gtype__ if hasattr(cairo.Surface, "__gtype__") else object)
        cb = Gtk.ComboBox(model=store)
        cell = Gtk.CellRendererPixbuf()
        cb.pack_start(cell, False)
        cb.set_cell_data_func(cell, lambda _l, r, m, it: r.set_property("surface", m[it][0]))
        for r, g, b in RGB:
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, 13)
            cr = cairo.Context(s)
            cr.set_source_rgb(r / 255, g / 255, b / 255)
            cr.paint()
            store.append((s,))
        cb.set_active(RGB.index(tuple(value)) if tuple(value) in RGB else 0)
        cb.connect("changed", changed)
        cb._fixed_h = 21                                   # the template gives the height of the open list
        return cb
    return make


def scrollbar(value, lo, hi):
    def make(_c):
        return Gtk.Scrollbar(orientation=Gtk.Orientation.HORIZONTAL,
                             adjustment=Gtk.Adjustment(value=value, lower=lo, upper=hi + 1, step_increment=1, page_increment=2, page_size=1))
    return make


def open_textures(parent, many=False):
    d = Gtk.FileChooserDialog(title="Choose Texture File", transient_for=parent, action=Gtk.FileChooserAction.OPEN)
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    d.add_button("Open", Gtk.ResponseType.OK)
    f = Gtk.FileFilter()
    f.set_name("Texture files (*.bmp)")
    f.add_pattern("*.bmp")
    f.add_pattern("*.BMP")
    d.add_filter(f)
    d.set_select_multiple(many)
    names = d.get_filenames() if d.run() == Gtk.ResponseType.OK else []
    d.destroy()
    from gi.repository import GdkPixbuf
    for n in names:
        try:
            GdkPixbuf.Pixbuf.new_from_file(n)
        except GLib.Error:
            message(parent, "Warning", "The texture you selected is not valid.", "warning")
            return []
    return names


class Setup:
    RADIOS = ()                                            # the originals group these in code (CheckRadioButton), not in the template

    def __init__(self, cls, module):
        self.cls = cls
        self.cfg = c = common.load_cfg(cls.ID, cls.DEFAULTS)
        self.d = res.dialog(None, module, 2003, custom=self.custom(c))
        self.p = self.d.page
        for first, *rest in self.RADIOS:
            for cid in rest:
                self.p.w[cid].join_group(self.p.w[first])
        self.build(self.p, c)

    def custom(self, c):
        return {}

    def slider(self, cid, value, lo=0, hi=100):
        t = self.p.w[cid]
        t.set_range(lo, hi)
        t.set_increments(1, max(1, (hi - lo) // 10))
        t.set_value(value)
        return t

    def value(self, cid):
        return int(round(self.p.w[cid].get_adjustment().get_value()))

    def number(self, cid, lo, hi):
        try:
            return max(lo, min(hi, int(self.p.text(cid))))
        except ValueError:
            return lo

    def listing(self, cid, items, value):
        self.p.combo(cid, items)
        low = [i.lower() for i in items]
        self.p.w[cid].set_active(low.index(value.lower()) if value.lower() in low else 0)

    def when(self, cid, fn):
        """fn(is checked) now and at every change."""
        self.p.w[cid].connect("toggled", lambda w: fn(w.get_active()))
        fn(self.p.check(cid))

    def run(self):
        self.d.show_all()
        ok = self.d.run() == Gtk.ResponseType.OK
        if ok:
            self.save(self.p, self.cfg)
            common.save_cfg(self.cls.ID, self.cfg)
        self.d.destroy()
        return 0 if ok else 1


class Pipes(Setup):
    RADIOS = ((3000, 3001), (3100, 3101), (2111, 2112))

    def build(self, p, c):
        p.check(3001 if c["Multiple"] else 3000, True)
        flex = c["PipeStyle"].lower().startswith("f")
        p.check(3101 if flex else 3100, True)
        self.listing(2200, ["Elbow", "Ball", "Mixed", "Cycle"], c["Joints"])
        self.slider(2001, c["Resolution"], 0, 200)
        p.check(2112 if c["Surface"].lower().startswith("t") else 2111, True)
        self.when(3100, lambda on: (p.sensitive(2200, on), p.sensitive(2106, on)))
        p.click(2002, self.textures)
        self.when(2112, lambda on: p.sensitive(2002, on))

    def textures(self):
        names = open_textures(self.d, many=True)
        if names:
            self.cfg["Textures"] = "|".join(names[:8])

    def save(self, p, c):
        c["Multiple"] = p.check(3001)
        c["PipeStyle"] = "Flex" if p.check(3101) else "Traditional"
        c["Joints"] = p.w[2200].get_active_text()
        c["Resolution"] = self.value(2001)
        c["Surface"] = "Textured" if p.check(2112) else "Solid"


class Text3D(Setup):
    RADIOS = ((5000, 5001), (2030, 2031))

    def build(self, p, c):
        self.font = {k: c[k] for k in ("Font", "Bold", "Italic")}
        p.check(5001 if c["Display"].lower().startswith("t") and c["Display"].lower() != "text" else 5000, True)
        p.text(3020, c["Text"])
        p.w[3020].set_max_length(20)
        p.check(2031 if c["Surface"].lower().startswith("t") else 2030, True)
        self.slider(2014, c["Size"])
        self.slider(2023, c["Speed"])
        self.slider(2012, c["Resolution"])
        self.listing(4100, ["None", "See-Saw", "Wobble", "Random"], c["Rotation"] if c["Rotation"].lower() != "spin" else "Random")
        self.when(5000, lambda on: p.sensitive(3020, on))
        p.click(2016, self.texture)
        self.when(2031, lambda on: p.sensitive(2016, on))
        p.click(2022, self.choose)

    def texture(self):
        names = open_textures(self.d)
        if names:
            self.cfg["Texture"] = names[0]

    def choose(self):
        self.font = choose_font(self.d, self.font, "sstext3d", 6001) or self.font

    def save(self, p, c):
        c.update(self.font)
        c["Display"] = "Time" if p.check(5001) else "Text"
        c["Text"] = p.text(3020)
        c["Surface"] = "Textured" if p.check(2031) else "Solid"
        c["Size"], c["Speed"], c["Resolution"] = self.value(2014), self.value(2023), self.value(2012)
        c["Rotation"] = p.w[4100].get_active_text()


class FlyingObjects(Setup):
    def build(self, p, c):
        self.listing(2002, ["Windows Logo", "Explode", "Ribbon", "Two Ribbons", "Splash", "Twist", "Textured Flag"], c["Style"])
        p.check(2006, c["Color"])
        p.check(2005, c["Smooth"])
        self.slider(2008, c["Resolution"], 0, 200)
        self.slider(2009, c["Size"])
        p.click(2010, self.texture)

        def style(*_):
            flag = p.w[2002].get_active_text() == "Textured Flag"
            p.sensitive(2010, flag)
            p.sensitive(2006, not flag)
        p.w[2002].connect("changed", style)
        style()

    def texture(self):
        names = open_textures(self.d)
        if names:
            self.cfg["Texture"] = names[0]

    def save(self, p, c):
        c["Style"] = p.w[2002].get_active_text()
        c["Color"], c["Smooth"] = p.check(2006), p.check(2005)
        c["Resolution"], c["Size"] = self.value(2008), self.value(2009)


class Maze(Setup):
    PARTS = (("Walls", 3100, 3300, 3200), ("Floor", 3101, 3301, 3201), ("Ceiling", 3102, 3302, 3202))

    def custom(self, c):
        self.tex = {k: c[k] for k, *_ in self.PARTS}
        return {area: (lambda _c, k=k: self.preview(k)) for k, _b, _u, area in self.PARTS}

    def preview(self, key):
        """The picture box: the texture at its own size, as far as it fits."""
        da = Gtk.DrawingArea()

        def draw(w, cr):
            from gi.repository import GdkPixbuf
            f = self.tex[key]
            f = f if os.sep in f else os.path.join(common.DATA, "textures", f + ".png")
            W, H = w.get_allocated_width(), w.get_allocated_height()
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(f, W - 2, H - 2, False)
                Gdk.cairo_set_source_pixbuf(cr, pb, 1, 1)
                cr.paint()
            except GLib.Error:
                pass
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(1)
            cr.rectangle(0.5, 0.5, W - 1, H - 1)
            cr.stroke()
        da.connect("draw", draw)
        return da

    def build(self, p, c):
        for key, button, spin, _area in self.PARTS:
            p.click(button, lambda k=key: self.configure(k))
            p.w[spin].cb = lambda d, k=key: self.step(k, d)
        p.check(2008, c["Overlay"])
        p.check(2009, c["FullScreen"])
        self.slider(2000, c["Size"])
        self.listing(3500, ["Default", "High"], c["ImageQuality"])
        self.when(2009, lambda on: [p.sensitive(i, not on) for i in (2000, 2001, 2002, 2003)])

    def step(self, key, d):
        from ss_maze import TEXTURES
        k = TEXTURES.index(self.tex[key]) if self.tex[key] in TEXTURES else 0
        self.tex[key] = TEXTURES[(k + d) % len(TEXTURES)]
        self.d.queue_draw()

    def configure(self, key):
        """Configure Texture: the built-in one, or a file of the user's."""
        t = res.dialog(self.d, "ssmaze", 4000)
        p = t.page
        p.w[4011].join_group(p.w[4010])
        std = self.cls.DEFAULTS[key]
        own = [self.tex[key] if os.sep in self.tex[key] else ""]

        def pick():
            names = open_textures(t)
            if names:
                own[0] = names[0]
        p.check(4011 if own[0] else 4010, True)
        p.click(4012, pick)
        p.w[4011].connect("toggled", lambda w: p.sensitive(4012, w.get_active()))
        p.sensitive(4012, p.check(4011))
        t.show_all()
        if t.run() == Gtk.ResponseType.OK:
            if p.check(4011) and own[0]:
                self.tex[key] = own[0]
            elif os.sep in self.tex[key]:
                self.tex[key] = std
        t.destroy()
        self.d.queue_draw()

    def save(self, p, c):
        c.update(self.tex)
        c["Overlay"], c["FullScreen"] = p.check(2008), p.check(2009)
        c["Size"] = self.value(2000)
        c["ImageQuality"] = p.w[3500].get_active_text()


class FlowerBox(Setup):
    RADIOS = ((500, 501, 502),)

    def build(self, p, c):
        p.check({"c": 500, "p": 501, "o": 502}.get(c["Coloring"].lower()[:1], 501), True)
        for cid, key in ((550, "Smooth"), (551, "Slanted"), (552, "Cycle"), (600, "Spin"), (601, "Bloom"), (602, "TwoSided")):
            p.check(cid, c[key])
        self.slider(401, c["Resolution"], 2, 10)
        self.slider(402, c["Size"], 10, 100)
        self.listing(650, ["Cube", "Tetrahedron", "Pyramids", "Cylinder", "Spring"], c["Geometry"])

    def save(self, p, c):
        c["Coloring"] = "Checkerboard" if p.check(500) else "One Color" if p.check(502) else "Per Side"
        for cid, key in ((550, "Smooth"), (551, "Slanted"), (552, "Cycle"), (600, "Spin"), (601, "Bloom"), (602, "TwoSided")):
            c[key] = p.check(cid)
        c["Resolution"], c["Size"], c["Geometry"] = self.value(401), self.value(402), p.w[650].get_active_text()


class Mystify(Setup):
    RADIOS = ((102, 103),)

    def custom(self, c):
        self.poly = [dict(Active=c["Active%d" % n], Lines=c["Lines%d" % n], Random=c["Random%d" % n],
                          A=c["ColorA%d" % n], B=c["ColorB%d" % n]) for n in (1, 2)]
        return {122: swatches(self.poly[0]["A"], lambda *_: self.keep()), 123: swatches(self.poly[0]["B"], lambda *_: self.keep())}

    def build(self, p, c):
        self.busy, self.cur = True, 0
        self.listing(100, ["Polygon 1", "Polygon 2"], "Polygon 1")
        p.updown(105, 104, 1, 15)
        p.check(121, c["ClearScreen"])
        self.show()
        p.w[100].connect("changed", lambda w: (setattr(self, "cur", max(0, w.get_active())), self.show()))
        for cid in (102, 106):
            p.w[cid].connect("toggled", lambda *_: self.keep())
        p.w[104].connect("changed", lambda *_: self.keep())

    def show(self):
        p, q = self.p, self.poly[self.cur]
        self.busy = True
        p.check(106, q["Active"])
        p.text(104, str(q["Lines"]))
        p.check(103 if q["Random"] else 102, True)
        for cid, k in ((122, "A"), (123, "B")):
            p.w[cid].set_active(RGB.index(tuple(q[k])) if tuple(q[k]) in RGB else 0)
        self.busy = False
        self.keep()

    def keep(self):
        if not getattr(self, "busy", True):
            p, q = self.p, self.poly[self.cur]
            q.update(Active=p.check(106), Lines=self.number(104, 1, 15), Random=p.check(103),
                     A=RGB[p.w[122].get_active()], B=RGB[p.w[123].get_active()])
            for cid in (102, 103, 104, 105, 129):
                p.sensitive(cid, q["Active"])
            for cid in (122, 123):
                p.sensitive(cid, q["Active"] and not q["Random"])

    def save(self, p, c):
        self.keep()
        for n, q in enumerate(self.poly, 1):
            for k, name in (("Active", "Active"), ("Lines", "Lines"), ("Random", "Random"), ("A", "ColorA"), ("B", "ColorB")):
                c[name + str(n)] = q[k]
        c["ClearScreen"] = p.check(121)


class Beziers(Setup):
    def custom(self, c):
        return {100: scrollbar(c["Velocity"], 2, 20)}

    def build(self, p, c):
        p.text(2004, str(c["Curves"]))
        p.text(2006, str(c["Repeat"]))
        p.updown(2005, 2004, 1, 10)
        p.updown(2007, 2006, 1, 100)

    def save(self, p, c):
        c["Curves"], c["Repeat"], c["Velocity"] = self.number(2004, 1, 10), self.number(2006, 1, 100), self.value(100)


class Stars(Setup):
    def custom(self, c):
        return {100: scrollbar(c["WarpSpeed"], 0, 10)}

    def build(self, p, c):
        p.text(101, str(c["Density"]))
        p.updown(102, 101, 10, 200)

    def save(self, p, c):
        c["WarpSpeed"], c["Density"] = self.value(100), self.number(101, 10, 200)


class Marquee(Setup):
    RADIOS = ((105, 106),)

    def custom(self, c):
        self.font = {k: c[k] for k in ("Font", "Size", "Bold", "Italic", "Underline", "TextColor")}
        self.x = 0.0
        return {104: swatches(c["BackgroundColor"], lambda *_: self.area.queue_draw()), 107: scrollbar(c["Speed"], 1, 30), 108: self.example}

    def example(self, _c):
        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self.draw)
        return self.area

    def build(self, p, c):
        p.check(106 if c["Position"].lower().startswith("r") else 105, True)
        p.text(102, c["Text"])
        p.w[102].set_max_length(255)
        p.click(109, self.format)
        GLib.timeout_add(40, self.tick)

    def tick(self):
        if not self.area.get_mapped():
            return self.d.get_visible() or not self.d.get_realized()
        self.x += 0.6 + self.value(107) * 0.35
        self.area.queue_draw()
        return True

    def draw(self, area, cr):
        from gi.repository import Pango, PangoCairo
        import textimg
        W, H = area.get_allocated_width(), area.get_allocated_height()
        cr.set_source_rgb(0.5, 0.5, 0.5)
        cr.paint()
        cr.rectangle(1, 1, W - 2, H - 2)
        cr.clip()
        cr.set_source_rgb(*(v / 255 for v in RGB[max(0, self.p.w[104].get_active())]))
        cr.paint()
        f = self.font
        lay = area.create_pango_layout(self.p.text(102))
        lay.set_font_description(textimg.font_desc(f["Font"], min(H * 0.75, f["Size"] * 96 / 72), f["Bold"], f["Italic"]))
        if f["Underline"]:
            al = Pango.AttrList()
            al.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
            lay.set_attributes(al)
        tw, th = lay.get_pixel_size()
        cr.set_source_rgb(*(v / 255 for v in f["TextColor"]))
        cr.move_to(int(W - self.x % (W + tw)), (H - th) // 2)
        PangoCairo.show_layout(cr, lay)

    def format(self):
        self.font.update(choose_font(self.d, self.font) or {})
        self.font.pop("Strikeout", None)

    def save(self, p, c):
        c.update(self.font)
        c["Position"] = "Random" if p.check(106) else "Centered"
        c["Speed"], c["Text"] = self.value(107), p.text(102)
        c["BackgroundColor"] = RGB[max(0, p.w[104].get_active())]


SETUPS = {"pipes": (Pipes, "sspipes"), "text3d": (Text3D, "sstext3d"), "flyingobjects": (FlyingObjects, "ss3dfo"),
          "maze": (Maze, "ssmaze"), "flowerbox": (FlowerBox, "ssflwbox"), "mystify": (Mystify, "ssmyst"),
          "beziers": (Beziers, "ssbezier"), "starfield": (Stars, "ssstars"), "marquee": (Marquee, "ssmarque")}


def run_dialog(cls):
    if cls.ID not in SETUPS:
        message(None, cls.NAME, "This screen saver has no options that you can set.")
        return 0
    setup, module = SETUPS[cls.ID]
    return setup(cls, module).run()
