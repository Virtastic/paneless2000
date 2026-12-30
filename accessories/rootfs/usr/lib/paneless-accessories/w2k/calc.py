"""Calculator - a pixel-faithful replica of Windows 2000 calc.exe (GTK3)."""
import re
import paneless_scheme
import sys
from decimal import Decimal, InvalidOperation

from .common import (Gtk, Gdk, GLib, W2KButton, DLG_FONT, MenuBuilder, RED, BLUE, MAGENTA, TEXT, FACE,
                     fill, sunken, thin_sunken, etched, draw_text, about, help_topics,
                     load_ini, save_ini, app_window)
import paneless_a11y as a11y
from .calcengine import Engine
from . import res

ICON = "accessories-calculator"
PURPLE = MAGENTA

# Standard view, client coordinates measured from a Windows 2000 screenshot
# (client 254 x 209 below the menu bar).
STD_W, STD_H = 254, 209
STD_DISPLAY = (8, 1, 239, 26)
STD_MEMBOX = (12, 40, 27, 26)
STD_TOP = [("Backspace", 54, 63), ("CE", 120, 62), ("Clear", 185, 62)]
STD_TOP_Y, STD_TOP_H = 38, 29
STD_ROWS = [74, 107, 139, 172]
STD_COLS_MEM = 8
STD_COLS = [54, 93, 132, 171, 210]
BTN_W, BTN_H = 36, 29
STD_GRID = [
    ["MC", "7", "8", "9", "/", "sqrt"],
    ["MR", "4", "5", "6", "*", "%"],
    ["MS", "1", "2", "3", "-", "1/x"],
    ["M+", "0", "+/-", ".", "+", "="],
]

# Scientific view: calc.exe's own dialog template 101 at 96 dpi, placed like the measured standard view is against
# its template 102 (controls 1 down of the template).
SCI_W, SCI_H = 474, 266
SCI_DISPLAY = (8, 1, 458, 26)
SCI_ROWS = [99, 131, 164, 196, 229]
SCI_COLS = [8, 57, 96, 135, 185, 234, 273, 312, 351, 390, 429]
SCI_TOP = [("Backspace", 266, 65), ("CE", 333, 65), ("Clear", 401, 65)]
SCI_TOP_Y = 63
SCI_FRAMES = [(8, 30, 212, 27), (221, 30, 245, 27), (8, 62, 126, 27)]
SCI_PAREN, SCI_MEM = (140, 63, 27, 26), (189, 63, 27, 26)
SCI_RADIX = [("Hex", 16, 12), ("Dec", 10, 62), ("Oct", 8, 111), ("Bin", 2, 161)]
SCI_ANGLE = [("Degrees", "deg", 225), ("Radians", "rad", 306), ("Grads", "grad", 387)]
SCI_WORD = [("Qword", "qword", 225), ("Dword", "dword", 285), ("Word", "word", 345), ("Byte", "byte", 405)]
SCI_RADIO_Y, SCI_INV, SCI_HYP = 35, (12, 68), (74, 68)
SCI_GRID = [
    ["Sta", "F-E", "(", ")", "MC", "7", "8", "9", "/", "Mod", "And"],
    ["Ave", "dms", "Exp", "ln", "MR", "4", "5", "6", "*", "Or", "Xor"],
    ["Sum", "sin", "x^y", "log", "MS", "1", "2", "3", "-", "Lsh", "Not"],
    ["s", "cos", "x^3", "n!", "M+", "0", "+/-", ".", "+", "=", "Int"],
    ["Dat", "tan", "x^2", "1/x", "pi", "A", "B", "C", "D", "E", "F"],
]


def label_color(lbl, sci):
    """red, blue and purple; the button's text colour where the buttons are too dark for them (High Contrast Black)"""
    return paneless_scheme.color("ButtonText") if sum(paneless_scheme.rgb("ButtonFace")) < 1.2 else key_color(lbl, sci)


def key_color(lbl, sci):
    if lbl in ("Backspace", "CE", "Clear", "MC", "MR", "MS", "M+", "/", "*", "-", "+", "=",
               "Mod", "And", "Or", "Xor", "Lsh", "Not", "Int"):
        return RED
    if sci and lbl in ("F-E", "(", ")", "dms", "Exp", "ln", "sin", "x^y", "log", "cos",
                       "x^3", "n!", "tan", "x^2", "1/x"):
        return PURPLE
    return BLUE


class Calculator:
    def __init__(self):
        self.eng = Engine()
        self.ini = load_ini("calc")
        sec = self.ini["calc"]
        self.eng.grouping = sec.get("UseSep", "0") == "1"
        self.sci = sec.get("layout", "1") == "0"   # calc.exe: layout=0 scientific, 1 standard
        self.inv = False
        self.hyp = False
        self.stat_win = None

        self.win = app_window("Calculator", ICON)
        self.win.connect("destroy", self.quit)
        self.win.connect("key-press-event", self.on_key)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vbox)

        self.mb = MenuBuilder(self.win)
        self.bar = None
        self.vbox = vbox
        self.holder = Gtk.Box()
        vbox.pack_start(self.holder, True, True, 0)
        self.build()
        self.win.show_all()

    # ------------------------------------------------------------ menus
    def build_menu(self):
        """calc.exe has three menus: 106 standard, 107 scientific decimal, 108 scientific hex/octal/binary."""
        mb, e = self.mb, self.eng
        mb.groups.clear()

        def pick(btns, i):
            return lambda: btns[i].set_active(True)
        view = [("radio", "view", "S_tandard", None, lambda: self.later(self.set_view, False), not self.sci),
                ("radio", "view", "_Scientific", None, lambda: self.later(self.set_view, True), self.sci), "-"]
        if self.sci:
            view += [("radio", "base", lbl, key, lambda b=b: self.later(self.radix[b].set_active, True), e.base == b)
                     for lbl, key, b in (("_Hex", "F5", 16), ("_Decimal", "F6", 10), ("_Octal", "F7", 8),
                                         ("_Binary", "F8", 2))] + ["-"]
            if e.base == 10:
                view += [("radio", "unit", lbl, key, pick(self.angle_btns, i), e.angle == a) for i, (lbl, key, a) in
                         enumerate((("D_egrees", "F2", "deg"), ("_Radians", "F3", "rad"), ("_Grads", "F4", "grad")))]
            else:
                view += [("radio", "unit", lbl, key, pick(self.word_btns, i), e.word == a) for i, (lbl, key, a) in
                         enumerate((("_Qword", "F12", "qword"), ("Dwo_rd", "F2", "dword"), ("_Word", "F3", "word"),
                                    ("B_yte", "F4", "byte")))]
            view.append("-")
        view.append(("check", "D_igit grouping", None, self.set_grouping, e.grouping))
        bar = mb.build([
            ("_Edit", [("_Copy", "<Control>c", self.copy), ("_Paste", "<Control>v", self.paste)]),
            ("_View", view),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self.win, "calc")), "-",
                       ("_About Calculator", None, lambda: about(self.win, "Calculator", ICON))]),
        ])
        if self.bar:
            self.bar.destroy()
        self.bar = bar
        self.vbox.pack_start(bar, False, False, 0)
        self.vbox.reorder_child(bar, 0)
        bar.show_all()

    def later(self, fn, *a):
        """Run after the menu has closed: the view and base commands replace the menu bar itself."""
        GLib.idle_add(lambda: fn(*a) and False)

    # ------------------------------------------------------------ layout
    def build(self):
        for c in self.holder.get_children():
            self.holder.remove(c)
        self.buttons = {}
        fx = Gtk.Fixed()
        W, H = (SCI_W, SCI_H) if self.sci else (STD_W, STD_H)
        bg = Gtk.DrawingArea()
        bg.set_size_request(W, H)
        bg.connect("draw", self.draw_bg)

        def shown():
            x, y, dw, dh = SCI_DISPLAY if self.sci else STD_DISPLAY
            out = [a11y.item("display", "text", self.eng.display(), x, y, dw, dh, "r")]
            if self.eng.memory != 0:
                out.append(a11y.item("memory", "label", "M", *(SCI_MEM if self.sci else STD_MEMBOX)))
            if self.sci and self.eng.parens:
                out.append(a11y.item("parens", "label", "(=%d" % len(self.eng.parens), *SCI_PAREN))
            return out
        a11y.items(bg, shown, None, "panel", "Calculator")
        fx.put(bg, 0, 0)
        self.bg = bg
        self.eng.scientific = self.sci
        if not self.sci:
            self.eng.base = 10
            self.eng.reset_keep = True
            for lbl, x, w in STD_TOP:
                self.add_btn(fx, lbl, x, STD_TOP_Y, w, STD_TOP_H)
            for r, row in enumerate(STD_GRID):
                for c, lbl in enumerate(row):
                    x = STD_COLS_MEM if c == 0 else STD_COLS[c - 1]
                    self.add_btn(fx, lbl, x, STD_ROWS[r], BTN_W, BTN_H)
        else:
            for lbl, x, w in SCI_TOP:
                self.add_btn(fx, lbl, x, SCI_TOP_Y, w, STD_TOP_H)
            for r, row in enumerate(SCI_GRID):
                for c, lbl in enumerate(row):
                    self.add_btn(fx, lbl, SCI_COLS[c], SCI_ROWS[r], BTN_W, BTN_H)
            self.build_sci_controls(fx)
        self.holder.pack_start(fx, False, False, 0)
        self.fixed = fx
        self.holder.show_all()
        self.update_enabled()
        self.build_menu()
        self.win.resize(1, 1)

    def add_btn(self, fx, lbl, x, y, w, h):
        # "Clear" is the C button; "C" is the hexadecimal digit
        b = W2KButton("C" if lbl == "Clear" else lbl, label_color(lbl, self.sci), lambda l=lbl: self.press(l), w, h)
        fx.put(b, x, y)
        self.buttons[lbl] = b

    def build_sci_controls(self, fx):
        def group(defs, current, chosen, hidden):
            btns, grp = [], None
            for lbl, val, x in defs:
                rb = grp = Gtk.RadioButton.new_with_label_from_widget(grp, lbl)
                rb.set_can_focus(False)
                rb.set_no_show_all(hidden)
                rb.set_active(val == current)
                rb.connect("toggled", lambda w, v=val: w.get_active() and chosen(v))
                rb.set_size_request(-1, 16)
                fx.put(rb, x, SCI_RADIO_Y)
                btns.append(rb)
            return btns
        self.radix = dict(zip((16, 10, 8, 2), group(SCI_RADIX, self.eng.base, self.set_base, False)))
        # angle and word size share the same place, like calc.exe
        self.angle_btns = group(SCI_ANGLE, self.eng.angle, self.set_angle, True)
        self.word_btns = group(SCI_WORD, self.eng.word, self.set_word, True)
        self.cb_inv = Gtk.CheckButton(label="Inv")
        self.cb_hyp = Gtk.CheckButton(label="Hyp")
        for cb in (self.cb_inv, self.cb_hyp):
            cb.set_can_focus(False)
            cb.set_size_request(-1, 16)
        self.cb_inv.connect("toggled", lambda w: setattr(self, "inv", w.get_active()))
        self.cb_hyp.connect("toggled", lambda w: setattr(self, "hyp", w.get_active()))
        fx.put(self.cb_inv, *SCI_INV)
        fx.put(self.cb_hyp, *SCI_HYP)

    def show_radix_groups(self):
        if not self.sci:
            return
        dec = self.eng.base == 10
        for b in self.angle_btns:
            b.set_visible(dec)
        for b in self.word_btns:
            b.set_visible(not dec)

    def draw_bg(self, w, cr):
        a = w.get_allocation()
        fill(cr, 0, 0, a.width, a.height, FACE)
        x, y, dw, dh = SCI_DISPLAY if self.sci else STD_DISPLAY
        sunken(cr, x, y, dw, dh)
        draw_text(cr, w, self.eng.display(), x + 2, y + 2, TEXT, DLG_FONT, align="right", w=dw - 7, h=dh - 4)
        mem = "M" if self.eng.memory != 0 else ""
        if not self.sci:
            mx, my, mw, mh = STD_MEMBOX
            sunken(cr, mx, my, mw, mh, None)
            draw_text(cr, w, mem, mx, my, TEXT, DLG_FONT, align="center", w=mw, h=mh)
        else:
            for r in SCI_FRAMES:
                etched(cr, *r)
            for (px, py, pw, ph), t in ((SCI_PAREN, "(=%d" % len(self.eng.parens) if self.eng.parens else ""),
                                        (SCI_MEM, mem)):
                sunken(cr, px, py, pw, ph, None)
                draw_text(cr, w, t, px, py, TEXT, DLG_FONT, align="center", w=pw, h=ph)
        return True

    # ------------------------------------------------------------ state
    def refresh(self):
        self.bg.queue_draw()

    def update_enabled(self):
        if not self.sci:
            for b in self.buttons.values():
                b.set_enabled(True)
            return
        base = self.eng.base
        stats_on = self.stat_win is not None
        for lbl, b in self.buttons.items():
            on = True
            if lbl in "0123456789ABCDEF" and len(lbl) == 1:
                on = int(lbl, 16) < base
            elif lbl in (".", "F-E", "dms", "Exp", "sin", "cos", "tan", "pi") or lbl == "x^y" and False:
                on = base == 10
            elif lbl in ("Ave", "Sum", "s", "Dat"):
                on = stats_on
            b.set_enabled(on)
        self.show_radix_groups()

    def set_view(self, sci):
        if sci == self.sci:
            return
        self.sci = sci
        self.inv = self.hyp = False
        if not sci and self.eng.base != 10:
            self.eng.set_base(10)
        self.eng.stack, self.eng.parens, self.eng.pending = [], [], None
        self.build()
        self.refresh()

    def set_grouping(self, on):
        self.eng.grouping = on
        self.refresh()

    def set_base(self, b):
        self.eng.set_base(b)
        self.update_enabled()
        self.build_menu()
        self.refresh()

    def set_word(self, wd):
        self.eng.set_word(wd)
        self.later(self.build_menu)
        self.refresh()

    def set_angle(self, a):
        self.eng.angle = a
        self.later(self.build_menu)

    def reset_invhyp(self):
        if self.sci:
            self.cb_inv.set_active(False)
            self.cb_hyp.set_active(False)
        self.inv = self.hyp = False

    # ------------------------------------------------------------ buttons
    def press(self, lbl):
        e = self.eng
        inv, hyp = self.inv, self.hyp
        if len(lbl) == 1 and lbl in "0123456789ABCDEF":
            e.digit(lbl)
        elif lbl == ".":
            e.point()
        elif lbl == "Backspace":
            e.backspace()
        elif lbl == "CE":
            e.clear_entry()
        elif lbl == "Clear":
            e.reset()
        elif lbl in ("+", "-", "*", "/"):
            e.operator(lbl)
        elif lbl == "Mod":
            e.operator("mod")
        elif lbl in ("And", "Or", "Xor"):
            e.operator(lbl.lower())
        elif lbl == "Lsh":
            e.operator("rsh" if inv else "lsh")
            self.reset_invhyp()
        elif lbl == "x^y":
            e.operator("root" if inv else "pow")
            self.reset_invhyp()
        elif lbl == "=":
            e.equals()
        elif lbl == "+/-":
            e.negate()
        elif lbl in ("MC", "MR", "MS", "M+"):
            e.mem(lbl)
        elif lbl == "(":
            e.paren_open()
        elif lbl == ")":
            e.paren_close()
        elif lbl == "Exp":
            e.exp()
        elif lbl == "F-E":
            e.value, e.entry, e.exp_entry = e.current(), None, None      # the number being typed is shown in the new way too
            e.just_evaluated = True
            e.fe = not e.fe
        elif lbl == "Sta":
            self.toggle_stats()
        elif lbl in ("Ave", "Sum", "s", "Dat"):
            e.stat(lbl, inv)
            self.reset_invhyp()
            self.update_stats()
        else:
            fn = {"sqrt": "sqrt", "%": "percent", "1/x": "recip", "sin": "sin", "cos": "cos", "tan": "tan",
                  "ln": "ln", "log": "log", "n!": "fact", "x^2": "sq", "x^3": "cube", "dms": "dms",
                  "pi": "pi", "Int": "int", "Not": "not"}.get(lbl)
            if fn:
                e.unary(fn, inv=inv, hyp=hyp)
                self.reset_invhyp()
        self.refresh()

    # ------------------------------------------------------------ keyboard
    KEYMAP = {
        "Return": "=", "KP_Enter": "=", "equal": "=", "KP_Equal": "=",
        "plus": "+", "KP_Add": "+", "minus": "-", "KP_Subtract": "-", "asterisk": "*", "KP_Multiply": "*",
        "slash": "/", "KP_Divide": "/", "period": ".", "comma": ".", "KP_Decimal": ".", "KP_Separator": ".",
        "BackSpace": "Backspace", "Delete": "CE", "KP_Delete": "CE", "Escape": "Clear",
        "F9": "+/-", "at": "sqrt", "percent": "%", "r": "1/x", "R": "1/x",
    }
    SCI_KEYS = {
        "s": "sin", "o": "cos", "t": "tan", "l": "log", "n": "ln", "exclam": "n!", "at": "x^2",
        "numbersign": "x^3", "y": "x^y", "x": "Exp", "m": "dms", "p": "pi", "v": "F-E",
        "parenleft": "(", "parenright": ")", "percent": "Mod", "ampersand": "And", "bar": "Or",
        "asciicircum": "Xor", "asciitilde": "Not", "less": "Lsh", "semicolon": "Int", "Insert": "Dat",
    }

    def on_key(self, w, ev):
        name = Gdk.keyval_name(ev.keyval) or ""
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if ev.state & Gdk.ModifierType.MOD1_MASK:       # Alt+H is the Help menu, not Hyp
            return False
        if name == "F1":
            help_topics(self.win, "calc")
            return True
        if ctrl:
            m = {"l": "MC", "r": "MR", "m": "MS", "p": "M+", "s": "Sta", "a": "Ave", "t": "Sum", "d": "s"}
            lbl = m.get(name.lower())
            if lbl and (lbl in self.buttons):
                self.fire(lbl)
                return True
            return False
        if self.sci:
            if name in ("F5", "F6", "F7", "F8"):
                b = {"F5": 16, "F6": 10, "F7": 8, "F8": 2}[name]
                self.radix[b].set_active(True)
                return True
            if name in ("F2", "F3", "F4", "F12"):
                if self.eng.base == 10 and name != "F12":
                    self.angle_btns[{"F2": 0, "F3": 1, "F4": 2}[name]].set_active(True)
                elif self.eng.base != 10:
                    self.word_btns[{"F12": 0, "F2": 1, "F3": 2, "F4": 3}[name]].set_active(True)
                return True
            if name in ("i", "I"):
                self.cb_inv.set_active(not self.cb_inv.get_active())
                return True
            if name in ("h", "H"):
                self.cb_hyp.set_active(not self.cb_hyp.get_active())
                return True
            if name in "abcdefABCDEF" and len(name) == 1 and self.eng.base == 16:
                self.fire(name.upper())
                return True
            if name in self.SCI_KEYS:
                self.fire(self.SCI_KEYS[name])
                return True
        ch = name
        if name.startswith("KP_") and name[3:].isdigit():
            ch = name[3:]
        if len(ch) == 1 and ch.isdigit():
            self.fire(ch)
            return True
        lbl = self.KEYMAP.get(name)
        if lbl:
            self.fire(lbl)
            return True
        return False

    def fire(self, lbl):
        b = self.buttons.get(lbl)
        if b is not None:
            if not b.sensitive_:
                return
            b.press_visual()
        self.press(lbl)

    # ------------------------------------------------------------ clipboard
    def copy(self):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(self.eng.copy_text(), -1)
        cb.set_can_store(None)                   # else store() does nothing and the number is gone with this window
        cb.store()

    def paste(self):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", cb.wait_for_text() or "")      # 1,234.50: the comma only groups digits
        # calc.exe treats pasted text as keystrokes
        seq = {":c": "MC", ":r": "MR", ":m": "MS", ":p": "M+", ":q": "Clear"}
        i = 0
        while i < len(text):
            two = text[i:i + 2].lower()
            if two in seq:
                self.press(seq[two])
                i += 2
                continue
            ch = text[i]
            i += 1
            if ch.isdigit() or (self.eng.base == 16 and ch.upper() in "ABCDEF"):
                self.press(ch.upper())
            elif ch in "+-*/":
                self.press(ch)
            elif ch in ".,":
                self.press(".")
            elif ch == "=" or ch == "\n":
                self.press("=")
            elif ch == "@":
                self.press("sqrt")
            elif ch == "%":
                self.press("%")
            elif ch in "()" and self.sci:
                self.press(ch)
            elif ch in "eE" and self.sci and self.eng.base == 10:
                self.press("Exp")
            elif ch == "\\" and self.sci:
                self.press("Dat")

    # ------------------------------------------------------------ statistics box
    def toggle_stats(self):
        if self.stat_win:
            self.stat_win.present()
            return
        m = res.w2kdlg()
        p = m.DlgPage("calc", 103)
        res.fix_page(p)
        w = Gtk.Window(title="Statistics Box")
        w.set_transient_for(self.win)
        w.set_resizable(False)
        w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        w.add(p)
        self.stat_page, self.stat_tv = p, p.w[407]
        self.stat_store = self.stat_tv.get_model()
        p.click(411, self.win.present)                   # RET: back to the calculator
        p.click(410, self.stat_load)
        p.click(404, self.stat_cd)
        p.click(405, self.stat_cad)
        w.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (w.destroy() or True))
        w.connect("destroy", self.stats_closed)
        self.stat_win = w
        w.show_all()
        self.update_stats()
        self.update_enabled()

    def stats_closed(self, *_):
        self.stat_win = None
        self.update_enabled()

    def update_stats(self):
        if not self.stat_win:
            return
        self.stat_store.clear()
        for v in self.eng.stats:
            self.stat_store.append([None, self.eng.group(self.eng.fmt_plain(v)), None])
        self.stat_page.text(408, str(len(self.eng.stats)))

    def _sel(self):
        m, it = self.stat_tv.get_selection().get_selected()
        return m.get_path(it)[0] if it else None

    def stat_load(self, *_):
        i = self._sel()
        if i is not None:
            self.eng.value = self.eng.stats[i]
            self.eng.entry = None
            self.eng.just_evaluated = True
            self.refresh()

    def stat_cd(self, *_):
        i = self._sel()
        if i is not None:
            del self.eng.stats[i]
            self.update_stats()

    def stat_cad(self, *_):
        self.eng.stats.clear()
        self.update_stats()

    # ------------------------------------------------------------
    def click_targets(self):
        """For tools/clicktest.py: every button and option of the scientific view."""
        self.set_view(True)
        for rb in list(self.radix.values()) + self.angle_btns + self.word_btns + [self.cb_inv, self.cb_hyp]:
            yield "option " + rb.get_label(), lambda rb=rb: rb.set_active(not rb.get_active())
        for lbl in list(self.buttons):
            yield "button " + lbl, lambda lbl=lbl: self.fire(lbl)

    def quit(self, *_):
        sec = self.ini["calc"]
        sec["layout"] = "0" if self.sci else "1"
        sec["UseSep"] = "1" if self.eng.grouping else "0"
        try:
            save_ini("calc", self.ini)
        except OSError:
            pass
        Gtk.main_quit()


def main(argv=None):
    Calculator()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
