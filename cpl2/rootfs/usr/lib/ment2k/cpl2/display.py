"""Display Properties (desk.cpl + shell32 Background/Web + plustab Effects), all six Win2K tabs from
the original templates. Backends: xfdesktop (wallpaper), xfce4-screensaver (screen saver),
xsettings/marco (appearance, effects), xrandr (screen area)."""
import glob
import json
import os
import re
import shlex
import subprocess
import sys

from cplbase import (Gtk, Gdk, GLib, GdkPixbuf, Pango, Sheet, SHARE, DRY, act, xset, xbool, xint, xfq, xfq_list,
                     run, read, message, spawn, dry_spawn, paint, surface, pixbuf, logical_size, edge, fill, rgb,
                     no_aa, pick_tab, FACE, log, cpl, win_icon, scale_factor)
import adapter
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S, white_box
from gi.repository import PangoCairo

DESK_BLUE = (58, 110, 165)

# "Use transition effects for menus and tooltips" also switches the flying title bar of minimize, maximize and restore,
# as in Windows 2000 (plustab.dll: SPI_SETANIMATION together with the menu, list and tooltip settings)
MENU_EFFECT = os.path.join(GLib.get_user_config_dir(), 'ment2k', 'menu-effect')     # read by libment2k-effects.so


def menu_effect():
    v = (read(MENU_EFFECT) or '').strip()
    return v if v in ('scroll', 'none') else 'fade'


def set_menu_effect(v):
    if DRY:
        return log('menu-effect', v)
    os.makedirs(os.path.dirname(MENU_EFFECT), exist_ok=True)
    with open(MENU_EFFECT + '.new', 'w') as f:
        f.write(v + '\n')
    os.replace(MENU_EFFECT + '.new', MENU_EFFECT)

if os.environ.get('MENT2K_WALLPAPER_DIRS'):          # tests only
    cpl.WALLPAPER_DIRS = os.environ['MENT2K_WALLPAPER_DIRS'].split(':')
SCREEN = (16, 17, 152, 112)          # screen rectangle inside desk.cpl's monitor bitmap (184 x 170)


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Monitor(Gtk.DrawingArea):
    """desk.cpl's monitor bitmap; draw_screen(cr, x, y, w, h) fills the screen."""

    def __init__(self, draw_screen=None, bitmap='monitor'):
        super().__init__()
        self.draw_screen, self.bitmap = draw_screen, bitmap
        self.connect('draw', self.draw)

    def origin(self):
        mw, mh = logical_size(self.bitmap)
        return (self.get_allocated_width() - mw) // 2, (self.get_allocated_height() - mh) // 2

    def draw(self, w, cr):
        x0, y0 = self.origin()
        paint(cr, self.bitmap, x0, y0)
        if self.draw_screen:
            sx, sy, sw, sh = SCREEN
            cr.save()
            cr.rectangle(x0 + sx, y0 + sy, sw, sh); cr.clip()
            self.draw_screen(cr, x0 + sx, y0 + sy, sw, sh)
            cr.restore()
        return True


# ----------------------------------------------------------------------------- wallpaper helpers
def desktop_keys():
    keys = [k for k in xfq_list('xfce4-desktop') if k.endswith('/last-image')]
    return keys or ['/backdrop/screen0/monitor%s/workspace0/last-image' % o['name'] for o in cpl.xrandr_outputs()] \
        or ['/backdrop/screen0/monitor0/workspace0/last-image']


def desktop_color(key):
    rgba = xfq('xfce4-desktop', key.replace('last-image', 'rgba1'), '')
    # xfconf-query prints "Value is an array with 4 items:" first: only take the decimals,
    # or that 4 becomes red = 1020 (pink Settings preview + ValueError in its mini desktop)
    nums = re.findall(r'\d*\.\d+', rgba)
    if len(nums) >= 3:
        return tuple(int(float(x) * 255) for x in nums[:3])
    return DESK_BLUE


# ----------------------------------------------------------------------------- screen savers
SAVER_DIRS = ['/usr/share/ment2k/screensavers'] + [d for d in os.environ.get('MENT2K_SAVER_DIRS', '').split(':') if d]


def screensavers():
    """Data-driven list: /usr/share/ment2k/screensavers/*.desktop (from the screensavers/ workstream).
    Keys: Name (Win2K name), Exec (xscreensaver-compatible hack, gets -window-id / -root),
    X-Ment2k-Theme (xfce4-screensaver theme id, default screensavers-<basename>),
    X-Ment2k-Configure (command for Settings...), NoDisplay."""
    out = []
    for d in SAVER_DIRS + [os.path.join(os.environ.get('MENT2K_CPL2_SHARE', ''), 'test-screensavers')]:
        for f in sorted(glob.glob(os.path.join(d, '*.desktop'))):
            kv = {}
            sect = False
            for line in read(f).splitlines():
                if line.startswith('['):
                    sect = line.strip() == '[Desktop Entry]'
                elif sect and '=' in line:
                    k, v = line.split('=', 1)
                    kv.setdefault(k.strip(), v.strip())
            if kv.get('NoDisplay', 'false') == 'true' or not kv.get('Name'):
                continue
            base = kv.get('X-Ment2k-Id') or os.path.splitext(os.path.basename(f))[0]
            has_cfg = kv.get('X-Ment2k-HasSettings', 'true' if kv.get('X-Ment2k-Configure') else 'false') == 'true'
            out.append({'id': base, 'name': kv['Name'], 'exec': kv.get('Exec', ''),
                        'theme': kv.get('X-Ment2k-Theme', 'screensavers-ment2k-' + base),
                        'configure': kv.get('X-Ment2k-Configure', '') if has_cfg else '',
                        'preview': kv.get('X-Ment2k-Preview', ''), 'fullscreen': kv.get('X-Ment2k-Fullscreen', '')})
    seen, uniq = set(), []
    for s in sorted(out, key=lambda s: s['name'].lower()):
        if s['name'] not in seen:
            seen.add(s['name']); uniq.append(s)
    return uniq


def saver_query():
    """Current settings from screensavers/: Saver=<id|none> Wait=<min> Password=<on|off>."""
    mock = os.environ.get('MENT2K_SAVER_QUERY_MOCK')
    out = mock.replace(';', '\n') if mock is not None else run(['ment2k-screensaver-apply', '--query'], 5)
    return dict(l.split('=', 1) for l in out.splitlines() if '=' in l)


def gsettings_get(schema, key, default=''):
    v = run(['gsettings', 'get', schema, key], 3).strip()
    return v if v else default


# ----------------------------------------------------------------------------- Appearance preview
def load_schemes():
    try:
        with open(os.path.join(SHARE, 'schemes.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


class LookPreview(Gtk.DrawingArea):
    """desk.cpl LookPreview: Inactive Window, Active Window (menu Normal/Disabled/Selected, Window Text,
    scroll bar) and Message Box, painted with the selected scheme's colours and metrics."""

    def __init__(self):
        super().__init__()
        self.scheme = None
        self.connect('draw', self.draw)

    def c(self, name):
        return hexrgb(self.scheme['colors'][name]) if self.scheme else FACE

    def font(self, lf, bold=None):
        fd = Pango.FontDescription()
        fd.set_family(lf.get('face') or 'Tahoma')
        h = abs(lf.get('height', -11)) or 11
        fd.set_absolute_size(h * Pango.SCALE)
        fd.set_weight(Pango.Weight.BOLD if (bold if bold is not None else lf.get('weight', 400) >= 700) else Pango.Weight.NORMAL)
        return fd

    def text(self, cr, s, x, y, col, fd, w=None, center=False):
        lay = self.create_pango_layout(s)
        lay.set_font_description(fd)
        tw, th = lay.get_pixel_size()
        if center and w:
            x += (w - tw) // 2
        rgb(cr, col)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        return tw, th

    def frame(self, cr, x, y, w, h, active):
        """Win2K window frame: raised 2-px edge + border-width face, then caption."""
        b = self.scheme.get('border', 1) if self.scheme else 1
        fill(cr, x, y, w, h, self.c('ActiveBorder' if active else 'InactiveBorder'))
        light, hi, sh, dk = self.c('ButtonLight'), self.c('ButtonHilight'), self.c('ButtonShadow'), self.c('ButtonDkShadow')
        for i, (tl, br) in enumerate(((light, dk), (hi, sh))):
            fill(cr, x + i, y + i, w - 2 * i, 1, tl); fill(cr, x + i, y + i, 1, h - 2 * i, tl)
            fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, br); fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, br)
        return 2 + b + 1          # inner offset (edge + border + 1 px padding like Win2K)

    def caption(self, cr, x, y, w, title, active, buttons=3):
        ch = (self.scheme.get('caption_h', 18) if self.scheme else 18)
        c1 = self.c('ActiveTitle' if active else 'InactiveTitle')
        c2 = self.c('GradientActiveTitle' if active else 'GradientInactiveTitle')
        hh = ch - 1
        for i in range(w):                                   # horizontal gradient (Win2K captions)
            t = i / float(max(1, w - 1))
            fill(cr, x + i, y, 1, hh, tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3)))
        fd = self.font(self.scheme['caption_font'] if self.scheme else {}, bold=True)
        lay = self.create_pango_layout(title); lay.set_font_description(fd)
        tw, th = lay.get_pixel_size()
        self.text(cr, title, x + 2, y + (hh - th) // 2, self.c('TitleText' if active else 'InactiveTitleText'), fd)
        bw, bh = ch - 2, ch - 4
        bx = x + w - 2 - bw
        kinds = ['close', 'max', 'min'][:buttons]
        for i, k in enumerate(kinds):
            self.capbutton(cr, bx, y + 2, bw, bh, k)
            bx -= bw + (2 if i == 0 else 0)
        return hh

    def capbutton(self, cr, x, y, w, h, kind):
        fill(cr, x, y, w, h, self.c('ButtonFace'))
        light, hi, sh, dk = self.c('ButtonLight'), self.c('ButtonHilight'), self.c('ButtonShadow'), self.c('ButtonDkShadow')
        for i, (tl, br) in enumerate(((hi, dk), (light, sh))):
            fill(cr, x + i, y + i, w - 2 * i, 1, tl); fill(cr, x + i, y + i, 1, h - 2 * i, tl)
            fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, br); fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, br)
        col = self.c('ButtonText')
        cx, cy = x + (w - 8) // 2, y + (h - 7) // 2
        if kind == 'close':
            for i in range(6):
                fill(cr, cx + 1 + i, cy + i, 2, 1, col); fill(cr, cx + 6 - i, cy + i, 2, 1, col)
            fill(cr, cx + 1, cy + 6, 2, 1, col); fill(cr, cx + 6, cy + 6, 2, 1, col)
        elif kind == 'max':
            rgb(cr, col); cr.set_line_width(1)
            cr.rectangle(cx + 0.5, cy - 0.5, 8, 7.5 + 0.5); cr.stroke()
            fill(cr, cx, cy - 1, 9, 2, col)
        else:
            fill(cr, cx + 1, cy + 5, 6, 2, col)

    def draw(self, w, cr):
        no_aa(cr)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        if not self.scheme:
            return True
        fill(cr, 0, 0, W, H, self.c('Background'))
        cr.save(); cr.rectangle(2, 2, W - 4, H - 4); cr.clip()
        msgfd = self.font(self.scheme['message_font'])
        menufd = self.font(self.scheme['menu_font'])
        # inactive window
        x, y, ww, hh = 10, 12, 317, 150
        o = self.frame(cr, x, y, ww, hh, False)
        self.caption(cr, x + o - 1, y + o - 1, ww - 2 * o + 2, S('desk', 1451, 'Inactive Window'), False)
        # active window
        x, y, ww, hh = 15, 35, 334, 131
        o = self.frame(cr, x, y, ww, hh, True)
        ch = self.caption(cr, x + o - 1, y + o - 1, ww - 2 * o + 2, S('desk', 1450, 'Active Window'), True)
        my = y + o - 1 + ch + 1
        mh = self.scheme.get('menu_h', 18)
        fill(cr, x + o - 1, my, ww - 2 * o + 2, mh, self.c('Menu'))
        mx = x + o + 5
        tw, th = self.text(cr, S('desk', 1454, 'Normal'), mx, my + (mh - 13) // 2, self.c('MenuText'), menufd)
        mx += tw + 12
        dis = S('desk', 1455, 'Disabled')
        self.text(cr, dis, mx + 1, my + (mh - 13) // 2 + 1, self.c('ButtonHilight'), menufd)
        tw, th = self.text(cr, dis, mx, my + (mh - 13) // 2, self.c('GrayText'), menufd)
        mx += tw + 12
        sel = S('desk', 1456, 'Selected')
        lay = self.create_pango_layout(sel); lay.set_font_description(menufd)
        sw_, _ = lay.get_pixel_size()
        edge(cr, mx - 6, my + 1, sw_ + 12, mh - 1, 'thin')
        self.text(cr, sel, mx, my + (mh - 13) // 2, self.c('MenuText'), menufd)
        # client area: sunken edge, white, scroll bar
        cy0 = my + mh + 1
        cx0, cw, chh = x + o - 1, ww - 2 * o + 2, y + hh - o - (my + mh)
        fill(cr, cx0, cy0, cw, chh, self.c('Window'))
        edge(cr, cx0, cy0, cw, chh, 'sunken')
        wfd = self.font(self.scheme['message_font'], bold=True)
        self.text(cr, S('desk', 1460, 'Window Text'), cx0 + 4, cy0 + 4, self.c('WindowText'), wfd)
        sbw = self.scheme.get('scroll', 16)
        sbx = cx0 + cw - 2 - sbw
        fill(cr, sbx, cy0 + 2, sbw, chh - 4, self.c('Scrollbar'))
        for yy, up in ((cy0 + 2, True), (cy0 + chh - 2 - sbw, False)):
            self.capbutton(cr, sbx, yy, sbw, sbw, 'none')
            col = self.c('ButtonText'); ax, ay = sbx + sbw // 2, yy + sbw // 2
            for i in range(4):
                if up:
                    fill(cr, ax - i, ay - 2 + i, 2 * i + 1, 1, col)
                else:
                    fill(cr, ax - i, ay + 1 - i, 2 * i + 1, 1, col)
        # message box
        x, y, ww, hh = 23, 119, 207, 62
        o = self.frame(cr, x, y, ww, hh, True)
        ch = self.caption(cr, x + o - 1, y + o - 1, ww - 2 * o + 2, S('desk', 1457, 'Message Box'), True, buttons=1)
        ty = y + o - 1 + ch + 3
        self.text(cr, S('desk', 1461, 'Message Text'), x + o + 3, ty, self.c('WindowText'), msgfd)
        bx, by, bw, bh = x + 70, y + hh - 4 - 23, 71, 23
        fill(cr, bx, by, bw, bh, self.c('ButtonFace'))
        self.capbutton(cr, bx, by, bw, bh, 'none')
        self.text(cr, S('desk', 1458, 'OK'), bx, by + 5, self.c('ButtonText'), msgfd, w=bw, center=True)
        cr.restore()
        edge(cr, 0, 0, W, H, 'sunken')
        return True


class ColorButton(Gtk.Button):
    """Win2K colour picker button: swatch + drop arrow; opens the colour chooser."""

    def __init__(self, on_pick):
        super().__init__()
        self.color, self.on_pick = (0, 0, 0), on_pick
        self.connect_after('draw', self.draw_face)
        self.get_style_context().add_class('ment2k-button')
        self.connect('clicked', self.pick)

    def set_color(self, c):
        self.color = c
        self.queue_draw()

    def draw_face(self, w, cr):
        W, H = w.get_allocated_width() - 9, w.get_allocated_height() - 8
        cr.translate(5, 4)
        if self.get_sensitive():
            fill(cr, 0, 1, W - 10, H - 2, (0, 0, 0))
            fill(cr, 1, 2, W - 12, H - 4, self.color)
        ax, ay = W - 7, H // 2 - 1
        col = (0, 0, 0) if self.get_sensitive() else (128, 128, 128)
        for i in range(3):
            fill(cr, ax + i, ay + i, 5 - 2 * i, 1, col)
        return False

    def pick(self, *_):
        c = choose_color(self.get_toplevel(), self.color)
        if c is not None:
            self.set_color(c)
            self.on_pick(self.color)


def choose_color(parent, color):
    """The common Color dialog (accessories2/, comdlg32 CHOOSECOLOR), else GTK's own. 0-255 tuples; None = cancelled."""
    try:
        if '/usr/lib/ment2k-accessories' not in sys.path:
            sys.path.append('/usr/lib/ment2k-accessories')
        from w2k.colordlg import ColorDialog
        d = ColorDialog(parent, [v / 255.0 for v in color])
    except Exception as e:
        print('Color dialog: %s' % e, file=sys.stderr)
        d = None
    if d is not None:
        c = d.run()
        return None if c is None else tuple(int(round(v * 255)) for v in c)
    d = Gtk.ColorChooserDialog(title='Color', transient_for=parent)
    rgba = Gdk.RGBA(); rgba.red, rgba.green, rgba.blue, rgba.alpha = [v / 255.0 for v in color] + [1.0]
    d.set_rgba(rgba)
    c = d.get_rgba() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return None if c is None else (int(c.red * 255), int(c.green * 255), int(c.blue * 255))


ITEMS = [  # Appearance "Item" list: (string id, colour key, colour 2 key, size key, has font)
    (1401, 'Background', None, None, False), (1410, 'ButtonFace', None, None, False),
    (1404, 'ActiveTitle', 'GradientActiveTitle', 'caption_h', True), (1405, 'ActiveBorder', None, 'border', False),
    (1417, 'AppWorkspace', None, None, False), (1413, None, None, 'caption_h', False),
    (1423, None, None, None, True), (1420, None, None, None, False), (1421, None, None, None, False),
    (1402, 'InactiveTitle', 'GradientInactiveTitle', 'caption_h', True), (1403, 'InactiveBorder', None, 'border', False),
    (1406, 'Menu', None, 'menu_h', True), (1415, None, None, None, True), (1411, None, None, 'smcaption_h', True),
    (1409, None, None, 'scroll', False), (1407, 'Hilight', None, None, True), (1422, 'InfoWindow', None, None, True),
    (1408, 'Window', None, None, False),
]


class DisplayProperties(Sheet):
    def __init__(self, tab=None):
        super().__init__('Display Properties', 'preferences-desktop-display', apply_cb=self.save)
        self.bg_keys = desktop_keys()
        self.bgcolor = desktop_color(self.bg_keys[0])
        self.pix_cache = {}
        self.saver_proc = None
        self.build_background()
        self.build_screensaver()
        self.build_appearance()
        self.build_web()
        self.build_effects()
        self.build_settings()
        fit_sheet(self)

        self.connect('destroy', lambda *_: self.stop_preview())
        self.show_all()
        pick_tab(self, tab)
        GLib.idle_add(w2kdlg.debug_overflow, self)

    # ------------------------------------------------------------------ Background (shell32 29952)
    def build_background(self):
        p = self.bg = DlgPage('shell32', '29952', custom={30053: lambda c: Monitor(self.draw_wallpaper)})
        add_page(self, p)
        tv = p.w[30048]
        store = tv.get_model()
        cur = xfq('xfce4-desktop', self.bg_keys[0], '')
        style = xfq('xfce4-desktop', self.bg_keys[0].replace('last-image', 'image-style'), '0')
        store.append(['action-unavailable', S('shell32', 30300, '(None)'), ''])
        sel = None
        for name, path in cpl.wallpapers():
            it = store.append(['image-x-generic', name, path])
            if path == cur and style != '0':
                sel = it
        if cur and not sel and style != '0' and os.path.exists(cur):
            sel = store.append(['image-x-generic', os.path.splitext(os.path.basename(cur))[0], cur])
        tv.get_selection().select_iter(sel or store.get_iter_first())
        p.combo(30051, [('1', S('shell32', 30236, 'Center')), ('2', S('shell32', 30237, 'Tile')),
                        ('3', S('shell32', 30238, 'Stretch'))], style if style in ('1', '2', '3') else '1')
        p.click(30049, self.browse)
        p.click(30050, lambda: message(self, 'Patterns are drawn by the desktop background colour on this computer.',
                                       title='Pattern'))
        tv.get_selection().connect('changed', self.on_wall)
        p.w[30051].connect('changed', self.on_wall)
        self.on_wall(initial=True)
        GLib.idle_add(tv.grab_focus)

    def wall_path(self):
        m, it = self.bg.w[30048].get_selection().get_selected()
        return m[it][2] if it else ''

    def draw_wallpaper(self, cr, x, y, w, h):
        fill(cr, x, y, w, h, self.bgcolor)
        path = self.wall_path() if hasattr(self, 'bg') else ''
        if not path:
            return
        try:
            pb = self.pix_cache.get(path) or GdkPixbuf.Pixbuf.new_from_file(path)
        except GLib.Error:
            return
        self.pix_cache[path] = pb
        scr = Gdk.Screen.get_default()
        sw = max(1, scr.get_width())
        k = w / float(sw)
        style = self.bg.w[30051].get_active_id() or '1'
        sf = scale_factor()
        if style == '3':
            s = pb.scale_simple(w * sf, h * sf, GdkPixbuf.InterpType.BILINEAR)
            surf = Gdk.cairo_surface_create_from_pixbuf(s, sf, None)
            cr.set_source_surface(surf, x, y); cr.paint()
            return
        pw, ph = max(1, int(pb.get_width() * k)), max(1, int(pb.get_height() * k))
        s = pb.scale_simple(pw * sf, ph * sf, GdkPixbuf.InterpType.BILINEAR)
        surf = Gdk.cairo_surface_create_from_pixbuf(s, sf, None)
        if style == '2':
            for yy in range(y, y + h, ph):
                for xx in range(x, x + w, pw):
                    cr.set_source_surface(surf, xx, yy); cr.paint()
        else:
            cr.set_source_surface(surf, x + (w - pw) // 2, y + (h - ph) // 2); cr.paint()

    def on_wall(self, *_, initial=False):
        has = bool(self.wall_path())
        self.bg.sensitive(30051, has); self.bg.sensitive(30055, has)
        self.bg.sensitive(30050, not has)
        self.bg.w[30053].queue_draw()
        if not initial:
            self.changed()

    def browse(self):
        d = Gtk.FileChooserDialog(title='Browse', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter(); f.set_name('Background Files'); f.add_pixbuf_formats(); d.add_filter(f)
        if d.run() == Gtk.ResponseType.ACCEPT:
            path = d.get_filename()
            st = self.bg.w[30048].get_model()
            it = st.append(['image-x-generic', os.path.splitext(os.path.basename(path))[0], path])
            self.bg.w[30048].get_selection().select_iter(it)
        d.destroy()

    # ------------------------------------------------------------------ Screen Saver (desk 150)
    def build_screensaver(self):
        self.savers = screensavers()
        p = self.ss = DlgPage('desk', '150', custom={1002: lambda c: self.make_saver_preview(),
                                                     1005: lambda c: self.bitmap_widget('energystar')})
        add_page(self, p)
        q = saver_query()
        cur = q.get('Saver', 'none')
        if cur not in [sv['id'] for sv in self.savers]:
            cur = '(None)'
        items = [('(None)', S('desk', 1100, '(None)'))] + [(s['id'], s['name']) for s in self.savers]
        p.combo(1000, items, cur)
        try:
            delay = int(q.get('Wait', '15'))
        except ValueError:
            delay = 15
        p.text(1006, str(delay))
        p.updown(1007, 1006, 1, 60, cb=lambda v: self.changed())
        p.check(1020, q.get('Password') == 'on')
        p.click(1003, self.saver_settings)
        p.click(1004, self.saver_fullscreen)
        p.click(1014, lambda: dry_spawn(['ment2k-cpl2', 'power']))
        p.w[1000].connect('changed', lambda *_: self.on_saver())
        p.w[1006].connect('changed', lambda *_: self.changed())
        p.w[1020].connect('toggled', lambda *_: self.changed())
        self.on_saver(initial=True)

    def colorbar(self):
        """desk.cpl colour sample (stretched into its sunken static, like SS_BITMAP|SS_CENTERIMAGE off)."""
        da = Gtk.DrawingArea()

        def draw(w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height()
            mw, mh = logical_size('colorbar-32')
            cr.save(); cr.scale(W / float(mw or 1), H / float(mh or 1)); paint(cr, 'colorbar-32', 0, 0); cr.restore()
            return True
        da.connect('draw', draw)
        return da

    def bitmap_widget(self, name):
        da = Gtk.DrawingArea()
        da.connect('draw', lambda w, cr: paint(cr, name, 0, 0) or True)
        return da

    def make_saver_preview(self):
        fx = Gtk.Fixed()
        self.ss_monitor = Monitor(self.draw_saver_screen)
        self.ss_monitor.set_size_request(188, 174)
        fx.put(self.ss_monitor, 0, 0)
        self.ss_socket = Gtk.DrawingArea()          # native child window the hack draws into (-window-id)
        self.ss_socket.set_has_window(True) if hasattr(self.ss_socket, 'set_has_window') else None
        self.ss_socket.set_size_request(SCREEN[2], SCREEN[3])
        self.ss_socket.set_no_show_all(True)
        fx.put(self.ss_socket, 2 + SCREEN[0], 2 + SCREEN[1])
        return fx

    def draw_saver_screen(self, cr, x, y, w, h):
        fill(cr, x, y, w, h, self.bgcolor if self.saver() is None else (0, 0, 0))

    def saver(self):
        sid = self.ss.w[1000].get_active_id()
        return next((s for s in self.savers if s['id'] == sid), None)

    def on_saver(self, initial=False):
        s = self.saver()
        p = self.ss
        p.sensitive(1003, bool(s and s['configure']))
        p.sensitive(1004, s is not None)
        for cid in (1020, 1016, 1006, 1007, 1022):
            p.sensitive(cid, s is not None)
        self.ss_monitor.queue_draw()
        GLib.idle_add(self.start_preview)
        if not initial:
            self.changed()

    def hack_argv(self, s, extra):
        argv = shlex.split(re.sub(r'%[a-zA-Z]', '', s['exec']))
        return argv + extra if argv else []

    def start_preview(self):
        self.stop_preview()
        s = self.saver()
        if not s or not s['exec'] or self.notebook.get_current_page() != 1 and False:
            self.ss_socket.hide()
            return False
        try:
            gi_x11 = __import__('gi.repository.GdkX11', fromlist=['GdkX11'])
            self.ss_socket.show()
            win = self.ss_socket.get_window()
            if win is None:
                return False
            xid = win.get_xid()
            argv = shlex.split(s['preview'].replace('%w', '0x%x' % xid)) if s['preview'] else \
                self.hack_argv(s, ['-window-id', '0x%x' % xid])
            self.saver_proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (ImportError, OSError, AttributeError):
            self.ss_socket.hide()
        return False

    def stop_preview(self):
        if self.saver_proc and self.saver_proc.poll() is None:
            self.saver_proc.terminate()
        self.saver_proc = None

    def saver_settings(self):
        s = self.saver()
        if s and s['configure']:
            dry_spawn(shlex.split(s['configure']))

    def saver_fullscreen(self):
        """Preview: full-screen window the hack draws into; any key or mouse move ends it."""
        s = self.saver()
        if not s:
            return
        self.stop_preview()
        if s['fullscreen']:                         # the saver's own /s mode (ends on input itself)
            try:
                subprocess.Popen(shlex.split(s['fullscreen'])).wait()
            except OSError:
                pass
            GLib.idle_add(self.start_preview)
            return
        w = Gtk.Window(type=Gtk.WindowType.POPUP)
        w.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0, 0, 0, 1))
        scr = Gdk.Screen.get_default()
        w.set_default_size(scr.get_width(), scr.get_height()); w.move(0, 0)
        w.show_all()
        proc = None
        try:
            __import__('gi.repository.GdkX11', fromlist=['GdkX11'])
            proc = subprocess.Popen(self.hack_argv(s, ['-window-id', '0x%x' % w.get_window().get_xid()]),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (ImportError, OSError):
            pass
        start = [None]

        def done(*_):
            if proc and proc.poll() is None:
                proc.terminate()
            w.destroy()
            GLib.idle_add(self.start_preview)
            return True

        def motion(_w, ev):
            if start[0] is None:
                start[0] = (ev.x_root, ev.y_root)
            elif abs(ev.x_root - start[0][0]) + abs(ev.y_root - start[0][1]) > 8:
                done()
            return True
        w.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        w.connect('motion-notify-event', motion)
        w.connect('button-press-event', done)
        w.connect('key-press-event', done)
        GLib.timeout_add(500, lambda: (Gdk.Seat.grab(Gdk.Display.get_default().get_default_seat(), w.get_window(),
                                                      Gdk.SeatCapabilities.ALL, True, None, None, None) and False))

    # ------------------------------------------------------------------ Appearance (desk 152)
    def build_appearance(self):
        # the theme has one set of colours; the text sizes of Windows Standard are real. Other schemes would change nothing.
        self.schemes = [s for s in load_schemes() if s['name'].startswith('Windows Standard')]
        p = self.ap = DlgPage('desk', '152', custom={
            1470: lambda c: LookPreview(),
            1412: lambda c: ColorButton(lambda col: self.set_item_color(0, col)),
            1600: lambda c: ColorButton(lambda col: self.set_item_color(1, col)),
            1413: lambda c: ColorButton(lambda col: None),
        })
        add_page(self, p)
        size = xfq('xsettings', '/Gtk/FontName', 'Tahoma 8').split()[-1]
        cur = self.scheme0 = 'Windows Standard' + {'10': ' (large)', '12': ' (extra large)'}.get(size, '')
        p.combo(1400, [(s['name'], s['name']) for s in self.schemes], cur)
        items = sorted(ITEMS, key=lambda it: S('desk', it[0]).lower())
        p.combo(1403, [(str(i[0]), S('desk', i[0])) for i in items], '1401')
        fonts = sorted({f.get_name() for f in self.get_pango_context().list_families() if not f.get_name().startswith('MENT2K ')}, key=str.lower)
        p.combo(1407, fonts)
        p.combo(1408, [str(v) for v in (6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24)])
        p.w[1400].connect('changed', lambda *_: self.on_scheme())
        p.w[1403].connect('changed', lambda *_: self.on_item())
        for cid in (1401, 1402):
            p.sensitive(cid, False)
        self.on_scheme(initial=True)

    def scheme(self):
        name = self.ap.w[1400].get_active_id()
        return next((s for s in self.schemes if s['name'] == name), None)

    def on_scheme(self, initial=False):
        s = self.scheme()
        self.ap.w[1470].scheme = json.loads(json.dumps(s)) if s else None
        if s:                                               # the desktop as it is now
            self.ap.w[1470].scheme['colors']['Background'] = '#%02x%02x%02x' % tuple(self.bgcolor)
        self.ap.w[1470].queue_draw()
        self.on_item()
        if not initial:
            self.changed()

    def item(self):
        k = self.ap.w[1403].get_active_id()
        return next((i for i in ITEMS if str(i[0]) == k), ITEMS[0])

    def on_item(self):
        p, sc = self.ap, self.ap.w[1470].scheme
        if not sc:
            return
        sid, ck, c2k, sk, hasfont = self.item()
        for cid in (1412, 1451):                    # the desktop's colour is the one an item can change
            p.sensitive(cid, ck == 'Background')
        for cid in (1600, 1455, 1404, 1411, 1450, 1407, 1408, 1413, 1409, 1410, 1452, 1454, 1453):
            p.sensitive(cid, False)
        if ck:
            p.w[1412].set_color(hexrgb(sc['colors'][ck]))
        if c2k:
            p.w[1600].set_color(hexrgb(sc['colors'][c2k]))
        p.text(1404, str(sc.get(sk, '')) if sk else '')
        if hasfont:
            lf = sc['caption_font'] if sid in (1404, 1402) else sc['menu_font'] if sid == 1406 else \
                sc['smcaption_font'] if sid == 1411 else sc['message_font'] if sid == 1415 else sc['icon_font']
            p.w[1407].get_child().set_text(lf['face'])
            p.w[1408].get_child().set_text(str(round(abs(lf['height']) * 72 / 96.0)))
            p.w[1413].set_color(hexrgb(sc['colors']['TitleText' if sid == 1404 else 'WindowText']))
        else:
            p.w[1407].get_child().set_text(''); p.w[1408].get_child().set_text('')

    def set_item_color(self, which, col):
        sc = self.ap.w[1470].scheme
        sid, ck, c2k, sk, hf = self.item()
        key = ck if which == 0 else c2k
        if sc and key:
            sc['colors'][key] = '#%02x%02x%02x' % col
            if key == 'Background':
                self.bgcolor = col
                self.bg.w[30053].queue_draw()
            self.ap.w[1470].queue_draw()
            self.changed()

    # ------------------------------------------------------------------ Web (shell32 29953)
    def build_web(self):
        p = self.web = DlgPage('shell32', '29953', custom={30069: lambda c: Monitor(lambda cr, x, y, w, h: fill(cr, x, y, w, h, self.bgcolor))})
        add_page(self, p)
        tv = p.w[30064]
        # the item list has check boxes: rebuild its columns (toggle + text)
        store = Gtk.ListStore(bool, str)
        tv.set_model(store)
        for col in tv.get_columns():
            tv.remove_column(col)
        tr = Gtk.CellRendererToggle(); tr.set_activatable(False)
        col = Gtk.TreeViewColumn(); col.pack_start(tr, False); col.add_attribute(tr, 'active', 0)
        tx = Gtk.CellRendererText(); col.pack_start(tx, True); col.add_attribute(tx, 'text', 1)
        tv.append_column(col)
        store.append([True, S('shell32', 30323, 'My Current Home Page')])
        p.check(30071, False)
        tv.get_style_context().add_class('ment2k-cpl2-disabled-list')     # Win2K: disabled list = face colour
        tv.set_can_focus(False)
        for cid in (30065, 30066, 30067, 30071):            # no web pages on this desktop
            p.sensitive(cid, False)

    # ------------------------------------------------------------------ Effects (plustab 2)
    def build_effects(self):
        p = self.fx = DlgPage('plustab', '2', custom={1005: lambda c: self.desktop_icons()})
        add_page(self, p)
        p.combo(1012, [('fade', S('plustab', 28, 'Fade effect')), ('scroll', S('plustab', 29, 'Scroll effect'))],
                'scroll' if menu_effect() == 'scroll' else 'fade')
        self.fx0 = {
            1006: menu_effect() != 'none',
            1007: xint('xsettings', '/Xft/Antialias', -1) != 0,         # -1: smooth from 17 px up, as Windows 2000
            1010: xint('xfce4-desktop', '/desktop-icons/icon-size', 32) >= 48,
            1002: True,
            1008: gsettings_get('org.mate.Marco.general', 'reduced-resources', 'false') != 'true',
            1011: True,
        }
        for cid, v in self.fx0.items():
            p.check(cid, v)
        # always all colors, the desktop icons are the icon theme's, and GTK always hides the underlined letters
        # until Alt is pressed
        for cid in (1002, 1004, 1009, 1011):
            p.sensitive(cid, False)
        self.fxkind0 = p.w[1012].get_active_id()
        p.sensitive(1012, p.check(1006))
        p.w[1006].connect('toggled', lambda b: p.sensitive(1012, b.get_active()))
        p.watch(self.changed, ids=(1006, 1012, 1007, 1010, 1008))

    def desktop_icons(self):
        store = Gtk.ListStore(GdkPixbuf.Pixbuf, str)
        iv = Gtk.IconView(model=store)
        iv.set_pixbuf_column(0); iv.set_text_column(1)
        iv.set_item_orientation(Gtk.Orientation.VERTICAL)
        iv.set_columns(10); iv.set_item_width(68); iv.set_spacing(0); iv.set_row_spacing(0); iv.set_margin(2)
        iv.set_column_spacing(0); iv.set_item_padding(2)
        theme = Gtk.IconTheme.get_default()
        for name, ic in (('My Computer', 'computer'), ('My Documents', 'folder-documents'),
                         ('My Network Places', 'network-workgroup'), ('Recycle Bin (full)', 'user-trash-full'),
                         ('Recycle Bin (empty)', 'user-trash')):
            try:
                pb = theme.load_icon(ic, 32, 0)
            except GLib.Error:
                pb = None
            store.append([pb, name])
        iv.select_path(Gtk.TreePath.new_first())
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.NEVER)
        sw.get_style_context().add_class('ment2k-sunken')
        iv.get_style_context().add_class('ment2k-white')
        sw.add(iv)
        return sw

    # ------------------------------------------------------------------ Settings (desk 157)
    def build_settings(self):
        p = self.st = DlgPage('desk', '157', custom={1812: lambda c: Monitor(self.draw_settings_screen),
                                                     1813: lambda c: self.colorbar()},
                              skip=(1819, 1801, 1800))
        add_page(self, p, 'Settings')
        self.outs = cpl.xrandr_outputs()
        out = self.outs[0] if self.outs else None
        mon = (cpl.edid_name_for(out['name']) if out else '') or S('desk', 105, '(Default Monitor)')
        p.text(1811, '%s on %s' % (mon, cpl.gpu_name() or 'Standard VGA Graphics Adapter'))
        p.combo(1807, [('32', S('desk', 3053, 'True Color (32 bit)'))], '32')
        self.modes = sorted(out['modes']) if out and out['modes'] else [(800, 600)]
        self.mode0 = out['cur'] if out and out['cur'] in self.modes else self.modes[-1]
        sc = p.w[1808]
        sc.set_range(0, max(1, len(self.modes) - 1))
        sc.get_adjustment().configure(self.modes.index(self.mode0), 0, max(1, len(self.modes) - 1), 1, 1, 0)
        sc.connect('value-changed', lambda *_: self.on_res())
        p.click(1802, lambda: adapter.Advanced(self, out['name'] if out else '', self.mode_changed))
        p.click(1821, lambda: dry_spawn(['ment2k-help']) if GLib.find_program_in_path('ment2k-help') else None)
        self.on_res(initial=True)

    def mode_changed(self, wh):
        """The Advanced pages changed the mode."""
        self.mode0 = wh
        if wh in self.modes:
            self.st.w[1808].set_value(self.modes.index(wh))

    def draw_settings_screen(self, cr, x, y, w, h):
        """desk.cpl's miniature desktop, with the teal recoloured to the desktop colour."""
        fill(cr, x, y, w, h, self.bgcolor)
        s = getattr(self, '_mini', None)
        if s is None or getattr(self, '_mini_col', None) != self.bgcolor:
            pb = pixbuf('monitor', sf=scale_factor())
            data = bytearray(pb.get_pixels())
            n = pb.get_n_channels()
            r, g, b = self.bgcolor
            for i in range(0, len(data) - n + 1, n):
                if data[i] == 0 and data[i + 1] == 128 and data[i + 2] == 128:
                    data[i], data[i + 1], data[i + 2] = r, g, b
            pb2 = GdkPixbuf.Pixbuf.new_from_data(bytes(data), pb.get_colorspace(), pb.get_has_alpha(), 8,
                                                 pb.get_width(), pb.get_height(), pb.get_rowstride())
            self._mini = s = Gdk.cairo_surface_create_from_pixbuf(pb2, scale_factor(), None)
            self._mini_col = self.bgcolor
        cr.set_source_surface(s, x - SCREEN[0], y - SCREEN[1])
        cr.paint()

    def mode(self):
        return self.modes[min(int(round(self.st.w[1808].get_value())), len(self.modes) - 1)]

    def on_res(self, initial=False):
        w, h = self.mode()
        self.st.text(1814, S('desk', 3054, '%d by %d pixels') % (w, h))
        if not initial:
            self.changed()

    # ------------------------------------------------------------------ apply
    def save(self):
        # Background
        path = self.wall_path()
        style = self.bg.w[30051].get_active_id() or '1'
        for k in self.bg_keys:
            if path:
                xset('xfce4-desktop', k, 'string', path)
            xset('xfce4-desktop', k.replace('last-image', 'image-style'), 'int', style if path else 0)
            r, g, b = self.bgcolor
            xset('xfce4-desktop', k.replace('last-image', 'rgba1'), 'double',
                 ['%.6f' % (r / 255.0), '%.6f' % (g / 255.0), '%.6f' % (b / 255.0), '1.000000'])
        # Screen saver (xfce4-screensaver)
        s = self.saver()
        try:
            delay = max(1, min(600, int(self.ss.text(1006) or 15)))
        except ValueError:
            delay = 15
        # screensavers/ owns the backend (xfce4-screensaver runs the saver; its own lock stays off,
        # "Password protected" goes to light-locker via ment2k-screensaver-lockd)
        act(['ment2k-screensaver-apply', '--saver', s['id'] if s else 'none', '--wait', str(delay),
             '--password', 'on' if (s and self.ss.check(1020)) else 'off'])
        # Appearance: the text size of the Windows Standard schemes
        sc = self.scheme()
        if sc and sc['name'] != self.scheme0:
            self.scheme0 = sc['name']
            xset('xsettings', '/Gtk/FontName', 'string', 'Tahoma %d' % (12 if 'extra' in sc['name'] else 10 if 'large' in sc['name'] else 8))
        # Effects
        p = self.fx
        new = {cid: p.check(cid) for cid in self.fx0}
        kind = p.w[1012].get_active_id()
        if new[1006] != self.fx0[1006] or kind != self.fxkind0:
            set_menu_effect(kind if new[1006] else 'none')
            self.fxkind0 = kind
        if new[1006] != self.fx0[1006]:
            act(['gsettings', 'set', 'org.mate.interface', 'enable-animations', 'true' if new[1006] else 'false'])
        if new[1007] != self.fx0[1007]:
            xset('xsettings', '/Xft/Antialias', 'int', -1 if new[1007] else 0)
        if new[1010] != self.fx0[1010]:
            xset('xfce4-desktop', '/desktop-icons/icon-size', 'uint', 48 if new[1010] else 32)
        if new[1008] != self.fx0[1008]:
            act(['gsettings', 'set', 'org.mate.Marco.general', 'reduced-resources', 'false' if new[1008] else 'true'])

        self.fx0 = new
        # Screen area
        if self.outs and self.mode() != self.mode0:
            out, new_m, old = self.outs[0], self.mode(), self.mode0
            act(['xrandr', '--output', out['name'], '--mode', '%dx%d' % new_m])
            if adapter.confirm(self):
                self.mode0 = new_m
                adapter.keep_mode(out['name'])              # xrandr alone lasts until the log off
            else:
                act(['xrandr', '--output', out['name'], '--mode', '%dx%d' % old])
                self.st.w[1808].set_value(self.modes.index(old))
