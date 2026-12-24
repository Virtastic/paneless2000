"""Print Preview inside the program's own window, as MFC programs have it (mfc42 dialog 30723: Print, Next Page, Prev Page,
Two Page, Zoom In, Zoom Out, Close)."""
from .common import Gtk, Gdk, FACE, WHITE, BLACK, SHADOW, HILIGHT, DKSHADOW, fill, edge, hline, install_css

GAP = 10


class Preview:
    """box: the window's vertical box, whose children are hidden meanwhile. pages: list of functions draw(cr) that draw in points,
    from the sheet's top left corner. setup: Gtk.PageSetup. show(text): status bar text; its bar stays visible as keep."""

    def __init__(self, win, box, pages, setup, print_cb, keep=(), show=lambda t: None, closed=lambda: None):
        self.win, self.box, self.pages, self.show, self.closed = win, box, pages, show, closed
        self.pw, self.ph = setup.get_paper_width(Gtk.Unit.POINTS), setup.get_paper_height(Gtk.Unit.POINTS)
        self.page, self.two, self.zoom = 0, False, 0
        self.hidden = [w for w in box.get_children() if w.get_visible() and w not in keep]
        for w in self.hidden:
            w.hide()
        install_css(b"button.w2k-preview { min-width: 0; min-height: 0; padding: 0 2px; }")
        bar = Gtk.Fixed()
        bar.set_size_request(-1, 27)
        bar.connect("draw", lambda w, cr: (fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), FACE),
                                           hline(cr, 0, w.get_allocated_width() - 1, 0, HILIGHT),
                                           hline(cr, 0, w.get_allocated_width() - 1, 26, SHADOW)) and False)
        self.b = {}
        for k, (key, text, cb) in enumerate((("print", "_Print...", print_cb), ("next", "_Next Page", lambda: self.go(1)),
                                             ("prev", "Pre_v Page", lambda: self.go(-1)), ("two", "_Two Page", self.toggle),
                                             ("in", "Zoom _In", lambda: self.set_zoom(self.zoom + 1)),
                                             ("out", "Zoom _Out", lambda: self.set_zoom(self.zoom - 1)), ("close", "_Close", self.close))):
            b = Gtk.Button.new_with_mnemonic(text)
            b.set_size_request(66, 20)
            b.get_style_context().add_class("w2k-preview")
            b.set_focus_on_click(False)
            b.connect("clicked", lambda _b, cb=cb: cb())
            bar.put(b, 3 + 69 * k, 3)
            self.b[key] = b
        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self.draw)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.area.connect("button-press-event", self.click)
        self.sw = Gtk.ScrolledWindow()
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.sw.set_shadow_type(Gtk.ShadowType.IN)
        self.sw.add(self.area)
        self.mine = [bar, self.sw]
        box.pack_start(bar, False, False, 0)
        box.pack_start(self.sw, True, True, 0)
        box.reorder_child(bar, 0)
        box.reorder_child(self.sw, 1)
        for w in self.mine:
            w.show_all()
        self.accels = [g for g in Gtk.accel_groups_from_object(win)]    # the program's own keys do nothing here
        for g in self.accels:
            win.remove_accel_group(g)
        self.keys = win.connect("key-press-event", self.key)
        self.sw.connect("size-allocate", lambda *_: self.area.queue_draw())
        self.update()

    def scale(self):
        a = self.sw.get_allocation()
        n = 2 if self.two else 1
        fit = max(.05, min((a.width - 4 - GAP * (n + 1)) / (self.pw * n), (a.height - 4 - 2 * GAP) / self.ph))
        full = max(fit, 96 / 72)
        return (fit, (fit + full) / 2, full)[self.zoom]

    def go(self, d):
        self.page = max(0, min(len(self.pages) - 1, self.page + d))
        self.update()

    def toggle(self):
        self.two, self.zoom = not self.two, 0
        self.update()

    def set_zoom(self, z):
        self.zoom = max(0, min(2, z))
        if self.zoom:
            self.two = False
        self.update()

    def update(self):
        n = len(self.pages)
        last = self.page + (1 if self.two and self.page + 1 < n else 0)
        self.b["next"].set_sensitive(last + 1 < n)
        self.b["prev"].set_sensitive(self.page > 0)
        self.b["two"].set_label("_One Page" if self.two else "_Two Page")
        self.b["two"].set_sensitive(n > 1)
        self.b["in"].set_sensitive(self.zoom < 2)
        self.b["out"].set_sensitive(self.zoom > 0)
        self.show("Page %d" % (self.page + 1) if last == self.page else "Pages %d-%d" % (self.page + 1, last + 1))
        s = self.scale()
        self.area.set_size_request(*((int(self.pw * s) + 2 * GAP, int(self.ph * s) + 2 * GAP) if self.zoom else (1, 1)))
        self.area.queue_draw()

    def places(self):
        s, out = self.scale(), []
        W, H = self.area.get_allocated_width(), self.area.get_allocated_height()
        n = 2 if self.two else 1
        w, h = int(self.pw * s), int(self.ph * s)
        x = max(GAP, (W - n * w - (n - 1) * GAP) // 2)
        for k in range(n):
            if self.page + k < len(self.pages):
                out.append((self.page + k, x + k * (w + GAP), max(GAP, (H - h) // 2), w, h))
        return out, s

    def draw(self, area, cr):
        fill(cr, 0, 0, area.get_allocated_width(), area.get_allocated_height(), SHADOW)
        places, s = self.places()
        for n, x, y, w, h in places:
            fill(cr, x + 3, y + 3, w, h, DKSHADOW)
            fill(cr, x, y, w, h, WHITE)
            edge(cr, x, y, w, h, BLACK, BLACK)
            cr.save()
            cr.rectangle(x + 1, y + 1, w - 2, h - 2)
            cr.clip()
            cr.translate(x, y)
            cr.scale(s, s)
            self.pages[n](cr)
            cr.restore()
        return True

    def click(self, _w, ev):
        """A click on a page shows it larger, a third one the whole page again."""
        for n, x, y, w, h in self.places()[0]:
            if x <= ev.x < x + w and y <= ev.y < y + h:
                self.page, fx, fy = n, (ev.x - x) / w, (ev.y - y) / h
                self.set_zoom((self.zoom + 1) % 3)
                if self.zoom:
                    def to():
                        for adj, f in ((self.sw.get_hadjustment(), fx), (self.sw.get_vadjustment(), fy)):
                            adj.set_value(f * adj.get_upper() - adj.get_page_size() / 2)
                        return False
                    from .common import GLib
                    GLib.timeout_add(60, to)
        return True

    def key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
        elif ev.keyval in (Gdk.KEY_Page_Down, Gdk.KEY_Page_Up) and not self.zoom:
            self.go(1 if ev.keyval == Gdk.KEY_Page_Down else -1)
        else:
            return False
        return True

    def close(self):
        self.win.disconnect(self.keys)
        for g in self.accels:
            self.win.add_accel_group(g)
        for w in self.mine:
            w.destroy()
        for w in self.hidden:
            w.show()
        self.show("")
        self.closed()
