"""Desktop Themes (themes.exe): the look of the desktop taken from a theme file, all at once or in parts, and saved into one.

The window is the program's own dialog; which button is grey when follows its code. It has no icon in Control Panel and Windows 2000
brings no theme files (LAYOUT.INF, DOSNET.INF): the list starts with "Current Windows settings" and "Other...", as there.
What a tick changes is the same setting that Display, Mouse, Sounds and Multimedia Properties change; "Icons" puts the theme's pictures
for the desktop's icons into the user's part of the icon theme. "Rotate theme monthly" is a real task in Scheduled Tasks (themes /r)."""
import copy
import filecmp
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

from cplbase import (Gtk, Gdk, GLib, GdkPixbuf, Pango, Sheet, DRY, act, run_live, xset, xfq, run, read, message, spawn, edge, fill, rgb, no_aa,
                     cpl, log, scale_factor)
import display
import mmsys
import mouse
import patterns
import pointers
import pointershadow
import sixteen
import themefile
import w2kdlg
import paneless_scheme
from w2kdlg import DlgPage, S, add_page, fit_sheet
from gi.repository import Gio, PangoCairo

CONF = os.path.join(GLib.get_user_config_dir(), 'paneless', 'themes')
PREVIOUS = os.path.join(CONF, 'Previous.theme')
STATE = os.path.join(CONF, 'state.json')            # {'folder', 'ticks', 'last', 'icons': {name: [file, number]}}
TASK = 'Desktop Themes'
PLAIN = '/usr/share/paneless/Background.png'          # the plain blue of a new desktop: no wallpaper
TICKS = {300: 'saver', 310: 'sounds', 320: 'pointers', 330: 'wallpaper', 340: 'icons', 350: 'colors', 360: 'fonts', 370: 'sizes'}
CURSOR = {'Arrow': 'Normal Select', 'Help': 'Help Select', 'AppStarting': 'Working In Background', 'Wait': 'Busy', 'NWPen': 'Handwriting',
          'No': 'Unavailable', 'SizeNS': 'Vertical Resize', 'SizeWE': 'Horizontal Resize', 'Crosshair': 'Precision Select', 'IBeam': 'Text Select',
          'SizeNWSE': 'Diagonal Resize 1', 'SizeNESW': 'Diagonal Resize 2', 'SizeAll': 'Move', 'UpArrow': 'Alternate Select'}
SOUND = {'.Default': 'bell', 'Maximize': 'window-maximized', 'MenuCommand': 'menu-click', 'MenuPopup': 'menu-popup', 'Minimize': 'window-minimized',
         'Open': 'window-new', 'Close': 'window-close', 'RestoreDown': 'window-unmaximized', 'RestoreUp': 'window-unminimized',
         'SystemAsterisk': 'dialog-information', 'SystemExclamation': 'dialog-warning', 'SystemExit': 'desktop-logout', 'SystemHand': 'dialog-error',
         'SystemQuestion': 'dialog-question', 'SystemStart': 'desktop-login', 'EmptyRecycleBin': 'trash-empty', 'MailBeep': 'message-new-email'}
STANDARD_POINTERS = 'Chicago95_Standard_Cursors'


def T(n, default=''):
    return S('themes', n, default)


def state():
    try:
        with open(STATE, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def keep(**new):
    d = dict(state(), **new)
    if DRY:
        return log('would keep', new)
    os.makedirs(CONF, exist_ok=True)
    with open(STATE + '.new', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(STATE + '.new', STATE)


# ----------------------------------------------------------------------------- the settings in use, as a theme
def file_place(path):
    p = themefile.Place(themefile.windows(path) if path else '')
    p.path = path or ''
    return p


def pointer_names():
    """{scheme's name: pointer theme}"""
    out = {n: t for t, n in mouse.SCHEMES.items() if n and n != '(None)' and os.path.isdir('/usr/share/icons/' + t)}
    out.update({n: t for t, n in pointers.saved()})
    return out


def sounds_of(tid):
    """{event: file} of a sound scheme, '' = none"""
    out = {}
    for sid in mmsys.EVENTS:
        f = cpl.sound_file(tid, sid) if tid else ''
        f = os.path.realpath(f) if f else ''
        if f.startswith('/usr/share/sounds/'):              # Windows' own name for the same sound
            f = next((m for m in sorted(glob.glob(mmsys.MEDIA + '/*.wav')) if filecmp.cmp(m, f, shallow=False)), f)
        out[sid] = f if f and os.path.isfile(f) else ''
    return out


def sound_scheme():
    cur = cpl.xsetting('/Net/SoundThemeName', mmsys.STOCK)
    return '' if cpl.xsetting('/Net/EnableEventSounds', 'true') != 'true' or cur not in cpl.sound_themes() else cur


def look_now():
    look = copy.deepcopy(paneless_scheme.load() or display.standard_scheme())
    look['colors']['Background'] = '#%02x%02x%02x' % display.desktop_color(display.desktop_keys()[0])
    return look


def current():
    look = look_now()
    key = display.desktop_keys()[0]
    wall, style = xfq('xfce4-desktop', key, ''), xfq('xfce4-desktop', key.replace('last-image', 'image-style'), '0')
    pat = patterns.of(wall) if style == '2' else None
    if pat or wall == PLAIN or style == '0' or not os.path.isfile(wall):
        wall, style = '', '0'
    saver = display.saver_query().get('Saver', 'none')
    theme = pointershadow.plain(cpl.xsetting('/Gtk/CursorThemeName', STANDARD_POINTERS))
    own = pointers.info(theme)
    names = {t: n for n, t in pointer_names().items()}
    roles = {k: v for k, v in (own or {'roles': {}})['roles'].items() if isinstance(v, str) and os.path.isfile(v)}
    snd = sounds_of(sound_scheme())
    return {'name': T(1, 'Current Windows settings'), 'colors': dict(look['colors']), 'look': look.get('name', ''),
            'metrics': {k: v for k, v in look.items() if k not in ('name', 'colors')},
            'wallpaper': file_place(wall), 'tile': style == '2', 'stretch': style in ('3', '5'), 'pattern': ' '.join(map(str, pat)) if pat else '',
            'saver': '' if saver in ('none', 'other') else saver, 'saver_file': '',
            'pointers': {k: file_place(roles.get(CURSOR[k], '')) for k in themefile.POINTERS},
            'pointer_scheme': names.get(theme) or names.get((own or {}).get('base'), ''),
            'sounds': {k: file_place(snd[SOUND[k]]) for k in themefile.SOUNDS if k in SOUND},
            'icons': current_icons()}


def with_ticks(t, now, on):
    """The theme as it would look with only the ticked parts taken from it"""
    out = copy.deepcopy(now)
    out['name'] = t['name']
    parts = {'saver': ('saver', 'saver_file'), 'wallpaper': ('wallpaper', 'tile', 'stretch', 'pattern'), 'pointers': ('pointers', 'pointer_scheme'),
             'sounds': ('sounds',)}
    for tick, keys in parts.items():
        if tick in on and keys[0] in t:
            out.update({k: t[k] for k in keys if k in t})
    if 'sounds' in on:
        out['sounds'] = dict(now['sounds'], **t.get('sounds', {}))
    if 'icons' in on and 'icons' in t:
        out['icons'] = {k: v for k, v in t['icons'].items() if v[0].path and not own_icon(v[0])}
    if 'colors' in on and t.get('colors'):
        c = out['colors']
        c.update(t['colors'])
        for new, old in (('GradientActiveTitle', 'ActiveTitle'), ('GradientInactiveTitle', 'InactiveTitle')):
            if new not in t['colors']:                      # themes from before Windows 98 have title bars of one colour
                c[new] = c[old]
    m = t.get('metrics', {})
    for k, v in m.items():
        if isinstance(v, dict):
            old = dict(out['metrics'].get(k) or v)
            if 'fonts' in on:
                old.update(face=v['face'], weight=v['weight'], italic=v['italic'])
            if 'sizes' in on:
                old['height'] = v['height']
            out['metrics'][k] = old
        elif 'sizes' in on:
            out['metrics'][k] = v
    return out


def scheme_of(t):
    """The scheme of Display Properties with these colours and sizes; under its name if Windows or the user has one"""
    s = dict(t['metrics'], name='', colors=dict(t['colors']))
    bare = lambda x: {k: v for k, v in x.items() if k in ('colors',) + themefile.FONTS + themefile.SIZES + ('icon_font',)}
    for k in display.load_schemes():
        both = set(k['colors']) & set(s['colors'])
        a, b = bare(k), bare(s)
        a['colors'], b['colors'] = ({c: x['colors'][c].lower() for c in both} for x in (k, s))
        if a == b:
            return k
    return s


# ----------------------------------------------------------------------------- icons
def own_icon(p):
    return not p or os.path.basename(p.replace('\\', '/').replace('%', '/')).lower() in themefile.OWN_ICONS


_pics = {}


def plain_pictures(path):
    """{size: picture} of a picture file; one of an icon theme brings its other sizes"""
    from PIL import Image
    m = re.fullmatch(r'(/usr/share/icons/[^/]+)/\d+x\d+(?:@2)?/(.+\.png)', path)
    if m:
        out = {}
        for size in (16, 22, 24, 32, 48):
            for k, dim in ((2, '%dx%d@2'), (1, '%dx%d')):
                f = os.path.join(m[1], dim % (size, size), m[2])
                if os.path.isfile(f):
                    out[size * k] = Image.open(f).convert('RGBA')
        return out
    pb = GdkPixbuf.Pixbuf.new_from_file_at_size(path, 96, 96) if path.lower().endswith('.svg') else GdkPixbuf.Pixbuf.new_from_file(path)
    side = max(pb.get_width(), pb.get_height())
    if side > 256:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_size(path, 256, 256)
        side = 256
    pb = pb.add_alpha(False, 0, 0, 0)
    im = Image.frombytes('RGBA', (pb.get_width(), pb.get_height()), pb.read_pixel_bytes().get_data(), 'raw', 'RGBA', pb.get_rowstride())
    out = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    out.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    return {side: out}


def icon_pictures(path, number):
    """{size: picture} of an .ico file, of a program's icon or of a picture"""
    if (path, number) not in _pics and path.lower().endswith(('.png', '.svg', '.xpm', '.bmp')):
        try:
            _pics[path, number] = plain_pictures(path)
        except (GLib.Error, OSError, ValueError) as e:
            log('icon', path, e)
            _pics[path, number] = {}
    if (path, number) not in _pics:
        import importlib.machinery
        import importlib.util
        sys.path.append('/usr/lib/paneless/wine')
        try:
            ld = importlib.machinery.SourceFileLoader('wine_types', '/usr/lib/paneless/wine/wine-types.py')
            mod = importlib.util.module_from_spec(importlib.util.spec_from_loader('wine_types', ld))
            ld.exec_module(mod)
            _pics[path, number] = mod.pictures(path, number)[0]
        except Exception as e:                              # a damaged file, whatever is wrong with it
            log('icon', path, e)
            _pics[path, number] = {}
    return _pics[path, number]


def sized(pics, px):
    from PIL import Image
    if px in pics:
        return pics[px]
    if px // 2 in pics:
        return pics[px // 2].resize((px, px), Image.NEAREST)
    return pics[min((s for s in pics if s > px), default=max(pics))].resize((px, px), Image.LANCZOS)


def icon_surface(name, icons, sf):
    """The 32 x 32 picture of a desktop icon in the preview"""
    got = icons.get(name)
    pics = icon_pictures(got[0].path, got[1]) if got and got[0].path else {}
    if pics:
        im = sized(pics, 32 * sf).convert('RGBA')
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()), GdkPixbuf.Colorspace.RGB, True, 8, im.width, im.height, im.width * 4)
        return Gdk.cairo_surface_create_from_pixbuf(pb, sf, None)
    root = '/usr/share/icons/%s/32x32%s/places/%s.png' % (cpl.xsetting('/Net/IconThemeName', 'Win2K'), '@2' if sf > 1 else '', name)
    try:                                                    # Windows' own picture, also while a theme's is in use
        return Gdk.cairo_surface_create_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file(root), sf, None)
    except GLib.Error:
        return Gtk.IconTheme.get_default().load_surface(name, 32, sf, None, 0)


def current_icons():
    return {k: (file_place(v[0]), v[1]) for k, v in state().get('icons', {}).items() if k in themefile.ICONS and os.path.isfile(v[0])}


def set_icons(icons):
    """ICONS: {name: (Place, number)}, what is not in it gets Windows' own picture back -> False if one of them is no icon"""
    theme = cpl.xsetting('/Net/IconThemeName', 'Win2K')
    root, ok, kept = os.path.join(GLib.get_user_data_dir(), 'icons', os.path.basename(theme)), True, {}
    few = sixteen.on() and root == sixteen.ROOT             # "Show icons using all possible colors" is cleared
    if DRY:
        log('would set icons', icons)
        return True
    for name in themefile.ICONS:
        got = icons.get(name)
        pics = icon_pictures(got[0].path, got[1]) if got else {}
        ok = ok and bool(pics or not got)
        for size in (16, 22, 24, 32, 48):
            for k in (1, 2):
                rel = os.path.join('%dx%d%s' % (size, size, '@2' if k == 2 else ''), 'places', name + '.png')
                f = os.path.join(root, rel)
                if pics:
                    os.makedirs(os.path.dirname(f), exist_ok=True)
                    im = sized(pics, size * k)
                    (sixteen.reduce(im, k) if few else im).save(f + '.new', 'PNG')
                    os.replace(f + '.new', f)
                elif few and os.path.lexists(os.path.join(sixteen.SYSTEM, rel)):
                    sixteen.copy(rel)
                elif os.path.lexists(f):
                    os.unlink(f)
        if pics:
            kept[name] = [got[0].path, got[1]]
    keep(icons=kept)
    if os.path.isdir(root):                                 # every program looks at this folder's time
        os.utime(root)
        cpl.xfq_set('xsettings', '/Net/IconThemeName', 'string', 'hicolor')         # and at once when the name changes
        cpl.xfq_set('xsettings', '/Net/IconThemeName', 'string', theme)
    return ok


# ----------------------------------------------------------------------------- putting a theme into use
def set_pointers(t):
    base = pointer_names().get(t.get('pointer_scheme', ''), STANDARD_POINTERS)
    was = cpl.xsetting('/Gtk/CursorThemeName', STANDARD_POINTERS)
    roles = {CURSOR[k]: p.path for k, p in t['pointers'].items() if p.path}
    ok = True
    for r, f in list(roles.items()):
        try:
            pointers.load(f)
        except ValueError:
            ok = False
            del roles[r]
    d = pointers.info(base)
    if d and d['roles'] and all(roles.get(r) == f for r, f in d['roles'].items()) and set(roles) == set(d['roles']):
        theme = base                                        # a scheme the user saved in Mouse Properties
    elif roles:
        theme = pointers.OWN[pointershadow.plain(was) == pointers.OWN[0]]
        if DRY:
            log('would write pointers', theme, roles)
            return ok
        pointers.write(theme, '', d['base'] if d else base, roles, mouse.CURSORS)
    else:
        theme = d['base'] if d else base
    theme = pointershadow.themed(theme, pointershadow.shadowed(was))        # the shadow is no part of a theme
    cpl.xfq_set('xsettings', '/Gtk/CursorThemeName', 'string', theme)
    size = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32
    act(['env', 'XCURSOR_THEME=' + theme, 'XCURSOR_SIZE=%d' % size, 'xsetroot', '-cursor_name', 'left_ptr'])
    return ok


def set_sounds(t):
    new, ok = sounds_of(sound_scheme()), True
    for k, p in t['sounds'].items():
        if k in SOUND:
            good = not p or bool(p.path and mmsys.is_wave(p.path))
            ok = ok and good
            if good:
                new[SOUND[k]] = p.path
    themes = [x for x in cpl.sound_themes() if x != mmsys.CURRENT]
    if not any(new.values()):
        tid = ''
    else:
        tid = next((x for x in sorted(themes, key=lambda x: x != mmsys.STOCK) if sounds_of(x) == new), mmsys.CURRENT)
        if tid == mmsys.CURRENT:
            mmsys.write_theme(tid, 'Current', new)
    xset('xsettings', '/Net/EnableEventSounds', 'bool', 'true' if tid else 'false')
    if tid:
        xset('xsettings', '/Net/SoundThemeName', 'string', tid)
    if not DRY:
        spawn(['gsettings', 'set', 'org.mate.sound', 'theme-name', tid or mmsys.STOCK])
    return ok


def set_wallpaper(t, colour):
    path, ok = t['wallpaper'].path, True
    if t['wallpaper'] and (not path or GdkPixbuf.Pixbuf.get_file_info(path)[0] is None):
        path, ok = '', False
    style = 3 if t.get('stretch') else 2 if t.get('tile') else 1
    if not path and t.get('pattern') and any(patterns.bits(t['pattern'])):
        path, style = patterns.tile(patterns.bits(t['pattern']), colour), 2
    for k in display.desktop_keys():
        if path:
            xset('xfce4-desktop', k, 'string', path)
        xset('xfce4-desktop', k.replace('last-image', 'image-style'), 'int', style if path else 0)
    return ok


def apply(t, on):
    """Put the parts ON of a theme into use -> False when something in it was missing or damaged"""
    now = current()
    os.makedirs(CONF, exist_ok=True)
    if not DRY:
        prev = dict(now, name=T(2, 'Previous Windows settings'))
        if t.get('file') == PREVIOUS:
            t = dict(t)                                     # read already: the file may be written over
        themefile.save(prev, PREVIOUS)
    new, ok = with_ticks(t, now, on), True
    colour = display.hexrgb(new['colors']['Background'])
    if 'saver' in on and 'saver' in t:
        ids = [s['id'] for s in display.screensavers()]
        ok = ok and not (t['saver'] is None or t['saver'] and t['saver'] not in ids)
        if t['saver'] in ids or t['saver'] == '':
            q = display.saver_query()
            act(['paneless-screensaver-apply', '--saver', t['saver'] or 'none', '--password', q.get('Password', 'off') if t['saver'] else 'off'])
    if 'sounds' in on and 'sounds' in t:
        ok = set_sounds(t) and ok
    if 'pointers' in on and 'pointers' in t:
        ok = set_pointers(t) and not any(p and not p.path for p in t['pointers'].values()) and ok
    if 'icons' in on and 'icons' in t:
        ok = set_icons(new['icons']) and not any(not v[0].path and not own_icon(v[0]) for v in t['icons'].values()) and ok
    look, old = scheme_of(new), scheme_of(now)
    if on & {'colors', 'fonts', 'sizes'} and look != old:
        if DRY:
            log('would apply scheme', look)
        else:
            run_live([display.SCHEMER, '--file', '-'], json.dumps(look))
    if 'colors' in on:
        for k in display.desktop_keys():
            xset('xfce4-desktop', k.replace('last-image', 'rgba1'), 'double', ['%.6f' % (c / 255.0) for c in colour] + ['1.000000'])
    if 'wallpaper' in on and 'wallpaper' in t:
        ok = set_wallpaper(t, colour) and ok
    elif 'colors' in on and now['pattern']:                 # a pattern is drawn on the desktop's colour
        set_wallpaper(now, colour)
    if t.get('file') != PREVIOUS:
        keep(last=t.get('file', ''))
    return ok


# ----------------------------------------------------------------------------- the picture
class Preview(display.LookPreview):
    """The desktop with this theme; places measured in a picture of the program (guidebookgallery.org, Windows 98: the same template)"""

    def __init__(self):
        super().__init__()
        self.theme = None

    def show_theme(self, t):
        self.theme, self.scheme = t, dict(t['metrics'], colors=t['colors'], name='')
        self.queue_draw()

    def paper(self, cr, W, H):
        t, colour = self.theme, self.c('Background')
        fill(cr, 0, 0, W, H, colour)
        path = t['wallpaper'].path
        if not path:
            if t.get('pattern') and any(patterns.bits(t['pattern'])):
                patterns.paint(cr, patterns.bits(t['pattern']), colour, 0, 0, W, H)
            return
        if getattr(self, '_paper', (None,))[0] != path:
            try:
                self._paper = (path, GdkPixbuf.Pixbuf.new_from_file(path))
            except GLib.Error:
                self._paper = (path, None)
        pb, sf = self._paper[1], scale_factor()
        if pb is None:
            return
        scr = Gdk.Screen.get_default()
        kx, ky = W / max(1, scr.get_width()), H / max(1, scr.get_height())
        w, h = (W, H) if t.get('stretch') else (max(1, round(pb.get_width() * kx)), max(1, round(pb.get_height() * ky)))
        s = Gdk.cairo_surface_create_from_pixbuf(pb.scale_simple(w * sf, h * sf, GdkPixbuf.InterpType.BILINEAR), sf, None)
        tile = t.get('tile') and not t.get('stretch')
        for x in (range(0, W, w) if tile else ((W - w) // 2,)):
            for y in (range(0, H, h) if tile else ((H - h) // 2,)):
                cr.set_source_surface(s, x, y)
                cr.paint()

    def draw(self, w, cr):
        no_aa(cr)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        if not self.theme:
            return True
        cr.save(); cr.rectangle(2, 2, W - 4, H - 4); cr.clip()
        self.paper(cr, W, H)
        bg = self.c('Background')
        ink = (0, 0, 0) if not self.theme['wallpaper'].path and bg[0] * 2 + bg[1] * 5 + bg[2] > 1024 else (255, 255, 255)     # as names on the desktop
        fd = self.font(self.scheme.get('icon_font') or {})
        for i, (name, n) in enumerate((('computer', 44), ('network-workgroup', 45), ('user-trash', 46))):
            s = icon_surface(name, self.theme['icons'], scale_factor())
            if s is not None:
                cr.set_source_surface(s, 53, 36 + 67 * i)
                cr.paint()
            self.text(cr, T(n), 17, 74 + 67 * i, ink, fd, w=105, center=True)
        x0, y0 = 163, 159
        n = self.scheme.get
        cap = n('caption_h', 18)
        # inactive window
        o = self.frame(cr, x0, y0, 207, 150, False)
        self.caption(cr, x0 + o, y0 + o, 207 - 2 * o, T(53), False)
        # active window
        x, y, ww, hh = x0 + 4, y0 + 5 + cap, 225, 132 - max(0, cap - 18)
        o = self.frame(cr, x, y, ww, hh, True)
        self.caption(cr, x + o, y + o, ww - 2 * o, T(52), True)
        menu, mh, my = self.font(n('menu_font') or {}), n('menu_h', 18), y + o + cap + 1
        fill(cr, x + o, my, ww - 2 * o, mh, self.c('Menu'))
        mx = x + o + 5
        th = self.create_pango_layout('X'); th.set_font_description(menu)
        ty = my + (mh - th.get_pixel_size()[1]) // 2 - 1
        mx += self.text(cr, T(56), mx, ty, self.c('MenuText'), menu)[0] + 12
        self.text(cr, T(57), mx + 1, ty + 1, self.c('ButtonHilight'), menu)
        mx += self.text(cr, T(57), mx, ty, self.c('GrayText'), menu)[0] + 12
        lay = self.create_pango_layout(T(58)); lay.set_font_description(menu)
        fill(cr, mx - 5, my, lay.get_pixel_size()[0] + 12, mh - 1, self.c('Hilight'))
        self.text(cr, T(58), mx, ty, self.c('HilightText'), menu)
        cx, cy, cw, ch = x + o, my + mh, ww - 2 * o, y + hh - o - my - mh
        fill(cr, cx, cy, cw, ch, self.c('Window'))
        edge(cr, cx, cy, cw, ch, 'sunken')
        self.text(cr, T(62), cx + 4, cy + 4, self.c('WindowText'), self.font(n('message_font') or {}, bold=True))
        sb = n('scroll', 16)
        sx = cx + cw - 2 - sb
        fill(cr, sx, cy + 2, sb, ch - 4, self.c('Scrollbar'))
        for yy, up in ((cy + 2, 1), (cy + ch - 2 - sb, -1)):
            self.capbutton(cr, sx, yy, sb, sb, 'scroll')
            for i in range(4):
                fill(cr, sx + sb // 2 - 1 - i, yy + sb // 2 + (i - 2 if up > 0 else 1 - i), 2 * i + 1, 1, self.c('ButtonText'))
        # message box
        x, y, ww, hh = x0 + 12, y0 + 93, 158, 75
        o = self.frame(cr, x, y, ww, hh, True, box=True)
        self.caption(cr, x + o, y + o, ww - 2 * o, T(59), True, buttons=1)
        msg = self.font(n('message_font') or {})
        self.text(cr, T(63), x + o + 3, y + o + cap + 3, self.c('WindowText'), msg)
        fill(cr, x + 48, y + 48, 63, 21, self.c('ButtonFace'))
        self.capbutton(cr, x + 48, y + 48, 63, 21, 'none')
        bold = self.font(n('caption_font') or {}, bold=True)
        lay = self.create_pango_layout(T(60)); lay.set_font_description(bold)
        self.text(cr, T(60), x + 48, y + 48 + (21 - lay.get_pixel_size()[1]) // 2, self.c('ButtonText'), bold, w=63, center=True)
        cr.restore()
        edge(cr, 0, 0, W, H, 'sunken')
        return True


# ----------------------------------------------------------------------------- Pointers, Sounds, etc...
class Previews(Sheet):
    def __init__(self, parent, t):
        super().__init__(T(48, 'Previews'), 'paneless-themes', parent=parent)
        self.t, self.file = t, ''
        self.connect('destroy', lambda *_: self.stop())
        self.player = None
        pages = ((30, 610, 49, [(n, k) for n, k in zip(range(64, 78), themefile.POINTERS)]),
                 (32, 612, 50, [(n, k) for n, k in zip(range(80, 101), ('.Default', 'AppGPFault', 'Maximize', 'MenuCommand', 'MenuPopup', 'Minimize', 'Open', 'Close',
                                                                         'RestoreDown', 'RestoreUp', 'RingIn', 'RingOut', 'SystemAsterisk', 'SystemDefault',
                                                                         'SystemExclamation', 'SystemExit', 'SystemHand', 'SystemQuestion', 'SystemStart',
                                                                         'EmptyRecycleBin', 'MailBeep')) if k in SOUND]),
                 (34, 614, 51, [(106, 'wallpaper'), (107, 'computer'), (108, 'network-workgroup'), (109, 'user-trash-full'), (110, 'user-trash'),
                                (111, 'folder-documents'), (112, 'saver')]))
        for dlg, box, title, rows in pages:
            pic = Gtk.DrawingArea()
            p = DlgPage('themes', str(dlg), custom={130: lambda c, pic=pic: pic})
            pic.connect('draw', self.draw_picture, p)
            p.chosen, p.kind = None, dlg
            add_page(self, p, T(title))
            store = p.w[box].get_model()
            for n, k in rows:
                store.append([None, T(n), k])
            p.w[620].set_can_focus(True)
            p.w[box].get_selection().connect('changed', self.picked, p)
            if dlg == 32:
                p.w[602].set_label('')
                p.w[602].connect_after('draw', mmsys.SoundsProperties2.draw_play)
                p.w[602].set_tooltip_text('Play')
                p.click(602, lambda: self.play())
                p.w[box].connect('row-activated', lambda *_: self.play())
                self.sound_page = p
            p.w[box].get_selection().select_path(Gtk.TreePath.new_first())
        fit_sheet(self)
        for b in (self.ok, self.apply):                     # PSM_CANCELTOCLOSE: only Close is left
            b.set_no_show_all(True)
            b.hide()
        self.cancel.set_label('Close')
        self.cancel.set_can_default(True)
        self.cancel.grab_default()
        self.show_all()

    def picked(self, sel, p):
        m, it = sel.get_selected()
        k = p.chosen = m[it][2] if it else None
        t = self.t
        if p.kind == 30:
            f = t['pointers'].get(k, '')
        elif p.kind == 32:
            f = t['sounds'].get(k, '')
            p.sensitive(602, bool(f and f.path))
        elif k == 'saver':
            f = '%WinDir%system32\\' + themefile.SAVERS[t['saver']] if t['saver'] in themefile.SAVERS else t.get('saver_file', '')
        elif k == 'wallpaper':
            f = t['wallpaper']
        else:
            got = t['icons'].get(k)
            f = got if got else themefile.ICONS[k][2] if k else ''
        self.text_of(p, f)
        p.w[130].queue_draw()

    @staticmethod
    def text_of(p, f):
        file, number = (f, '') if not isinstance(f, tuple) else (f[0], ',%d' % f[1])
        if getattr(file, 'path', ''):
            import shellns
            return p.text(620, shellns.to_win(file.path) + number)
        f = str(file) + number
        if f.lower().startswith('%windir%'):
            f = 'C:\\WINNT\\' + f[8:].lstrip('\\')
        p.text(620, f or mmsys.NONE)

    def draw_picture(self, w, cr, p):
        W, H, k, t, sf = w.get_allocated_width(), w.get_allocated_height(), p.chosen, self.t, scale_factor()
        edge(cr, 0, 0, W, H, 'thin')
        cr.rectangle(1, 1, W - 2, H - 2); cr.clip()
        s, size = None, 32
        if p.kind == 30 and k:
            f = t['pointers'].get(k)
            size = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32
            try:
                c = pointers.FileCursor(pointers.load(f.path), size, sf) if f and f.path else None
            except ValueError:
                c = None
            base = pointer_names().get(t.get('pointer_scheme', ''), STANDARD_POINTERS)
            s = (c or mouse.ThemeCursor(base, mouse.CURSORS[CURSOR[k]], size, sf)).get_surface()[0]
        elif p.kind == 32 and k and t['sounds'].get(k):
            s = Gtk.IconTheme.get_default().load_surface('audio-x-wav', 32, sf, None, Gtk.IconLookupFlags.GENERIC_FALLBACK) \
                if Gtk.IconTheme.get_default().has_icon('audio-x-wav') else None
        elif k == 'wallpaper' and t['wallpaper'].path:
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(t['wallpaper'].path, (W - 2) * sf, (H - 2) * sf, True)
                s = Gdk.cairo_surface_create_from_pixbuf(pb, sf, None)
            except GLib.Error:
                pass
        elif k == 'saver' and t['saver']:
            th = Gtk.IconTheme.get_default()
            s = th.load_surface('preferences-desktop-screensaver', 32, sf, None, 0) if th.has_icon('preferences-desktop-screensaver') else None
        elif k in themefile.ICONS:
            s = icon_surface(k, t['icons'], sf)
        if s is not None:
            cr.set_source_surface(s, (W - s.get_width() // sf) // 2, (H - s.get_height() // sf) // 2)
            cr.paint()
        return True

    def stop(self):
        if self.player and self.player.poll() is None:
            self.player.terminate()

    def play(self):
        self.stop()
        f = self.t['sounds'].get(self.sound_page.chosen)
        if f and f.path:
            for prog in ('paplay', 'pw-play', 'aplay'):
                if GLib.find_program_in_path(prog):
                    self.player = subprocess.Popen([prog, f.path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    break


# ----------------------------------------------------------------------------- the window
def tasks():
    sys.path.append('/usr/lib/paneless')
    import schedtasks
    return schedtasks


def rotation():
    """The monthly task, or None"""
    return next((t for t in tasks().own_tasks() if t.name == TASK), None)


def set_rotation(on):
    """-> error text"""
    st, old = tasks(), rotation()
    if DRY:
        log('would rotate monthly:', on)
        return ''
    if on and old is None:
        return st.save({'name': TASK, 'run': 'paneless-cpl2 themes /r', 'comments': T(702), 'kind': 'monthly', 'day': 1, 'time': '12:00', 'ac_only': False,
                        'creator': GLib.get_user_name()})[1]
    if not on and old is not None:
        return st.delete(old) or ''
    return ''


def themes_in(folder):
    try:
        return sorted((os.path.join(folder, n) for n in os.listdir(folder) if n.lower().endswith('.theme') and not n.startswith('.')),
                      key=lambda p: os.path.basename(p).lower())
    except OSError:
        return []


def documents():
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser('~')


def full(t, now):
    """What a file leaves out is what is in use"""
    out = with_ticks(t, now, set(TICKS.values()))
    out['file'] = t.get('file', '')
    return out


class DesktopThemes(Gtk.Window):
    def __init__(self):
        super().__init__(title=T(0, 'Desktop Themes'))
        self.set_icon_name('paneless-themes')
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (self.destroy() or True))
        st = state()
        self.folder = st.get('folder') if os.path.isdir(str(st.get('folder') or '')) else documents()
        self.now, self.shown, self.theme, self.filling = current(), None, None, False
        self.preview = Preview()
        p = self.page = DlgPage('themes', '10', custom={130: lambda c: self.preview}, skip=(140, 150))
        self.add(p)
        on = st.get('ticks')
        for cid, k in TICKS.items():
            p.check(cid, k in on if isinstance(on, list) else True)
            p.w[cid].connect('toggled', self.ticked)
        p.w[160].set_xalign(0.5)
        self.rotate0 = rotation() is not None
        p.check(380, self.rotate0)
        self.fill('')
        p.w[100].connect('changed', self.chosen)
        p.click(110, self.save_as)
        p.click(120, self.delete)
        p.click(200, self.saver)
        p.click(210, lambda: Previews(self, self.seen()))
        p.click(1, self.ok)
        p.click(2, self.destroy)
        p.click(400, self.apply_now)
        p.w[1].set_can_default(True)
        p.w[1].grab_default()
        self.pick()
        self.show_all()
        p.w[100].get_child().grab_focus()

    # the list
    def fill(self, active):
        self.filling = True
        rows = [('', T(1))] + ([('previous', T(2))] if os.path.isfile(PREVIOUS) else [])
        rows += [(f, os.path.splitext(os.path.basename(f))[0]) for f in themes_in(self.folder)] + [('other', T(9))]
        self.page.combo(100, rows, active)
        self.shown = self.page.w[100].get_active_id()
        self.filling = False

    def chosen(self, *_):
        new = self.page.w[100].get_active_id()
        if self.filling or new is None or new == self.shown:
            return
        if new == 'other':
            GLib.idle_add(self.other)
            return
        self.shown = new
        self.pick()

    def back(self):
        self.filling = True
        self.page.w[100].set_active_id(self.shown)
        self.filling = False

    def other(self):
        self.back()
        d = Gtk.FileChooserDialog(title=T(35, 'Open Theme'), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        self.only_themes(d)
        d.set_current_folder(self.folder)
        f = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if f:
            self.open(f)

    def open(self, f):
        if not themefile.is_theme(f):
            message(self, T(17) % self.name(f), Gtk.MessageType.WARNING, title=T(0))
            return
        self.folder = os.path.dirname(f)
        keep(folder=self.folder)
        self.fill(f)
        self.pick()

    @staticmethod
    def only_themes(d):
        f = Gtk.FileFilter()
        f.set_name('Theme Files')
        f.add_pattern('*.[Tt][Hh][Ee][Mm][Ee]')
        d.add_filter(f)

    @staticmethod
    def name(f):
        import shellns
        return shellns.to_win(f)

    def pick(self):
        """Show the chosen entry"""
        f = {'': None, 'previous': PREVIOUS}.get(self.shown, self.shown)
        self.theme = None
        if f:
            try:
                self.theme = themefile.load(f)
            except (OSError, themefile.NotATheme):
                if self.get_mapped():
                    message(self, T(16) % self.name(f), Gtk.MessageType.WARNING, title=T(0))
                self.filling = True
                self.page.w[100].remove(self.page.w[100].get_active())
                self.page.w[100].set_active_id('')
                self.shown, self.filling = '', False
            else:
                if self.shown == 'previous':
                    self.theme['name'] = T(2)
        self.refresh()

    def ticks(self):
        return {k for cid, k in TICKS.items() if self.page.check(cid)}

    def seen(self):
        return full(self.theme, self.now) if self.theme else self.now

    def ticked(self, *_):
        self.refresh()

    def refresh(self):
        p, t = self.page, self.theme
        p.sensitive(110, t is None)
        p.sensitive(120, t is not None and self.shown != 'previous')
        for cid in TICKS:
            p.sensitive(cid, t is not None)
        p.sensitive(400, t is not None and bool(self.ticks()))
        p.sensitive(200, bool(self.seen()['saver']))
        self.preview.show_theme(with_ticks(t, self.now, self.ticks()) if t else self.now)
        p.text(160, T(6) % (t or self.now)['name'])

    # the buttons
    def save_as(self):
        d = Gtk.FileChooserDialog(title=T(34, 'Save Theme'), transient_for=self, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.ACCEPT)
        self.only_themes(d)
        d.set_do_overwrite_confirmation(True)
        d.set_current_folder(self.folder)
        d.set_current_name(T(33, 'Untitled.Theme'))
        f = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if not f:
            return
        if not f.lower().endswith('.theme'):
            f += '.Theme'
            if os.path.exists(f) and not self.ask(self.name(f) + T(37)):
                return
        try:
            themefile.save(self.now, f)
        except OSError as e:
            log('save', e)
            message(self, T(20) % self.name(f), Gtk.MessageType.WARNING, title=T(0))
            return
        self.folder = os.path.dirname(f)
        keep(folder=self.folder)
        self.fill(f)
        self.pick()

    def ask(self, text):
        q = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
        q.set_title(T(0))
        yes = q.run() == Gtk.ResponseType.YES
        q.destroy()
        return yes

    def delete(self):
        f = self.shown
        if not self.ask(T(32) % self.theme['name']):
            return
        try:
            Gio.File.new_for_path(f).trash(None)
        except GLib.Error as e:
            log('delete', e)
            message(self, T(18) % self.theme['name'], Gtk.MessageType.WARNING, title=T(0))
            return
        self.fill('')
        self.pick()

    def saver(self):
        """The theme's screen saver on the whole screen, until a key or the mouse ends it"""
        s = next((s for s in display.screensavers() if s['id'] == self.seen()['saver']), None)
        if s and s['fullscreen']:
            spawn(shlex.split(s['fullscreen']))

    def apply_now(self):
        """-> False: something went wrong and was said"""
        p, good = self.page, True
        want = p.check(380)
        if want != self.rotate0:
            err = set_rotation(want)
            if err:
                log('rotation', err)
                message(self, T(25), Gtk.MessageType.WARNING, title=T(0))
                p.check(380, self.rotate0)
                good = False
            else:
                self.rotate0 = want
        keep(ticks=sorted(self.ticks()))
        if self.theme is None or not self.ticks():
            return good
        name, chosen = self.theme['name'], self.shown
        self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'watch'))
        try:
            fine = apply(self.theme, self.ticks())
        except (OSError, ValueError, GLib.Error) as e:
            log('apply', e)
            fine = False
        self.get_window().set_cursor(None)
        self.now = current()
        self.fill(chosen)
        self.pick()
        if not fine:
            message(self, T(19) % name, Gtk.MessageType.WARNING, title=T(0))
        return good and fine

    def ok(self):
        self.apply_now()
        self.destroy()


def rotate():
    """themes /r: the next theme of the folder, once a month"""
    st = state()
    files = [f for f in themes_in(st.get('folder') or documents()) if themefile.is_theme(f)]
    if not files:
        return
    last = st.get('last')
    f = files[(files.index(last) + 1) % len(files)] if last in files else files[0]
    on = st.get('ticks')
    if f != last:
        apply(themefile.load(f), set(on) if isinstance(on, list) else set(TICKS.values()))


def show(*args):
    if args and args[0].lower() == '/r':
        rotate()
        return None
    w = DesktopThemes()
    if args and os.path.isfile(args[0]):                # a .theme file was double-clicked
        GLib.idle_add(lambda: w.open(os.path.abspath(args[0])) and False)
    return w
