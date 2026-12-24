"""How a folder looks (View > Customize This Folder): background picture, colours of the names, folder comment.

Kept where Windows 2000 keeps it: in the hidden file desktop.ini of the folder, with a copy of the picture in its hidden folder
"Folder Settings".  A customized folder on a disk looks the same in Windows 2000 itself, and the other way round.
Folder templates (folder.htt) are programs in a Web page that run when the folder is opened: they are never read."""
import configparser
import os
import shutil
import stat

INI, SETTINGS = 'desktop.ini', 'Folder Settings'
VIEW = '{BE098140-A513-11D0-A3A4-00C04FD706EC}'
TYPES = ('.bmp', '.dib', '.jpg', '.jpeg', '.gif', '.png', '.tif', '.tiff')
MAX_FILE, MAX_SIDE, MAX_COMMENT = 16 << 20, 4096, 4000


def _parse(folder):
    cp = configparser.ConfigParser(interpolation=None, strict=False, delimiters=('=',), comment_prefixes=(';',), allow_no_value=True)
    cp.optionxform = str
    try:
        fd = os.open(os.path.join(folder, INI), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return cp
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return cp
        raw = f.read(65536)
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = raw.decode('utf-16', 'replace')
    else:
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252', 'replace')
    try:
        cp.read_string(text)
    except configparser.Error:
        pass
    return cp


def _get(cp, section, key):
    for s in cp.sections():
        if s.lower() == section.lower():
            for k, v in cp.items(s):
                if k.lower() == key.lower():
                    return (v or '').strip()
    return ''


def _put(cp, section, key, value):
    s = next((s for s in cp.sections() if s.lower() == section.lower()), None)
    if s is None:
        if value is None:
            return
        s = section
        cp.add_section(s)
    for k in [k for k in cp.options(s) if k.lower() == key.lower()]:
        cp.remove_option(s, k)
    if value is not None:
        cp.set(s, key, value)
    elif not cp.options(s):
        cp.remove_section(s)


def _color(text):
    """COLORREF 0x00BBGGRR -> (r, g, b) 0-255"""
    try:
        v = int(text, 0)
    except ValueError:
        return None
    return (v & 255, v >> 8 & 255, v >> 16 & 255) if 0 <= v <= 0xffffff else None


def read(folder):
    """{'image': path or '', 'text': (r, g, b) or None, 'back': ..., 'comment': ''}"""
    cp = _parse(folder)
    name = _get(cp, VIEW, 'IconArea_Image').replace('\\', '/')
    image = ''
    if name and not name.startswith('/') and ':' not in name and name.lower().endswith(TYPES):       # only a picture inside the folder itself
        base = os.path.realpath(folder)
        p = os.path.realpath(os.path.join(base, name))
        if p.startswith(base.rstrip('/') + '/') and os.path.isfile(p) and os.path.getsize(p) <= MAX_FILE:
            image = p
    return {'image': image, 'text': _color(_get(cp, VIEW, 'IconArea_Text')), 'back': _color(_get(cp, VIEW, 'IconArea_TextBackground')),
            'comment': _get(cp, '.ShellClassInfo', 'InfoTip')[:MAX_COMMENT].replace('\\n', '\n')}


def _hide(folder, names, on):
    """the list that Explorer's Hidden box and all other programs use (props._set_hidden)"""
    p = os.path.join(folder, '.hidden')
    if os.path.islink(p):
        return
    try:
        with open(p) as f:
            have = [x for x in f.read().split('\n') if x]
    except OSError:
        have = []
    new = [x for x in have if x not in names] + (list(names) if on else [])
    if new == have:
        return
    if new:
        with open(p, 'w') as f:
            f.write('\n'.join(new) + '\n')
    else:
        os.remove(p)


def write(folder, **change):
    """image (path of any picture, '' = none), text, back (colours or None), comment: only what is given changes"""
    cp = _parse(folder)
    ini, own = os.path.join(folder, INI), os.path.join(folder, SETTINGS)
    if 'image' in change:
        src = change['image']
        if os.path.isdir(own) and not os.path.islink(own):
            for n in os.listdir(own):                                    # the picture of the last time
                if os.path.splitext(n)[0] == 'Background' and not (src and os.path.realpath(src) == os.path.realpath(os.path.join(own, n))):
                    os.remove(os.path.join(own, n))
        name = None
        if src:
            if os.path.islink(own):
                raise OSError(own)
            name = 'Background' + os.path.splitext(src)[1].lower()
            os.makedirs(own, exist_ok=True)
            if os.path.realpath(src) != os.path.realpath(os.path.join(own, name)):
                shutil.copyfile(src, os.path.join(own, name))
            name = SETTINGS + '\\' + name
        elif os.path.isdir(own) and not os.listdir(own):
            os.rmdir(own)
        _put(cp, VIEW, 'IconArea_Image', name)
    for key, k in (('text', 'IconArea_Text'), ('back', 'IconArea_TextBackground')):
        if key in change:
            c = change[key]
            _put(cp, VIEW, k, None if c is None else '0x00%02X%02X%02X' % (c[2], c[1], c[0]))
    if 'comment' in change:
        _put(cp, '.ShellClassInfo', 'InfoTip', change['comment'].strip().replace('\n', '\\n') or None)
    used = any(k.lower().startswith('iconarea_') for k in (cp.options(VIEW) if cp.has_section(VIEW) else ()))
    _put(cp, VIEW, 'Attributes', '1' if used else None)
    _put(cp, 'ExtShellFolderViews', VIEW, VIEW if used else None)
    if not cp.sections():
        if os.path.lexists(ini):
            os.remove(ini)
        _hide(folder, (INI, SETTINGS), False)
        return
    text = ''.join('[%s]\r\n%s\r\n' % (s, ''.join('%s\r\n' % k if v is None else '%s=%s\r\n' % (k, v) for k, v in cp.items(s))) for s in cp.sections())
    raw = text.encode('ascii' if text.isascii() else 'utf-16')           # both are read by Windows, whatever its language
    tmp = ini + '.new'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw)
    os.replace(tmp, ini)
    _hide(folder, (INI, SETTINGS), True)


_last = {}


def surface(path):
    """the picture as a cairo surface, one pixel of it = one point of the screen; None: it cannot be shown"""
    from gi.repository import Gdk, GdkPixbuf, GLib
    try:
        key = (path, os.path.getmtime(path))
        if _last.get('key') != key:
            _fmt, w, h = GdkPixbuf.Pixbuf.get_file_info(path)
            ok = _fmt is not None and 0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE
            _last.update(key=key, s=Gdk.cairo_surface_create_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file(path), 1, None) if ok else None)
        return _last['s']
    except (OSError, GLib.Error):
        return None
