"""Installed fonts for the Win2K Fonts folder. No GTK: used by Explorer's Fonts folder and by cpl2/fonts.py.

win2k_fonts()  the fonts of a Windows 2000 Professional installation, each one resolved by fontconfig to
               the file that programs really get for that name on this computer (see 29-paneless-win2k-aliases)
font_list()    every font file on the computer
"""
import ctypes
import os
import subprocess

USER_FONTS = os.path.expanduser('~/.local/share/fonts')
ALL_FONTS = '/usr/local/share/fonts/installed'                        # installed for all users, as in Windows 2000 (paneless-font-helper)
HELPER = '/usr/local/libexec/paneless-font-helper'
WINE_FONTS = os.path.expanduser('~/.wine/drive_c/windows/Fonts')      # what Windows programs install

# name shown by Windows 2000, family, style, file name on Windows 2000
R, B, I, Z = 'Regular', 'Bold', 'Italic', 'Bold Italic'


def _fam(name, *styles):
    return [(name if s == R else '%s %s' % (name, s), name, s, f) for s, f in styles]


WIN2K = (
    _fam('Arial', (R, 'ARIAL.TTF'), (B, 'ARIALBD.TTF'), (Z, 'ARIALBI.TTF'), (I, 'ARIALI.TTF')) +
    _fam('Arial Black', (R, 'ARIBLK.TTF')) +
    _fam('Comic Sans MS', (R, 'COMIC.TTF'), (B, 'COMICBD.TTF')) +
    [('Courier 10,12,15', 'Courier', 'Bitmap', 'COURE.FON')] +
    _fam('Courier New', (R, 'COUR.TTF'), (B, 'COURBD.TTF'), (Z, 'COURBI.TTF'), (I, 'COURI.TTF')) +
    _fam('Georgia', (R, 'GEORGIA.TTF'), (B, 'GEORGIAB.TTF'), (Z, 'GEORGIAZ.TTF'), (I, 'GEORGIAI.TTF')) +
    _fam('Impact', (R, 'IMPACT.TTF')) +
    _fam('Lucida Console', (R, 'LUCON.TTF')) +
    _fam('Lucida Sans Unicode', (R, 'L_10646.TTF')) +
    _fam('Microsoft Sans Serif', (R, 'MICROSS.TTF')) +
    [('Modern', 'Modern', 'Vector', 'MODERN.FON'),
     ('MS Sans Serif 8,10,12,14,18,24', 'MS Sans Serif', 'Bitmap', 'SSERIFE.FON'),
     ('MS Serif 8,10,12,14,18,24', 'MS Serif', 'Bitmap', 'SERIFE.FON')] +
    _fam('Palatino Linotype', (R, 'PALA.TTF'), (B, 'PALAB.TTF'), (Z, 'PALABI.TTF'), (I, 'PALAI.TTF')) +
    [('Roman', 'Roman', 'Vector', 'ROMAN.FON'), ('Script', 'Script', 'Vector', 'SCRIPT.FON'),
     ('Small Fonts', 'Small Fonts', 'Bitmap', 'SMALLE.FON')] +
    _fam('Sylfaen', (R, 'SYLFAEN.TTF')) +
    _fam('Symbol', (R, 'SYMBOL.TTF')) +
    [('Symbol 8,10,12,14,18,24', 'Symbol', 'Bitmap', 'SYMBOLE.FON')] +
    _fam('Tahoma', (R, 'TAHOMA.TTF'), (B, 'TAHOMABD.TTF')) +
    _fam('Times New Roman', (R, 'TIMES.TTF'), (B, 'TIMESBD.TTF'), (Z, 'TIMESBI.TTF'), (I, 'TIMESI.TTF')) +
    _fam('Trebuchet MS', (R, 'TREBUC.TTF'), (B, 'TREBUCBD.TTF'), (Z, 'TREBUCBI.TTF'), (I, 'TREBUCIT.TTF')) +
    _fam('Verdana', (R, 'VERDANA.TTF'), (B, 'VERDANAB.TTF'), (Z, 'VERDANAZ.TTF'), (I, 'VERDANAI.TTF')) +
    _fam('Webdings', (R, 'WEBDINGS.TTF')) + _fam('Wingdings', (R, 'WINGDING.TTF')))
# in the fonts folder of every Windows 2000 computer too, but hidden: Marlett


class Font:
    def __init__(self, name, path, family='', style='', file_name='', kind=None, win2k=False):
        self.name, self.path, self.family, self.style = name, path, family, style
        self.file_name = file_name or os.path.basename(path)
        self.kind = kind or kind_of(path)          # truetype | opentype | type1 | bitmap
        self.win2k = win2k
        self.variation = style not in ('', 'Regular', 'Book', 'Normal', 'Roman', 'Medium', 'Bitmap', 'Vector')


def kind_of(path):
    l = path.lower()
    if l.endswith(('.ttf', '.ttc')):
        return 'truetype'
    if l.endswith('.otf'):
        return 'opentype'
    if l.endswith(('.pfb', '.pfa', '.t1')):
        return 'type1'
    return 'bitmap'


def icon_for(path):
    """cpl2 icon of a font file (used by the font viewer and the stand-alone Fonts window)"""
    return {'truetype': 'fontext-2-32', 'opentype': 'fontext-6-32', 'type1': 'fontext-5-32'}.get(kind_of(path), 'fontext-3-32')


def panose(path):
    """the ten PANOSE numbers that describe how a TrueType font looks (OS/2 table), or None"""
    try:
        with open(path, 'rb') as f:
            head = f.read(16)
            at = int.from_bytes(head[12:16], 'big') if head[:4] == b'ttcf' else 0
            f.seek(at)
            head = f.read(12)
            if head[:4] not in (b'\0\1\0\0', b'OTTO', b'true'):
                return None
            for _ in range(min(int.from_bytes(head[4:6], 'big'), 200)):
                t = f.read(16)
                if t[:4] == b'OS/2':
                    f.seek(int.from_bytes(t[8:12], 'big') + 32)
                    v = tuple(f.read(10))
                    return v if len(v) == 10 and v[0] else None         # 0: the maker did not say
    except OSError:
        pass
    return None


def likeness(a, b):
    """how far two fonts are from each other: 0 = the same numbers; None = one of them has none. Other kinds of fonts
    (text, script, decoration, symbols) are never similar."""
    if a is None or b is None:
        return None
    if a[0] != b[0]:
        return 1000 + abs(a[0] - b[0])
    return sum((x - y) ** 2 for x, y in zip(a[1:], b[1:]) if x > 1 and y > 1)       # 0 any, 1 no fit: says nothing


REASONS = {'bad': 'Cannot install the %s font file.\n\nThe font file may be damaged, or it is not a font file.',
           'there': 'The %s font is already installed.\n\nTo install a new version, first remove the old version.',
           'big': 'Cannot install the %s font file.\n\nThe file is too large for a font.',
           'gone': 'Cannot find the file %s.'}
NO_RIGHT = 'You must be an administrator to install or remove fonts on this computer.'


def _helper(word, args):
    try:
        r = subprocess.run(['pkexec', HELPER, word] + args, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace')
    except OSError as e:
        return [e.strerror]
    if r.returncode == 126:                                 # the password question was closed: nothing was done, and the user knows it
        return []
    if r.returncode:
        return [NO_RIGHT if r.returncode == 127 else r.stderr.strip() or NO_RIGHT]
    out = []
    for line in r.stdout.splitlines():
        name, _, why = line.partition('\t')
        out.append(REASONS[why] % name if why in REASONS else '%s\n\n%s' % (name, why))
    return out


def install(paths):
    """copy font files into the computer's fonts folder, for all users, after the administrator's password -> [what went wrong]"""
    errs, good = [], []
    for path in paths:
        name = os.path.basename(path)
        if not os.path.isfile(path) or not name.lower().endswith(('.ttf', '.ttc', '.otf', '.pfb', '.pfa', '.pcf', '.pcf.gz', '.fon')) or \
                subprocess.run(['fc-query', '--format=x', '--', path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout == b'':
            errs.append(REASONS['bad'] % name)              # no password question for a file that is no font; the helper looks again
        elif any(os.path.exists(os.path.join(d, name)) for d in (ALL_FONTS, USER_FONTS)):
            errs.append(REASONS['there'] % name)
        else:
            good.append(os.path.abspath(path))
    return errs + (_helper('install', good) if good else [])


def remove(paths):
    """take fonts away that were installed for all users -> [what went wrong]"""
    return _helper('remove', [os.path.basename(p) for p in paths])


class _FC:
    """the few fontconfig calls needed, in-process (fc-match would mean one process per font)"""
    def __init__(self):
        L = self.L = ctypes.CDLL('libfontconfig.so.1')
        P, S = ctypes.c_void_p, ctypes.c_char_p
        for n, res, args in (('FcInitLoadConfigAndFonts', P, []), ('FcConfigDestroy', None, [P]), ('FcNameParse', P, [S]),
                             ('FcConfigSubstitute', ctypes.c_int, [P, P, ctypes.c_int]),
                             ('FcDefaultSubstitute', None, [P]), ('FcFontMatch', P, [P, P, ctypes.POINTER(ctypes.c_int)]),
                             ('FcPatternGetString', ctypes.c_int, [P, S, ctypes.c_int, ctypes.POINTER(S)]),
                             ('FcPatternDestroy', None, [P])):
            f = getattr(L, n)
            f.restype, f.argtypes = res, args
        self.cfg = L.FcInitLoadConfigAndFonts()

    def match(self, family, style):
        L = self.L
        name = family.replace('-', '\\-') + {B: ':bold', I: ':italic', Z: ':bold:italic'}.get(style, '')
        p = L.FcNameParse(name.encode())
        L.FcConfigSubstitute(self.cfg, p, 0)
        L.FcDefaultSubstitute(p)
        r = ctypes.c_int()
        m = L.FcFontMatch(self.cfg, p, ctypes.byref(r))
        L.FcPatternDestroy(p)
        if not m:
            return '', '', ''
        out = []
        for key in (b'file', b'family', b'style'):
            s = ctypes.c_char_p()
            out.append(s.value.decode('utf-8', 'replace') if L.FcPatternGetString(m, key, 0, ctypes.byref(s)) == 0 and s.value else '')
        L.FcPatternDestroy(m)
        return tuple(out)

    def close(self):
        self.L.FcConfigDestroy(self.cfg)


def win2k_fonts():
    fc = _FC()
    try:
        out = []
        for name, family, style, fn in WIN2K:
            path, fam, sty = fc.match(family, style)
            if path:
                out.append(Font(name, path, family, style, fn, 'bitmap' if style in ('Bitmap', 'Vector') else 'truetype', True))
        return out
    finally:
        fc.close()


def _hidden(family):
    # helper faces of the PANELESS text rendering: not fonts a user picks (Marlett is hidden on Win2K too)
    return family.startswith(('PANELESS', '.')) or family == 'Marlett'


def font_list():
    """[(display name, file, family, style)] from fontconfig: every font file on the computer"""
    try:
        out = subprocess.run(['fc-list', '--format', '%{family[0]}\t%{style[0]}\t%{file}\n'], capture_output=True,
                             text=True, errors='replace', timeout=30, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        out = ''
    seen, res = set(), []
    for line in out.splitlines():
        p = line.split('\t')
        if len(p) != 3 or p[2] in seen or p[0].startswith('PANELESS '):
            continue
        seen.add(p[2])
        fam, sty, f = p
        name = fam if sty in ('Regular', 'Book', 'Normal', 'Roman', '') else '%s %s' % (fam, sty)
        l = f.lower()
        kind = ' (TrueType)' if l.endswith('.ttf') else ' (OpenType)' if l.endswith(('.otf', '.ttc')) else ''
        res.append((name + kind, f, fam, sty))
    return sorted(res, key=lambda r: r[0].lower())


def installed(path):
    """a font that was installed for all users, by the user (up to release 25) or by one of his Windows programs (as opposed to those of the system)"""
    return path.startswith((ALL_FONTS + os.sep, USER_FONTS + os.sep, WINE_FONTS + os.sep))


def fonts(everything=False):
    """The folder's list: the Windows 2000 fonts plus fonts the user installed; with everything=True all others too.
    -> ([Font], number left out)"""
    base = win2k_fonts()
    names = {f.name.casefold() for f in base}
    out, hidden = list(base), 0
    for label, path, fam, sty in font_list():
        name = label.rsplit(' (', 1)[0] if label.endswith(')') else label
        if _hidden(fam) or name.casefold() in names:
            continue
        if everything or installed(path):
            out.append(Font(name, path, fam, sty))
        else:
            hidden += 1
    return sorted(out, key=lambda f: f.name.casefold()), hidden
