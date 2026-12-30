"""Colour schemes (Display Properties > Appearance): which of Windows' system colours each colour of our own look stands for.

The look is written with the colours of Windows Standard (#d4d0c8 is the button face, #ffffff a window, a highlight or a
selected text ...). css(text, colors) puts another scheme's colours in their place; what a white or black is, is told by the
property and the selector. /usr/local/lib/paneless/schemes/apply uses it for the theme; paneless_scheme.pth loads this file in
Python programs while a scheme other than Windows Standard is in use, and hook() then does the same to their own style sheets.
colors: {'Window': '#ffffff', ...}, the names of HKEY_CURRENT_USER\\Control Panel\\Colors."""
import json
import os
import re
import sys

CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'color-scheme.json')
STANDARD = {
    'Scrollbar': '#d4d0c8', 'Background': '#3a6ea5', 'ActiveTitle': '#0a246a', 'InactiveTitle': '#808080', 'Menu': '#d4d0c8',
    'Window': '#ffffff', 'WindowFrame': '#000000', 'MenuText': '#000000', 'WindowText': '#000000', 'TitleText': '#ffffff',
    'ActiveBorder': '#d4d0c8', 'InactiveBorder': '#d4d0c8', 'AppWorkspace': '#808080', 'Hilight': '#0a246a',
    'HilightText': '#ffffff', 'ButtonFace': '#d4d0c8', 'ButtonShadow': '#808080', 'GrayText': '#808080', 'ButtonText': '#000000',
    'InactiveTitleText': '#d4d0c8', 'ButtonHilight': '#ffffff', 'ButtonDkShadow': '#404040', 'ButtonLight': '#d4d0c8',
    'InfoText': '#000000', 'InfoWindow': '#ffffe1', 'HotTrackingColor': '#000080', 'GradientActiveTitle': '#a6caf0',
    'GradientInactiveTitle': '#c0c0c0'}

# @define-color names of the theme that say themselves what they are
DEFINE = {
    'bg_color': 'ButtonFace', 'fg_color': 'WindowText', 'panel_fg_color': 'ButtonText', 'panel_fg_color_bright': 'HilightText',
    'base_color': 'Window', 'text_color': 'WindowText', 'text_color_light': 'GrayText', 'selected_bg_color': 'Hilight',
    'selected_fg_color': 'HilightText', 'selected_inactive_bg_color': 'ButtonFace', 'selected_inactive_fg_color': 'ButtonText',
    'tooltip_bg_color': 'InfoWindow', 'tooltip_fg_color': 'InfoText', 'bg_bright': 'Window', 'bg_shade': 'ButtonShadow',
    'border_bright': 'ButtonHilight', 'border_light': 'ButtonLight', 'border_dark': 'ButtonDkShadow', 'border_shade': 'ButtonShadow',
    'border_shade_dark': 'ButtonDkShadow', 'outline_color': 'WindowText', 'font_bright': 'HilightText', 'menu_text_color': 'MenuText',
    'menu_bg_color': 'Menu', 'button_text_color': 'ButtonText', 'button_bg_color': 'ButtonFace',
    'scrollbar_trough_bg_color': 'Scrollbar', 'scrollbar_solid_color': 'Scrollbar', 'window_title_bg_color': 'ActiveTitle',
    'window_title_text_color': 'TitleText', 'inactive_title_bg_color': 'InactiveTitle', 'inactive_title_text_color': 'InactiveTitleText',
    'info_bg_color': 'InfoWindow', 'link_color': 'HotTrackingColor', 'link_color_shadow': 'ButtonHilight', 'light_shadow': 'ButtonHilight',
    'dark_shadow': 'ButtonShadow', 'text_bright': 'HilightText'}

HEX = re.compile(r'#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_-])')
WORD = re.compile(r'(?<![\w@.#/-])(white|black)(?![\w./-])')
MENU = re.compile(r'\bmenu\b|menupopup|menubar|menuitem|\.menu\b|context-menu|popup-menu', re.I)
TIP = re.compile(r'tooltip|balloon|infotip', re.I)
BUTTON = re.compile(r'\bbutton\b|\.button|toolbar|tasklist|notebook|\btab\b|\bheader\b|xfce4-panel|statusbar|scrollbar|\bcombobox\b(?!.*(entry|window))', re.I)
PICKED = re.compile(r':selected|selection|:hover|:checked|progress|\.selected|:focus|-selected|highlight', re.I)
TITLE = re.compile(r'title|headerbar|caption', re.I)


def full(h):
    h = h.lower()
    if h in ('white', 'black'):
        return {'white': '#ffffff', 'black': '#000000'}[h]
    return h if len(h) == 7 else '#' + ''.join(c * 2 for c in h[1:])


def variable(name, h):
    """The same for a variable of a style sheet of Internet Explorer or Outlook Express (--face: #d4d0c8), which says by its name what it is."""
    fore = re.search(r'text|-fg$|(?<!background)-color$', name) and not re.search(r'background|-bg|border|accent|indicator|selected-item-color|outline', name)
    if h == '#ffffff':
        return 'ButtonHilight' if re.search(r'hilite|hilight', name) else 'HilightText' if re.search(r'sel(ected)?.*text|number-fg', name) else 'Window'
    if h == '#000000':
        return 'WindowFrame' if 'border' in name else 'MenuText' if 'menu' in name else 'ButtonText' if re.search(r'button|toolb', name) else 'WindowText'
    if h == '#d4d0c8':
        return 'ButtonLight' if name == '--light' else 'Menu' if 'mface' in name else 'ButtonFace'
    if h == '#808080':
        return 'GrayText' if fore or name == '--gray' else 'AppWorkspace' if 'body-bg' in name else 'ButtonShadow'
    return {'#404040': 'ButtonDkShadow', '#0a246a': 'Hilight', '#ffffe1': 'InfoWindow', '#a6caf0': 'GradientActiveTitle'}.get(h)


def role(prop, sel, value, h):
    """The system colour that colour h (#rrggbb) of Windows Standard is in this declaration; None: leave it alone."""
    prop, last = prop.lower(), sel.split(',')[-1]
    if prop.startswith('--'):
        return variable(prop, h)
    line = prop.startswith(('border', 'outline')) or prop == 'box-shadow'       # edges
    fore = prop in ('color', 'caret-color', '-gtk-secondary-caret-color', '-gtk-icon-palette', 'text-decoration-color')
    gradient = 'gradient' in value
    if h == '#d4d0c8':
        if fore:
            return 'InactiveTitleText' if TITLE.search(last) else 'ButtonFace'
        if prop == 'box-shadow':
            return 'ButtonLight'
        return 'Menu' if MENU.search(last) and not line else 'ButtonFace'
    if h in ('#ffffff', '#fcfcfc'):
        if prop == 'text-shadow':
            return 'ButtonHilight'
        if fore:
            return 'TitleText' if TITLE.search(last) else 'HilightText'
        if line or gradient:
            return 'ButtonHilight'
        return 'InfoWindow' if TIP.search(last) else 'Window'
    if h == '#000000':
        if prop == 'text-shadow':
            return None
        if fore:
            return ('InfoText' if TIP.search(last) else 'MenuText' if MENU.search(last) else
                    'ButtonText' if BUTTON.search(last) else 'WindowText')
        if line:
            return 'InfoText' if TIP.search(last) else 'WindowFrame'
        return 'WindowText' if gradient or 'outline' in prop else 'WindowFrame'
    if h == '#0a246a':
        return 'ActiveTitle' if TITLE.search(last) else 'Hilight'
    if h == '#808080':
        return 'GrayText' if fore else 'InactiveTitle' if TITLE.search(last) and not line else 'ButtonShadow'
    return {'#404040': 'ButtonDkShadow', '#ffffe1': 'InfoWindow', '#a6caf0': 'GradientActiveTitle', '#000080': 'HotTrackingColor',
            '#0000ff': 'HotTrackingColor'}.get(h)


def flat(colors):
    """Disabled text is grey over a white edge, unless the scheme has a colour of its own for it (High Contrast's green)."""
    return colors.get('GrayText') != colors.get('ButtonShadow')


def value(prop, sel, text, colors):
    if prop.lower() == 'text-shadow' and flat(colors) and HEX.search(text):
        return ' none'
    parts = re.split(r'(url\([^)]*\)|"[^"]*"|\'[^\']*\')', text)
    for i in range(0, len(parts), 2):
        def swap(m):
            r = role(prop, sel, text, full(m.group(0)))
            return colors.get(r, m.group(0)) if r else m.group(0)
        parts[i] = WORD.sub(swap, HEX.sub(swap, parts[i])) if 'icon-effect' not in prop else parts[i]
    return ''.join(parts)


TOKEN = re.compile(r'(/\*.*?\*/)|("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|url\([^)]*\))|([{};])', re.S)


def css(text, colors):
    """A GTK style sheet in the colours of a scheme."""
    if isinstance(text, (bytes, bytearray)):
        return css(bytes(text).decode('utf-8'), colors).encode('utf-8')
    out, stack, pos, start = [], [], 0, 0
    chunk = []                                  # (text, is comment) since the last { } or ;

    def plain():
        return ''.join(t for t, comment in chunk if not comment)

    def declaration(end):
        s = plain()
        m = re.match(r'\s*@define-color\s+(\w+)\s+(.*)$', s, re.S)
        if m:
            name, val = m.group(1), m.group(2)
            if name in ('disabled_font', 'disabled_fg_color'):
                val = colors['GrayText']
            elif name == 'disabled_font_shadow' and flat(colors):
                val = 'rgba(0,0,0,0)'
            elif DEFINE.get(name) in colors and not val.strip().startswith(('@', 'shade', 'mix', 'alpha')):
                val = colors[DEFINE[name]]
            else:
                val = value('background-color' if 'bg' in name else 'color', name, val, colors)
            out.append(''.join(t for t, comment in chunk if comment) + '\n@define-color %s %s' % (name, val) + end)
        elif ':' in s and stack:
            prop = s.split(':', 1)[0].strip()
            sel = next((x for x in reversed(stack) if not re.match(r'\s*(\d+%|from|to)\b', x)), '')
            seen = False
            for t, comment in chunk:
                if comment:
                    out.append(t)
                    continue
                if not seen and ':' in t:
                    head, t = t.split(':', 1)
                    out.append(head + ':')
                    seen = True
                out.append(value(prop, sel, t, colors) if seen else t)
            out.append(end)
        else:
            out.append(''.join(t for t, _c in chunk) + end)
        chunk.clear()

    # url() and strings must stay in one piece with their declaration
    buf = ''
    for m in TOKEN.finditer(text):
        buf += text[pos:m.start()]
        pos = m.end()
        if m.group(1):
            if buf:
                chunk.append((buf, False))
                buf = ''
            chunk.append((m.group(1), True))
        elif m.group(2):
            buf += m.group(2)
        else:
            if buf:
                chunk.append((buf, False))
                buf = ''
            c = m.group(3)
            if c == '{':
                sel = plain().strip()
                out.append(''.join(t for t, _c in chunk) + '{')
                chunk.clear()
                stack.append(sel)
            elif c == ';':
                declaration(';')
            else:
                declaration('')
                out.append('}')
                if stack:
                    stack.pop()
    buf += text[pos:]
    if buf:
        chunk.append((buf, False))
    out.append(''.join(t for t, _c in chunk))
    return ''.join(out)


_seen = [None, {}]


def load():
    """The scheme in use: {'name', 'colors', ...}; {} = Windows Standard."""
    try:
        st = os.stat(CONF)
        stamp = (st.st_mtime_ns, st.st_ino)
    except OSError:
        stamp = None
    if stamp != _seen[0]:
        _seen[:] = [stamp, {}]
        try:
            with open(CONF, encoding='utf-8') as f:
                s = json.load(f)
            if all(re.match(r'#[0-9a-f]{6}\Z', v) for v in s['colors'].values()):
                s['colors'] = dict(STANDARD, **s['colors'])
                _seen[1] = s
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            pass
    return _seen[1]


def colors():
    return load().get('colors', STANDARD)


def rgb(name):
    """(r, g, b), 0-1 as cairo wants it, of a system colour in the scheme in use."""
    h = colors().get(name) or STANDARD[name]
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def paint(cr, name):
    cr.set_source_rgb(*rgb(name))


def hook(gtk):
    """gtk: gi.overrides.Gtk. Style sheets given to load_from_data() are mapped, and mapped again when the scheme changes."""
    cls = getattr(gtk, 'CssProvider', None) or gtk.Gtk.CssProvider   # PyGObject puts its own class over GTK's
    real = cls.load_from_data
    kept, state = {}, {'on': False, 'busy': False, 'colors': None}

    def give(provider, data):
        c = load().get('colors')
        return real(provider, css(data, c) if c else data)

    def changed(*_a):
        c = load().get('colors')
        if c == state['colors'] or state['busy']:
            return
        state['colors'], state['busy'] = c, True
        for p, d in list(kept.items()):
            try:
                give(p, d)
            except Exception:
                pass
        state['busy'] = False

    def load_from_data(self, data, *a):
        kept[self] = data                       # held for good: GTK keeps the provider, but not this Python object of it
        if not state['on']:
            s = gtk.Gtk.Settings.get_default()
            if s is not None:
                state.update(on=True, colors=load().get('colors'))
                s.connect('notify::gtk-theme-name', changed)
        return give(self, data)
    cls.load_from_data = load_from_data


class Color(tuple):
    """A system colour for cairo that always is the one of the scheme in use: FACE = color('ButtonFace'); cr.set_source_rgb(*FACE)"""

    def now(self):
        h = colors().get(self.role) or STANDARD[self.role]
        if self.plain and not load():
            h = self.plain
        return tuple(int(h[i:i + 2], 16) / self.div for i in (1, 3, 5))

    def __iter__(self):
        return iter(self.now())

    def __getitem__(self, i):
        return self.now()[i]


def color(name, top=1, plain=None):
    """top: 1 for 0-1, 255 for 0-255. plain: what it is in Windows Standard, when that is not the system colour itself"""
    h, div = plain or STANDARD[name], 255 if top == 1 else 1
    c = Color(int(h[i:i + 2], 16) / div for i in (1, 3, 5))
    c.role, c.div, c.plain = name, div, plain
    return c


def glyphs(pb):
    """A toolbar picture (GdkPixbuf) in the scheme's colours, as Windows maps its button bitmaps: black, greys and white are the
    button's text, edges and face; everything else stays."""
    s = load().get('colors')
    if pb is None or not s or not pb.get_has_alpha():
        return pb
    from gi.repository import GdkPixbuf, GLib
    want = {(0, 0, 0): 'ButtonText', (128, 128, 128): 'ButtonShadow', (192, 192, 192): 'ButtonFace', (212, 208, 200): 'ButtonFace'}
    if s['ButtonFace'] == STANDARD['ButtonFace'] and s['ButtonText'] == '#000000':
        return pb
    swap = {k: tuple(int(s[v][i:i + 2], 16) for i in (1, 3, 5)) for k, v in want.items()}
    d, w, h, rs = bytearray(pb.get_pixels()), pb.get_width(), pb.get_height(), pb.get_rowstride()
    for y in range(h):
        for i in range(y * rs, y * rs + 4 * w, 4):
            n = swap.get(tuple(d[i:i + 3])) if d[i + 3] else None
            if n:
                d[i:i + 3] = bytes(n)
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(d)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, rs)
