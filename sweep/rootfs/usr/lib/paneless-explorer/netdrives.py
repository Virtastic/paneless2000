"""Mapped network drives: which letter stands for which GVfs location. One small file for Explorer (shows them in My
Computer) and for Map / Disconnect Network Drive (usr/lib/paneless/cpl2/netdrive.py). The mounts themselves are GVfs mounts."""
import json
import os
import re

PLACES = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless', 'nethood')
_DIR = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless')
CONF = os.path.join(_DIR, 'mapped-drives.json')              # {"Z:": {"uri": ..., "user": ..., "reconnect": true}}; never a password
RECENT = os.path.join(_DIR, 'mapped-recent.json')            # the Folder list of Map Network Drive


def _read(path, kind):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return kind()
    return d if isinstance(d, kind) else kind()


def _write(path, d):
    os.makedirs(_DIR, exist_ok=True)
    with open(path + '.new', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    os.replace(path + '.new', path)


def load():
    drives = [{'letter': k[0], 'uri': v['uri'], 'user': v.get('user') or '', 'reconnect': bool(v.get('reconnect'))}
              for k, v in sorted(_read(CONF, dict).items())
              if re.match(r'^[A-Z]:$', k) and isinstance(v, dict) and isinstance(v.get('uri'), str)]
    return {'drives': drives, 'recent': [r for r in _read(RECENT, list) if isinstance(r, str)][:10]}


def save(d):
    _write(CONF, {x['letter'] + ':': {k: x.get(k) for k in ('uri', 'user', 'reconnect')} for x in d['drives']})
    if d['recent'] != _read(RECENT, list):
        _write(RECENT, d['recent'])


def norm(uri):
    """the same share, however it is written"""
    m = re.match(r'^([a-z]+)://(?:[^/@]*@)?([^/]*)(/.*)?$', uri or '', re.I)
    if not m:
        return (uri or '').rstrip('/')
    path = (m.group(3) or '').rstrip('/')
    if m.group(1).lower() == 'smb':
        path = path.lower()
    return '%s://%s%s' % (m.group(1).lower(), m.group(2).lower(), path)


def for_uri(uri, drives=None):
    """the mapped drive whose share this is, or None"""
    n = norm(uri)
    for d in (load()['drives'] if drives is None else drives):
        if norm(d['uri']) == n:
            return d
    return None


def unc(uri):
    """smb://server/share/dir -> \\\\server\\share\\dir; a Web folder as http://..., other addresses as they are"""
    m = re.match(r'^smb://(?:[^/@]*@)?([^/]+)/?(.*)$', uri or '', re.I)
    if not m:
        return re.sub(r'^dav(s?)://', r'http\1://', uri or '')
    from urllib.parse import unquote
    rest = unquote(m.group(2)).strip('/').replace('/', '\\')
    return '\\\\' + re.sub(r'(?i)(\.local)?(:445)?$', '', m.group(1)) + ('\\' + rest if rest else '')


def label(uri, letter):
    """Win2K: share on 'server' (Z:)"""
    m = re.match(r'^\\\\([^\\]+)\\(.+)$', unc(uri))
    if m:
        return "%s on '%s' (%s:)" % (m.group(2).rsplit('\\', 1)[-1], m.group(1), letter)
    return '%s (%s:)' % (re.sub(r'^[a-z]+://(?:[^/@]*@)?', '', uri).rstrip('/'), letter)
