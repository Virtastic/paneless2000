# PANELESS Explorer - what stands behind the Properties window (fileprops.py): Windows names of programs, attributes, trust of shortcuts
import os, re, shlex
from gi.repository import Gio, GLib
import shellns as ns
import pages


def _hidden_list(dirpath):
    try:
        with open(os.path.join(dirpath, '.hidden')) as f:
            return [l.rstrip('\n') for l in f if l.strip()]
    except OSError:
        return []


def _set_hidden(path, hidden):
    d, name = os.path.split(path)
    lst = _hidden_list(d)
    if hidden and name not in lst:
        lst.append(name)
    elif not hidden and name in lst:
        lst.remove(name)
    else:
        return
    with open(os.path.join(d, '.hidden'), 'w') as f:
        f.write('\n'.join(lst) + ('\n' if lst else ''))


PROGRAMS = '/usr/share/paneless/startmenu/programs.txt'      # shell3/: Windows name -> program, shared with Start > Run and cmd
SYSTEM32 = '%SystemRoot%\\system32'
# where Windows 2000 keeps the ones that are not in system32
FOLDERS = {'explorer': '%SystemRoot%', 'regedit': '%SystemRoot%', 'hh': '%SystemRoot%',
           'iexplore': 'C:\\Program Files\\Internet Explorer', 'msimn': 'C:\\Program Files\\Outlook Express',
           'wordpad': 'C:\\Program Files\\Windows NT\\Accessories', 'hypertrm': 'C:\\Program Files\\Windows NT',
           'mplayer2': 'C:\\Program Files\\Windows Media Player', 'excel': 'C:\\Program Files\\Microsoft Office\\Office',
           'winword': 'C:\\Program Files\\Microsoft Office\\Office', 'powerpnt': 'C:\\Program Files\\Microsoft Office\\Office',
           'conf': 'C:\\Program Files\\NetMeeting', 'mnmsrvc': 'C:\\Program Files\\NetMeeting',
           'discord': 'C:\\Program Files\\Discord'}
OURS = 'paneless'                                            # the project's old name: never on the screen


def _programs():
    rows = []
    try:
        with open(PROGRAMS, encoding='utf-8') as f:
            for line in f:
                col = line.rstrip('\n').split('\t')
                if len(col) > 1 and not line.startswith('#'):
                    rows.append((col[0], shlex.split(col[1]), col[2] if len(col) > 2 else None))
    except (OSError, ValueError):
        pass
    return rows + [('iexplore', ['exo-open', '--launch', 'WebBrowser'], None),
                   ('msimn', ['exo-open', '--launch', 'MailReader'], None), ('cmd', ['paneless-cmd'], None),
                   ('compmgmt.msc', ['paneless-cpl', 'compmgmt'], None), ('eventvwr.msc', ['paneless-cpl', 'eventvwr'], None),
                   ('services.msc', ['paneless-cpl', 'services'], None)]


def _plain(word):
    """/usr/local/bin/x and x are the same program"""
    return os.path.basename(word) if os.path.dirname(word) in ('/bin', '/usr/bin', '/usr/local/bin') else word


def _windows_name(argv):
    """(name in the table, number of words it stands for) of a command, or None"""
    best = None
    for i, (name, words, need) in enumerate(_programs()):
        n = len(words)
        if argv[:1] and [_plain(argv[0])] + argv[1:n] == [_plain(words[0])] + words[1:]:
            rank = (-n, name in ('fonts', 'printers', 'hdwwiz'), not ' '.join(words).endswith(name), i)     # those three are no .exe files
            if best is None or rank < best[0]:
                best = (rank, name, n)
    return best[1:] if best else None


def _windows_path(name):
    """the file as Win2K's own shortcuts write it, in quotation marks when there is a space in the path"""
    name, _, arg = name.partition(' ')
    p = '%s\\%s' % (FOLDERS.get(name, SYSTEM32), name if '.' in name else name + '.exe')
    return ('"%s"' % p if ' ' in p else p) + (' ' + arg if arg else '')


def shortcut_location(it):
    """what a shortcut stands for, with its folder, as Windows would write it; '' when nobody can say"""
    import launching
    path = it.path or ''
    if it.kind != 'launcher':
        if path.lower().endswith('.lnk'):
            import compat
            path = compat.lnk_target(path)
        return ns.to_win(os.path.realpath(path)) if path else ''
    if it.extra.get('type') == 'Link':
        url = it.extra.get('url') or ''
        p = Gio.File.new_for_uri(url).get_path() if url.startswith('file:') else None
        return ns.to_win(p) if p else url
    cmd = launching.split_as(launching.split_run(it.extra.get('exec') or '')[1])[1]
    try:
        argv = [w for w in shlex.split(cmd) if not re.fullmatch('%[a-zA-Z]', w)]
    except ValueError:
        return ''
    if not argv:
        return ''
    if len(argv) > 2 and _plain(argv[0]) == 'paneless-wine' and argv[1] == 'open':       # a Windows program
        import compat
        p = compat.unix(argv[2])
        p = compat.lnk_target(p) if p and p.lower().endswith('.lnk') else p
        return ns.to_win(os.path.realpath(p)) if p else ''
    if len(argv) == 2 and argv[1].startswith('/') and _plain(argv[0]) in ('exo-open', 'xdg-open', 'paneless-explorer', 'paneless-explore'):
        return ns.to_win(argv[1])
    found = _windows_name(argv)
    if found:
        return _words(_windows_path(found[0]))[0].replace('%SystemRoot%', 'C:\\WINNT')
    p = argv[0] if argv[0].startswith('/') else GLib.find_program_in_path(argv[0])
    if not p or OURS in p:                                 # a command of ours that has no Windows name: as in Properties
        return 'C:\\WINNT\\system32\\' + re.sub('^Shortcut to ', '', it.name) + '.exe'
    return ns.to_win(p)


def _words(text):
    """Windows command line: only the quotation mark is special, a backslash is not"""
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in re.finditer(r'"([^"]*)"|(\S+)', text)]


def real_command(words):
    """a Windows command line -> the words to run, or None when there is no such program"""
    name = re.sub(r'\.exe$', '', re.split(r'[\\/]', words[0])[-1].lower()) if words else ''
    for full, n in ((name + ' ' + words[1].lower(), 2) if len(words) > 1 else ('', 1), (name, 1)):
        for row, real, need in _programs():
            if full and row == full and (need is None or os.path.exists(need)) and GLib.find_program_in_path(real[0]):
                return real + words[n:]
    if words and GLib.find_program_in_path(words[0]):
        return words
    p = ns.path_of(ns.parse_address(words[0]) or ns.MYCOMPUTER) if words and re.match(r'(?i)[a-z]:\\', words[0]) else None
    if p and os.path.exists(p):
        return ([p] if os.path.isfile(p) and os.access(p, os.X_OK) else ['exo-open', p]) + words[1:]
    return None


def _exec_word(w):
    w = w.replace('%%', '%').replace('%', '%%')
    return w if re.fullmatch(r'[\w@%+=:,./~-]+', w) else '"' + re.sub(r'(["`$\\])', r'\\\1', w) + '"'


def _trusted(path, mark=False):
    """the desktop starts a shortcut without asking when this checksum is right (see paneless-trust-launchers)"""
    import hashlib
    f = Gio.File.new_for_path(path)
    try:
        with open(path, 'rb') as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        if mark:
            f.set_attribute_string('metadata::xfce-exe-checksum', h, 0, None)
            return True
        return f.query_info('metadata::xfce-exe-checksum', 0, None).get_attribute_string('metadata::xfce-exe-checksum') == h
    except (OSError, GLib.Error):
        return False


def _set_attributes(paths, change, deep):
    """change = [read-only, hidden], None leaves it alone.  The first file that refused, or None.  Links inside are not followed."""
    bad = []

    def one(p, link_ok):
        try:
            if change[0] is not None and (link_ok or not os.path.islink(p)):
                ns.set_read_only(p, change[0])
            if change[1] is not None and not os.path.basename(p).startswith('.'):
                _set_hidden(p, change[1])
        except OSError:
            bad.append(p)
    for p in paths:
        if deep and os.path.isdir(p) and not os.path.islink(p):
            for d, dirs, files in os.walk(p, topdown=False):
                for n in files + dirs:
                    if n != '.hidden':
                        one(os.path.join(d, n), False)
        one(p, True)
    return bad[0] if bad else None


def attributes(path):
    """(read-only, hidden) of a file"""
    try:
        ro = ns.read_only(path)
    except OSError:
        return None
    name = os.path.basename(path)
    return ro, name.startswith('.') or name in _hidden_list(os.path.dirname(path))


def PropertiesDialog(parent, items, folder_uri=None, tab=None):
    """the Properties window (fileprops.py); the Control Panel's page modules are loaded with the first one"""
    pages.load()
    from fileprops import FileProperties
    return FileProperties(parent, items, folder_uri, tab)
