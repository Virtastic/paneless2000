"""Keyboard Properties: the apps/ sheet's settings code (cpl.KeyboardProperties) on main.cpl's original
Speed page, Regional Options' Input Locales page (Win2K shows the same page in both) and Hardware."""
from cplbase import Gtk, cpl, pick_tab, fill
from w2kdlg import DlgPage, add_page, fit_sheet
from intl import RegionalOptions, xkb_layouts
from mouse import Slider, clear_pages, hardware_page, picture


class KeyboardProperties2(cpl.KeyboardProperties):
    def __init__(self, tab=None):
        super().__init__()
        page = self.notebook.get_nth_page(self.notebook.get_n_pages() - 1)       # Hardware: its device names
        names = [r[1] for r in self.find_list(page).get_model()]
        delay, rate, blink = self.delay.get_value(), self.rate.get_value(), self.blink.get_value()
        clear_pages(self)

        p = add_page(self, DlgPage('main', '104', custom={
            190: picture('paneless-kbd-delay'), 191: picture('paneless-kbd-rate'), 104: self.new_caret}))
        p.move_ctrl(104, w=2)
        # Win2K's positions: 4 delays (1 s to 1/4 s), 32 rates (2 to 30 a second), 11 blink rates (1.2 to 0.2 s)
        self.delay = Slider(p.w[100], 3, lambda v: (v - 250) / 250, lambda n: 250 + 250 * n, delay, self.changed)
        self.rate = Slider(p.w[101], 31, lambda v: (v - 2) * 31 / 28, lambda n: 2 + 28 * n / 31, rate, self.changed)
        self.blink = Slider(p.w[105], 10, lambda v: (v - 200) / 200, lambda n: 200 + 200 * n, blink, self.changed)
        self.blink.connect('value-changed', self.restart_blink)
        p.hide(103)
        self.restart_blink()

        self.layouts, self.variants = xkb_layouts()
        self.laydesc = dict(self.layouts)
        self.build_input()
        hardware_page(self, names, 'Keyboards', 'input-keyboard', '(Standard keyboards)')
        fit_sheet(self)
        self.apply.set_sensitive(False)
        self.show_all()
        pick_tab(self, tab)

    @staticmethod
    def find_list(w):
        todo = [w]
        while todo:
            w = todo.pop()
            if isinstance(w, Gtk.TreeView):
                return w
            if isinstance(w, Gtk.Container):
                todo += w.get_children()

    def new_caret(self, ctrl):
        self.caret = Gtk.DrawingArea()
        self.caret.connect('draw', lambda w, cr: self.caret_on and fill(cr, 0, 0, 2, 13, (0, 0, 0)))
        return self.caret

    def save(self):
        super().save()
        self.save_input()


for _n in ('build_input', 'right_text', 'input_buttons', 'layout', 'fill_inputs', 'key_name', 'KEY_NAMES', 'render_hotkey', 'sel_input',
           'layouts_for', 'takes', 'add_input', 'input_props', 'remove_input', 'set_default', 'hotkey', 'save_input'):
    setattr(KeyboardProperties2, _n, RegionalOptions.__dict__[_n])
