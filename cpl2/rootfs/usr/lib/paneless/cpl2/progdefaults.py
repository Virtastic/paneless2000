"""Set Program Access and Defaults: the fourth page of Add/Remove Programs since Service Pack 3 (KB 327931).

A choice writes the default programs of this user (GIO, ~/.config/mimeapps.list), which is what Explorer, Start > Run and every other
program ask.  "Enable access" shows how it is and stays grey: hiding a program from the Start menu is not something this page does here.
The instant messaging and Java sections are left out: there is no such program."""
from cplbase import Gtk, Gdk, GLib, message, dry_spawn, DRY, fill, SHADOW, HILIGHT
from gi.repository import Gio

INTRO = ('A program configuration specifies default programs for certain activities, such as Web browsing or sending e-mail, and which '
         'programs are accessible from the Start menu, desktop, and other locations.')
OURS = {'firefox.desktop': 'Internet Explorer', 'paneless-outlook-express.desktop': 'Outlook Express', 'paneless-mplayer2.desktop': 'Windows Media Player'}
SKIP = {'org.xfce.Parole.desktop', 'xfce4-web-browser.desktop', 'xfce4-mail-reader.desktop', 'paneless-wine.desktop'}
#        head of the summary, "Choose a default ...", "Use my current ...", types asked, types set
KINDS = (('Web browser', 'web browser', 'Web browser', ('x-scheme-handler/http',), ('x-scheme-handler/http', 'x-scheme-handler/https', 'text/html', 'application/xhtml+xml')),
         ('E-mail program', 'e-mail program', 'e-mail program', ('x-scheme-handler/mailto',), ('x-scheme-handler/mailto',)),
         ('Media player', 'media player', 'media player', ('audio/mpeg', 'video/mp4'), None))


def label_of(app):
    return OURS.get(app.get_id()) or app.get_display_name()


def candidates(kind):
    seen = {}
    for t in kind[3]:
        for a in Gio.AppInfo.get_all_for_type(t):
            i = a.get_id()
            if i and i not in SKIP and (i in OURS or a.should_show()):
                seen.setdefault(i, a)
    return sorted(seen.values(), key=lambda a: label_of(a).lower())


def current(kind):
    a = Gio.AppInfo.get_default_for_type(kind[3][0], False)
    return a.get_id() if a else None


def make_default(kind, app):
    have = set(app.get_supported_types() or ())
    for t in kind[4] or sorted(x for x in have if x.startswith(('audio/', 'video/')) or x in ('application/ogg', 'application/x-ogg')):
        if t in have or t in kind[3]:
            app.set_as_default_for_type(t)


def text(s, bold=False, **kw):
    lab = Gtk.Label(xalign=0, yalign=.5, **kw)
    lab.set_markup(('<b>%s</b>' if bold else '%s') % GLib.markup_escape_text(s))
    return lab


class Arrow(Gtk.EventBox):
    """the double arrow that opens and closes a configuration"""

    def __init__(self, cb):
        super().__init__()
        self.open = False
        self.set_visible_window(False)
        self.set_above_child(True)
        a = Gtk.DrawingArea()
        a.set_size_request(17, 17)
        a.connect('draw', self.draw_it)
        self.add(a)
        self.set_valign(Gtk.Align.CENTER)
        self.connect('button-press-event', lambda *_: cb() or True)

    def draw_it(self, _w, cr):
        fill(cr, 0, 0, 17, 1, HILIGHT); fill(cr, 0, 0, 1, 17, HILIGHT)
        fill(cr, 0, 16, 17, 1, SHADOW); fill(cr, 16, 0, 1, 17, SHADOW)
        for top in (4, 8):
            for i in range(4):
                y = top + (3 - i if self.open else i)
                fill(cr, 5 + i, y, 1, 2, (0, 0, 0)); fill(cr, 11 - i, y, 1, 2, (0, 0, 0))
        return True


class Config(Gtk.EventBox):
    """one configuration: option button, name, arrow, and what it holds"""

    def __init__(self, page, name, radio, body):
        super().__init__()
        self.body, self.radio = body, radio
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        head = Gtk.Box()
        head.set_size_request(-1, 28)
        radio.set_margin_start(9)
        head.pack_start(radio, False, False, 0)
        self.arrow = Arrow(lambda: self.show_body(not self.arrow.open))
        self.arrow.set_margin_end(9)
        head.pack_end(self.arrow, False, False, 0)
        v.pack_start(head, False, False, 0)
        body.set_margin_start(30); body.set_margin_end(9); body.set_margin_bottom(8)
        body.show_all()
        body.set_no_show_all(True)
        v.pack_start(body, False, False, 0)
        self.add(v)
        radio.connect('toggled', lambda r: self.show_body(True) if r.get_active() else self.show_body(False))
        self.show_body(False)

    def show_body(self, on):
        self.arrow.open = on
        self.arrow.queue_draw()
        self.body.set_visible(on)
        self.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(212 / 255, 208 / 255, 200 / 255, 1) if on or self.radio.get_active() else Gdk.RGBA(1, 1, 1, 1))


class DefaultsPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.set_margin_start(11); self.set_margin_end(11); self.set_margin_top(11)
        top = text(INTRO, wrap=True, max_width_chars=1)
        top.set_margin_bottom(11)
        self.pack_start(top, False, False, 0)
        lab = text('Choose a configuration:')
        lab.set_margin_bottom(5)
        self.pack_start(lab, False, False, 0)
        self.apps = [(k, candidates(k), current(k)) for k in KINDS]
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        first = None
        self.configs = []
        for name, build in (('_Microsoft Windows', lambda: self.summary(True)), ('_Non-Microsoft', lambda: self.summary(False)), ('C_ustom', self.custom)):
            r = Gtk.RadioButton.new_with_mnemonic_from_widget(first, name)
            first = first or r
            c = Config(self, name, r, build())
            self.configs.append(c)
            box.pack_start(c, False, False, 0)
        ev = Gtk.EventBox()
        ev.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(1, 1, 1, 1))
        ev.add(box)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.get_style_context().add_class('paneless-sunken')
        vp = Gtk.Viewport(); vp.set_shadow_type(Gtk.ShadowType.NONE)
        vp.add(ev); sw.add(vp)
        self.pack_start(sw, True, True, 0)
        self.pack_start(Gtk.Box(), False, False, 5)
        self.show_all()
        self.configs[2].radio.set_active(True)
        self.configs[2].show_body(False)            # Custom is chosen and closed when the page opens

    def pick(self, ms, apps, cur):
        """the program a ready-made configuration sets, None = leave it as it is"""
        fit = [a for a in apps if (a.get_id() in OURS) == ms]
        return next((a for a in fit if a.get_id() == cur), fit[0] if fit else None)

    def summary(self, ms):
        g = Gtk.Grid(column_spacing=11, row_spacing=6)
        what = ('Sets programs included in Microsoft Windows as defaults, and enables or removes access to the programs shown below.' if ms else
                'Sets non-Microsoft programs (when available) as defaults, and enables or removes access to the programs shown below.')
        t = text(what, wrap=True, max_width_chars=1, hexpand=True)
        g.attach(t, 0, 0, 2, 1)
        y = 1
        for k, apps, cur in self.apps:
            a = self.pick(ms, apps, cur) or next((x for x in apps if x.get_id() == cur), None)
            for name, value, bold in ((k[0] + ' :', label_of(a) if a else '(none)', True), ('Enable access:', ', '.join(map(label_of, apps)) or '(none)', False)):
                n = text(name, bold)
                n.set_xalign(1)
                n.set_yalign(0)
                n.set_size_request(110, -1)
                g.attach(n, 0, y, 1, 1)
                g.attach(text(value, wrap=True, max_width_chars=1, hexpand=True), 1, y, 1, 1)
                y += 1
        return g

    def custom(self):
        g = Gtk.Grid(column_spacing=11, row_spacing=6)
        self.radios, y = [], 0
        for k, apps, cur in self.apps:
            g.attach(text('Choose a default %s :' % k[1], True), 0, y, 2, 1)
            y += 1
            keep = Gtk.RadioButton.new_with_label(None, 'Use my current %s' % k[2])
            keep.set_margin_start(20)
            keep.set_hexpand(True)
            g.attach(keep, 0, y, 2, 1)
            y += 1
            group = [(keep, None)]
            for a in apps:
                r = Gtk.RadioButton.new_with_label_from_widget(keep, label_of(a))
                r.set_margin_start(20)
                g.attach(r, 0, y, 1, 1)
                c = Gtk.CheckButton.new_with_label('Enable access to this program')
                c.set_active(True)
                c.set_sensitive(False)
                g.attach(c, 1, y, 1, 1)
                group.append((r, a))
                y += 1
            self.radios.append(group)
        return g

    def apply(self):
        """what is chosen becomes the default; False when the system refused"""
        n = next(i for i, c in enumerate(self.configs) if c.radio.get_active())
        for i, (k, apps, cur) in enumerate(self.apps):
            a = next(a for r, a in self.radios[i] if r.get_active()) if n == 2 else self.pick(n == 0, apps, cur)
            if a is None or DRY:
                continue
            try:
                make_default(k, a)
            except GLib.Error as e:
                message(self.get_toplevel(), 'The default %s could not be set.\n\n%s' % (k[1], e.message), title='Set Program Access and Defaults')
                return False
        return True
