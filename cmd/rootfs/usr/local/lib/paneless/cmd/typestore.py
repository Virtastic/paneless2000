#!/usr/bin/python3 -I
"""ASSOC and FTYPE over the store of Folder Options > File Types (the user's own shared-mime-info package, mimeapps.list and hidden
program entries), so that a change made here is seen there, in Explorer and on the desktop, and the other way round.  Per user, as there.

  typestore.py assoc [.ext[=[type]]]     typestore.py ftype [type[=[command]]]      (called by winnet; the text is one word)

A process of its own: folderoptions needs GTK, and the Command Prompt that asks must be able to fork.  Reading does without GTK.
The names of the types come from winnet's table (txtfile, Word.Document.8 ...); a name that was typed here is kept in openwith.list.
"""
import importlib.machinery
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = ['/usr/lib/paneless-shell2', '/usr/lib/paneless-explorer']
import gi  # noqa: E402
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib  # noqa: E402
import openlist  # noqa: E402

_l = importlib.machinery.SourceFileLoader('winnet', os.path.join(HERE, 'winnet'))
N = importlib.util.module_from_spec(importlib.util.spec_from_loader('winnet', _l))
_l.exec_module(N)
out, err = N.out, N.err

IDS, MADE = 'Type Names', 'Made Types'                  # openwith.list: .ext = name;content type      name = content type
OWN = 'application/x-paneless-type-'
NONE = 'paneless-no-program.desktop'                      # of folderoptions: a double-click asks for the program
FIXED = ('exefile', 'comfile', 'batfile', 'cmdfile')    # a wrong word there and no program starts any more: Folder Options keeps them too


def extensions():
    """{'.ext': content type} of everything File Types lists, as folderoptions.registered_extensions() finds it, the hidden ones too"""
    best = {}
    for d in list(reversed(GLib.get_system_data_dirs())) + [GLib.get_user_data_dir()]:
        try:
            with open(os.path.join(d, 'mime', 'globs2'), encoding='utf-8', errors='replace') as f:
                rows = [ln.rstrip('\n').split(':') for ln in f]
        except OSError:
            continue
        for r in rows:
            if len(r) > 2 and r[0].isdigit() and re.fullmatch(r'\*\.[A-Za-z0-9_+~-]+', r[2]):
                e = r[2][1:].lower()
                if e not in best or int(r[0]) >= best[e][0]:
                    best[e] = (int(r[0]), r[1])
    return {e: m for e, (_w, m) in best.items()}


def keys(group):
    kf = openlist._load()
    try:
        return {k: kf.get_string(group, k) for k in kf.get_keys(group)[0]}
    except GLib.Error:
        return {}


class Types:
    def __init__(self):
        std = dict(N.TYPES)
        N.registered()                                  # the types of Windows programs go first, as in the registry
        self.mime = extensions()
        self.kind = {}                                  # .ext -> name
        self.of = {}                                    # name in small letters -> (name, content type, one of its endings)
        given, by = keys(IDS), {}
        for e, t in std.items():
            by.setdefault(self.mime.get(e), t)
        for e, m in self.mime.items():
            if m.startswith('application/x-paneless-deleted-'):
                continue
            name, _c, was = given.get(e, '').partition(';')
            self.kind[e] = name if name and was == m else N.TYPES.get(e) if e in N.TYPES and not m.startswith('application/x-paneless-') else by.get(m) or e[1:] + '_auto_file'
        for e, t in N.TYPES.items():                    # endings that only Windows programs know
            if e not in self.mime:
                self.kind[e] = t
        for e in sorted(self.kind, key=lambda e: (e not in std, e)):
            if self.mime.get(e):
                self.of.setdefault(self.kind[e].lower(), (self.kind[e], self.mime[e], e))
        for n, m in keys(MADE).items():
            self.of.setdefault(n.lower(), (n, m, None))

    def command(self, low):
        name, mime, e = self.of.get(low, (None, None, None))
        if name is None:
            return next((c for n, c in N.SELF.items() if n.lower() == low), None)
        app = Gio.AppInfo.get_default_for_type(mime, False)
        if app is not None and app.get_id() == NONE:
            return None
        own = getattr(app, 'get_string', lambda k: None)('X-PANELESS-WinCommand') if app else None
        if own:
            return own
        chosen = app is not None and re.match(r'paneless-(open|action)-', app.get_id() or '')
        if not chosen and name in N.SELF:
            return N.SELF[name]
        return N.opener(e, mime) if app else None


def writer():
    import folderoptions
    return folderoptions


def tell(F):
    F.touch_options()                                   # the desktop looks again when this file is written
    F.notify_explorer()


def assoc(s):
    T = Types()
    if '=' not in s:
        if not s:
            for e in sorted(T.kind):
                out('%s=%s' % (e, T.kind[e]))
            return 0
        t = T.kind.get(s.lower())
        if t:
            out('%s=%s' % (s, t))
            return 0
        err('File association not found for extension ' + s)
        return 1
    ext, _e, name = (x.strip() for x in s.partition('='))
    low = ext.lower()
    if not re.fullmatch(r'\.[a-z0-9_+~-]{1,16}', low) or re.search(r'[\x00-\x1f\\;\[\]]', name) or len(name) > 128:
        err('The syntax of the command is incorrect.')
        return 1
    if low in ('.exe', '.com', '.bat', '.cmd') and name.lower() != T.kind.get(low, '').lower():      # File Types does not let go of them either
        err('Access is denied.')
        return 1
    if not name:
        if low not in T.kind:
            err('File association not found for extension ' + ext)
            return 1
        F = writer()
        F.delete_extension(low[1:])
        openlist.put(IDS, low, None)
        tell(F)
        return 0
    F = writer()
    known = T.of.get(name.lower())
    if known:
        name, mime = known[0], known[1]
        if T.kind.get(low, '').lower() != name.lower():
            mime = F.add_user_extension(low[1:], mime, None)
    else:
        mime = F.add_user_extension(low[1:], OWN + re.sub(r'[^a-z0-9]', '-', name.lower()), '%s File' % low[1:].upper())
        openlist.put(MADE, name, mime)
    now = extensions().get(low)
    if now != mime and T.kind.get(low, '').lower() != name.lower():
        err('Access is denied.')
        return 1
    openlist.put(IDS, low, '%s;%s' % (name, now))
    tell(F)
    out('%s=%s' % (ext, name))
    return 0


def exec_line(text):
    """a Windows command line -> an Exec= line with the file at its place, None when there is no such program"""
    from props import real_command, _exec_word, _words
    text = re.sub(r'%(SystemRoot|windir)%', lambda m: 'C:\\WINNT', text, flags=re.I)
    words = [w for w in _words(text) if not re.fullmatch(r'%\*|%[2-9]', w)]
    at = next((i for i, w in enumerate(words) if re.fullmatch(r'%[1lLfFuU]', w)), None)
    real = real_command([w for i, w in enumerate(words) if i != at][:at]) if at != 0 and words else None
    if not real:
        return None
    if at is None:                                      # Windows adds the file at the end
        return ' '.join([_exec_word(w) for w in real] + ['%f'])
    return ' '.join([_exec_word(w) for w in real] + ['%f'] + [_exec_word(w) for w in words[at + 1:]])


def ftype(s):
    T = Types()
    if '=' not in s:
        if not s:
            names = {**{k: v[0] for k, v in T.of.items()}, **{n.lower(): n for n in N.SELF}}
            for low in sorted(names):
                c = T.command(low)
                if c:
                    out('%s=%s' % (names[low], c))
            return 0
        c = T.command(s.lower())
        if c:
            out('%s=%s' % (T.of.get(s.lower(), (s,))[0], c))
            return 0
        err("File type '%s' not found or no open command associated with it." % s)
        return 1
    name, _e, text = (x.strip() for x in s.partition('='))
    if not name or re.search(r'[\x00-\x1f\\;\[\]]', name) or re.search(r'[\x00-\x1f]', text) or len(name) > 128:
        err('The syntax of the command is incorrect.')
        return 1
    if name.lower() in FIXED:
        err('Access is denied.')
        return 1
    known = T.of.get(name.lower())
    if not text and (not known or not T.command(name.lower())):
        err("File type '%s' not found or no open command associated with it." % name)
        return 1
    line = exec_line(text) if text else None
    if text and not line:
        err('The system cannot find the file specified.')
        return 1
    F = writer()
    if not known:
        mime = OWN + re.sub(r'[^a-z0-9]', '-', name.lower())

        def named(ET, mt):
            if mt.find('{%s}comment' % F.MIME_NS) is None:
                ET.SubElement(mt, '{%s}comment' % F.MIME_NS).text = name
        F._own_type(mime, named)
        openlist.put(MADE, name, mime)
    else:
        name, mime = known[0], known[1]
    if not text:
        F.set_default(mime, NONE)
        tell(F)
        return 0
    import filetypes
    did = 'paneless-open-%s.desktop' % re.sub(r'\W', '-', mime)
    old = Gio.AppInfo.get_default_for_type(mime, False)
    from props import _words
    prog = re.sub(r'(?i)\.(exe|com|bat|cmd)$', '', re.split(r'[\\/]', _words(text)[0])[-1])
    filetypes.write_app(old.get_name() if old and old.get_id() == did else prog, line, did)
    path = os.path.join(filetypes.APPS, did)
    kf = GLib.KeyFile()
    kf.load_from_file(path, GLib.KeyFileFlags.NONE)
    kf.set_string('Desktop Entry', 'X-PANELESS-WinCommand', text)
    kf.set_string('Desktop Entry', 'Name', prog)
    kf.save_to_file(path)
    if any(a.get_id() == (old.get_id() if old else '') for _n, a in openlist.actions(mime)):       # another action is the usual one: it stays that
        openlist.put(openlist.OPEN, mime, did)
    else:
        F.set_default(mime, did)
    tell(F)
    out('%s=%s' % (name, text))
    return 0


if __name__ == '__main__':
    try:
        sys.exit({'assoc': assoc, 'ftype': ftype}[sys.argv[1]](sys.argv[2].strip() if len(sys.argv) > 2 else ''))
    except (OSError, GLib.Error) as e:
        err(getattr(e, 'strerror', None) or getattr(e, 'message', None) or 'Access is denied.')
        sys.exit(1)
    except (KeyError, IndexError):
        sys.exit(2)
    except BrokenPipeError:
        sys.exit(0)
