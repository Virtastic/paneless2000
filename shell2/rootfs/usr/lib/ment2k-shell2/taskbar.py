# MENT2K shell2 - Windows 2000 "Taskbar and Start Menu Properties"
# (right-click the taskbar > Properties, Start > Settings > Taskbar & Start Menu...).
#
# General:  preview picture + Always on top / Auto hide / Show small icons in Start menu /
#           Show clock / Use Personalized Menus
# Advanced: Customize Start menu (Add... Remove... Advanced... Re-sort, Clear) +
#           Start Menu Settings check list.
#
# Backends: xfce4-panel xfconf (panel-1 autohide-behavior / enable-struts, clock plugin in
# plugin-ids) and the Start menu config: /etc/ment2k/startmenu.conf overridden per user by
# ~/.config/ment2k/startmenu.conf ([menu] section), then the resident ment2k-startmenu is asked
# to rebuild over D-Bus.
import os
import re
import configparser
import subprocess

from w2kui import (Gtk, Gdk, GLib, Gio, Pango, W2KSheet as Sheet, button, group, sunken, label, message,
                   Bitmap, CheckList, xfq, xfq_set, have, run_quiet, CONF_DIR, spawn)

DIALOG_W = 380
SM_SHARE = os.environ.get('MENT2K_STARTMENU_SHARE', '/usr/share/ment2k/startmenu')
SM_USER = os.path.join(CONF_DIR, 'startmenu.conf')
SM_SYSTEM = '/etc/ment2k/startmenu.conf'
TB_STATE = os.path.join(CONF_DIR, 'taskbar.ini')
PANEL = os.environ.get('MENT2K_PANEL', '/panels/panel-1')

# Start Menu Settings (Win2K wording) -> startmenu.conf key, built-in default
SM_SETTINGS = [
    ('Display Administrative Tools', 'show_admin_tools', False),
    ('Display Favorites', 'show_favorites', False),
    ('Display Logoff', 'show_logoff', False),
    ('Expand Control Panel', 'expand_control_panel', False),
    ('Expand My Documents', 'expand_my_documents', False),
    ('Expand Network and Dial-up Connections', 'expand_network', False),
    ('Expand Printers', 'expand_printers', False),
    ('Scroll the Programs menu', 'scroll_programs', False),
]


# ----------------------------------------------------------------------------- Start menu config
def sm_config():
    cp = configparser.ConfigParser(interpolation=None)
    cp.read_dict({'menu': {}})
    cp.read([SM_SYSTEM, SM_USER])
    return cp


def sm_save(values):
    """Write only our keys into the per-user override, keeping everything else in it."""
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        cp.read(SM_USER)
    except configparser.Error:
        pass
    if not cp.has_section('menu'):
        cp.add_section('menu')
    for k, v in values.items():
        cp.set('menu', k, 'true' if v else 'false')
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = SM_USER + '.tmp'
    with open(tmp, 'w') as f:
        f.write('# MENT2K Start menu, per-user overrides of /etc/ment2k/startmenu.conf\n'
                '# (written by Taskbar and Start Menu Properties)\n')
        cp.write(f)
    os.replace(tmp, SM_USER)
    startmenu_action('rebuild')


def startmenu_action(name):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync('org.ment2k.StartMenu', '/org/ment2k/StartMenu', 'org.gtk.Actions', 'Activate',
                      GLib.Variant('(sava{sv})', (name, [], {})), None,
                      Gio.DBusCallFlags.NO_AUTO_START, 800, None)
    except GLib.Error:
        pass


# ----------------------------------------------------------------------------- panel (xfconf)
def panel_plugin_ids():
    out = run_quiet(['xfconf-query', '-c', 'xfce4-panel', '-p', PANEL + '/plugin-ids'])
    # one id per line, after "Value is an array with 8 items:": that 8 is not a plugin. Written back as one, it
    # made the panel ask at the next logon whether to quit ("Plugin loading failure"), with no taskbar until then
    return [int(x) for x in out.splitlines() if x.strip().isdigit()]


def set_plugin_ids(ids):
    argv = ['xfconf-query', '-c', 'xfce4-panel', '-p', PANEL + '/plugin-ids', '--force-array']
    for i in ids:
        argv += ['-t', 'int', '-s', str(i)]
    run_quiet(argv)


def plugin_type(i):
    return xfq('xfce4-panel', '/plugins/plugin-%d' % i, '')


def clock_id():
    """The clock plugin id (also when it is currently removed from the taskbar)."""
    for i in panel_plugin_ids():
        if plugin_type(i) == 'clock':
            return i, True
    st = tb_state()
    cid = st.getint('taskbar', 'clock_id', fallback=0)
    if cid and plugin_type(cid) == 'clock':
        return cid, False
    for line in run_quiet(['xfconf-query', '-c', 'xfce4-panel', '-l']).splitlines():
        m = re.fullmatch(r'/plugins/plugin-(\d+)', line.strip())
        if m and plugin_type(int(m.group(1))) == 'clock':
            return int(m.group(1)), False
    return 0, False


def tb_state():
    cp = configparser.ConfigParser(interpolation=None)
    cp.read_dict({'taskbar': {}})
    cp.read(TB_STATE)
    return cp


def tb_state_save(**kw):
    cp = tb_state()
    for k, v in kw.items():
        cp.set('taskbar', k, str(v))
    os.makedirs(CONF_DIR, exist_ok=True)
    with open(TB_STATE, 'w') as f:
        cp.write(f)


def read_panel():
    ah = xfq('xfce4-panel', PANEL + '/autohide-behavior', '0').strip()
    ds = xfq('xfce4-panel', PANEL + '/enable-struts', 'true').strip()
    cid, shown = clock_id()
    return {
        'auto_hide': ah not in ('0', ''),
        'always_on_top': ds != 'false',
        'show_clock': shown if cid else True,
    }


def write_panel(always_on_top, auto_hide, show_clock):
    if not have('xfconf-query'):
        return
    xfq_set('xfce4-panel', PANEL + '/autohide-behavior', 'uint', 2 if auto_hide else 0)
    # Win2K "Always on top" off: maximized windows may cover the taskbar = no work-area strut
    xfq_set('xfce4-panel', PANEL + '/enable-struts', 'bool', 'true' if always_on_top else 'false')
    cid, shown = clock_id()
    if not cid or show_clock == shown:
        return
    ids = panel_plugin_ids()
    if show_clock:
        # next to the notification area, not at the old index: Quick Launch may have come or gone meanwhile
        tray = [n for n, i in enumerate(ids) if plugin_type(i) == 'systray']
        ids.insert(tray[-1] + 1 if tray else len(ids), cid)
    else:
        tb_state_save(clock_id=cid, clock_index=ids.index(cid))
        ids.remove(cid)
    set_plugin_ids(ids)
    run_quiet(['xfce4-panel', '-r'])        # the panel reads its plugin list only when it starts


# ----------------------------------------------------------------------------- preview picture
class Preview(Gtk.DrawingArea):
    """The General tab picture: bottom of the Start menu over a folder window and the taskbar.
    It follows Auto hide, Show small icons in Start menu and Show clock, like Win2K's."""
    W, H = 308, 150

    def __init__(self, sheet):
        super().__init__()
        self.sheet = sheet
        self.set_size_request(self.W, self.H)
        self.set_halign(Gtk.Align.CENTER)
        self.connect('draw', self.draw)
        self._cache = {}

    def surf(self, path):
        sf = self.get_scale_factor()
        key = (path, sf)
        if key not in self._cache:
            from gi.repository import GdkPixbuf
            s = None
            for f, sc in (((path + '@2.png', 2), (path + '.png', 1)) if sf >= 2 else ((path + '.png', 1),)):
                if os.path.exists(f):
                    try:
                        s = Gdk.cairo_surface_create_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file(f), sc, None)
                        break
                    except GLib.Error:
                        pass
            self._cache[key] = s
        return self._cache[key]

    def icon(self, name, size):
        theme = Gtk.IconTheme.get_default()
        try:
            pb = theme.load_icon_for_scale(name, size, self.get_scale_factor(), Gtk.IconLookupFlags.FORCE_SIZE)
            return Gdk.cairo_surface_create_from_pixbuf(pb, self.get_scale_factor(), None)
        except (GLib.Error, TypeError):
            return None

    @staticmethod
    def rect(cr, x, y, w, h, c):
        cr.set_source_rgb(*c)
        cr.rectangle(x, y, w, h)
        cr.fill()

    def raised(self, cr, x, y, w, h):
        R = self.rect
        R(cr, x, y, w, h, (0.831, 0.816, 0.784))
        R(cr, x, y, w - 1, 1, (0.831, 0.816, 0.784)); R(cr, x, y, 1, h - 1, (0.831, 0.816, 0.784))
        R(cr, x + 1, y + 1, w - 2, 1, (1, 1, 1)); R(cr, x + 1, y + 1, 1, h - 2, (1, 1, 1))
        R(cr, x, y + h - 1, w, 1, (0.251, 0.251, 0.251)); R(cr, x + w - 1, y, 1, h, (0.251, 0.251, 0.251))
        R(cr, x + 1, y + h - 2, w - 2, 1, (0.5, 0.5, 0.5)); R(cr, x + w - 2, y + 1, 1, h - 2, (0.5, 0.5, 0.5))

    def text(self, cr, s, x, y, bold=False, color=(0, 0, 0)):
        lo = self.create_pango_layout('')
        lo.set_markup(s, -1)
        fd = Pango.FontDescription('Tahoma 8')
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        lo.set_font_description(fd)
        cr.set_source_rgb(*color)
        cr.move_to(x, y)
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lo)
        return lo.get_pixel_size()

    def draw(self, w, cr):
        s = self.sheet
        W, H = self.W, self.H
        R = self.rect
        small = s.c_small.get_active()
        auto = s.c_autohide.get_active()
        clock = s.c_clock.get_active()
        R(cr, 0, 0, W, H, (0.227, 0.431, 0.647))            # desktop (Win2K #3A6EA5)
        # a folder window behind, top right (Sound Recorder / WordPad icons on white)
        self.raised(cr, 236, -4, 90, 128)
        R(cr, 240, 0, 82, 120, (1, 1, 1))
        for i, (ic, name) in enumerate((('ment2k-sndrec32', 'Sound Re...'), ('accessories-text-editor', 'Wordpad'))):
            sf = self.icon(ic, 32) or self.icon('application-x-executable', 32)
            if sf:
                cr.set_source_surface(sf, 262, 6 + i * 56)
                cr.paint()
            self.text(cr, name, 250, 40 + i * 56)
        tb_h = 2 if auto else 28
        tb_y = H - tb_h
        # Start menu bottom (clipped at the top like Win2K's bitmap)
        rows = [('help', '<u>H</u>elp', 'help-browser'), ('run', '<u>R</u>un...', 'system-run'), (None, None, None),
                ('shutdown', 'Sh<u>u</u>t Down...', 'system-shutdown')]
        rh = 20 if small else 32
        mh = rh * 3 + 8 + 6
        mw = 150 if not small else 118
        my = tb_y - mh - (0 if auto else 0)
        self.raised(cr, 2, my, mw, mh + 3)
        x0 = 5
        if not small:
            # banner: black strip with the bottom of the "Windows 2000 Professional" bitmap
            R(cr, 5, my + 3, 21, mh - 3, (0, 0, 0))
            bs = self.surf(os.path.join(SM_SHARE, 'banner'))
            if bs:
                cr.save()
                cr.rectangle(2, my + 3, 24, mh - 3)
                cr.clip()
                cr.set_source_surface(bs, 2, my + mh - 276)
                cr.paint()
                cr.restore()
            x0 = 26
        y = my + 3
        for key, name, theme in rows:
            if key is None:
                R(cr, x0 + 2, y + 3, mw - x0 - 4, 1, (0.5, 0.5, 0.5))
                R(cr, x0 + 2, y + 4, mw - x0 - 4, 1, (1, 1, 1))
                y += 8
                continue
            ic = self.surf(os.path.join(SM_SHARE, 'icons', key + ('-16' if small else '')))
            if ic is None:
                ic = self.icon(theme, 16 if small else 32)
            isz = 16 if small else 32
            if ic:
                cr.set_source_surface(ic, x0 + 2, y + (rh - isz) // 2)
                cr.paint()
            self.text(cr, name, x0 + isz + 11, y + (rh - 13) // 2 + 1)
            y += rh
        # taskbar
        R(cr, 0, tb_y, W, tb_h, (0.831, 0.816, 0.784))
        R(cr, 0, tb_y, W, 1, (0.831, 0.816, 0.784))
        R(cr, 0, tb_y + 1, W, 1, (1, 1, 1))
        if not auto:
            # pressed Start button
            bx, by, bw, bh = 2, tb_y + 4, 55, 22
            R(cr, bx, by, bw, bh, (0.831, 0.816, 0.784))
            R(cr, bx, by, bw, 1, (0, 0, 0)); R(cr, bx, by, 1, bh, (0, 0, 0))
            R(cr, bx + 1, by + 1, bw - 2, 1, (0.5, 0.5, 0.5)); R(cr, bx + 1, by + 1, 1, bh - 2, (0.5, 0.5, 0.5))
            R(cr, bx, by + bh - 1, bw, 1, (1, 1, 1)); R(cr, bx + bw - 1, by, 1, bh, (1, 1, 1))
            fl = self.surf(os.path.join(SM_SHARE, 'start-flag'))
            if fl:
                cr.set_source_surface(fl, bx + 4, by + 4)
                cr.paint()
            self.text(cr, 'Start', bx + 22, by + 5, bold=True)
            if clock:
                t = GLib.DateTime.new_now_local()
                h = t.get_hour() % 12 or 12
                txt = '%d:%02d %s' % (h, t.get_minute(), 'AM' if t.get_hour() < 12 else 'PM')
                cw = 62
                cx = W - cw - 2
                cy = tb_y + 4
                R(cr, cx, cy, cw, 22, (0.831, 0.816, 0.784))
                R(cr, cx, cy, cw, 1, (0.5, 0.5, 0.5)); R(cr, cx, cy, 1, 22, (0.5, 0.5, 0.5))
                R(cr, cx, cy + 21, cw, 1, (1, 1, 1)); R(cr, cx + cw - 1, cy, 1, 22, (1, 1, 1))
                lo = self.create_pango_layout(txt)
                lo.set_font_description(Pango.FontDescription('Tahoma 8'))
                tw, th = lo.get_pixel_size()
                self.text(cr, txt, cx + (cw - tw) // 2, cy + 5)
        # the picture sits in a sunken client edge
        R(cr, 0, 0, W, 1, (0.5, 0.5, 0.5)); R(cr, 0, 0, 1, H, (0.5, 0.5, 0.5))
        R(cr, 1, 1, W - 2, 1, (0.251, 0.251, 0.251)); R(cr, 1, 1, 1, H - 2, (0.251, 0.251, 0.251))
        R(cr, 0, H - 1, W, 1, (1, 1, 1)); R(cr, W - 1, 0, 1, H, (1, 1, 1))
        R(cr, 1, H - 2, W - 2, 1, (0.831, 0.816, 0.784)); R(cr, W - 2, 1, 1, H - 2, (0.831, 0.816, 0.784))
        return False


# ----------------------------------------------------------------------------- the sheet
class TaskbarSheet(Sheet):
    def __init__(self, tab=0, parent=None):
        super().__init__('Taskbar and Start Menu Properties', 'org.xfce.panel', DIALOG_W,
                         apply_cb=self.save, parent=parent)
        self.cp = sm_config()
        self.panel = read_panel()
        self.build_general()
        self.build_advanced()
        self.show_all()
        self.notebook.set_current_page(tab)

    def smb(self, key, default=False):
        return self.cp.getboolean('menu', key, fallback=default)

    def build_general(self):
        p = self.page('General')
        p.set_spacing(0)
        frame = Gtk.Box()
        self.preview = Preview(self)
        frame.pack_start(self.preview, True, False, 0)
        frame.set_margin_top(14)
        frame.set_margin_bottom(14)
        p.pack_start(frame, False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        v.set_margin_start(24)

        def cb(text, active):
            c = Gtk.CheckButton.new_with_mnemonic(text)
            c.set_active(active)
            c.connect('toggled', lambda *_: (self.preview.queue_draw(), self.changed()))
            v.pack_start(c, False, False, 0)
            return c
        self.c_ontop = cb('Always on _top', self.panel['always_on_top'])
        self.c_autohide = cb('Auto _hide', self.panel['auto_hide'])
        self.c_small = cb('Show _small icons in Start menu', self.smb('small_icons'))
        self.c_clock = cb('Show _clock', self.panel['show_clock'])
        self.c_pers = cb('Use _Personalized Menus', self.smb('personalized_menus'))
        p.pack_start(v, False, False, 0)
        p.pack_start(Gtk.Box(), True, True, 0)

    def build_advanced(self):
        p = self.page('Advanced')
        p.set_spacing(6)
        # picture, text and a column of buttons, as in explorer.exe's own dialog 9
        inner = Gtk.Grid(column_spacing=12, row_spacing=3)

        def part(row, bitmap, text, rows):
            b = Bitmap(bitmap, 32)
            b.set_valign(Gtk.Align.START)
            inner.attach(b, 0, row, 1, rows)
            t = label(text, wrap=True, width=26)
            t.set_valign(Gtk.Align.START)
            t.set_hexpand(True)
            inner.attach(t, 1, row, 1, rows)
        part(0, 'startmenu-customize', 'You can customize your Start menu by adding or removing items from it.', 4)
        for row, (text, fn) in enumerate((('A_dd...', self.add_item), ('_Remove...', self.remove_item),
                                          ('Ad_vanced...', self.advanced), ('Re-_sort', self.resort))):
            inner.attach(button(text, fn), 2, row, 1, 1)
        part(4, 'startmenu-clear', 'To remove records of recently accessed documents, programs, and Web sites, '
             'click Clear.', 1)
        bc = button('_Clear', self.clear)
        bc.set_valign(Gtk.Align.END)
        inner.attach(bc, 2, 4, 1, 1)
        p.pack_start(group('Customize Start menu', inner), False, False, 0)
        lb = label('Start Menu Se_ttings')
        lb.set_use_underline(True)
        lb.set_margin_top(4)
        p.pack_start(lb, False, False, 0)
        self.sm = CheckList(on_change=self.changed)
        for text, key, dflt in SM_SETTINGS:
            self.sm.add(None, 'check', text, key=key, active=self.smb(key, dflt))
        lb.set_mnemonic_widget(self.sm)
        sw = sunken(self.sm)
        sw.set_size_request(-1, 92)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        p.pack_start(sw, False, False, 0)

    # ---------------------------------------------------------------- Advanced buttons
    def add_item(self):
        CreateShortcut(self).run_and_destroy()

    def remove_item(self):
        RemoveShortcuts(self).run_and_destroy()

    def advanced(self):
        """Win2K: Explorer on the user's Start Menu folder, with the Folders tree."""
        d = os.path.join(os.path.expanduser('~'), 'Start Menu')
        os.makedirs(d, exist_ok=True)
        for cmd in (['ment2k-explorer', '/e,' + d], ['thunar', d]):
            if have(cmd[0]):
                spawn(cmd)
                return

    def resort(self):
        startmenu_action('resort')              # folders first, then A-Z: forgets the order made by dragging

    def clear(self):
        try:
            Gtk.RecentManager.get_default().purge_items()
        except GLib.Error:
            pass
        # Run history, and which programs count as recently used (Personalized Menus)
        for f in (os.path.join(CONF_DIR, 'run-mru'), os.path.join(CONF_DIR, 'startmenu-usage.json')):
            try:
                os.remove(f)
            except OSError:
                pass
        startmenu_action('rebuild')

    # ---------------------------------------------------------------- save
    def save(self):
        vals = self.sm.values()
        vals['small_icons'] = self.c_small.get_active()
        vals['personalized_menus'] = self.c_pers.get_active()
        sm_save(vals)
        write_panel(self.c_ontop.get_active(), self.c_autohide.get_active(), self.c_clock.get_active())


class CreateShortcut(Gtk.Dialog):
    """Win2K 'Create Shortcut' wizard, reduced to its two pages in one dialog:
    'Type the location of the item' + 'Type a name for this shortcut'.  Writes a .desktop entry
    to ~/.local/share/applications (the Start menu lists it under Programs)."""

    def __init__(self, parent):
        super().__init__(title='Create Shortcut', transient_for=parent, modal=True)
        self.set_resizable(False)
        b = self.get_content_area()
        b.set_border_width(11)
        b.set_spacing(6)
        b.pack_start(label('This wizard helps you to create shortcuts to local or network programs, files, '
                           'folders, computers, or Internet addresses.', wrap=True, width=52), False, False, 0)
        b.pack_start(label('Type the location of the item:'), False, False, 6)
        h = Gtk.Box(spacing=6)
        self.loc = Gtk.Entry()
        self.loc.set_width_chars(40)
        h.pack_start(self.loc, True, True, 0)
        h.pack_start(button('B_rowse...', self.browse), False, False, 0)
        b.pack_start(h, False, False, 0)
        b.pack_start(label('Type a name for this shortcut:'), False, False, 6)
        self.name = Gtk.Entry()
        b.pack_start(self.name, False, False, 0)
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.END)
        row.pack_start(button('Finish', lambda: self.response(Gtk.ResponseType.OK)), False, False, 8)
        row.pack_start(button('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL)), False, False, 0)
        b.pack_start(row, False, False, 4)
        self.show_all()

    def browse(self):
        fc = Gtk.FileChooserDialog(title='Browse', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons('OK', Gtk.ResponseType.ACCEPT, 'Cancel', Gtk.ResponseType.CANCEL)
        if fc.run() == Gtk.ResponseType.ACCEPT:
            p = fc.get_filename()
            self.loc.set_text(p)
            if not self.name.get_text():
                self.name.set_text(os.path.splitext(os.path.basename(p))[0])
        fc.destroy()

    def run_and_destroy(self):
        if self.run() == Gtk.ResponseType.OK:
            loc = self.loc.get_text().strip()
            name = self.name.get_text().strip() or os.path.basename(loc)
            if loc:
                d = os.path.join(GLib.get_user_data_dir(), 'applications')
                os.makedirs(d, exist_ok=True)
                fn = os.path.join(d, 'ment2k-shortcut-%s.desktop' % re.sub(r'[^A-Za-z0-9]+', '-', name).strip('-'))
                if os.path.isfile(loc) and os.access(loc, os.X_OK):
                    body = 'Type=Application\nExec=%s\n' % GLib.shell_quote(loc)
                    icon = 'application-x-executable'
                elif '://' in loc or os.path.exists(loc):
                    uri = loc if '://' in loc else Gio.File.new_for_path(loc).get_uri()
                    body = 'Type=Application\nExec=xdg-open %s\n' % GLib.shell_quote(uri)
                    icon = 'folder' if os.path.isdir(loc) else 'text-x-generic'
                else:
                    body = 'Type=Application\nExec=%s\n' % loc
                    icon = 'application-x-executable'
                with open(fn, 'w') as f:
                    f.write('[Desktop Entry]\n%sName=%s\nIcon=%s\nTerminal=false\n' % (body, name, icon))
                startmenu_action('rebuild')
        self.destroy()


def start_menu_items():
    """Names and .desktop ids of what the Start menu shows; empty when it cannot be asked (then everything is listed)"""
    out = set()
    for line in run_quiet(['ment2k-startmenu', '--dump'], 15).splitlines():
        m = re.match(r'\s*(\S.*?)\s{2,}\[(.*)\]$', line)
        if m:
            out.update(m.groups())
    return out


class RemoveShortcuts(Gtk.Dialog):
    """Win2K 'Remove Shortcuts/Folders': pick a Start menu item, Remove hides it for this user."""

    def __init__(self, parent):
        super().__init__(title='Remove Shortcuts/Folders', transient_for=parent, modal=True)
        self.set_resizable(False)
        b = self.get_content_area()
        b.set_border_width(11)
        b.set_spacing(6)
        b.pack_start(label('To remove an item from the Start menu, select the item and click Remove.',
                           wrap=True, width=46), False, False, 0)
        self.store = Gtk.ListStore(object, str, object)
        tv = Gtk.TreeView(model=self.store)
        tv.set_headers_visible(False)
        col = Gtk.TreeViewColumn()
        pr = Gtk.CellRendererPixbuf()
        tr = Gtk.CellRendererText()
        col.pack_start(pr, False)
        col.pack_start(tr, True)
        col.add_attribute(pr, 'gicon', 0)
        col.add_attribute(tr, 'text', 1)
        tv.append_column(col)
        self.tv = tv
        sw = sunken(tv)
        sw.set_size_request(300, 220)
        b.pack_start(sw, True, True, 0)
        shown, listed = start_menu_items(), set()
        for a in sorted((a for a in Gio.AppInfo.get_all() if a.should_show()),
                        key=lambda a: GLib.utf8_casefold(a.get_display_name(), -1)):
            aid, name = a.get_id() or '', a.get_display_name()
            if shown and (name in listed or not (aid in shown or aid.startswith('ment2k-') and name in shown)):
                continue                       # installed, but not in the Start menu: nothing to remove
            listed.add(name)
            self.store.append([a.get_icon() or Gio.ThemedIcon.new('application-x-executable'),
                               a.get_display_name(), a])
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.END)
        row.pack_start(button('_Remove', self.remove), False, False, 0)
        row.pack_start(button('Close', lambda: self.response(Gtk.ResponseType.CLOSE)), False, False, 0)
        b.pack_start(row, False, False, 0)
        self.show_all()

    def remove(self):
        m, it = self.tv.get_selection().get_selected()
        if not it:
            return
        a = m[it][2]
        d = os.path.join(GLib.get_user_data_dir(), 'applications')
        os.makedirs(d, exist_ok=True)
        aid = a.get_id() or ''
        src = a.get_filename() if hasattr(a, 'get_filename') else None
        dst = os.path.join(d, aid)
        if src and os.path.dirname(src) == d and os.path.basename(src).startswith('ment2k-shortcut-'):
            try:
                os.remove(src)
            except OSError:
                pass
        elif aid:
            # a per-user copy with NoDisplay hides the system entry (XDG menu rules)
            try:
                with open(src or dst) as f:
                    txt = f.read()
            except OSError:
                txt = '[Desktop Entry]\nType=Application\nName=%s\n' % a.get_display_name()
            txt = re.sub(r'(?m)^NoDisplay=.*\n?', '', txt)
            txt = txt.replace('[Desktop Entry]\n', '[Desktop Entry]\nNoDisplay=true\n', 1)
            with open(dst, 'w') as f:
                f.write(txt)
        self.store.remove(it)
        startmenu_action('rebuild')

    def run_and_destroy(self):
        self.run()
        self.destroy()


def main(argv):
    tab = 0
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ('--tab', '-t') and args:
            v = args.pop(0).lower()
            tab = 1 if v in ('1', 'advanced') else 0
        elif a in ('advanced', '1'):
            tab = 1
    TaskbarSheet(tab)
    Gtk.main()
    return 0
