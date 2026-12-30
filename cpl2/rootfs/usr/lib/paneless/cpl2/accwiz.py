"""Accessibility Wizard (accwiz.exe): Start > Programs > Accessories > Accessibility; Run: accwiz [FILE.acw].

Pages, texts and pictures are the program's own (dlg/accwiz, img/accwiz-*). What a page asks for is set as soon as Next is clicked, in the
same places as Accessibility Options, Mouse, Display and Taskbar Properties use; Cancel offers to put everything back as it was.
Grey: MouseKeys by NUM LOCK (the X server has no such rule), inverting pointers (X pointers cannot invert), and for users who are no
administrators the settings for the logon desktop and new users (they ask for the password, paneless-access-helper).
Saved settings (.acw) are a small text file of choices; everything read from one is checked against the lists below."""
import configparser
import json
import os

from cplbase import Gtk, Gdk, GLib, DRY, act, cpl, run, run_live, xset, xfq, xbool, xint, spawn, log, message, surface, \
    fill, rgb, edge, no_aa, FACE, SELBG, SELTEXT, TEXT, WINDOW, WINTEXT, cairo
import access
import adapter
import cues
import mouse
import pointershadow
import w2kdlg
from display import LookPreview, delivered, load_schemes
from hdwwiz import text, _area, _white
from w2kdlg import DlgPage, Etched, S, unescape
from wizard97 import H, W, PPage, Wizard
import paneless_scheme
import trayconf

M = 'accwiz'
AX = 'accessibility'
SCROLL, BORDER = (16, 20, 25, 30), (1, 2, 3, 4)                  # string 3000: the four scroll bars of dialog 405
TEXT_PT = (8, 10, 14)                                            # string 3003: the three lines of dialog 423
ICONS = (32, 48, 64)
FONTS = ('caption_font', 'menu_font', 'status_font', 'message_font', 'icon_font', 'smcaption_font')
HEIGHTS = ('caption_h', 'caption_w', 'menu_h', 'smcaption_h')
# dialog 181: button -> (pointer theme, file of the CD it shows)
POINTERS = {1043: 'Chicago95_Standard_Cursors', 1044: 'Windows-Standard-large', 1045: 'Windows-Standard-extra-large',
            1046: 'Windows-Black', 1047: 'Windows-Black-large', 1048: 'Windows-Black-extra-large'}
COLORS = ((2005, None), (2004, 'Windows Standard'), (2002, 'High Contrast #1'), (2003, 'High Contrast #2'),
          (2000, 'High Contrast Black'), (2001, 'High Contrast White'))
STARTMENU = os.path.expanduser('~/.config/paneless/startmenu.conf')
XF = [(AX, p) for p in ('/StickyKeys', '/StickyKeys/LatchToLock', '/StickyKeys/TwoKeysDisable', '/BounceKeys', '/BounceKeys/Delay',
                        '/SlowKeys', '/MouseKeys', '/MouseKeys/MaxSpeed', '/MouseKeys/TimeToMax')] + \
     [('xfce4-desktop', '/desktop-icons/icon-size'), ('xsettings', '/Gtk/CursorThemeName')]


# ----------------------------------------------------------------------------------------------------------- the settings themselves
def scheme_named(name):
    return next((s for s in load_schemes() if s['name'] == name), None) or delivered(name)      # the user may have deleted it in Display


def look_now():
    s = paneless_scheme.load()
    std = scheme_named('Windows Standard') or {}
    return json.loads(json.dumps({**std, **s, 'colors': {**paneless_scheme.STANDARD, **s['colors']}} if s else std))


def set_look(look):
    if DRY:
        return log('would apply look', {k: v for k, v in look.items() if k != 'colors'})
    run_live([access.SCHEMER, '--file', '-'], json.dumps(look))


def startmenu_flag(value=None):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        if value is None:
            cp.read(['/etc/paneless/startmenu.conf', STARTMENU])
            return cp.get('menu', 'personalized_menus', fallback='true').lower() != 'false'
        cp.read(STARTMENU)
    except configparser.Error:
        return True
    if not cp.has_section('menu'):
        cp.add_section('menu')
    cp.set('menu', 'personalized_menus', 'true' if value else 'false')
    write(STARTMENU, cp)


def write(path, cp):
    if DRY:
        return log('would write', path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        cp.write(f) if hasattr(cp, 'write') else f.write(cp)
    os.replace(path + '.tmp', path)


def magnifier(on=None):
    """is it running? / start it / end it"""
    pids = [p for p in run(['pgrep', '-u', str(os.getuid()), '-f', 'paneless-magnify'], 5).split() if p != str(os.getpid())]
    if on is None:
        return bool(pids)
    if on and not pids:
        spawn(['paneless-magnify'])
    elif pids and not on:
        act(['kill'] + pids)


def pointer_theme(theme=None):
    if theme is None:
        return xfq('xsettings', '/Gtk/CursorThemeName', 'default')
    if theme == pointershadow.plain(theme):                                             # a scheme; NAME-Shadow is what Cancel puts back
        theme = pointershadow.themed(theme, pointershadow.shadowed(pointer_theme()))
    xset('xsettings', '/Gtk/CursorThemeName', 'string', theme)
    size = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32
    act(['gsettings', 'set', 'org.mate.peripherals-mouse', 'cursor-theme', theme])      # the window frames' pointer
    act(['env', 'XCURSOR_THEME=' + theme, 'XCURSOR_SIZE=%d' % size, 'xsetroot', '-cursor_name', 'left_ptr'])


def mouse_keys():
    known = [p.split('/')[1] for p in cpl.xfq_list('pointers') if p.count('/') >= 2]
    return sorted(set([cpl.xfce_dev_key(d) for d in cpl.pointer_devices()] + known))


def left_handed(on=None):
    keys = mouse_keys()
    if on is None:
        return bool(keys) and xfq('pointers', '/%s/RightHanded' % keys[0], 'true') == 'false'
    for k in keys:
        xset('pointers', '/%s/RightHanded' % k, 'bool', not on)


def read_settings():
    """the choices the pages show at first"""
    look = look_now()
    accel, level = cpl.pointer_motion(cpl.pointer_devices())
    return {
        'scroll': min(range(4), key=lambda i: abs(SCROLL[i] - look.get('scroll', 16))),
        'icons': min(range(3), key=lambda i: abs(ICONS[i] - xint('xfce4-desktop', '/desktop-icons/icon-size', 32))),
        'text': 0 if abs((look.get('menu_font') or {}).get('height', -11)) <= 12 else 1,
        'colors': None, 'pointer': pointer_theme(), 'personalized': startmenu_flag(), 'magnifier': magnifier(),
        'sticky': xbool(AX, '/StickyKeys', False), 'bounce': xbool(AX, '/BounceKeys', False),
        'bouncedelay': xint(AX, '/BounceKeys/Delay', 0) or access.BOUNCE,
        'toggle': access.trayconf.get('togglekeys', False), 'mouse': xbool(AX, '/MouseKeys', False),
        'mousemax': access.nearest(access.SPEEDS, xint(AX, '/MouseKeys/MaxSpeed', 0) or access.SPEEDS[4]),
        'mousetime': access.nearest(access.TIMES, xint(AX, '/MouseKeys/TimeToMax', 0) or access.TIMES[4]),
        'left': left_handed(), 'speed': int(round(accel)), 'level': level,
        'bell': access.gs_get('visual-bell', 'false') == 'true',
        'timeout': trayconf.get('timeout', False), 'minutes': trayconf.number('timeout.minutes', 5),
        'showsounds': cues.load()['sounds'], 'keyhelp': cues.load()['keyboard'],
    }


DEFAULTS = {'scroll': 0, 'icons': 0, 'text': 0, 'colors': 'Windows Standard', 'pointer': POINTERS[1043], 'personalized': True,
            'magnifier': False, 'sticky': False, 'bounce': False, 'bouncedelay': access.BOUNCE, 'toggle': False, 'mouse': False,
            'mousemax': 4, 'mousetime': 4, 'left': False, 'speed': 5, 'level': 2, 'bell': False, 'timeout': False, 'minutes': 5,
            'showsounds': False, 'keyhelp': False}
RANGE = {'scroll': range(4), 'icons': range(3), 'text': range(2), 'bouncedelay': (500, 700, 1000, 1500, 2000), 'mousemax': range(9),
         'mousetime': range(9), 'speed': range(11), 'level': range(4), 'minutes': (5, 10, 15, 20, 25, 30),
         'colors': [n for _i, n in COLORS], 'pointer': list(POINTERS.values())}
# what the last page and a program that asks "what changed" call them (strings 7000 on)
NAMES = {'scroll': (7017, 7018), 'icons': (7015,), 'text': (7012,), 'colors': (7011,), 'pointer': (7016,), 'sticky': (7003,),
         'bounce': (7000,), 'bouncedelay': (7000,), 'toggle': (7004,), 'mouse': (7001,), 'mousemax': (7001,), 'mousetime': (7001,),
         'left': (7010,), 'speed': (7013,), 'bell': (7005,), 'timeout': (7006,), 'minutes': (7006,), 'showsounds': (7008,), 'keyhelp': (7009,)}


def apply_settings(new, old):
    """Set what differs. -> nothing; each value goes to the place its own Control Panel item uses"""
    ch = {k: v for k, v in new.items() if old.get(k) != v}
    if {'scroll', 'text', 'colors'} & set(ch):
        look = look_now()
        if 'text' in ch:
            src = scheme_named(('Windows Standard', 'Windows Standard (large)')[ch['text']])
            for k in FONTS + HEIGHTS:
                if src and k in src:
                    look[k] = src[k]
        if ch.get('colors'):
            src = scheme_named(ch['colors'])
            if src:
                look['colors'] = dict(src['colors'])
        if 'scroll' in ch:
            look['scroll'], look['border'] = SCROLL[ch['scroll']], BORDER[ch['scroll']]
        same = next((s['name'] for s in load_schemes() if all(s.get(k) == v for k, v in look.items() if k != 'name')), '')
        look['name'] = same
        set_look(look)
    if 'icons' in ch:
        xset('xfce4-desktop', '/desktop-icons/icon-size', 'uint', ICONS[ch['icons']])
    if 'pointer' in ch:
        pointer_theme(ch['pointer'])
    if 'personalized' in ch:
        startmenu_flag(ch['personalized'])
    if 'magnifier' in ch:
        magnifier(ch['magnifier'])
    for key, prop, val in (('sticky', '/StickyKeys', None), ('bouncedelay', '/BounceKeys/Delay', None), ('bounce', '/BounceKeys', None),
                           ('mousemax', '/MouseKeys/MaxSpeed', access.SPEEDS), ('mousetime', '/MouseKeys/TimeToMax', access.TIMES),
                           ('mouse', '/MouseKeys', None)):
        if key in ch:
            v = val[ch[key]] if val else ch[key]
            if key == 'sticky' and v:                               # Windows' defaults, never written before the first time
                for p in ('/StickyKeys/LatchToLock', '/StickyKeys/TwoKeysDisable'):
                    if xfq(AX, p, '') == '':
                        xset(AX, p, 'bool', True)
            if key == 'bounce' and v:
                xset(AX, '/BounceKeys/Delay', 'int', new['bouncedelay'])
                xset(AX, '/SlowKeys', 'bool', False)
            if key == 'mouse' and v:
                xset(AX, '/MouseKeys/MaxSpeed', 'int', access.SPEEDS[new['mousemax']])
                xset(AX, '/MouseKeys/TimeToMax', 'int', access.TIMES[new['mousetime']])
            xset(AX, prop, 'bool' if isinstance(v, bool) else 'int', v)
    for key, name in (('toggle', 'togglekeys'), ('timeout', 'timeout'), ('minutes', 'timeout.minutes')):
        if key in ch:
            log('would set tray.conf', name) if DRY else trayconf.put(name, ch[key])
    if 'showsounds' in ch or 'keyhelp' in ch:
        cues.put(sounds=new['showsounds'], keyboard=new['keyhelp'])
    if 'left' in ch:
        left_handed(ch['left'])
    if 'speed' in ch or 'level' in ch:
        if not DRY:
            cpl.set_pointer_motion(cpl.pointer_devices(), float(new['speed']), new['level'])
    if 'bell' in ch:
        act(['gsettings', 'set', 'org.mate.Marco.general', 'visual-bell', 'true' if ch['bell'] else 'false'])


class Before:
    """Everything as it was when the wizard began, down to "never set"."""

    def __init__(self, settings):
        self.s = dict(settings)
        self.look = paneless_scheme.load() or None
        self.xf = {(c, p): xfq(c, p, None) for c, p in XF + [('pointers', p) for p in cpl.xfq_list('pointers')]}
        self.files = {}
        for p in (trayconf.PATH, STARTMENU):
            try:
                with open(p, encoding='utf-8') as f:
                    self.files[p] = f.read()
            except OSError:
                self.files[p] = None

    def restore(self, now):
        if any(now[k] != self.s[k] for k in ('scroll', 'text', 'colors')):
            if self.look is None:
                run_live([access.SCHEMER, 'Windows Standard'])
            else:
                run_live([access.SCHEMER, '--file', '-'], json.dumps(self.look))
        if now['pointer'] != self.s['pointer']:
            pointer_theme(self.s['pointer'])
        if now['bell'] != self.s['bell']:
            act(['gsettings', 'set', 'org.mate.Marco.general', 'visual-bell', 'true' if self.s['bell'] else 'false'])
        if (now['showsounds'], now['keyhelp']) != (self.s['showsounds'], self.s['keyhelp']):
            cues.put(sounds=self.s['showsounds'], keyboard=self.s['keyhelp'])
        if now['magnifier'] != self.s['magnifier']:
            magnifier(self.s['magnifier'])
        if now['left'] != self.s['left']:
            left_handed(self.s['left'])                             # stays written: the driver keeps the last word it was told
        if (now['speed'], now['level']) != (self.s['speed'], self.s['level']):
            cpl.set_pointer_motion(cpl.pointer_devices(), float(self.s['speed']), self.s['level'])
        for (c, p), v in self.xf.items():
            if xfq(c, p, None) == v:
                continue
            if v is None:
                act(['xfconf-query', '-c', c, '-p', p, '-r'])
            else:
                act(['xfconf-query', '-c', c, '-p', p, '-s', v])
        for p, t in self.files.items():
            if t is None:
                if os.path.exists(p) and not DRY:
                    os.unlink(p)
            else:
                write(p, t)


def load_file(path):
    """The choices in a settings file. ValueError: it is not one."""
    cp = configparser.ConfigParser(interpolation=None)
    try:
        if os.path.getsize(path) > 65536:
            raise ValueError('too long')
        with open(path, encoding='utf-8') as f:
            cp.read_file(f)
        sec = cp['Accessibility Wizard Settings']
    except (OSError, UnicodeError, configparser.Error, KeyError) as e:
        raise ValueError(str(e)) from None
    out = {}
    for k, d in DEFAULTS.items():
        if k not in sec or k == 'magnifier':
            continue
        t = sec[k].strip()
        if isinstance(d, bool):
            if t.lower() not in ('yes', 'no'):
                raise ValueError(k)
            v = t.lower() == 'yes'
        elif isinstance(d, int):
            if not t.isdigit():
                raise ValueError(k)
            v = int(t)
        else:
            v = t
        if k in RANGE and v not in RANGE[k]:
            raise ValueError(k)
        out[k] = v
    return out


def save_file(path, st):
    cp = configparser.ConfigParser(interpolation=None)
    cp['Accessibility Wizard Settings'] = {
        k: ('yes' if v else 'no') if isinstance(v, bool) else str(v) for k, v in st.items()
        if k != 'magnifier' and v is not None and (k not in RANGE or v in RANGE[k])}
    with open(path, 'w', encoding='utf-8') as f:
        cp.write(f)


# ----------------------------------------------------------------------------------------------------------- the pictures to click on
class Choice(Gtk.RadioButton):
    """an owner-drawn option button; look: 'list' (a line that turns blue), 'box' (blue around the picture), 'push' (stays pressed)"""

    def __init__(self, paint, look='box', name=''):
        super().__init__()
        self.set_mode(False)
        self.paint, self.how = paint, look
        self.get_accessible().set_name(name)
        self.connect('draw', self.draw)
        self.connect('toggled', lambda *_: self.queue_draw())
        self.connect('focus-in-event', lambda *_: self.set_active(True) or self.queue_draw())     # arrow keys choose, as with every option
        self.connect('focus-out-event', lambda *_: self.queue_draw())

    def do_get_preferred_width(self):
        return 1, 1

    def do_get_preferred_height(self):
        return 1, 1

    def draw(self, _w, cr):
        no_aa(cr)
        w, h, on = self.get_allocated_width(), self.get_allocated_height(), self.get_active()
        if self.how == 'push':
            fill(cr, 0, 0, w, h, FACE)
            if on:
                edge(cr, 0, 0, w, h, 'pressed')
            if on and sum(FACE[:3]) > 384:
                rgb(cr, (255, 255, 255))
                for y in range(2, h - 2):                           # the light pattern of a button that stays down
                    for x in range(2 + y % 2, w - 2, 2):
                        cr.rectangle(x, y, 1, 1)
                cr.fill()
            elif not on:
                edge(cr, 0, 0, w, h, 'raised')
        else:
            fill(cr, 0, 0, w, h, SELBG if on else FACE)
        cr.save()
        if self.how == 'push' and on:
            cr.translate(1, 1)
        self.paint(self, cr, w, h, on)
        cr.restore()
        if self.has_focus() and self.how != 'push':
            rgb(cr, SELTEXT if on else TEXT)
            for x in range(1, w - 1, 2):
                cr.rectangle(x, 1, 1, 1); cr.rectangle(x, h - 2, 1, 1)
            for y in range(1, h - 1, 2):
                cr.rectangle(1, y, 1, 1); cr.rectangle(w - 2, y, 1, 1)
            cr.fill()
        return True


def words(widget, cr, s, x, y, w, h, col, pt=8, center=False):
    from gi.repository import Pango, PangoCairo
    lay = widget.create_pango_layout(s)
    fd = Pango.FontDescription.from_string('Tahoma')
    fd.set_absolute_size(round(pt * 96 / 72) * Pango.SCALE)
    lay.set_font_description(fd)
    a = Pango.AttrList()                                            # GDI neither kerns nor joins letters
    a.insert(Pango.attr_font_features_new('liga=0, clig=0, dlig=0, kern=0'))
    lay.set_attributes(a)
    tw, th = lay.get_pixel_size()
    rgb(cr, col)
    cr.move_to(x + ((w - tw) // 2 if center else 0), y + (h - th) // 2)
    PangoCairo.show_layout(cr, lay)


def picture_button(name):
    s = surface('accwiz-' + name)

    def paint(_b, cr, w, h, _on):
        if s is None:
            return
        k = s.get_device_scale()[0]
        iw, ih = s.get_width() / k, s.get_height() / k
        cr.set_source_surface(s, (w - iw) // 2, (h - ih) // 2)
        cr.paint()
    return paint


def scroll_button(n, border):
    """a corner of a window with a scroll bar of this width (dialog 405)"""
    def paint(_b, cr, w, h, _on):
        x0, y0, cw, ch = 5, 5, w - 10, h - 10
        fill(cr, x0, y0, cw, ch, FACE)
        edge(cr, x0, y0, cw, ch, 'raised')
        i = 2 + border
        fill(cr, x0 + i, y0 + i, cw - 2 * i, ch - 2 * i, WINDOW)
        edge(cr, x0 + i, y0 + i, cw - 2 * i, ch - 2 * i, 'sunken')
        x, y, hh = x0 + cw - i - 2 - n, y0 + i + 2, ch - 2 * i - 4
        for yy in range(y, y + hh):
            for xx in range(x + yy % 2, x + n, 2):
                cr.rectangle(xx, yy, 1, 1)
        rgb(cr, FACE); cr.fill()
        for yy, bh in ((y, n), (y + n + 6, n + 8), (y + hh - n, n)):
            fill(cr, x, yy, n, bh, FACE); edge(cr, x, yy, n, bh, 'raised')
        a = n // 4                                                  # half the width of the arrow
        for k in range(a):
            fill(cr, x + n // 2 - 1 - k, y + n // 2 - a // 2 + k, 2 * k + 1, 1, TEXT)
            fill(cr, x + n // 2 - 1 - k, y + hh - n + n // 2 + a // 2 - k, 2 * k + 1, 1, TEXT)
    return paint


class Preview(LookPreview):
    """LookPreview of accwiz (dialog 410) is smaller than Display Properties' one"""

    def draw(self, w, cr):
        no_aa(cr)
        w0, h0 = self.get_allocated_width(), self.get_allocated_height()
        if not self.scheme:
            return True
        fill(cr, 0, 0, w0, h0, self.c('Background'))
        cr.save(); cr.rectangle(2, 2, w0 - 4, h0 - 4); cr.clip()
        msg, menu = self.font(self.scheme['message_font']), self.font(self.scheme['menu_font'])
        o = self.frame(cr, 8, 8, w0 - 36, 90, False)
        self.caption(cr, 8 + o - 1, 8 + o - 1, w0 - 36 - 2 * o + 2, S(M, 1451), False)
        x, y, ww, hh = 14, 30, w0 - 26, 104
        o = self.frame(cr, x, y, ww, hh, True)
        ch = self.caption(cr, x + o - 1, y + o - 1, ww - 2 * o + 2, S(M, 1450), True)
        mh, my = self.scheme.get('menu_h', 18), y + o - 1 + ch + 1
        fill(cr, x + o - 1, my, ww - 2 * o + 2, mh, self.c('Menu'))
        mx = x + o + 5
        for sid, col in ((1454, 'MenuText'), (1455, 'GrayText'), (1456, 'HilightText')):
            lay = self.create_pango_layout(S(M, sid)); lay.set_font_description(menu)
            tw, th = lay.get_pixel_size()
            if sid == 1456:
                fill(cr, mx - 6, my + 1, tw + 12, mh - 1, self.c('Hilight'))
            self.text(cr, S(M, sid), mx, my + (mh - th) // 2, self.c(col), menu)
            mx += tw + 12
        top = my + mh + 1
        fill(cr, x + o - 1, top, ww - 2 * o + 2, y + hh - o - my - mh, self.c('Window'))
        edge(cr, x + o - 1, top, ww - 2 * o + 2, y + hh - o - my - mh, 'sunken')
        self.text(cr, S(M, 1460), x + o + 3, top + 3, self.c('WindowText'), msg)
        lay = self.create_pango_layout(S(M, 1458)); lay.set_font_description(msg)
        th = lay.get_pixel_size()[1]
        bh = th + 8
        hh = self.scheme.get('caption_h', 18) + th + bh + 18
        x, y, ww = 28, h0 - 8 - hh, 150
        o = self.frame(cr, x, y, ww, hh, True, box=True)
        ch = self.caption(cr, x + o - 1, y + o - 1, ww - 2 * o + 2, S(M, 1457), True, buttons=1)
        self.text(cr, S(M, 1461), x + o + 3, y + o + ch + 2, self.c('ButtonText'), msg)
        bx, by = x + (ww - 60) // 2, y + hh - o - 2 - bh
        self.capbutton(cr, bx, by, 60, bh, 'none')
        self.text(cr, S(M, 1458), bx, by + (bh - th) // 2, self.c('ButtonText'), msg, w=60, center=True)
        cr.restore()
        edge(cr, 0, 0, w0, h0, 'sunken')
        return True


# ----------------------------------------------------------------------------------------------------------- the wizard
def bitmap(name):
    s = surface('accwiz-' + name)

    def draw(_w, cr):
        if s is not None:
            cr.set_source_surface(s, 0, 0); cr.paint()
        return True
    return draw


class Plain(PPage):
    def do_get_preferred_width(self):
        return W, W

    def do_get_preferred_height(self):
        return H, H


class Outside(Plain):
    """Welcome and Completing: white, with the picture at the left"""

    def __init__(self, dlg, custom=None):
        super().__init__()
        self.put(_area(W, H, _white), 0, 0)
        self.put(_area(164, H, bitmap('watermark')), 0, 0)
        self.d = DlgPage(M, dlg, custom=custom)
        self.d.dw, self.d.dh = 317, 193
        self.put(self.d, 0, 0)
        title = self.d.w[2092]
        title.set_markup('<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288">%s</span>' % GLib.markup_escape_text(title.get_text()))


class Inside(Plain):
    def __init__(self, title, sub, d):
        super().__init__()
        self.put(_area(W, 58, _white), 0, 0)
        self.put(text(S(M, title), bold=True), 22, 10)
        self.put(text(S(M, sub), 380), 44, 25)
        self.put(_area(49, 49, bitmap('header')), W - 54, 5)
        e = Etched('horz'); e.set_size_request(W, 2); self.put(e, 0, 58)
        self.d = d
        self.put(d, 11, 71)


PAGES = {'text': ('423', 8005, 8004), 'display': ('404', 3110, 3111), 'options': ('154', 26, 27), 'scroll': ('405', 3104, 3105),
         'icons': ('424', 3108, 3109), 'colors': ('410', 3102, 3103), 'pointer': ('181', 92, 93), 'sentry': ('182', 112, 113),
         'sounds': ('422', 114, 115), 'sticky': ('184', 10, 11), 'bounce': ('426', 8, 9), 'bounce2': ('427', 8002, 9),
         'toggle': ('186', 12, 13), 'keyhelp': ('187', 14, 15), 'mousekeys': ('183', 90, 91), 'mousekeys2': ('419', 8003, 91),
         'button': ('400', 94, 95), 'speed': ('425', 96, 97), 'timeout': ('417', 22, 23), 'default': ('176', 20, 21),
         'save': ('402', 24, 25), 'none': ('177', 4, 5)}
YES_NO = {'sentry': 'bell', 'sticky': 'sticky', 'bounce': 'bounce', 'toggle': 'toggle', 'mousekeys': 'mouse',
          'sounds': 'showsounds', 'keyhelp': 'keyhelp'}                 # 1077 Yes, 1111 No
WAYS = ((1006, ('scroll', 'icons', 'colors', 'pointer')), (1008, ('sentry', 'sounds')),
        (1007, ('sticky', 'bounce', 'bounce2', 'toggle', 'keyhelp', 'mousekeys', 'mousekeys2', 'pointer', 'button', 'speed')),
        (1009, ('timeout', 'default', 'save')))


class AccessibilityWizard(Wizard):
    title, icon_name = 'Accessibility Wizard', 'paneless-accwiz'
    close_button = False

    def __init__(self, path=None, *_):
        self.st = read_settings()
        self.first, self.before = dict(self.st), Before(self.st)
        self.colors0 = look_now()['colors']
        self.mode0 = None
        given, bad = {}, False
        if path:
            try:
                given = load_file(cpl_path(path))
            except ValueError:
                bad = True
        super().__init__()
        if bad:
            GLib.idle_add(lambda: self.say(1504, Gtk.MessageType.WARNING) and False)
        elif given:
            GLib.idle_add(lambda: self.from_file(given) and False)

    def box(self, s, kind, buttons):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=kind, buttons=buttons, text=s)
        d.set_title(self.title)
        r = d.run()
        d.destroy()
        return r

    def say(self, sid, kind):
        self.box(S(M, sid), kind, Gtk.ButtonsType.OK)

    # ---- the pages
    def pages(self):
        self.stack.add_named(Outside('432'), 'welcome')
        self.p = p = {}
        for name, (dlg, title, sub) in PAGES.items():
            p[name] = d = DlgPage(M, dlg, custom=self.custom(name))
            self.stack.add_named(Inside(title, sub, d), name)
        for name, key in YES_NO.items():
            p[name].check(1077 if self.st[key] else 1111, True)
        p['text'].check(1118 if self.st['magnifier'] else 1117 if self.st['text'] else 1116, True)
        p['scroll'].check(1123 + self.st['scroll'], True)
        p['icons'].check(1120 + self.st['icons'], True)

        d = p['display']
        self.lower = self.lower_mode()
        d.sensitive(1053, self.lower is not None)
        d.check(1010, not self.st['personalized'])
        p['options'].click(1057, self.defaults)

        d = p['colors']
        tv = d.w[1074]
        for sid, name in COLORS:
            tv.get_model().append([None, S(M, sid), name])
        tv.get_column(0).get_cells()[0].set_visible(False)
        tv.get_style_context().add_class('w2k-list')                 # rows of 13 pixels
        self.look = look_now()
        d.outer[1470].scheme = self.look
        tv.get_selection().connect('changed', self.preview)
        tv.get_selection().select_path(Gtk.TreePath.new_first())

        d = p['pointer']
        d.check(1042, True)
        for cid in (1049, 1050, 1051):
            d.sensitive(cid, False)

        d = p['bounce2']
        bar, values = d.w[1057], RANGE['bouncedelay']
        bar.set_range(0, len(values) - 1)
        bar.set_value(access.nearest(values, self.st['bouncedelay']))
        d.w[1056].set_editable(False)
        show = lambda *_, d=d: d.text(1056, '%.1f' % (values[int(bar.get_value())] / 1000.0))
        bar.connect('value-changed', show); show()
        d.check(1114, True)                                         # xfsettingsd has no tone for an accepted key
        d.sensitive(1113, False)

        d = p['mousekeys2']
        d.check(1018, True)
        for cid in (1039, 1018, 1019):
            d.sensitive(cid, False)
        for cid, key in ((603, 'mousemax'), (604, 'mousetime')):
            d.w[cid].set_range(0, 8)
            d.w[cid].set_value(self.st[key])

        d = p['button']
        d.check(100 if self.st['left'] else 101, True)
        d.w[101].connect('toggled', self.hands)
        self.hands()
        d = p['speed']
        d.w[1105].set_range(0, 10)
        d.w[1105].set_value(self.st['speed'])

        d = p['timeout']
        d.combo(1038, [str(m) for m in RANGE['minutes']], str(self.st['minutes']))
        d.check(1037 if self.st['timeout'] else 1089, True)
        d.w[1037].connect('toggled', lambda b, d=d: d.sensitive(1038, b.get_active()))
        d.sensitive(1038, self.st['timeout'])
        d = p['default']
        d.check(1043, True)
        d.sensitive(1000, access.administrator())
        p['save'].click(1048, self.save_settings)

        last = Outside('109', custom={7050: self.link})
        self.done = last.d
        self.stack.add_named(last, 'finish')

    def custom(self, name):
        name_of = lambda c: w2kdlg.plain(c.text)
        if name == 'text':
            return {1116 + i: (lambda c, pt=pt: Choice(lambda b, cr, w, h, on: words(b, cr, name_of(c), 6, 0, w - 12, h,
                                                                                     SELTEXT if on else TEXT, pt), 'list', name_of(c)))
                    for i, pt in enumerate(TEXT_PT)}
        if name == 'scroll':
            return {1123 + i: (lambda c, i=i: Choice(scroll_button(SCROLL[i], BORDER[i]), 'box', name_of(c))) for i in range(4)}
        if name == 'icons':
            return {1120 + i: (lambda c, n=n: Choice(picture_button(n), 'box', name_of(c)))
                    for i, n in enumerate(('icon-normal', 'icon-large', 'icon-exlarge'))}
        if name == 'colors':
            return {1470: lambda c: Preview()}
        if name == 'pointer':
            out = {1043 + i: (lambda c: Choice(self.pointer_paint(c.id), 'push', name_of(c))) for i in range(9)}
            out[1042] = lambda c: Choice(lambda b, cr, w, h, on: words(b, cr, 'Current Cursor', 0, 0, w, h, TEXT, center=True), 'push',
                                         'Current Cursor')
            return out
        if name == 'button':
            self.hand = Gtk.DrawingArea()
            self.hand.connect('draw', lambda w, cr: bitmap('mouse-left' if self.p['button'].check(100) else 'mouse-right')(w, cr))
            return {1098: lambda c: self.hand}
        return None

    def pointer_paint(self, cid):
        size, scale = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32, max(1, self.get_scale_factor())
        cur = {}

        def paint(_b, cr, w, h, _on):
            if cid not in POINTERS:                                 # the shape is known, only X cannot show it
                s = surface('accwiz-inv-%d' % (cid - 1049))
            else:
                if cid not in cur:
                    cur[cid] = mouse.ThemeCursor(POINTERS[cid], 'left_ptr', size, scale)
                s = cur[cid].get_surface()[0]
            if s is not None:
                k = s.get_device_scale()[0]
                cr.set_source_surface(s, (w - s.get_width() / k) // 2, (h - s.get_height() / k) // 2)
                cr.paint()
        return paint

    def link(self, c):
        head, _x, tail = c.text.partition('<A>')
        url = tail.partition('</A>')[0]
        l = Gtk.Label(xalign=0, yalign=0)
        l.set_markup('%s<a href="%s"><span foreground="#0000ff">%s</span></a>' % tuple(GLib.markup_escape_text(s) for s in (head, url, url)))
        l.set_line_wrap(True); l.set_max_width_chars(1)
        l.set_track_visited_links(False)
        l.connect('activate-link', lambda _l, u: spawn(['firefox', u]) or True)
        return l

    def hands(self, *_):
        d = self.p['button']
        left = d.check(100)
        a, b = (d.ctrl[c].text for c in (109, 110))
        d.text(109, unescape(b if left else a)); d.text(110, unescape(a if left else b))
        self.hand.queue_draw()

    def preview(self, sel):
        m, it = sel.get_selected()
        if it:
            s = scheme_named(m[it][2]) if m[it][2] else None
            w = self.p['colors'].outer[1470]
            w.scheme = dict(self.look, colors=dict(s['colors'])) if s else self.look
            w.queue_draw()

    # ---- screen
    def lower_mode(self):
        """the next smaller size of the same shape, or of any shape, that still holds an 800 x 600 desktop"""
        outs = [o for o in cpl.xrandr_outputs() if o['cur']]
        if len(outs) != 1:
            return None
        (w, h), k = outs[0]['cur'], max(1, self.get_scale_factor())
        fits = [m for m in outs[0]['modes'] if m[0] < w and m[1] < h and m[0] >= 800 * k and m[1] >= 600 * k]
        same = [m for m in fits if abs(m[0] / m[1] - w / h) < 0.02]
        best = max(same or fits, default=None)
        return (outs[0]['name'], best, (w, h)) if best else None

    def set_mode(self, wh):
        act(['xrandr', '--output', self.lower[0], '--mode', '%dx%d' % wh])
        adapter.keep_mode(self.lower[0])

    # ---- setting things
    def put(self, **new):
        old = dict(self.st)
        self.st.update(new)
        if self.st != old:
            apply_settings(self.st, old)

    def display_page(self):
        """Fonts, screen area, Magnifier, menus: told before, asked after. -> False: put back, stay"""
        d = self.p['display']
        large, low = d.check(1054), d.check(1053) and self.mode0 is None
        new = dict(self.st, text=1 if large else 0, magnifier=d.check(1055), personalized=not d.check(1010))
        if not low and new['text'] == self.st['text']:
            self.put(**new)
            return True
        if self.box(S(M, 1510), Gtk.MessageType.INFO, Gtk.ButtonsType.OK_CANCEL) != Gtk.ResponseType.OK:
            return False
        old = dict(self.st)
        if low:
            self.mode0 = self.lower[2]
            self.set_mode(self.lower[1])
        self.put(**dict(new, magnifier=old['magnifier']))            # its own boxes would cover the question
        q = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL,
                              text=S(M, 1512))
        q.set_title(self.title)
        t = [GLib.timeout_add_seconds(20, lambda: t.clear() or q.response(Gtk.ResponseType.CANCEL) or False)] if low else []
        ok = q.run() == Gtk.ResponseType.OK
        if t:
            GLib.source_remove(t[0])
        q.destroy()
        if ok:
            self.put(**new)
            return True
        self.put(**old)
        if low:
            self.set_mode(self.mode0)
            self.mode0 = None
            d.check(1053, False)
        return False

    def defaults(self):
        self.put(**DEFAULTS)
        if self.mode0:
            self.set_mode(self.mode0)
            self.mode0 = None
        self.show_all_again()

    def from_file(self, given):
        if self.box(S(M, 1510), Gtk.MessageType.INFO, Gtk.ButtonsType.OK_CANCEL) == Gtk.ResponseType.OK:
            self.put(**given)
            self.show_all_again()

    def show_all_again(self):
        """the pages show the settings as they are now"""
        p, st = self.p, self.st
        for name, key in YES_NO.items():
            p[name].check(1077 if st[key] else 1111, True)
        p['text'].check(1118 if st['magnifier'] else 1117 if st['text'] else 1116, True)
        p['scroll'].check(1123 + st['scroll'], True)
        p['icons'].check(1120 + st['icons'], True)
        p['display'].check(1010, not st['personalized'])
        p['bounce2'].w[1057].set_value(access.nearest(RANGE['bouncedelay'], st['bouncedelay']))
        for cid, key in ((603, 'mousemax'), (604, 'mousetime')):
            p['mousekeys2'].w[cid].set_value(st[key])
        p['button'].check(100 if st['left'] else 101, True)
        p['speed'].w[1105].set_value(st['speed'])
        p['timeout'].check(1037 if st['timeout'] else 1089, True)
        p['timeout'].w[1038].set_active_id(str(st['minutes']))
        self.look = look_now()
        self.preview(p['colors'].w[1074].get_selection())

    def save_settings(self):
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.ACCEPT)
        d.set_do_overwrite_confirmation(True)
        f = Gtk.FileFilter(); f.set_name(S(M, 1701)); f.add_pattern('*.[aA][cC][wW]')
        d.add_filter(f)
        d.set_current_folder(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser('~'))
        d.set_current_name(S(M, 1700))
        path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if path:
            if not path.lower().endswith('.acw'):
                path += '.acw'
            try:
                save_file(path, self.st)
            except OSError:
                self.say(1508, Gtk.MessageType.ERROR)

    # ---- the way through
    def way(self):
        """the pages after the options, in this order, each one once"""
        d, out = self.p['options'], []
        for cid, names in WAYS:
            if d.check(cid):
                out += [n for n in names if n not in out]
        if not self.p['bounce'].check(1077) and 'bounce2' in out:
            out.remove('bounce2')
        if not self.p['mousekeys'].check(1077) and 'mousekeys2' in out:
            out.remove('mousekeys2')
        return out or ['none']

    def entered(self, n):
        if n == 'finish':
            names = []
            for k in NAMES:
                if self.st[k] != self.first[k] and not (k == 'colors' and look_now()['colors'] == self.colors0):
                    names += [S(M, i) for i in NAMES[k] if S(M, i) not in names]
            if self.mode0:
                names.append('Screen resolution')
            if self.st['personalized'] != self.first['personalized']:
                names.append('Personalized menus')
            if self.st['magnifier'] != self.first['magnifier']:
                names.append(S(M, 8001))
            self.done.w[1110].get_buffer().set_text('\n'.join(names) or S(M, 7023))
            return self.next
        if n == 'welcome':
            return self.next
        d = self.p[n]
        return next((w for w in d.w.values() if w.get_sensitive() and (w.get_active() if isinstance(w, Gtk.RadioButton) else isinstance(
            w, (Gtk.CheckButton, Gtk.Button, Gtk.TreeView, w2kdlg.Trackbar)))), None)          # the first one in the page's order

    def next_page(self, n):
        if n == 'finish':
            self.destroy()
            return None
        if n == 'welcome':
            return 'text'
        d = self.p[n]
        if n == 'text':                                             # "The preselected options are based on the font size you selected"
            self.p['display'].check(1054, not d.check(1116))
            self.p['display'].check(1055, d.check(1118))
            return 'display'
        if n == 'display':
            return 'options' if self.display_page() else None
        if n == 'options':
            return self.way()[0]
        if n in YES_NO:
            self.put(**{YES_NO[n]: d.check(1077)})
        elif n == 'scroll':
            self.put(scroll=next(i for i in range(4) if d.check(1123 + i)))
        elif n == 'icons':
            self.put(icons=next(i for i in range(3) if d.check(1120 + i)))
        elif n == 'colors':
            m, it = d.w[1074].get_selection().get_selected()
            if it and m[it][2]:
                self.put(colors=m[it][2])
        elif n == 'pointer':
            cid = next((c for c in POINTERS if d.check(c)), None)
            if cid:
                self.put(pointer=POINTERS[cid])
        elif n == 'bounce2':
            self.put(bouncedelay=RANGE['bouncedelay'][int(d.w[1057].get_value())])
        elif n == 'mousekeys2':
            self.put(mousemax=int(d.w[603].get_value()), mousetime=int(d.w[604].get_value()))
        elif n == 'button':
            self.put(left=d.check(100))
        elif n == 'speed':
            self.put(speed=int(round(d.w[1105].get_value())))
        elif n == 'timeout':
            self.put(timeout=d.check(1037), minutes=int(d.w[1038].get_active_id() or 5))
        elif n == 'default' and d.check(1000):
            wrong = access.push(self.everything(), 'logon', 'newusers')
            if wrong != '':                                 # None: the question was cancelled
                if wrong:
                    self.box(wrong, Gtk.MessageType.ERROR, Gtk.ButtonsType.OK)
                return None
        w = self.way()
        return w[w.index(n) + 1] if n in w and w.index(n) + 1 < len(w) else 'finish'

    def everything(self):
        """The settings of Accessibility Options as they are now, those the wizard does not show among them"""
        sheet = access.AccessibilityOptions.settings()
        sheet['latch'], sheet['twokeys'] = (True if sheet[k] is None else sheet[k] for k in ('latch', 'twokeys'))
        return sheet

    def on_cancel(self):
        if self.st == self.first and not self.mode0 or self.page == 'finish':
            return self.destroy()
        r = self.box(S(M, 1502).strip(), Gtk.MessageType.QUESTION, Gtk.ButtonsType.YES_NO)
        if r == Gtk.ResponseType.NO:
            if self.mode0:
                self.set_mode(self.mode0)
            self.before.restore(self.st)
        if r in (Gtk.ResponseType.NO, Gtk.ResponseType.YES):
            self.destroy()


def cpl_path(p):
    return os.path.abspath(p[7:] if p.startswith('file://') else p)
