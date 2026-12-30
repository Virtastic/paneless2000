"""Desktop theme files (.theme) of Windows 95 Plus! to Windows 2000: reading and writing them. No GTK here.

A theme here is a dictionary:
  name        the file's name without its ending
  colors      {'Window': '#ffffff', ...}, the names of HKEY_CURRENT_USER\\Control Panel\\Colors
  metrics     {'border', 'scroll', 'caption_h', 'smcaption_h', 'menu_h': pixels, '..._font': {'face', 'height', 'weight', 'italic'}}
  look        name of the Appearance scheme ('' = none)
  wallpaper   Place: a picture; tile, stretch: bool; pattern: '170 85 ...' or ''
  saver       our name of the screen saver, '' = none; saver_file: what the file says
  pointers    {'Arrow': Place, ...}; pointer_scheme: name
  sounds      {'SystemHand': Place, ...}
  icons       {'computer': (Place, number), ...}
A file made by somebody else may lack any of them: the key is missing then and that setting stays as it is."""
import os
import re
import struct
import sys

from paneless_scheme import STANDARD

sys.path.append('/usr/lib/paneless-explorer')
import paneless_oldname                                                 # noqa: E402

MAGIC = ('MasterThemeSelector', 'MTSM', 'DABJDKT')              # themes.exe takes a file for a theme only with this line in it
FONTS = ('caption_font', 'smcaption_font', 'menu_font', 'status_font', 'message_font')
SIZES = ('border', 'scroll', 'caption_h', 'smcaption_h', 'menu_h')
POINTERS = ('Arrow', 'Help', 'AppStarting', 'Wait', 'NWPen', 'No', 'SizeNS', 'SizeWE', 'Crosshair', 'IBeam', 'SizeNWSE', 'SizeNESW',
            'SizeAll', 'UpArrow')                                       # in the order of the strings 64 to 77
SOUNDS = ('.Default', 'AppGPFault', 'Maximize', 'MenuCommand', 'MenuPopup', 'Minimize', 'Open', 'Close', 'RestoreDown', 'RestoreUp', 'RingIn',
          'RingOut', 'SystemAsterisk', 'SystemDefault', 'SystemExclamation', 'SystemExit', 'SystemHand', 'SystemQuestion', 'SystemStart',
          'EmptyRecycleBin', 'MailBeep')                                # strings 80 to 100
ICONS = {'computer': ('{20D04FE0-3AEA-1069-A2D8-08002B30309D}', 'DefaultValue', '%WinDir%explorer.exe,0'),
         'network-workgroup': ('{208D2C60-3AEA-1069-A2D7-08002B30309D}', 'DefaultValue', '%WinDir%system32\\shell32.dll,17'),
         'user-trash-full': ('{645FF040-5081-101B-9F08-00AA002F954E}', 'full', '%WinDir%system32\\shell32.dll,32'),
         'user-trash': ('{645FF040-5081-101B-9F08-00AA002F954E}', 'empty', '%WinDir%system32\\shell32.dll,31'),
         'folder-documents': ('{450D8FBA-AD25-11D0-98A8-0800361B1103}', 'DefaultValue', 'mydocs.dll,0')}
OWN_ICONS = ('explorer.exe', 'shell32.dll', 'mydocs.dll', 'cool.dll')           # Windows' own pictures: the ones of our icon theme
SAVERS = {'beziers': 'ssbezier.scr', 'blank': 'scrnsave.scr', 'flowerbox': 'ssflwbox.scr', 'flyingobjects': 'ss3dfo.scr', 'logon': 'logon.scr',
          'marquee': 'ssmarque.scr', 'maze': 'ssmaze.scr', 'mystify': 'ssmyst.scr', 'pipes': 'sspipes.scr', 'starfield': 'ssstars.scr',
          'text3d': 'sstext3d.scr'}
SAVERS98 = {'blank screen.scr': 'blank', 'curves and colors.scr': 'beziers', 'mystify your mind.scr': 'mystify', 'scrolling marquee.scr': 'marquee',
            'flying through space.scr': 'starfield', 'starfield simulation.scr': 'starfield', '3d pipes.scr': 'pipes', '3d maze.scr': 'maze',
            '3d text.scr': 'text3d', '3d flower box.scr': 'flowerbox', '3d flying objects.scr': 'flyingobjects'}     # Windows 98's file names


class NotATheme(ValueError):
    pass


class Place(str):
    """A file named in a theme, as Windows writes it; .path: the real file, '' when it is not there"""
    path = ''


def place(text, home):
    """TEXT from a theme file in the folder HOME -> Place"""
    import shellns
    p = Place(text)
    t = text.strip().strip('"')
    if not t:
        return p
    t = re.sub(r'(?i)%themedir%\\?', lambda m: home.rstrip('/') + '/', t)
    t = re.sub(r'(?i)%(windir|systemroot)%\\?', lambda m: 'C:\\WINNT\\', t)
    if t.startswith(('\\\\', '//')):                                     # another computer: never asked just because a file names it
        return p
    if t.startswith('/'):
        real = shellns.resolve_ci(os.path.normpath(t.replace('\\', '/')))
        if not real or not os.path.isfile(real): real = shellns.resolve_ci(os.path.normpath(paneless_oldname.text(t.replace('\\', '/'))))     # saved before release 24
    elif re.match(r'[A-Za-z]:', t):
        real = shellns.from_win(t)
    else:
        real = shellns.from_win('C:\\WINNT\\' + t)
    for c in (real, shellns.resolve_ci(os.path.join(home, re.split(r'[\\/]', t)[-1]))):       # moved together with the theme
        if c and os.path.isfile(c):
            p.path = os.path.realpath(c) if c.startswith('/WINNT/') else c
            break
    return p


def windows(path):
    """A real file -> how the theme names it. Only a name that leads back to the same file."""
    import shellns
    if not path:
        return ''
    w = shellns.to_win(path)
    back = shellns.from_win(w) if w else None
    if not back or os.path.realpath(back) != os.path.realpath(path):
        return path
    return re.sub(r'(?i)^C:\\WINNT\\', lambda m: '%WinDir%', w)


# ----------------------------------------------------------------------------- Windows' binary structures, written as decimal bytes
def raw(text):
    try:
        return bytes(int(x) for x in text.split())
    except ValueError:
        return b''


def text(data):
    return ' '.join(str(b) for b in data)


def font(b, at):
    h, _w, _e, _o, weight = struct.unpack_from('<5i', b, at)
    face = b[at + 28:at + 60].split(b'\0')[0].decode('cp1252', 'replace')
    face = ''.join(c for c in face if c.isprintable())
    if not face or not 4 <= abs(h) <= 100:
        return None
    return {'face': face, 'height': -abs(h), 'weight': 700 if weight >= 600 else 400, 'italic': bool(b[at + 20])}


def font_raw(f):
    face = f.get('face', '').encode('cp1252', 'replace')[:31]
    return struct.pack('<5i8B32s', f.get('height', -11), 0, 0, 0, f.get('weight', 400), 1 if f.get('italic') else 0, 0, 0, 0, 0, 0, 0, 0, face)


def metrics(nonclient, icon):
    out, b = {}, raw(nonclient)
    if len(b) >= 340:                                                   # NONCLIENTMETRICSA
        v = struct.unpack_from('<6i', b)
        sm, menu = struct.unpack_from('<2i', b, 84), struct.unpack_from('<2i', b, 152)
        for k, n, lo, hi in (('border', v[1], 1, 50), ('scroll', v[2], 13, 100), ('caption_w', v[4], 18, 100), ('caption_h', v[5], 18, 100),
                             ('smcaption_h', sm[1], 8, 100), ('menu_h', menu[1], 18, 100)):
            out[k] = max(lo, min(hi, n))                                # the limits of Display Properties > Appearance
        for k, at in zip(FONTS, (24, 92, 160, 220, 280)):
            f = font(b, at)
            if f:
                out[k] = f
    b = raw(icon)
    if len(b) >= 76:                                                    # ICONMETRICSA
        f = font(b, 16)
        if f:
            out['icon_font'] = f
    return out


def metrics_raw(m):
    f = lambda k: font_raw(m.get(k) or {'face': 'Tahoma', 'height': -11})
    n = lambda k, d: int(m.get(k) or d)
    b = struct.pack('<6i', 340, n('border', 1), n('scroll', 16), n('scroll', 16), n('caption_w', n('caption_h', 18)), n('caption_h', 18)) + f('caption_font')
    b += struct.pack('<2i', n('smcaption_h', 15), n('smcaption_h', 15)) + f('smcaption_font')
    b += struct.pack('<2i', n('menu_h', 18), n('menu_h', 18)) + f('menu_font') + f('status_font') + f('message_font')
    return text(b), text(struct.pack('<4i', 76, 75, 75, 1) + f('icon_font'))


# ----------------------------------------------------------------------------- the file
def sections(data):
    out, cur = {}, None
    if data[:2] == b'\xff\xfe':
        t = data.decode('utf-16', 'replace')
    else:
        try:
            t = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            t = data.decode('cp1252', 'replace')
    for line in t.splitlines():
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            cur = out.setdefault(line[1:-1].strip().lower(), {})
        elif cur is not None and '=' in line and not line.startswith(';'):
            k, v = line.split('=', 1)
            cur.setdefault(k.strip().lower(), ''.join(c for c in v.strip() if c.isprintable()))
    return out


def is_theme(path):
    try:
        with open(path, 'rb') as f:
            s = sections(f.read(1 << 20))
    except OSError:
        return False
    return s.get(MAGIC[0].lower(), {}).get(MAGIC[1].lower(), '').upper() == MAGIC[2]


def load(path):
    """OSError: it cannot be read; NotATheme: it is something else"""
    with open(path, 'rb') as f:
        s = sections(f.read(1 << 20))
    if s.get(MAGIC[0].lower(), {}).get(MAGIC[1].lower(), '').upper() != MAGIC[2]:
        raise NotATheme(path)
    home = os.path.dirname(os.path.abspath(path))
    t = {'name': os.path.splitext(os.path.basename(path))[0], 'file': path}
    get = lambda sec: s.get(sec.lower())
    c = get('Control Panel\\Colors')
    if c is not None:
        t['colors'], names = {}, {k.lower(): k for k in STANDARD}
        for k, v in c.items():
            n = re.fullmatch(r'(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})', v)
            if n and k in names:
                t['colors'][names[k]] = '#%02x%02x%02x' % tuple(min(255, int(x)) for x in n.groups())
    m = get('Metrics')
    if m is not None:
        t['metrics'] = metrics(m.get('nonclientmetrics', ''), m.get('iconmetrics', ''))
    t['look'] = (get('Control Panel\\Appearance') or {}).get('current', '')
    d = get('Control Panel\\Desktop')
    if d is not None:
        t.update(wallpaper=place('' if d.get('wallpaper', '').lower() in ('(none)', 'none') else d.get('wallpaper', ''), home),
                 tile=d.get('tilewallpaper') == '1', stretch=d.get('wallpaperstyle') == '2')
        pat = d.get('pattern', '')
        t['pattern'] = pat if re.fullmatch(r'\d{1,3}( \d{1,3}){7}', pat) and all(int(x) < 256 for x in pat.split()) else ''
    b = get('boot')
    if b is not None and 'scrnsave.exe' in b:
        t['saver_file'] = f = b['scrnsave.exe']
        base = re.split(r'[\\/%]', f)[-1].lower()
        t['saver'] = next((k for k, v in SAVERS.items() if v == base), SAVERS98.get(base, None if base else ''))
    p = get('Control Panel\\Cursors')
    if p is not None:
        t['pointers'] = {k: place(p.get(k.lower(), ''), home) for k in POINTERS}
        t['pointer_scheme'] = p.get('defaultvalue', '')
    snd = {}
    for k in SOUNDS:
        v = get('AppEvents\\Schemes\\Apps\\%s\\%s\\.Current' % ('Explorer' if k == 'EmptyRecycleBin' else '.Default', k))
        if v is not None:
            snd[k] = place(v.get('defaultvalue', ''), home)
    if snd:
        t['sounds'] = snd
    ico = {}
    for k, (cls, key, _d) in ICONS.items():
        v = (get('CLSID\\%s\\DefaultIcon' % cls) or get('Software\\Classes\\CLSID\\%s\\DefaultIcon' % cls) or {}).get(key.lower())
        if v:
            n = re.fullmatch(r'(.*?)(?:,\s*(-?\d{1,5}))?', v)
            ico[k] = (place(n.group(1), home), int(n.group(2) or 0))
    if ico:
        t['icons'] = ico
    return t


def dump(t):
    """The text of a theme file"""
    rgb = lambda h: ' '.join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    nc, ic = metrics_raw(t['metrics'])
    out = ['; Windows 2000 Desktop Theme']

    def sec(name, *pairs):
        out.extend(['', '[%s]' % name] + ['%s=%s' % p for p in pairs])
    for k, (cls, _key, _d) in ICONS.items():
        if k != 'user-trash':                                           # both pictures of the Recycle Bin are in one section
            keys = [k] if k != 'user-trash-full' else ['user-trash-full', 'user-trash']
            sec('CLSID\\%s\\DefaultIcon' % cls, *[(ICONS[x][1], '%s,%d' % t['icons'][x] if x in t['icons'] else ICONS[x][2]) for x in keys])
    sec('Control Panel\\Cursors', *([(k, t['pointers'].get(k, '')) for k in POINTERS] + [('DefaultValue', t.get('pointer_scheme', ''))]))
    sec('Control Panel\\Desktop', ('Wallpaper', t['wallpaper']), ('TileWallpaper', int(t['tile'])), ('WallpaperStyle', 2 if t['stretch'] else 0),
        ('Pattern', t['pattern']), ('ScreenSaveActive', int(bool(t['saver']))))
    for k in SOUNDS:
        if k in t['sounds']:
            sec('AppEvents\\Schemes\\Apps\\%s\\%s\\.Current' % ('Explorer' if k == 'EmptyRecycleBin' else '.Default', k), ('DefaultValue', t['sounds'][k]))
    sec('Metrics', ('IconMetrics', ic), ('NonclientMetrics', nc))
    sec('Control Panel\\Appearance', ('Current', t.get('look', '')))
    sec('Control Panel\\Colors', *[(k, rgb(v)) for k, v in t['colors'].items() if k in STANDARD])
    sec('boot', ('SCRNSAVE.EXE', '%WinDir%system32\\' + SAVERS[t['saver']] if t['saver'] in SAVERS else ''))
    sec(MAGIC[0], MAGIC[1:])
    return '\r\n'.join(''.join(c for c in line if c.isprintable()) for line in out) + '\r\n'


def save(t, path):
    data = dump(t)
    try:
        data = data.encode('cp1252')
    except UnicodeEncodeError:
        data = data.encode('utf-8-sig')                                 # a file name with letters that Windows' own code page lacks
    new = path + '.new'
    with open(new, 'wb') as f:
        f.write(data)
    os.replace(new, path)
