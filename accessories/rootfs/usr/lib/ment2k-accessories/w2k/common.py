"""Shared helpers for the MENT2K Windows 2000 accessory replicas (GTK3).

Everything is drawn in logical pixels with 1px lines, so at GDK_SCALE=2 the
result is an exact pixel-doubled Windows 2000 look.
"""
import os
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo  # noqa: E402

from ment2k_scheme import color  # noqa: E402

# the colours of the scheme in use (Display Properties > Appearance)
FACE = color("ButtonFace")
HILIGHT = color("ButtonHilight")
LIGHT = color("ButtonLight")
SHADOW = color("ButtonShadow")
DKSHADOW = color("ButtonDkShadow")
WINDOW = color("Window")
TEXT = color("WindowText")
BLACK = (0.0, 0.0, 0.0)
WHITE = (1.0, 1.0, 1.0)
RED = (1.0, 0.0, 0.0)
BLUE = (0.0, 0.0, 1.0)
MAGENTA = (1.0, 0.0, 1.0)
NAVY = color("Hilight")
GRAYTEXT = color("GrayText")

UI_FONT = "Tahoma 8"


def rgb(hexstr):
    hexstr = hexstr.lstrip("#")
    return tuple(int(hexstr[i:i + 2], 16) / 255 for i in (0, 2, 4))


def ui_font():
    """System UI font (xsettings 'Tahoma 8' on MENT2K)."""
    s = Gtk.Settings.get_default()
    name = s.get_property("gtk-font-name") if s else None
    if not name or not any(f in name for f in ("Tahoma", "MS Sans", "Sans Serif", "W95")):
        name = UI_FONT
    return Pango.FontDescription.from_string(name)


def hline(cr, x0, x1, y, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x0, y, x1 - x0 + 1, 1)
    cr.fill()


def vline(cr, x, y0, y1, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y0, 1, y1 - y0 + 1)
    cr.fill()


def fill(cr, x, y, w, h, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y, w, h)
    cr.fill()


def edge(cr, x, y, w, h, tl, br):
    """1px edge: top/left colour tl, bottom/right colour br."""
    hline(cr, x, x + w - 1, y, tl)
    vline(cr, x, y, y + h - 1, tl)
    hline(cr, x, x + w - 1, y + h - 1, br)
    vline(cr, x + w - 1, y, y + h - 1, br)


def raised(cr, x, y, w, h, face=True):
    """DrawEdge(EDGE_RAISED): button / window style 3D border."""
    if face:
        fill(cr, x, y, w, h, FACE)
    edge(cr, x, y, w, h, HILIGHT, DKSHADOW)
    edge(cr, x + 1, y + 1, w - 2, h - 2, LIGHT, SHADOW)


def push_button(cr, x, y, w, h):
    """The push button of USER32 as programs of the time show it (measured in the real Calculator and Sound Recorder):
    the dark line takes the whole right and bottom side, white and grey lie one pixel inside, grey over white."""
    fill(cr, x, y, w, h, FACE)
    hline(cr, x + 1, x + w - 2, y + 1, HILIGHT)
    vline(cr, x + 1, y + 1, y + h - 2, HILIGHT)
    hline(cr, x + 1, x + w - 2, y + h - 2, SHADOW)
    vline(cr, x + w - 2, y + 1, y + h - 2, SHADOW)
    hline(cr, x, x + w - 1, y + h - 1, DKSHADOW)
    vline(cr, x + w - 1, y, y + h - 1, DKSHADOW)


def sunken(cr, x, y, w, h, inner=WINDOW):
    """DrawEdge(EDGE_SUNKEN): edit-box / client-edge style border."""
    if inner is not None:
        fill(cr, x, y, w, h, inner)
    edge(cr, x, y, w, h, SHADOW, HILIGHT)
    edge(cr, x + 1, y + 1, w - 2, h - 2, DKSHADOW, LIGHT)


def thin_sunken(cr, x, y, w, h, inner=None):
    """BDR_SUNKENOUTER: status-bar panes, small indicator boxes."""
    if inner is not None:
        fill(cr, x, y, w, h, inner)
    edge(cr, x, y, w, h, SHADOW, HILIGHT)


def thin_raised(cr, x, y, w, h, inner=None):
    if inner is not None:
        fill(cr, x, y, w, h, inner)
    edge(cr, x, y, w, h, HILIGHT, SHADOW)


def etched(cr, x, y, w, h):
    """Group-box style etched rectangle."""
    edge(cr, x, y, w - 1, h - 1, SHADOW, SHADOW)
    edge(cr, x + 1, y + 1, w - 1, h - 1, HILIGHT, HILIGHT)
    # fix the overlap corners like Windows does
    hline(cr, x + 1, x + w - 3, y + 1, HILIGHT)
    vline(cr, x + 1, y + 1, y + h - 3, HILIGHT)


def pushed(cr, x, y, w, h, face=True):
    """Pressed push button: dark frame + inner shadow on top/left."""
    if face:
        fill(cr, x, y, w, h, FACE)
    edge(cr, x, y, w, h, DKSHADOW, DKSHADOW)
    hline(cr, x + 1, x + w - 2, y + 1, SHADOW)
    vline(cr, x + 1, y + 1, y + h - 2, SHADOW)


def focus_rect(cr, x, y, w, h):
    """Dotted focus rectangle (DrawFocusRect)."""
    cr.set_source_rgb(*BLACK)
    for i in range(x, x + w, 2):
        cr.rectangle(i, y, 1, 1)
        cr.rectangle(i, y + h - 1, 1, 1)
    for j in range(y, y + h, 2):
        cr.rectangle(x, j, 1, 1)
        cr.rectangle(x + w - 1, j, 1, 1)
    cr.fill()


def layout(widget_or_ctx, text, font=None, bold=False):
    if isinstance(widget_or_ctx, Gtk.Widget):
        lay = widget_or_ctx.create_pango_layout(text)
    else:
        lay = PangoCairo.create_layout(widget_or_ctx)
        lay.set_text(text, -1)
    fd = font.copy() if font else ui_font()
    if bold:
        fd.set_weight(Pango.Weight.BOLD)
    lay.set_font_description(fd)
    # GDI never kerns or forms ligatures (letter spacing itself is fixed by the
    # /etc/fonts/conf.d/30-ment2k-tahoma-pixelsize.conf rule).
    attrs = Pango.AttrList()
    attrs.insert(Pango.attr_font_features_new("liga=0, clig=0, dlig=0, hlig=0, rlig=0, kern=0"))
    lay.set_attributes(attrs)
    return lay


# "MS Shell Dlg" of programs whose dialog templates do not ask for the shell font: Microsoft Sans Serif, not Tahoma
DLG_FONT = Pango.FontDescription.from_string("MENT2K MS Shell Dlg, Tahoma 8")


def draw_text(cr, widget, text, x, y, color=TEXT, font=None, bold=False, align=None, w=None, h=None,
              disabled=False, markup=False):
    lay = layout(widget, "", font, bold)
    if markup:
        lay.set_markup(text, -1)
    else:
        lay.set_text(text, -1)
    tw, th = lay.get_pixel_size()
    if align == "center" and w is not None:
        x = x + (w - tw) // 2
    elif align == "right" and w is not None:
        x = x + w - tw
    if h is not None:
        y = y + (h - th) // 2
    if disabled:
        cr.set_source_rgb(*HILIGHT)
        cr.move_to(x + 1, y + 1)
        PangoCairo.show_layout(cr, lay)
        color = SHADOW
    cr.set_source_rgb(*color)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return tw, th


class W2KButton(Gtk.DrawingArea):
    """A Windows 2000 push button drawn pixel-exactly (used where the
    original uses owner-drawn or tightly packed buttons: calc, sndrec32...)."""

    def __init__(self, label, color=BLACK, on_click=None, width=36, height=29, painter=None, repeat=False):
        super().__init__()
        self.label = label
        self.color = color
        self.on_click = on_click
        self.painter = painter  # optional callable(cr, x, y, w, h, button) for glyph buttons
        self.pressed = False
        self.inside = False
        self.flash = False
        self.sensitive_ = True
        self.repeat = repeat
        self._rep = None
        self.set_size_request(width, height)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", self._release)
        self.connect("enter-notify-event", self._enter)
        self.connect("leave-notify-event", self._leave)

    def set_enabled(self, on):
        self.sensitive_ = on
        self.queue_draw()

    def press_visual(self, ms=110):
        """Briefly show the pressed state (keyboard accelerator feedback)."""
        self.flash = True
        self.queue_draw()

        def done():
            self.flash = False
            self.queue_draw()
            return False
        GLib.timeout_add(ms, done)

    def _draw(self, w, cr):
        a = self.get_allocation()
        W, H = a.width, a.height
        down = (self.pressed and self.inside) or self.flash
        if down:
            pushed(cr, 0, 0, W, H)
        else:
            push_button(cr, 0, 0, W, H)
        off = 1 if down else 0
        if self.painter:
            self.painter(cr, off, off, W, H, self)
        else:
            draw_text(cr, self, self.label, off, off, self.color, DLG_FONT, align="center", w=W, h=H,
                      disabled=not self.sensitive_)
        return True

    def _press(self, w, ev):
        if ev.button != 1 or not self.sensitive_:
            return True
        self.pressed = True
        self.inside = True
        self.queue_draw()
        if self.repeat and self.on_click:
            self.on_click()
            self._rep = GLib.timeout_add(400, self._rep_start)
        return True

    def _rep_start(self):
        self._rep = GLib.timeout_add(60, self._rep_tick)
        return False

    def _rep_tick(self):
        if self.pressed and self.inside and self.on_click:
            self.on_click()
        return self.pressed

    def _release(self, w, ev):
        if ev.button != 1 or not self.pressed:
            return True
        self.pressed = False
        if self._rep:
            GLib.source_remove(self._rep)
            self._rep = None
        self.queue_draw()
        if self.inside and self.on_click and not self.repeat and self.sensitive_:
            self.on_click()
        return True

    def _enter(self, w, ev):
        self.inside = True
        self.queue_draw()

    def _leave(self, w, ev):
        self.inside = False
        self.queue_draw()


# ---------------------------------------------------------------- menus

class MenuBuilder:
    """Builds a GtkMenuBar from a compact spec.

    spec = [("_Game", [("_New", "F2", cb), "-", ("check", "_Marks (?)", None, cb, initial),
                        ("radio", "groupname", "_Beginner", None, cb, active), ...]), ...]
    Returns the menubar; widgets are kept in self.items[label_without_underscore].
    """

    def __init__(self, window):
        self.window = window
        self.accel = Gtk.AccelGroup()
        window.add_accel_group(self.accel)
        self.items = {}
        self.groups = {}

    def _accel(self, item, accel):
        if not accel:
            return
        key, mods = Gtk.accelerator_parse(accel)
        if key:
            item.add_accelerator("activate", self.accel, key, mods, Gtk.AccelFlags.VISIBLE)

    def build(self, spec):
        bar = Gtk.MenuBar()
        for title, entries in spec:
            top = Gtk.MenuItem.new_with_mnemonic(title)
            top.set_submenu(self.menu(entries))
            bar.append(top)
            self.items[title.replace("_", "")] = top
        return bar

    def menu(self, entries):
        m = Gtk.Menu()
        m.set_accel_group(self.accel)
        for e in entries:
            if e == "-":
                m.append(Gtk.SeparatorMenuItem())
                continue
            kind = e[0]
            if kind == "check":
                _, label, accel, cb, init = e
                it = Gtk.CheckMenuItem.new_with_mnemonic(label)
                it.set_active(bool(init))
                if cb:
                    it.connect("toggled", lambda w, cb=cb: cb(w.get_active()))
            elif kind == "radio":
                _, group, label, accel, cb, init = e
                prev = self.groups.get(group)
                it = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(prev, label)
                self.groups[group] = it
                it.set_active(bool(init))
                if cb:
                    it.connect("toggled", lambda w, cb=cb: w.get_active() and cb())
            elif kind == "sub":
                _, label, sub = e
                it = Gtk.MenuItem.new_with_mnemonic(label)
                it.set_submenu(self.menu(sub))
                accel = None
            else:
                label, accel, cb = e
                it = Gtk.MenuItem.new_with_mnemonic(label)
                if cb:
                    it.connect("activate", lambda w, cb=cb: cb())
                else:
                    it.set_sensitive(False)
            self._accel(it, accel)
            m.append(it)
            self.items[label.replace("_", "")] = it
        return m


# ---------------------------------------------------------------- dialogs

def mem_kb():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return 0


def about(parent, app_title, icon_name, extra=""):
    """Windows 2000 'About <App>' box. Uses the branding agent's `winver --app` (real ShellAbout layout
    with the Windows 2000 banner) when installed; otherwise a banner-less fallback."""
    import shutil
    import subprocess
    wv = shutil.which("winver")
    if wv and not os.environ.get("MENT2K_NO_WINVER"):
        cmd = [wv, "--app", app_title, "--icon", icon_name]
        if extra:
            cmd += ["--text", extra]
        try:
            subprocess.Popen(cmd)
            return
        except OSError:
            pass
    d = Gtk.Dialog(title="About " + app_title, transient_for=parent, modal=True)
    d.set_resizable(False)
    box = d.get_content_area()
    box.set_border_width(10)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.DND)
    img.set_pixel_size(32)
    img.set_valign(Gtk.Align.START)
    row.pack_start(img, False, False, 0)
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    lines = [
        app_title,
        "An accessory of Windows 2000",
        "Free software (GPL-3.0-or-later).",
        "Not affiliated with Microsoft Corporation.",
        "",
        "This product is licensed to:",
        "    " + (GLib.get_real_name() or GLib.get_user_name()),
        "    " + GLib.get_host_name(),
    ]
    if extra:
        lines += ["", extra]
    for t in lines:
        lab = Gtk.Label(label=t, xalign=0)
        col.pack_start(lab, False, False, 0)
    col.pack_start(Gtk.Separator(), False, False, 6)
    kb = "{:,}".format(mem_kb())
    col.pack_start(Gtk.Label(label="Physical memory available to Windows: %s KB" % kb, xalign=0), False, False, 0)
    row.pack_start(col, True, True, 0)
    box.pack_start(row, True, True, 0)
    d.add_button("OK", Gtk.ResponseType.OK)
    d.show_all()
    d.run()
    d.destroy()


def message(parent, title, text, kind="info", buttons=("OK",), default=None):
    """MessageBox look-alike. Returns the label of the clicked button. "default" is the one that Enter presses (else the first)."""
    from ment2k_words import plain
    text = plain(text)
    icon = {"info": "dialog-information", "warning": "dialog-warning",
            "error": "dialog-error", "question": "dialog-question"}[kind]
    d = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    d.set_resizable(False)
    box = d.get_content_area()
    box.set_border_width(12)
    row = Gtk.Box(spacing=14)
    img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG)
    img.set_pixel_size(32)
    img.set_valign(Gtk.Align.START)
    row.pack_start(img, False, False, 0)
    lab = Gtk.Label(label=text, xalign=0)
    lab.set_line_wrap(True)
    lab.set_max_width_chars(60)
    row.pack_start(lab, True, True, 0)
    box.pack_start(row, True, True, 0)
    for i, b in enumerate(buttons):                                     # user32's letters: Y and N answer, as in Windows
        d.add_button(b if b in ("OK", "Cancel") or "_" in b else "_" + b, i)
    d.set_default_response(buttons.index(default) if default in buttons else 0)
    d.show_all()
    r = d.run()
    d.destroy()
    return buttons[r] if isinstance(r, int) and 0 <= r < len(buttons) else None


def help_topics(parent, app, search=None):
    """Windows Help at this program's topic, or at its Index with a word already typed in."""
    topic = app + ".htm"
    tool = GLib.find_program_in_path("ment2k-help")
    if tool and os.path.exists("/usr/share/ment2k/help/topics/" + topic):
        import subprocess
        subprocess.Popen([tool] + (["--index", search] if search else [topic]), start_new_session=True)
    else:
        message(parent, "Help", "Help for this program is not installed.", "info")


def config_dir(app):
    d = os.path.join(GLib.get_user_config_dir(), "ment2k", app)
    os.makedirs(d, exist_ok=True)
    return d


def load_ini(app):
    import configparser
    c = configparser.ConfigParser(interpolation=None, strict=False)      # a "%" in a name or path is just a character
    try:
        c.read(os.path.join(config_dir(app), app + ".ini"), encoding="utf-8")
    except (OSError, UnicodeError, configparser.Error):
        c = configparser.ConfigParser(interpolation=None)               # a damaged file: start with the defaults
    if not c.has_section(app):
        c.add_section(app)
    return c


def save_ini(app, c):
    path = os.path.join(config_dir(app), app + ".ini")
    with open(path + ".new", "w", encoding="utf-8") as f:
        c.write(f)
    os.replace(path + ".new", path)


APP_CSS = b"""
/* Windows 2000: menu bar is 18 px high (SM_CYMENU 19 with the line it shares with the client area) */
menubar > menuitem { min-height: 16px; padding-top: 1px; padding-bottom: 1px; }
/* GDI never kerns or forms ligatures */
* { font-feature-settings: "liga=0, clig=0, dlig=0, rlig=0, kern=0"; }
"""
_css_done = False


def install_css(extra=b""):
    global _css_done
    if _css_done and not extra:
        return
    prov = Gtk.CssProvider()
    prov.load_from_data(APP_CSS + extra)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done = True


def app_window(title, icon_name, resizable=False):
    install_css()
    w = Gtk.Window(title=title)
    w.set_icon_name(icon_name)
    w.set_resizable(resizable)
    w.set_wmclass(icon_name, title)
    return w
