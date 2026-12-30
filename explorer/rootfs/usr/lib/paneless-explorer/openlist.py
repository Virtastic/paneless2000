# PANELESS Explorer - Open With >: the programs somebody has already opened files of a type with (Windows keeps them in
# FileExts\.xxx\OpenWithList). As long as there are none the menu has only "Open With...".  The desktop's menu
# (paneless-deskmenu-module.c) reads the same file.
import os, re
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

FILE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'openwith.list')
BUILTIN = '/usr/share/paneless/shell/type-actions.list'         # what Windows 2000 itself has: Edit for .bat, Install for .inf, Merge for .reg
GROUP = 'Open With'
MOST = 10


def _load():
    kf = GLib.KeyFile()
    try:
        kf.load_from_file(FILE, GLib.KeyFileFlags.NONE)
    except GLib.Error:
        pass
    return kf


def _ids(kf, ctype):
    try:
        return [i for i in kf.get_string_list(GROUP, ctype) if i]
    except GLib.Error:
        return []


def _app(did):
    try:
        try:
            gi.require_version('GioUnix', '2.0')
            from gi.repository import GioUnix
            return GioUnix.DesktopAppInfo.new(did)
        except (ImportError, ValueError, AttributeError):
            return Gio.DesktopAppInfo.new(did)
    except TypeError:                       # removed since then
        return None


def remember(ctype, app):
    did = app.get_id() if app is not None else None
    if not did or not ctype:
        return
    kf = _load()
    kf.set_string_list(GROUP, ctype, [did] + [x for x in _ids(kf, ctype) if x != did][:MOST - 1])
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        kf.save_to_file(FILE)
    except (OSError, GLib.Error):
        pass


PROGRAMS = re.compile(r'\.(desktop|exe|com|pif|scr|msi|bat|cmd|lnk)$', re.I)


def opened(files):
    """a file opened from a folder or the desktop comes into Start > Documents and the History bar, whatever program opens it"""
    paths = [os.path.realpath(p) if os.path.islink(p) else p for p in (f.get_path() for f in files if f is not None and f.has_uri_scheme('file')) if p]
    paths = [p for p in paths if os.path.isfile(p) and not PROGRAMS.search(p)]
    if not paths:
        return
    name = os.path.join(GLib.get_user_data_dir(), 'recently-used.xbel')
    bf = GLib.BookmarkFile()
    try:
        bf.load_from_file(name)
    except GLib.Error:
        if os.path.exists(name) and os.path.getsize(name):
            return                          # somebody else's trouble: leave it as it is
    now = GLib.DateTime.new_now_utc()
    try:
        for p in paths:
            uri = GLib.filename_to_uri(p, None)
            bf.set_mime_type(uri, Gio.content_type_guess(p, None)[0] or 'application/octet-stream')
            bf.add_application(uri, 'Windows Explorer', 'paneless-explorer %u')
            bf.set_modified_date_time(uri, now)
            bf.set_visited_date_time(uri, now)
        os.makedirs(os.path.dirname(name), exist_ok=True)
        bf.to_file(name)
        os.chmod(name, 0o600)
    except (OSError, GLib.Error):
        pass


def programs(ctype):
    """[(name, app)], the usual program among them; [] when nobody has chosen one yet"""
    ids = _ids(_load(), ctype) if ctype else []
    out, seen = [], set()
    if not ids:
        return out
    first = usual(ctype)[1]
    for app in ([first] if first else []) + [_app(i) for i in ids]:
        if app is None or app.get_id() in seen:
            continue
        seen.add(app.get_id())
        out.append((app.get_display_name() or app.get_name(), app))
    return sorted(out, key=lambda x: x[0].casefold())


# ---- Folder Options > File Types > Advanced: further actions of a type (each is a hidden program entry of the user), the program
# behind "open" while another action is the usual one, the type's own name, and "Always show extension"
VERBS, OPEN, NAMES, SHOWN = 'Actions', 'Open', 'Names', 'Always Show Extension'
_seen = [None, None]


def _builtin():
    kf = GLib.KeyFile()
    try:
        kf.load_from_file(BUILTIN, GLib.KeyFileFlags.NONE)
        return [(g, k, kf.get_value(g, k)) for g in kf.get_groups()[0] for k in kf.get_keys(g)[0]]
    except GLib.Error:
        return []


def _has(kf, group, ctype):
    try:
        return kf.get_value(group, ctype) is not None
    except GLib.Error:
        return False


def _now():
    """the file as it is, read again only when it changed"""
    try:
        st = os.stat(FILE)
        key = (st.st_mtime_ns, st.st_ino)
    except OSError:
        key = 0
    if key != _seen[0]:
        _seen[:] = [key, _load() if key else GLib.KeyFile()]
        for group, ctype, value in _builtin():
            if not _has(_seen[1], group, ctype):
                _seen[1].set_value(group, ctype, value)
    return _seen[1]


def _get(group, ctype):
    try:
        return _now().get_string(group, ctype)
    except GLib.Error:
        return ''


def actions(ctype):
    """[(name, app)] made by the user"""
    try:
        ids = _now().get_string_list(VERBS, ctype or '-')
    except GLib.Error:
        return []
    return [(a.get_name(), a) for a in map(_app, filter(None, ids)) if a is not None]


def usual(ctype):
    """(id of what a double click starts, the program behind "open")"""
    app = Gio.AppInfo.get_default_for_type(ctype, False) if ctype else None
    did = app.get_id() if app else ''
    if any(a.get_id() == did for _n, a in actions(ctype)):
        return did, _app(_get(OPEN, ctype)) if _get(OPEN, ctype) else None
    return did, app


def open_name(ctype):
    """what "Open" is called for this type (.reg: Merge)"""
    return (_get('Open Name', ctype) if ctype else '') or '&Open'


def own_name(ctype):
    return _get(NAMES, ctype) if ctype else ''


def always_ext(ctype):
    return _get(SHOWN, ctype) == 'true' if ctype else False


def put(group, ctype, value):
    """a word, a list, or None to forget it"""
    kf = _load()
    if group == VERBS and not value and any(g == VERBS and c == ctype for g, c, _v in _builtin()):
        value = ['-']                       # all of them removed: not back to the built-in ones
    try:
        if value:
            (kf.set_string_list if isinstance(value, list) else kf.set_string)(group, ctype, value)
        else:
            kf.remove_key(group, ctype)
    except GLib.Error:
        return
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    kf.save_to_file(FILE)


# ---- New >: what installed Windows programs add to it (HKCR\.xyz\ShellNew; wine-types.py keeps one empty document of each here)
NEW = os.path.join(GLib.get_user_data_dir(), 'paneless', 'shellnew')


def new_items():
    """[(name of the type, extension with its dot, file)]"""
    try:
        names = sorted(os.listdir(NEW), key=str.casefold)
    except OSError:
        return []
    return [os.path.splitext(n) + (os.path.join(NEW, n),) for n in names if os.path.splitext(n)[1]]


def has_print(ctype):
    """the type has an action "Print" of its own"""
    return any(n.replace('&', '').lower() == 'print' for n, _a in actions(ctype))
