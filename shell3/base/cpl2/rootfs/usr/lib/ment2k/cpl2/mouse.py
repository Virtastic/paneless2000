"""Mouse Properties: the apps/ sheet (cpl.MouseProperties) with main.cpl's original Buttons artwork:
the Win2K mouse picture (left/right-handed variants) and the jack-in-the-box test area (AVI_100,
32 frames 48x64: first double-click opens the box and holds, second closes it)."""
from cplbase import Gtk, GLib, Gdk, cpl, paint, surface, logical_size, pick_tab, fill, FACE


class MousePicture(Gtk.DrawingArea):
    def __init__(self, sheet):
        super().__init__()
        self.sheet = sheet
        w, h = logical_size('mouse-right')
        self.set_size_request(w, h)
        self.connect('draw', self.draw)

    def draw(self, w, cr):
        name = 'mouse-right' if self.sheet.rh.get_active() else 'mouse-left'
        mw, mh = logical_size(name)
        paint(cr, name, (w.get_allocated_width() - mw) // 2, (w.get_allocated_height() - mh) // 2)
        return True


class JackInTheBox(Gtk.DrawingArea):
    FW, FH, N = 48, 64, 32

    def __init__(self):
        super().__init__()
        self.frame, self.target, self.timer = 0, 0, None
        self.set_size_request(self.FW + 8, self.FH + 8)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)

    def draw(self, w, cr):
        s = surface('jack-strip')
        x = (w.get_allocated_width() - self.FW) // 2
        y = (w.get_allocated_height() - self.FH) // 2
        if s is not None:
            cr.rectangle(x, y, self.FW, self.FH); cr.clip()
            cr.set_source_surface(s, x - self.frame * self.FW, y); cr.paint()
        return True

    def press(self, w, ev):
        if ev.type == Gdk.EventType._2BUTTON_PRESS and self.timer is None:
            if self.frame == 0:
                self.target = 15                          # open: frames 0..15, hold
            else:
                self.target = self.N - 1                  # close: 16..31, then back to 0
            self.timer = GLib.timeout_add(1000 // 15, self.step)
        return True

    def step(self):
        if self.frame < self.target:
            self.frame += 1
            self.queue_draw()
            return True
        if self.target == self.N - 1:
            self.frame = 0
            self.queue_draw()
        self.timer = None
        return False


def _find(widget, pred, out):
    if pred(widget):
        out.append(widget)
    if isinstance(widget, Gtk.Container):
        for c in widget.get_children():
            _find(c, pred, out)
    return out


def _replace(old, new):
    parent = old.get_parent()
    if isinstance(parent, Gtk.Box):
        expand, fill_, pad, pack = parent.query_child_packing(old)
        pos = parent.get_children().index(old)
        parent.remove(old)
        parent.pack_start(new, expand, fill_, pad)
        parent.reorder_child(new, pos)
    else:
        parent.remove(old)
        parent.add(new)
    new.show_all()


class MouseProperties2(cpl.MouseProperties):
    def __init__(self, tab=None):
        super().__init__()
        mice = _find(self, lambda w: isinstance(w, Gtk.Image) and w.get_storage_type() == Gtk.ImageType.ICON_NAME
                     and w.get_icon_name()[0] == 'input-mouse', [])
        if mice:
            self.mouse_pic = MousePicture(self)
            _replace(mice[0], self.mouse_pic)
            self.rh.connect('toggled', lambda *_: self.mouse_pic.queue_draw())
        ev = self.test_img.get_parent()                 # EventBox inside the sunken test frame
        if isinstance(ev, Gtk.EventBox):
            ev.remove(self.test_img)
            ev.add(JackInTheBox())
            ev.show_all()
        pick_tab(self, tab)
