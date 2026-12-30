"""One path for a network folder that has offline files, whether its server is there or not: /run/user/UID/net/SERVER/share/...
offlined.py (usr/lib/paneless/offline) keeps that folder and writes down which shares it holds; without offline files there is no such list and
everything stays as it was: smb:// addresses and GVfs. Used by Explorer, the file dialogs, wine-drives, the command prompt and the Briefcase."""
import json
import os
import re
import time
from urllib.parse import quote, unquote

RUN = os.environ.get('XDG_RUNTIME_DIR') or '/run/user/%d' % os.getuid()
NET = os.path.join(RUN, 'net')
LIST = os.path.join(RUN, 'paneless-offline.json')          # {"shares": [{"id", "server", "share", "online", "cache"}]}, there only while NET is in use
_policy = {}
_known = {'at': 0.0, 'stamp': None, 'shares': []}


def host(name):
    """one computer, however its name is written"""
    return re.sub(r'(?i)(\.local)?(:445)?$', '', name or '').lower()


def shares():
    now = time.monotonic()
    if now - _known['at'] > .3:
        _known['at'] = now
        try:
            st = os.stat(LIST)
            stamp = (st.st_mtime_ns, st.st_ino)
            if stamp != _known['stamp']:
                with open(LIST, encoding='utf-8') as f:
                    _known['shares'] = [x for x in json.load(f)['shares'] if x.get('server') and x.get('share')]
                _known['stamp'] = stamp
        except (OSError, ValueError, KeyError, TypeError):
            _known['shares'], _known['stamp'] = [], None
    return _known['shares']


def split(uri):
    """smb://[user@]server/share/a/b -> (server, share, 'a/b'), names as they are; None for anything else"""
    m = re.match(r'(?i)^smb://(?:[^/@]*@)?([^/]+)(?:/([^/]*))?(?:/(.*))?$', uri or '')
    return (unquote(m[1]), unquote(m[2] or ''), unquote(m[3] or '').strip('/')) if m else None


def share_of(uri):
    """the entry of the share this address or path lies in, and what follows; (None, None) otherwise"""
    if not shares():
        return None, None
    if (uri or '').startswith(NET + '/'):
        server, _, rest = uri[len(NET) + 1:].partition('/')
        share, _, rel = rest.partition('/')
    else:
        x = split(uri)
        if not x:
            return None, None
        server, share, rel = x
    for s in _known['shares']:
        if host(s['server']) == host(server) and s['share'].lower() == share.lower():
            return s, rel.strip('/')
    return None, None


def path_of(uri):
    """the lasting path of an smb:// address, or None: then GVfs has it, as ever"""
    if not (uri or '')[:6].lower() == 'smb://':
        return None
    s, rel = share_of(uri)
    if s:
        return os.path.join(NET, s['server'], s['share'], rel).rstrip('/')
    x = split(uri)
    if x and not x[1] and any(host(k['server']) == host(x[0]) for k in shares()) and not any(k['online'] for k in shares() if host(k['server']) == host(x[0])):
        return os.path.join(NET, next(k['server'] for k in shares() if host(k['server']) == host(x[0])))          # the computer itself, while it is away
    return None


def uri_of(path):
    """the lasting path back to the smb:// address; None for a path that is not a network folder's"""
    if not (path or '').startswith(NET + '/'):
        return None
    return 'smb://' + '/'.join(quote(p, safe="$!'()*~") for p in path[len(NET) + 1:].split('/'))


def connected(uri):
    """the folder of a network share as a program can use it: the lasting path, or GVfs' own while it is connected; None otherwise"""
    from gi.repository import Gio
    p = path_of(uri) or Gio.File.new_for_uri(uri).get_path()
    return p if p and re.match(r'/run/user/\d+/(gvfs|net)/', p) else None


def kept(uri):
    """are there offline files of this share? Also before the program that has them runs (at logon)"""
    x, top = split(uri), os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless/offline/files')
    try:
        return bool(x and x[1]) and enabled() and any(x[1].lower() == n.lower() for s in os.listdir(top) if host(s) == host(x[0]) for n in os.listdir(os.path.join(top, s)))
    except OSError:
        return False


def back(uri):
    """the lasting path written as a file: address, or the path itself -> the smb:// address; anything else as it is"""
    if (uri or '').startswith('file://' + NET + '/'):
        return uri_of(unquote(uri[7:], errors='surrogateescape')) or uri
    return uri_of(uri) or uri


def enabled():
    """Folder Options > Offline Files > Enable Offline Files (on, as in Windows 2000 Professional)"""
    try:
        with open(os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless/offline/settings.json'), encoding='utf-8') as f:
            return json.load(f).get('enabled') is not False
    except (OSError, ValueError, AttributeError):
        return True


def policy(uri):
    """the share's Caching Settings (policy.py: 3 = no caching); None as long as nobody knows. The server is asked in the background, once"""
    x = split(uri)
    if not x or not x[1]:
        return None
    key = (host(x[0]), x[1].lower())
    if key not in _policy:
        _policy[key] = None

        def ask():
            import subprocess
            try:
                _policy[key] = int(subprocess.run(['/usr/bin/python3', '-I', '/usr/lib/paneless/offline/policy.py', 'smb://%s/%s' % (quote(x[0], safe='[]:'), quote(x[1]))],
                                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=15).stdout)
            except (OSError, ValueError, subprocess.SubprocessError):
                _policy.pop(key, None)
        import threading
        threading.Thread(target=ask, daemon=True).start()
    return _policy[key]


def call(method, uris):
    """tell the program behind Offline Files (offlined.py); it is started when it does not run"""
    from gi.repository import Gio, GLib
    Gio.bus_get_sync(Gio.BusType.SESSION, None).call('org.paneless.OfflineFiles', '/org/paneless/OfflineFiles', 'org.paneless.OfflineFiles', method,
                                                     GLib.Variant('(as)', (list(uris),)), None, Gio.DBusCallFlags.NONE, 30000, None, None)


def cached(uri_or_path):
    """(entry of the share, its name there, the copy on this computer) or None"""
    s, rel = share_of(uri_or_path)
    return (s, rel, os.path.join(s['cache'], rel) if rel else s['cache']) if s else None


def attr(path, name):
    try:
        return os.getxattr(path, 'user.offline.' + name, follow_symlinks=False).decode()
    except OSError:
        return None


def pinned(uri_or_path):
    """was it made available offline? (what the double arrow on its icon says)"""
    c = cached(uri_or_path)
    return bool(c) and attr(c[2], 'pin') == '1'


def install(Gio):
    """In a program of ours every Gio.File.new_for_uri() of such a share is the lasting path"""
    plain = Gio.File.new_for_uri
    if getattr(plain, 'offline', False):
        return

    def new_for_uri(uri):
        p = path_of(uri) if uri[:4].lower() == 'smb:' else None
        return Gio.File.new_for_path(p) if p else plain(uri)
    new_for_uri.offline, new_for_uri.plain = True, plain
    Gio.File.new_for_uri = staticmethod(new_for_uri)
