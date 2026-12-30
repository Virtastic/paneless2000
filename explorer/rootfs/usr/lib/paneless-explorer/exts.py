# PANELESS Explorer - which file endings Windows 2000 knows, which of them it always shows, and which files it warns about before opening.
# From the CD: HIVECLS.INF (AlwaysShowExt) and the registry script inside shell32.dll (NoOpen).  The desktop's module and the Desktop
# toolbar (paneless-deskmenu-module.c, paneless-toolbar.c) hold the same lists: qa/round16/tests/exts.py compares them.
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
             'vcf': 'vCard File', 'mht': 'Microsoft MHTML Document 5.0', 'mhtml': 'Microsoft MHTML Document 5.0',
             # the names in the CD's INF files and in cryptext, msi, msxml, mshtml and wab32.dll
             '323': 'H.323 Internet Telephony', 'aaf': 'Microsoft Agent Character File', 'acf': 'Microsoft Agent Character File',
             'acs': 'Microsoft Agent Character File', 'ani': 'Animated Cursor', 'bfc': 'Briefcase', 'bkf': 'Microsoft Backup File',
             'cat': 'Security Catalog', 'cda': 'CD Audio Track', 'cer': 'Security Certificate', 'clp': 'Clipboard Clip',
             'cnf': 'SpeedDial', 'com': 'MS-DOS Application', 'cov': 'Fax Cover Page File', 'crl': 'Certificate Revocation List',
             'crt': 'Security Certificate', 'cur': 'Cursor', 'dcx': 'DCX Image Document', 'der': 'Security Certificate',
             'evt': 'Event Log', 'fnd': 'Saved Search', 'fon': 'Font file', 'ht': 'HyperTerminal File', 'hta': 'HTML Application',
             'icc': 'ICC Profile', 'icm': 'ICC Profile', 'iii': 'Intel IPhone Compatible', 'ins': 'Internet Communication Settings',
             'isp': 'Internet Communication Settings', 'job': 'Task Scheduler Task Object', 'jse': 'JScript Encoded Script File',
             'lwv': 'Microsoft Linguistically Enhanced Sound File', 'mmm': 'Media Clip', 'msg': 'Mail Message',
             'msi': 'Windows Installer Package', 'msp': 'Windows Installer Patch', 'nfo': 'MSInfo Document',
             'nmw': 'Microsoft Netmeeting T126 Compatible Whiteboard Document', 'otf': 'OpenType Font file',
             'p10': 'Certificate Request', 'p12': 'Personal Information Exchange', 'p7b': 'PKCS #7 Certificates',
             'p7c': 'PKCS #7 MIME Message', 'p7m': 'PKCS #7 MIME Message', 'p7s': 'PKCS #7 Signature', 'pbk': 'Dial-Up Phonebook',
             'pcx': 'PCX Image Document', 'pfm': 'Type 1 Font file', 'pfx': 'Personal Information Exchange',
             'pif': 'Shortcut to MS-DOS Program', 'pko': 'Public Key Security Object', 'pma': 'Performance Monitor File',
             'pmc': 'Performance Monitor File', 'pml': 'Performance Monitor File', 'pmr': 'Performance Monitor File',
             'pmw': 'Performance Monitor File', 'que': 'Scheduler Queue Object', 'rnk': 'Dial-Up Shortcut',
             'scf': 'Windows Explorer Command', 'scp': 'Text Document', 'shb': 'Shortcut into a document', 'spc': 'PKCS #7 Certificates',
             'sst': 'Microsoft Serialized Certificate Store', 'stl': 'Certificate Trust List', 'theme': 'Theme File',
             'tif': 'TIF Image Document', 'tiff': 'TIF Image Document', 'ttc': 'TrueType Collection Font file',
             'uls': 'Internet Location Service', 'vbe': 'VBScript Encoded Script File', 'wab': 'Address Book File', 'webpnp': 'Webpnp',
             'wht': 'Microsoft NetMeeting Old Whiteboard Document', 'wif': 'WIF Image Document',
             'wsh': 'Windows Script Host Settings File', 'wtx': 'Text Document', 'xif': 'XIF Image Document', 'xml': 'XML Document',
             'xsl': 'XSL Stylesheet', 'zap': 'Software Installation Settings'}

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
        _known[ctype] = app is not None and app.get_id() != 'paneless-no-program.desktop'      # its type was deleted in Folder Options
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
    return ending(name) in NOOPEN and (app is None or 'paneless-wine' in (app.get_id() or ''))
