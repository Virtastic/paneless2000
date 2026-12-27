# MENT2K Explorer - which file endings Windows 2000 knows, which of them it always shows, and which files it warns about before opening.
# From the CD: HIVECLS.INF (AlwaysShowExt) and the registry script inside shell32.dll (NoOpen).  The desktop's module and the Desktop
# toolbar (ment2k-deskmenu-module.c, ment2k-toolbar.c) hold the same lists: qa/round16/tests/exts.py compares them.
from gi.repository import Gio

EXT_NAMES = {'msc': 'Microsoft Common Console Document',
             'ini': 'Configuration Settings', 'inf': 'Setup Information', 'log': 'Text Document',
             'txt': 'Text Document', 'bat': 'MS-DOS Batch File', 'cmd': 'Windows NT Command Script',
             'exe': 'Application', 'dll': 'Application Extension', 'sys': 'System file',
             'lnk': 'Shortcut', 'url': 'Internet Shortcut', 'reg': 'Registration Entries',
             'hlp': 'Help File', 'chm': 'Compiled HTML Help file', 'cab': 'Cabinet File',
             'wri': 'Write Document', 'doc': 'Microsoft Word Document', 'bmp': 'Bitmap Image',
             'desktop': 'Shortcut', 'css': 'Cascading Style Sheet Document', 'avi': 'Video Clip',
             'csv': 'Microsoft Excel Comma Separated Values File', 'shs': 'Scrap object',
             'cpl': 'Control Panel extension', 'scr': 'Screen Saver', 'ocx': 'ActiveX Control', 'drv': 'Device driver', 'pnf': 'Precompiled Setup Information',
             'chk': 'Recovered File Fragments',
             'vbs': 'VBScript Script File', 'js': 'JScript Script File', 'wsf': 'Windows Script File',
             'vcf': 'vCard File', 'mht': 'Microsoft MHTML Document 5.0', 'mhtml': 'Microsoft MHTML Document 5.0'}

ALWAYS = ('dll', 'sys', 'drv', 'pnf')                          # shown even with "Hide file extensions for known file types"
LIBRARY = ('dll', 'sys', 'drv', 'pnf', 'ocx', 'chk')           # shell32's icon 154
NOOPEN = ('dll', 'sys', 'ocx', 'drv', 'vxd', 'bin', 'dos', 'dat', 'nls', 'chk')      # "Caution" before Open With
_known = {}
_monitor = None


def ending(name):
    """'txt' of a file name, '' without one"""
    base, dot, ext = name.rpartition('.')
    return ext.lower() if dot and base.strip('.') else ''


def _forget(*_):
    _known.clear()


def registered(ctype, name):
    """Does Windows know this ending? It is in Windows' own list, or a program for it is installed. Else it is an "XYZ File": the ending
    is shown, with the plain icon"""
    global _monitor
    ext = ending(name)
    if ext in EXT_NAMES:
        return True
    if not ext or not ctype or Gio.content_type_is_unknown(ctype):
        return False
    if _monitor is None:
        _monitor = Gio.AppInfoMonitor.get()
        _monitor.connect('changed', _forget)
    if ctype not in _known:
        app = Gio.AppInfo.get_default_for_type(ctype, False)
        _known[ctype] = app is not None and app.get_id() != 'ment2k-no-program.desktop'      # its type was deleted in Folder Options
    return _known[ctype]


def shown(ctype, name):
    """Is the ending shown whatever Folder Options say?"""
    return ending(name) in ALWAYS or not registered(ctype, name)


def icon(ctype, name):
    """the icon that differs from the one of the content type, or None"""
    ext = ending(name)
    if ext in LIBRARY:
        return Gio.ThemedIcon.new('application-x-sharedlib')
    if ext and ctype and not registered(ctype, name):
        return Gio.content_type_get_icon('application/octet-stream')
    return None


def caution(name, app):
    """Ask before a double-click opens this file? Not once the user has chosen a program for the type"""
    return ending(name) in NOOPEN and (app is None or 'ment2k-wine' in (app.get_id() or ''))
