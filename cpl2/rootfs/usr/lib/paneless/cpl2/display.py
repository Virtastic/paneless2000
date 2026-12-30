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

from cplbase import (Gtk, Gdk, GLib, GdkPixbuf, Pango, Sheet, hide_page, SHARE, DRY, act, run_live, xset, xbool, xint, xfq, xfq_list,
                     run, read, message, spawn, dry_spawn, paint, surface, pixbuf, logical_size, edge, fill, rgb,
                     no_aa, pick_tab, FACE, SHADOW, HILIGHT, TEXT, SELBG, log, cpl, win_icon, scale_factor)
import paneless_a11y as a11y
import adapter
import cues
import paneless_policy
import sixteen
import monitors
import patterns
import w2kdlg
import webitems
from w2kdlg import DlgPage, add_page, fit_sheet, S, white_box
from gi.repository import GObject, PangoCairo

DESK_BLUE = (58, 110, 165)
SCHEMER = os.environ.get('PANELESS_SCHEMER', '/usr/local/lib/paneless/schemes/apply')
SAVED = os.path.join(GLib.get_user_config_dir(), 'paneless', 'schemes')       # Save As...

# "Use transition effects for menus and tooltips" also switches the flying title bar of minimize, maximize and restore,
# as in Windows 2000 (plustab.dll: SPI_SETANIMATION together with the menu, list and tooltip settings)
MENU_EFFECT = os.path.join(GLib.get_user_config_dir(), 'paneless', 'menu-effect')     # read by libpaneless-effects.so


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

if os.environ.get('PANELESS_WALLPAPER_DIRS'):          # tests only
    cpl.WALLPAPER_DIRS = os.environ['PANELESS_WALLPAPER_DIRS'].split(':')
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
        return tuple(int(round(float(x) * 255)) for x in nums[:3])
    return DESK_BLUE


# ----------------------------------------------------------------------------- screen savers
SAVER_DIRS = ['/usr/share/paneless/screensavers'] + [d for d in os.environ.get('PANELESS_SAVER_DIRS', '').split(':') if d]


def screensavers():
    """Data-driven list: /usr/share/paneless/screensavers/*.desktop (from the screensavers/ workstream).
    Keys: Name (Win2K name), Exec (xscreensaver-compatible hack, gets -window-id / -root),
    X-Paneless-Theme (xfce4-screensaver theme id, default screensavers-<basename>),
    X-Paneless-Configure (command for Settings...), NoDisplay."""
    out = []
    for d in SAVER_DIRS + [os.path.join(os.environ.get('PANELESS_CPL2_SHARE', ''), 'test-screensavers')]:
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
            base = kv.get('X-Paneless-Id') or os.path.splitext(os.path.basename(f))[0]
            has_cfg = kv.get('X-Paneless-HasSettings', 'true' if kv.get('X-Paneless-Configure') else 'false') == 'true'
            out.append({'id': base, 'name': kv['Name'], 'exec': kv.get('Exec', ''),
                        'theme': kv.get('X-Paneless-Theme', 'screensavers-paneless-' + base),
                        'configure': kv.get('X-Paneless-Configure', '') if has_cfg else '',
                        'preview': kv.get('X-Paneless-Preview', ''), 'fullscreen': kv.get('X-Paneless-Fullscreen', '')})
    seen, uniq = set(), []
    for s in sorted(out, key=lambda s: s['name'].lower()):
        if s['name'] not in seen:
            seen.add(s['name']); uniq.append(s)
    return uniq


def saver_query():
    """Current settings from screensavers/: Saver=<id|none> Wait=<min> Password=<on|off>."""
    mock = os.environ.get('PANELESS_SAVER_QUERY_MOCK')
    out = mock.replace(';', '\n') if mock is not None else run(['paneless-screensaver-apply', '--query'], 5)
    return dict(l.split('=', 1) for l in out.splitlines() if '=' in l)


def gsettings_get(schema, key, default=''):
    v = run(['gsettings', 'get', schema, key], 3).strip()
    return v if v else default


# ----------------------------------------------------------------------------- Appearance preview
def delivered(name):
    """A scheme as Windows brought it, also when the user has taken it off the list."""
    try:
        with open(os.path.join(SHARE, 'schemes.json'), encoding='utf-8') as f:
            return next(s for s in json.load(f) if s['name'] == name)
    except (OSError, ValueError, StopIteration):
        return None


def standard_scheme():
    return delivered('Windows Standard') or {'name': '', 'colors': {}}


def load_schemes():
    """Windows' own schemes and the saved ones; a saved one takes the place of Windows' own of that name."""
    out = {}
    for path in [os.path.join(SHARE, 'schemes.json')] + sorted(glob.glob(os.path.join(SAVED, '*.json'))):
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        for s in d if isinstance(d, list) else [d]:
            if 'colors' in s:
                out[s['name']] = s
            else:
                out.pop(s['name'], None)                # one of Windows' own that the user deleted
    return sorted(out.values(), key=lambda s: s['name'].lower())


def saved_file(name):
    return os.path.join(SAVED, re.sub(r'[^\w -]', '_', name) + '.json')


def shade(h, light):
    """What Windows makes of a new colour of the 3D objects: the lit and the dark edge."""
    return '#%02x%02x%02x' % tuple(int(v + (255 - v) * .5) if light else int(v * 2 / 3) for v in hexrgb(h))


class DesktopIconCell(Gtk.CellRenderer):
    """One icon of the Effects page as the real list draws it: 75 px wide, the name in up to two lines,
    chosen = navy dots over the icon and a navy bar as wide as the name."""
    __gtype_name__ = 'PanelessDesktopIconCell'
    pixbuf = GObject.Property(type=GdkPixbuf.Pixbuf)
    label = GObject.Property(type=str, default='')

    def do_get_preferred_width(self, w):
        return 75, 75

    def do_get_preferred_height(self, w):
        return 68, 68

    def do_render(self, cr, widget, bg, cell, flags):
        x, y, on = bg.x, bg.y, bool(flags & Gtk.CellRendererState.SELECTED)
        if self.pixbuf is not None:
            Gdk.cairo_set_source_pixbuf(cr, self.pixbuf, x + 21, y + 2)
            cr.paint()
            if on:
                for j in range(32):
                    for i in range(j & 1, 32, 2):
                        cr.rectangle(x + 21 + i, y + 2 + j, 1, 1)
                Gdk.cairo_set_source_pixbuf(cr, self.pixbuf, x + 21, y + 2)
                shape = cr.get_source()
                cr.save(); cr.clip(); rgb(cr, SELBG); cr.mask(shape); cr.restore()
        lay = widget.create_pango_layout(self.label)
        lay.set_width(74 * Pango.SCALE); lay.set_wrap(Pango.WrapMode.WORD); lay.set_alignment(Pango.Alignment.CENTER)
        tw, th = lay.get_pixel_size()
        if on:
            fill(cr, x + (75 - tw) // 2 - 2, y + 38, tw + 4, th + 2, SELBG)
        rgb(cr, HILIGHT if on else TEXT)
        cr.move_to(x, y + 38)
        PangoCairo.show_layout(cr, lay)


class LookPreview(Gtk.DrawingArea):
    """desk.cpl LookPreview: Inactive Window, Active Window (menu Normal/Disabled/Selected, Window Text,
    scroll bar) and Message Box, painted with the selected scheme's colours and metrics."""

    def __init__(self):
        super().__init__()
        self.scheme, self.picked, self.parts = None, None, []
        self.connect('draw', self.draw)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('button-press-event', self.press)
        a11y.items(self, lambda: [a11y.item('%d-%d' % (n, k), 'list item', S('desk', k), x, y, w, h, 'p') for n, (x, y, w, h, k) in enumerate(self.parts)],
                   lambda key: self.picked and self.picked(int(key.split('-')[1])), 'panel', 'Preview')

    def press(self, _w, e):
        """A click on a part of the picture chooses it in the Item list."""
        if e.button == 1 and self.picked:
            self.picked(next((k for x, y, w, h, k in reversed(self.parts) if x <= e.x < x + w and y <= e.y < y + h), 1401))
        return True

    def c(self, name):
        return hexrgb(self.scheme['colors'][name]) if self.scheme else FACE

    def font(self, lf, bold=None):
        fd = Pango.FontDescription()
        fd.set_family(lf.get('face') or 'Tahoma')
        h = abs(lf.get('height', -11)) or 11
        fd.set_absolute_size(h * Pango.SCALE)
        fd.set_style(Pango.Style.ITALIC if lf.get('italic') else Pango.Style.NORMAL)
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

    def frame(self, cr, x, y, w, h, active, box=False):
        """Win2K window frame: raised 2-px edge + border-width face, then caption."""
        b = self.scheme.get('border', 1) if self.scheme else 1
        fill(cr, x, y, w, h, self.c('ButtonFace' if box else 'ActiveBorder' if active else 'InactiveBorder'))
        light, hi, sh, dk = self.c('ButtonLight'), self.c('ButtonHilight'), self.c('ButtonShadow'), self.c('ButtonDkShadow')
        for i, (tl, br) in enumerate(((light, dk), (hi, sh))):
            fill(cr, x + i, y + i, w - 2 * i, 1, tl); fill(cr, x + i, y + i, 1, h - 2 * i, tl)
            fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, br); fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, br)
        return 3 if box else 2 + b + 1          # inner offset (edge + border + 1 px padding like Win2K)

    def caption(self, cr, x, y, w, title, active, buttons=3):
        ch = (self.scheme.get('caption_h', 18) if self.scheme else 18)
        c1 = self.c('ActiveTitle' if active else 'InactiveTitle')
        c2 = self.c('GradientActiveTitle' if active else 'GradientInactiveTitle')
        hh = ch
        span = max(1, w - 4 - (ch - 2) * buttons - (2 if buttons > 1 else 0))      # as in real captions: ends 2 px before the first button
        for i in range(w):
            t = min(1.0, i / float(span))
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
        for i, (tl, br) in enumerate(((light, dk), (hi, sh)) if kind == 'scroll' else ((hi, dk), (light, sh))):
            fill(cr, x + i, y + i, w - 2 * i, 1, tl); fill(cr, x + i, y + i, 1, h - 2 * i, tl)
            fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, br); fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, br)
        col = self.c('ButtonText')
        cx, cy = x + (w - 8) // 2, y + (h - 7) // 2
        if kind == 'close':
            for i in range(7):
                k = min(i, 6 - i)
                fill(cr, cx + k, cy + i, 2, 1, col); fill(cr, cx + 6 - k, cy + i, 2, 1, col)
        elif kind == 'max':
            rgb(cr, col); cr.set_line_width(1)
            cr.rectangle(cx - 0.5, cy - 0.5, 8, 7.5 + 0.5); cr.stroke()
            fill(cr, cx - 1, cy - 1, 9, 2, col)
        elif kind == 'min':
            fill(cr, cx, cy + 6, 6, 2, col)

    def draw(self, w, cr):
        no_aa(cr)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        if not self.scheme:
            return True
        fill(cr, 0, 0, W, H, self.c('Background'))
        cr.save(); cr.rectangle(2, 2, W - 4, H - 4); cr.clip()
        msgfd = self.font(self.scheme['message_font'])
        menufd = self.font(self.scheme['menu_font'])
        at = self.parts = []                                        # (x, y, width, height, number in the Item list)
        # inactive window
        x, y, ww, hh = 10, 10, 317, 151                      # places measured in the real Display Properties
        o = self.frame(cr, x, y, ww, hh, False)
        ch = self.caption(cr, x + o, y + o, ww - 2 * o, S('desk', 1451, 'Inactive Window'), False)
        at += [(x, y, ww, hh, 1403), (x + o, y + o, ww - 2 * o, ch, 1402)]
        # active window
        x, y, ww, hh = 14, 33, 335, 133
        o = self.frame(cr, x, y, ww, hh, True)
        ch = self.caption(cr, x + o, y + o, ww - 2 * o, S('desk', 1450, 'Active Window'), True)
        my = y + o + ch + 1
        mh = self.scheme.get('menu_h', 18)
        at += [(x, y, ww, hh, 1405), (x + o, y + o, ww - 2 * o, ch, 1404), (x + o, my, ww - 2 * o, mh, 1406)]
        fill(cr, x + o, my, ww - 2 * o, mh, self.c('Menu'))
        mx = x + o + 6
        tw, th = self.text(cr, S('desk', 1454, 'Normal'), mx, my + (mh - 13) // 2 - 1, self.c('MenuText'), menufd)
        mx += tw + 12
        dis = S('desk', 1455, 'Disabled')
        self.text(cr, dis, mx + 1, my + (mh - 13) // 2, self.c('ButtonHilight'), menufd)
        tw, th = self.text(cr, dis, mx, my + (mh - 13) // 2 - 1, self.c('GrayText'), menufd)
        mx += tw + 12
        sel = S('desk', 1456, 'Selected')
        lay = self.create_pango_layout(sel); lay.set_font_description(menufd)
        sw_, _ = lay.get_pixel_size()
        edge(cr, mx - 6, my, sw_ + 12, mh - 1, 'thin')
        self.text(cr, sel, mx + 1, my + (mh - 13) // 2, self.c('MenuText'), menufd)
        at.append((mx - 6, my, sw_ + 12, mh - 1, 1407))
        # client area: sunken edge, white, scroll bar
        cy0 = my + mh
        cx0, cw, chh = x + o, ww - 2 * o, y + hh - o - (my + mh)
        fill(cr, cx0, cy0, cw, chh, self.c('Window'))
        edge(cr, cx0, cy0, cw, chh, 'sunken')
        wfd = self.font(self.scheme['message_font'], bold=True)
        self.text(cr, S('desk', 1460, 'Window Text'), cx0 + 4, cy0 + 4, self.c('WindowText'), wfd)
        sbw = self.scheme.get('scroll', 16)
        sbx = cx0 + cw - 2 - sbw
        fill(cr, sbx, cy0 + 2, sbw, chh - 4, self.c('Scrollbar'))
        at += [(cx0, cy0, cw, chh, 1408), (sbx, cy0 + 2, sbw, chh - 4, 1409)]
        for yy, up in ((cy0 + 2, True), (cy0 + chh - 2 - sbw, False)):
            self.capbutton(cr, sbx, yy, sbw, sbw, 'scroll')
            col = self.c('ButtonText'); ax, ay = sbx + sbw // 2 - 1, yy + sbw // 2
            for i in range(4):
                if up:
                    fill(cr, ax - i, ay - 2 + i, 2 * i + 1, 1, col)
                else:
                    fill(cr, ax - i, ay + 1 - i, 2 * i + 1, 1, col)
        # message box
        lay = self.create_pango_layout('OK')
        lay.set_font_description(msgfd)
        th = lay.get_pixel_size()[1]
        bh = max(23, th + 6)                                        # the box grows with its title and its text
        hh = 69 + max(0, self.scheme.get('caption_h', 18) - 18) + max(0, th - 13) + bh - 23
        x, y, ww = 22, min(118, H - 4 - hh), 213
        o = self.frame(cr, x, y, ww, hh, True, box=True)
        ch = self.caption(cr, x + o, y + o, ww - 2 * o, S('desk', 1457, 'Message Box'), True, buttons=1)
        ty = y + o + ch + 3
        self.text(cr, S('desk', 1461, 'Message Text'), x + o + 3, ty, self.c('WindowText'), msgfd)
        bx, by, bw = x + 70, y + hh - 7 - bh, 72
        at += [(x, y, ww, hh, 1415), (x + o, y + o, ww - 2 * o, ch, 1404), (bx, by, bw, bh, 1410)]
        fill(cr, bx, by, bw, bh, self.c('ButtonFace'))
        self.capbutton(cr, bx, by, bw, bh + 1, 'none')
        self.text(cr, S('desk', 1458, 'OK'), bx, by + (bh - th) // 2, self.c('ButtonText'), msgfd, w=bw, center=True)
        cr.restore()
        edge(cr, 0, 0, W, H, 'sunken')
        return True


class Palette(Gtk.Window):
    """What the colour button drops: the 20 system colours, and Other... for the Color dialog."""
    COLORS = ('ffffff', '000000', 'c0c0c0', '808080', 'ff0000', '800000', 'ffff00', '808000', '00ff00', '008000',
              '00ffff', '008080', '0000ff', '000080', 'ff00ff', '800080', 'c0dcc0', 'a6caf0', 'fffbf0', 'a0a0a4')
    CELL, PAD, OTHER = 18, 3, 23

    def __init__(self, button, done):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.done, self.now = done, tuple(button.color)
        self.rgb = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in self.COLORS]
        self.at = self.rgb.index(self.now) if self.now in self.rgb else -1       # 20 = Other...
        self.w, self.h = 4 * self.CELL + 2 * self.PAD, 5 * self.CELL + 2 * self.PAD + 6 + self.OTHER
        self.set_transient_for(button.get_toplevel())
        self.set_type_hint(Gdk.WindowTypeHint.COMBO)
        da = Gtk.DrawingArea()
        da.set_size_request(self.w, self.h)
        da.connect('draw', self.draw)
        self.add(da)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.release)
        self.connect('motion-notify-event', self.move)
        self.connect('key-press-event', self.key)
        self.connect('grab-broken-event', lambda *_: self.close_with(None))
        a = button.get_allocation()
        _, ox, oy = button.get_window().get_origin()
        x, y = ox + a.x, oy + a.y + a.height
        geo = button.get_display().get_monitor_at_window(button.get_window()).get_geometry()
        if y + self.h > geo.y + geo.height:
            y -= a.height + self.h
        self.move_to = (max(geo.x, min(x, geo.x + geo.width - self.w)), y)
        self.show_all()
        Gtk.Window.move(self, *self.move_to)
        self.grab_add()
        self.get_display().get_default_seat().grab(self.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)

    def cell(self, i):
        if i == 20:
            return self.PAD, self.h - self.PAD - self.OTHER, 4 * self.CELL, self.OTHER
        return self.PAD + i % 4 * self.CELL, self.PAD + i // 4 * self.CELL, self.CELL, self.CELL

    def hit(self, e):
        for i in range(21):
            x, y, w, h = self.cell(i)
            if x <= e.x < x + w and y <= e.y < y + h:
                return i
        return -1

    def draw(self, da, cr):
        fill(cr, 0, 0, self.w, self.h, FACE)
        edge(cr, 0, 0, self.w, self.h, 'raised')
        for i, c in enumerate(self.rgb):
            x, y, w, h = self.cell(i)
            if i == self.at:
                fill(cr, x, y, w, h, TEXT)
                fill(cr, x + 1, y + 1, w - 2, h - 2, HILIGHT)
            fill(cr, x + 2, y + 2, w - 4, h - 4, c)
            edge(cr, x + 2, y + 2, w - 4, h - 4, 'sunken')
        x, y, w, h = self.cell(20)
        fill(cr, x, y - 4, w, 1, SHADOW)
        fill(cr, x, y - 3, w, 1, HILIGHT)
        edge(cr, x, y, w, h, 'raised')
        lay = self.create_pango_layout('')
        lay.set_markup('<u>O</u>ther...')
        tw, th = lay.get_pixel_size()
        rgb(cr, TEXT)
        cr.move_to(x + (w - tw) // 2, y + (h - th) // 2)
        PangoCairo.show_layout(cr, lay)
        if self.at == 20:
            cr.set_line_width(1); cr.set_dash([1, 1]); cr.rectangle(x + 3.5, y + 3.5, w - 7, h - 7); cr.stroke()
        return True

    def move(self, _w, e):
        i = self.hit(e)
        if i >= 0 and i != self.at:
            self.at = i
            self.queue_draw()

    def press(self, _w, e):
        if e.window != self.get_window() and e.window.get_toplevel() != self.get_window() or self.hit(e) < 0:
            self.close_with(None)
        return True

    def release(self, _w, e):
        if e.window.get_toplevel() == self.get_window() and self.hit(e) >= 0:
            self.choose(self.hit(e))
        return True

    def key(self, _w, e):
        k = Gdk.keyval_name(e.keyval)
        step = {'Left': -1, 'Right': 1, 'Up': -4, 'Down': 4}.get(k)
        if k == 'Escape':
            self.close_with(None)
        elif k in ('Return', 'KP_Enter', 'space') and self.at >= 0:
            self.choose(self.at)
        elif k in ('o', 'O'):
            self.choose(20)
        elif step:
            self.at = 0 if self.at < 0 else min(20, max(0, self.at + step)) if self.at < 20 else 16 if step < 0 else 20
            self.queue_draw()
        return True

    def choose(self, i):
        self.close_with('other' if i == 20 else self.rgb[i])

    def close_with(self, answer):
        if self.done:
            done, self.done = self.done, None
            self.get_display().get_default_seat().ungrab()
            self.grab_remove()
            self.destroy()
            if answer is not None:
                GLib.idle_add(lambda: done(answer) and False)


class ColorButton(Gtk.Button):
    """Win2K colour picker button: swatch + drop arrow; drops the palette."""

    def __init__(self, on_pick):
        super().__init__()
        self.color, self.on_pick = (0, 0, 0), on_pick
        self.connect_after('draw', self.draw_face)
        self.get_style_context().add_class('paneless-button')
        self.connect('clicked', self.pick)

    def set_color(self, c):
        self.color = c
        self.queue_draw()

    def draw_face(self, w, cr):
        # DrawEdge(EDGE_RAISED) as the owner draws it: the light grey line outside, the white one inside
        W, H = w.get_allocated_width(), w.get_allocated_height()
        down = bool(self.get_state_flags() & Gtk.StateFlags.ACTIVE)
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, 'sunken' if down else 'raised')
        W, H = W - 9, H - 8
        cr.translate(5 + down, 4 + down)
        if self.get_sensitive():
            fill(cr, 0, 0, W - 11, H, TEXT)
            fill(cr, 1, 1, W - 13, H - 2, self.color)
        fill(cr, W - 8, 0, 1, H, SHADOW)
        fill(cr, W - 7, 0, 1, H, HILIGHT)
        ax, ay = W - 5, H // 2 - 1
        for d, col in ((0, TEXT),) if self.get_sensitive() else ((1, HILIGHT), (0, SHADOW)):
            for i in range(3):
                fill(cr, ax + i + d, ay + i + d, 5 - 2 * i, 1, col)
        return False

    def pick(self, *_):
        Palette(self, self.picked)

    def picked(self, c):
        if c == 'other':
            c = choose_color(self.get_toplevel(), self.color)
        if c is not None:
            self.set_color(c)
            self.on_pick(self.color)


def choose_color(parent, color):
    """The common Color dialog (accessories2/, comdlg32 CHOOSECOLOR), else GTK's own. 0-255 tuples; None = cancelled."""
    try:
        if '/usr/lib/paneless-accessories' not in sys.path:
            sys.path.append('/usr/lib/paneless-accessories')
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
    return None if c is None else (int(round(c.red * 255)), int(round(c.green * 255)), int(round(c.blue * 255)))


ITEMS = [  # Appearance "Item" list: (string id, colour key, colour 2 key, size key, font key, font colour key)
    (1401, 'Background', None, None, None, None), (1410, 'ButtonFace', None, None, None, 'ButtonText'),
    (1404, 'ActiveTitle', 'GradientActiveTitle', 'caption_h', 'caption_font', 'TitleText'),
    (1405, 'ActiveBorder', None, 'border', None, None), (1417, 'AppWorkspace', None, None, None, None),
    (1413, None, None, 'caption_h', None, None), (1423, None, None, None, 'icon_font', None),
    (1420, None, None, None, None, None), (1421, None, None, None, None, None),
    (1402, 'InactiveTitle', 'GradientInactiveTitle', 'caption_h', 'caption_font', 'InactiveTitleText'),
    (1403, 'InactiveBorder', None, 'border', None, None), (1406, 'Menu', None, 'menu_h', 'menu_font', 'MenuText'),
    (1415, None, None, None, 'message_font', 'WindowText'), (1411, None, None, 'smcaption_h', 'smcaption_font', None),
    (1409, None, None, 'scroll', None, None), (1407, 'Hilight', None, None, 'menu_font', 'HilightText'),
    (1422, 'InfoWindow', None, None, 'status_font', 'InfoText'), (1408, 'Window', None, None, None, 'WindowText'),
]
LIMITS = {'caption_h': (18, 100), 'border': (1, 50), 'scroll': (13, 100), 'menu_h': (18, 100), 'smcaption_h': (15, 100)}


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
        for p, name in ((self.bg, 'NoDispBackgroundPage'), (self.ss, 'NoDispScrSavPage'), (self.ap, 'NoDispAppearancePage'), (self.st, 'NoDispSettingsPage')):
            hide_page(self, p, name)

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
        self.pattern = patterns.of(cur) if style == '2' else None
        page = webitems.wd.load()['wallpaper']                  # an HTML document as wallpaper (Active Desktop)
        if patterns.of(cur) or cur == '/usr/share/paneless/Background.png':        # that one is the plain blue of a new desktop: no wallpaper
            cur, style = '', '0'
        store.append(['action-unavailable', S('shell32', 30300, '(None)'), ''])
        sel = None
        for name, path in cpl.wallpapers():
            it = store.append(['image-x-generic', name, path])
            if path == cur and style != '0':
                sel = it
        if page:
            sel = store.append(['text-html', os.path.splitext(os.path.basename(webitems.wd.local(page) or page))[0], page])
        if cur and not sel and style != '0' and os.path.exists(cur):
            sel = store.append(['image-x-generic', os.path.splitext(os.path.basename(cur))[0], cur])
        tv.get_selection().select_iter(sel or store.get_iter_first())
        p.combo(30051, [('1', S('shell32', 30236, 'Center')), ('2', S('shell32', 30237, 'Tile')),
                        ('3', S('shell32', 30238, 'Stretch'))], style if style in ('1', '2', '3') else '1')
        p.click(30049, self.browse)
        p.click(30050, self.choose_pattern)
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
        if path.startswith('file:'):
            return webitems.thumbnail(cr, 'wallpaper', path, x, y, w, h)
        if not path:
            if getattr(self, 'pattern', None):
                patterns.paint(cr, self.pattern, self.bgcolor, x, y, w, h)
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
        pic = has and not self.wall_path().startswith('file:')
        self.bg.sensitive(30051, pic); self.bg.sensitive(30055, pic)
        self.bg.sensitive(30050, not has)
        if paneless_policy.on('NoChangingWallPaper') or paneless_policy.text('Wallpaper'):          # it is shown, not changed
            for cid in (30048, 30049, 30050, 30051, 30055):
                self.bg.sensitive(cid, False)
        self.bg.w[30053].queue_draw()
        if not initial:
            self.changed()

    def choose_pattern(self):
        new = patterns.choose(self, self.pattern, tuple(self.bgcolor))
        if new is not False and new != self.pattern:
            self.pattern = new
            self.bg.w[30053].queue_draw()
            self.changed()

    def browse(self):
        d = Gtk.FileChooserDialog(title='Browse', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter(); f.set_name(S('shell32', 30262, 'Background Files')); f.add_pixbuf_formats(); d.add_filter(f)
        for x in webitems.wd.PICTURES + webitems.wd.PAGES:
            f.add_pattern('*' + x)
        if d.run() == Gtk.ResponseType.ACCEPT:
            path = d.get_filename()
            if path.lower().endswith(webitems.wd.PAGES):
                path = GLib.filename_to_uri(path)
            st = self.bg.w[30048].get_model()
            it = st.append(['text-html' if path.startswith('file:') else 'image-x-generic', os.path.splitext(os.path.basename(webitems.wd.local(path) or path))[0], path])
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
        p.click(1014, lambda: dry_spawn(['paneless-cpl2', 'power']))
        p.w[1000].connect('changed', lambda *_: self.on_saver())
        p.w[1006].connect('changed', lambda *_: self.changed())
        p.w[1020].connect('toggled', lambda *_: self.changed())
        self.on_saver(initial=True)

    def colorbar(self):
        """desk.cpl's colour sample: the middle of the picture, not scaled, in a thin sunken frame."""
        da = Gtk.DrawingArea()

        def draw(w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height()
            mw, mh = logical_size('colorbar-32')
            cr.save(); cr.rectangle(1, 1, W - 2, H - 2); cr.clip()
            paint(cr, 'colorbar-32', -((mw - W + 1) // 2), -((mh - H) // 2)); cr.restore()
            for c, r in (((.502,) * 3, ((0, 0, W, 1), (0, 0, 1, H))), ((1, 1, 1), ((0, H - 1, W, 1), (W - 1, 0, 1, H)))):
                cr.set_source_rgb(*c)
                for q in r:
                    cr.rectangle(*q)
                cr.fill()
            return True
        da.connect('draw', draw)
        return da

    def bitmap_widget(self, name):
        da = Gtk.DrawingArea()
        # in the middle of its box, as SS_CENTERIMAGE puts it
        da.connect('draw', lambda w, cr: paint(cr, name, (w.get_allocated_width() - logical_size(name)[0]) // 2,
                                               (w.get_allocated_height() - logical_size(name)[1]) // 2) or True)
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
        P = paneless_policy                                       # what a policy says, nobody changes here
        off = P.value('ScreenSaveActive') == 0
        for ids, fixed in (((1000,), off or P.text('SCRNSAVE.EXE')), ((1016, 1006, 1007, 1022), off or P.number('ScreenSaveTimeOut', 0, 599940) is not None),
                           ((1020,), off or P.value('ScreenSaverIsSecure') is not None)):
            for cid in ids if fixed else ():
                p.sensitive(cid, False)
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
        import paneless_scheme
        self.schemes = load_schemes()
        p = self.ap = DlgPage('desk', '152', custom={
            1470: lambda c: LookPreview(),                      # moved below: the real one starts 1 px further right and down
            1412: lambda c: ColorButton(lambda col: self.set_item_color(1, col)),
            1600: lambda c: ColorButton(lambda col: self.set_item_color(2, col)),
            1413: lambda c: ColorButton(lambda col: self.set_item_color(5, col)),
        })
        add_page(self, p)
        x, y, pw, ph = p.outer[1470]._w2k_rect
        p.move_ctrl(1470, x=x + 1, y=y + 1, w=pw - 2, h=ph - 2)
        for cid, tag in ((1409, 'b'), (1410, 'i')):                # the letters show what they do
            p.w[cid].get_child().set_markup('<%s>%s</%s>' % (tag, p.w[cid].get_child().get_text(), tag))
        now = paneless_scheme.load()
        # "scheme" is what the tab shows; its name is empty once something in it was changed, as in Windows
        self.look = json.loads(json.dumps(now or standard_scheme()))
        self.look0 = json.dumps(self.look, sort_keys=True)
        self.filling = True
        p.combo(1400, [(s['name'], s['name']) for s in self.schemes])
        items = sorted(ITEMS, key=lambda it: S('desk', it[0]).lower())
        p.combo(1403, [(str(i[0]), S('desk', i[0])) for i in items], '1401')
        fonts = sorted({f.get_name() for f in self.get_pango_context().list_families() if not f.get_name().startswith('PANELESS ')}, key=str.lower)
        p.combo(1407, fonts)
        p.combo(1408, [str(v) for v in (6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24)])
        self.filling = False
        p.w[1470].picked = lambda k: p.w[1403].set_active_id(str(k))
        p.w[1400].connect('changed', lambda *_: self.on_scheme())
        p.w[1403].connect('changed', lambda *_: self.on_item())
        p.w[1404].connect('changed', lambda *_: self.set_size())
        p.updown(1411, 1404, 0, 100)
        p.w[1407].connect('changed', lambda *_: self.set_font())
        p.w[1408].connect('changed', lambda *_: self.set_font())
        for cid in (1409, 1410):
            p.w[cid].connect('toggled', lambda *_: self.set_font())
        p.click(1401, self.save_scheme)
        p.click(1402, self.delete_scheme)
        self.show_look()

    def show_look(self):
        """The look into the preview, the list and the item's fields."""
        p = self.ap
        self.look['colors']['Background'] = '#%02x%02x%02x' % tuple(self.bgcolor)      # the desktop as it is now
        p.w[1470].scheme = self.look
        p.w[1470].queue_draw()
        self.filling = True
        if not p.w[1400].set_active_id(self.look.get('name') or ''):
            p.w[1400].set_active(-1)
            p.w[1400].get_child().set_text('')
        self.filling = False
        p.sensitive(1402, bool(self.look.get('name')))
        self.on_item()

    def on_scheme(self):
        if self.filling:
            return
        name = self.ap.w[1400].get_active_id()
        s = next((s for s in self.schemes if s['name'] == name), None)
        if s:
            self.look = json.loads(json.dumps(s))
            self.bgcolor = hexrgb(s['colors']['Background'])
            self.bg.w[30053].queue_draw()
            self.show_look()
            self.changed()

    def item(self):
        k = self.ap.w[1403].get_active_id()
        return next((i for i in ITEMS if str(i[0]) == k), ITEMS[0])

    def on_item(self):
        p, sc = self.ap, self.look
        _sid, ck, c2k, sk, fk, fck = self.item()
        self.filling = True
        for cids, on in (((1412, 1451), ck), ((1600, 1455), c2k), ((1404, 1411, 1450), sk), ((1407, 1408, 1452, 1454, 1409, 1410), fk),
                         ((1413, 1453), fck)):
            for cid in cids:
                p.sensitive(cid, bool(on))
        for cid, k in ((1412, ck), (1600, c2k), (1413, fck)):
            if k:
                p.w[cid].set_color(hexrgb(sc['colors'][k]))
        p.text(1404, str(sc.get(sk, '')) if sk else '')
        lf = sc.get(fk) if fk else None
        for cid, v in ((1407, lf['face'] if lf else ''), (1408, str(round(abs(lf['height']) * 72 / 96.0)) if lf else '')):
            if not p.w[cid].set_active_id(v):                       # the open list starts at the value in the box
                p.w[cid].set_active(-1)
            p.w[cid].get_child().set_text(v)
        p.check(1409, bool(lf) and lf.get('weight', 400) >= 600)
        p.check(1410, bool(lf) and bool(lf.get('italic')))
        self.filling = False

    def edited(self):
        """The scheme has no name any more."""
        self.look['name'] = ''
        self.filling = True
        self.ap.w[1400].set_active(-1)
        self.ap.w[1400].get_child().set_text('')                   # a look without a name
        self.filling = False
        self.ap.sensitive(1402, False)
        self.ap.w[1470].queue_draw()
        self.changed()

    def set_item_color(self, which, col):
        key = self.item()[which]
        if not key:
            return
        c = self.look['colors']
        c[key] = '#%02x%02x%02x' % tuple(col)
        if key == 'Background':
            self.bgcolor = tuple(col)
            self.bg.w[30053].queue_draw()
        elif key == 'ButtonFace':
            c['ButtonLight'], c['ButtonHilight'], c['ButtonShadow'] = c[key], shade(c[key], True), shade(c[key], False)
            c['Scrollbar'] = c['ActiveBorder'] = c['InactiveBorder'] = c[key]
        self.edited()

    def set_size(self):
        sk = self.item()[3]
        if self.filling or not sk:
            return
        try:
            v = int(self.ap.text(1404))
        except ValueError:
            return
        lo, hi = LIMITS[sk]
        v = max(lo, min(hi, v))
        if v != self.look.get(sk):
            self.look[sk] = v
            self.edited()

    def set_font(self):
        fk = self.item()[4]
        if self.filling or not fk:
            return
        p, lf = self.ap, dict(self.look[fk])
        lf['face'] = p.w[1407].get_child().get_text().strip() or lf['face']
        try:
            pt = max(4, min(72, int(p.w[1408].get_child().get_text())))
        except ValueError:
            return
        if round(abs(lf['height']) * 72 / 96.0) != pt:
            lf['height'] = -round(pt * 96 / 72.0)
        lf['weight'], lf['italic'] = 700 if p.check(1409) else 400, int(p.check(1410))
        if lf == self.look[fk]:
            return
        self.look[fk] = lf
        need = -(-abs(lf['height']) * 13 // 11) + 5              # a bigger font needs a higher bar
        sk = {'caption_font': 'caption_h', 'menu_font': 'menu_h', 'smcaption_font': 'smcaption_h'}.get(fk)
        if sk and self.look.get(sk, 18) < need:
            self.look[sk] = need
        self.edited()
        self.on_item()

    def save_scheme(self):
        """desk.cpl dialog 159"""
        d = w2kdlg.dialog(self, 'desk', '159')
        e = d.page.w[1401]
        e.set_text(self.look.get('name') or '')
        e.set_activates_default(True)
        d.show_all()
        name = e.get_text().strip()[:60] if d.run() == Gtk.ResponseType.OK else ''
        d.destroy()
        if not name:
            return
        self.look['name'] = name
        if DRY:
            return log('would save scheme', name)
        os.makedirs(SAVED, exist_ok=True)
        with open(saved_file(name), 'w', encoding='utf-8') as f:
            json.dump(self.look, f, indent=1)
        self.fill_schemes()

    def apply_look(self):
        if DRY:
            return log('would apply scheme', self.look.get('name') or '(changed)')
        if xfq('xsettings', '/Gtk/FontName', 'Tahoma 8').split()[-1] in ('10', '12'):
            xset('xsettings', '/Gtk/FontName', 'string', 'Tahoma 8')        # an earlier version's "Windows Standard (large)"
        run_live([SCHEMER, '--file', '-'], json.dumps(self.look))

    def fill_schemes(self):
        self.schemes = load_schemes()
        self.filling = True
        self.ap.combo(1400, [(s['name'], s['name']) for s in self.schemes])
        self.filling = False
        self.show_look()

    def delete_scheme(self):
        """Without a question, as in Windows. Windows' own schemes only leave this user's list."""
        name = self.look.get('name')
        if not name or DRY:
            return
        with open(os.path.join(SHARE, 'schemes.json'), encoding='utf-8') as f:
            own = any(s['name'] == name for s in json.load(f))
        path = saved_file(name)
        if own:
            os.makedirs(SAVED, exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({'name': name}, f)
        elif os.path.exists(path):
            os.unlink(path)
        self.look = dict(self.look, name='')
        self.fill_schemes()

    # ------------------------------------------------------------------ Web (shell32 29953)
    def build_web(self):
        self.web = webitems.WebPage(self, lambda draw: Monitor(lambda cr, x, y, w, h: (self.draw_wallpaper(cr, x, y, w, h), draw(cr, x, y, w, h))))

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
            1002: not sixteen.on(),
            1008: gsettings_get('org.mate.Marco.general', 'reduced-resources', 'false') != 'true',
            1011: not cues.load()['always'],
        }
        for cid, v in self.fx0.items():
            p.check(cid, v)
        import themes                                               # the pictures of the desktop icons are a theme's, too
        self.icons, self.icons0 = themes.current_icons(), themes.current_icons()
        p.click(1004, self.change_icon)
        p.click(1009, self.default_icon)
        self.fxkind0 = p.w[1012].get_active_id()
        p.sensitive(1012, p.check(1006))
        p.w[1006].connect('toggled', lambda b: p.sensitive(1012, b.get_active()))
        p.watch(self.changed, ids=(1006, 1012, 1007, 1010, 1002, 1008, 1011))

    def desktop_icons(self):
        store = Gtk.ListStore(GdkPixbuf.Pixbuf, str)
        iv = Gtk.IconView(model=store)
        cell = DesktopIconCell()
        iv.pack_start(cell, False); iv.add_attribute(cell, 'pixbuf', 0); iv.add_attribute(cell, 'label', 1)
        iv.set_item_orientation(Gtk.Orientation.VERTICAL)
        iv.set_columns(5); iv.set_item_width(75); iv.set_spacing(0); iv.set_row_spacing(0); iv.set_margin(0)
        iv.set_column_spacing(0); iv.set_item_padding(0)
        theme = Gtk.IconTheme.get_default()
        for name, ic in (('My Computer', 'computer'), ('My Documents', 'folder-documents'),
                         ('My Network Places', 'network-workgroup'), ('Recycle Bin (full)', 'user-trash-full'),
                         ('Recycle Bin (empty)', 'user-trash')):
            try:
                pb = theme.load_icon(ic, 32, 0)
            except GLib.Error:
                pb = None
            store.append([pb, name])
        self.deskicons = iv
        iv.select_path(Gtk.TreePath.new_first())
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.NEVER)
        sw.get_style_context().add_class('paneless-sunken')
        iv.get_style_context().add_class('paneless-white')
        sw.add(iv)
        return sw

    ICON_NAMES = ('computer', 'folder-documents', 'network-workgroup', 'user-trash-full', 'user-trash')     # in the order of the list

    def chosen_icon(self):
        got = self.deskicons.get_selected_items()
        return got[0].get_indices()[0] if got else None

    def show_icon(self, i):
        import themes
        name = self.ICON_NAMES[i]
        got = self.icons.get(name) or (themes.file_place(os.path.join(sixteen.SYSTEM, '32x32', 'places', name + '.png')), 0)
        pics = themes.icon_pictures(got[0].path, got[1])
        if not pics:
            return
        im = themes.sized(pics, 32)
        im = sixteen.reduce(im) if sixteen.on() else im.convert('RGBA')
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()), GdkPixbuf.Colorspace.RGB, True, 8, 32, 32, 128)
        self.deskicons.get_model()[i][0] = pb
        self.changed()

    def change_icon(self):
        import themes
        i = self.chosen_icon()
        if i is None:
            return
        sys.path.append('/usr/lib/paneless-explorer')
        import launching
        name = self.ICON_NAMES[i]
        was = self.icons.get(name)
        new = launching.ChangeIcon(self, was[0].path if was else name).pick()
        if new and not new.startswith('/'):                         # out of our own library
            new = launching.ChangeIcon._png(new)
        if new:
            self.icons[name] = (themes.file_place(new), 0)
            self.show_icon(i)

    def default_icon(self):
        i = self.chosen_icon()
        if i is not None and self.icons.pop(self.ICON_NAMES[i], None):
            self.show_icon(i)

    # ------------------------------------------------------------------ Settings (desk 157)
    def build_settings(self):
        outs = monitors.query()
        self.many = None
        if len(outs) > 1:                                           # desk.cpl has a page of its own for this
            p = self.st = DlgPage('desk', '156', custom={1801: lambda c: monitors.Icons(self.many), 1813: lambda c: self.colorbar()},
                                  skip=(1812, 1811))
            add_page(self, p, 'Settings ')
            p.combo(1807, [('32', S('desk', 3053, 'True Color (32 bit)'))], '32')
            self.outs = []
            self.many = p.w[1801].page = monitors.Page(p, outs, self.changed)
            p.click(1802, lambda: adapter.Advanced(self, self.many.sel.name, lambda wh: self.many.told(wh)))
            p.click(1821, lambda: dry_spawn(['paneless-help']) if GLib.find_program_in_path('paneless-help') else None)
            return
        p = self.st = DlgPage('desk', '157', custom={1812: lambda c: Monitor(self.draw_settings_screen),
                                                     1813: lambda c: self.colorbar()},
                              skip=(1819, 1801, 1800))
        add_page(self, p, 'Settings ')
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
        p.click(1821, lambda: dry_spawn(['paneless-help']) if GLib.find_program_in_path('paneless-help') else None)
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
            pb, sf = pixbuf('monitor'), scale_factor()
            data = bytearray(pb.get_pixels())
            n, row, W, H = pb.get_n_channels(), pb.get_rowstride(), pb.get_width(), pb.get_height()
            teal, todo = b'\0\x80\x80', [SCREEN[0] + 2 + (SCREEN[1] + 2) * W]
            colour = bytes(int(v) for v in self.bgcolor)
            while todo:                                     # filled from the corner: the teal of the small icons stays, as in the original
                q = todo.pop()
                i = q // W * row + q % W * n
                if data[i:i + 3] == teal:
                    data[i:i + 3] = colour
                    todo += [q + d for d in (1, -1, W, -W) if 0 <= q + d < W * H]
            pb2 = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), pb.get_colorspace(), pb.get_has_alpha(), 8, W, H, row)
            if sf > 1:
                pb2 = pb2.scale_simple(W * sf, H * sf, GdkPixbuf.InterpType.NEAREST)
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
        page = path if path.startswith('file:') else ''         # an HTML document: Active Desktop draws it
        if page and page != self.web.d.get('wallpaper') and not self.web.on() and webitems.ask(self, S('shell32', 30301)):
            self.web.switch(True)
        if page:
            path = ''
        self.web.save(page)
        if not path and self.pattern:
            path, style = patterns.tile(self.pattern, self.bgcolor), 2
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
        # "Password protected" goes to light-locker via paneless-screensaver-lockd)
        act(['paneless-screensaver-apply', '--saver', s['id'] if s else 'none', '--wait', str(delay),
             '--password', 'on' if (s and self.ss.check(1020)) else 'off'])
        # Appearance
        look = json.dumps(self.look, sort_keys=True)
        if look != self.look0:
            self.look0 = look
            self.apply_look()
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
        if new[1011] != self.fx0[1011]:
            cues.put(always=not new[1011])
        same = lambda d: {k: (v[0].path, v[1]) for k, v in d.items()}
        if same(self.icons) != same(self.icons0):
            import themes
            themes.set_icons(self.icons)
            self.icons0 = dict(self.icons)
        if new[1002] != self.fx0[1002] and not DRY:                 # some seconds of work: on its own, the window stays usable
            GLib.spawn_async(['/usr/bin/python3', '-I', '/usr/lib/paneless/cpl2/sixteen.py', 'off' if new[1002] else 'on'])
        self.fx0 = new
        # Screen area
        if self.many:
            self.many.apply(lambda: adapter.confirm(self))
        elif self.outs and self.mode() != self.mode0:
            out, new_m, old = self.outs[0], self.mode(), self.mode0
            act(['xrandr', '--output', out['name'], '--mode', '%dx%d' % new_m])
            if adapter.confirm(self):
                self.mode0 = new_m
                adapter.keep_mode(out['name'])              # xrandr alone lasts until the log off
            else:
                act(['xrandr', '--output', out['name'], '--mode', '%dx%d' % old])
                self.st.w[1808].set_value(self.modes.index(old))
