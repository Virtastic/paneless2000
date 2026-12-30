#!/usr/bin/python3 -I
"""Service packs of this system, for Windows Update and Automatic Updates: is a newer release offered, and fetching its file.
Runs as the user, also when root's helper starts it: nothing that comes from the network is read by a program with rights.
What this program says is a proposal only. Whether a file may be installed is decided by "helper service-pack", from the signature.

  svcpack.py offer               JSON: {} or {"release", "name", "size", "sha256", "changes", "url", "sig"}
  svcpack.py daily               the same, but asks at most once a day (the check of Automatic Updates); not when that is turned off
  svcpack.py get PLACE OFFSET LIMIT    the file on standard output: a line "OFFSET n" (where it starts), never beyond byte LIMIT

Where it looks: /etc/paneless/update-source. Never sent: a name, a password, anything about this computer or its user.
Every failure to get an answer means "nothing is offered": the project may be private (404), away, or this computer offline."""
import errno
import http.client
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import paneless_release

CONF = '/etc/paneless/update-source'
SIGNERS = '/usr/share/paneless/update-signers'
AUTO = '/etc/apt/apt.conf.d/21paneless-automatic-updates'
NAMESPACE, SIGNER = 'windows2000-update', 'windows-2000'    # ssh-keygen -Y: what the signature is for, and whose it must be
MAX_FILE, MAX_JSON, MAX_SIG = 1 << 30, 1 << 20, 16 << 10    # a release is about 40 MB
AGENT = 'Windows-Update-Agent'
WAIT = 20
UNPROVEN = 'Windows Update could not verify the publisher of %s, so it was not installed. (0x800B0109)\n\nIf you trust its publisher, get the update file from there, and then open it.'
FORGED = 'The digital signature of %s is not valid, so it was not installed. The file may have been changed. (0x80096010)'      # no hint to open it by hand here
DAY = 86400
UNC = re.compile(r'\\\\([A-Za-z0-9][A-Za-z0-9.-]*)\\([A-Za-z0-9_$. -]+)((?:\\[A-Za-z0-9_$. ()-]+)*)\\?')


class No(Exception):
    """nothing can be had from there; the text is for the log only"""


class Away(No):
    """nobody was reached: this does not count as today's question"""


# ------------------------------------------------------------------------------------------------ places
def source():
    """the one line of the settings file, or ''"""
    try:
        with open(CONF, encoding='utf-8') as f:
            for line in f.read(8192).splitlines():
                if line.strip() and not line.lstrip().startswith('#'):
                    return line.strip()
    except (OSError, ValueError):
        pass
    return ''


def good_url(u):
    """https only, and nothing in it that could be a name or a password"""
    try:
        p = urllib.parse.urlsplit(u)
        return p.scheme == 'https' and bool(p.hostname) and '@' not in p.netloc and p.port != 0 and not re.search(r'[\x00-\x20\x7f-\uffff]', u)
    except ValueError:
        return False


def kind(place):
    if place.startswith('https://') and good_url(place):
        return 'github' if re.fullmatch(r'https://api\.github\.com/repos/[\w.-]+/[\w.-]+/releases/latest', place, re.A) else 'web'
    if place.startswith('/') and '\0' not in place:
        return 'folder'
    if UNC.fullmatch(place) and '\\..' not in place:
        return 'network'
    return ''


class OnlyHttps(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not good_url(newurl):
            raise No('redirected to an address that is not https')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def ask(url, headers=()):
    if not good_url(url):
        raise No('not an https address')
    op = urllib.request.OpenerDirector()            # no handler for http, ftp, file, data or passwords exists in here
    for h in (urllib.request.ProxyHandler(), urllib.request.HTTPSHandler(context=ssl.create_default_context()), OnlyHttps(), urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPErrorProcessor()):
        op.add_handler(h)
    op.addheaders = [('User-Agent', AGENT), ('Accept-Encoding', 'identity')]
    try:
        r = op.open(urllib.request.Request(url, headers=dict(headers)), timeout=WAIT)
    except (OSError, http.client.HTTPException, ValueError) as e:       # HTTPError and URLError are OSErrors
        why = getattr(e, 'reason', e)
        if isinstance(why, socket.gaierror) or getattr(why, 'errno', 0) in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN, errno.ECONNREFUSED):
            raise Away('nobody there') from e
        raise No('%s' % (getattr(e, 'code', '') or type(why).__name__)) from e
    if r is None:
        raise No('no answer')
    return r


def opened(place, offset=0):
    """(where it really starts, something with read())"""
    k = kind(place)
    if k in ('web', 'github'):
        r = ask(place, {'Range': 'bytes=%d-' % offset} if offset else {})
        m = re.match(r'bytes (\d+)-', r.headers.get('Content-Range', '')) if r.status == 206 else None
        if r.status == 206 and not (m and int(m.group(1)) == offset):
            raise No('the server sent another part')
        return (offset if r.status == 206 else 0), r
    if k == 'folder':
        try:
            f = open(os.open(place, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC), 'rb')
            if not os.path.isfile('/proc/self/fd/%d' % f.fileno()):
                raise No('not a file')
            f.seek(offset)
        except OSError as e:
            raise No(type(e).__name__) from e
        return offset, f
    if k == 'network':                              # as a guest; smbclient has no "from here on" for its standard output
        host, share, path = UNC.fullmatch(place).groups()
        p = subprocess.Popen(['smbclient', '-N', '-E', '-t', str(WAIT), '//%s/%s' % (host, share), '-c', 'get "%s" -' % path.lstrip('\\')], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8', 'HOME': '/nonexistent'})
        return 0, p.stdout
    raise No('not a place')


def small(place, limit):
    _, f = opened(place)
    try:
        b = f.read(limit + 1)
    except (OSError, http.client.HTTPException) as e:
        raise No(type(e).__name__) from e
    finally:
        f.close()
    if len(b) > limit:
        raise No('too large')
    return b


# ------------------------------------------------------------------------------------------------ what is offered
def obj(b):
    try:
        j = json.loads(b.decode('utf-8'))
    except (ValueError, RecursionError) as e:
        raise No('not JSON') from e
    if not isinstance(j, dict):
        raise No('not an object')
    return j


def inside(folder, name):
    return folder.rstrip('\\') + '\\' + name if folder.startswith('\\\\') else folder.rstrip('/') + '/' + name


def words(text, place):
    """what the maker says about it, as plain text; left out as a whole when it names the place it comes from"""
    if not isinstance(text, str):
        return ''
    t = re.sub(r'\n{3,}', '\n\n', ''.join(c for c in text[:4000].replace('\r', '') if c == '\n' or c.isprintable())).strip()
    if kind(place) in ('web', 'github'):
        p = urllib.parse.urlsplit(place); names = [x for x in re.split(r'[^a-z0-9]+', (p.hostname + p.path).lower()) if len(x) > 3 and x not in ('github', 'repos', 'releases', 'latest', 'download', 'https', 'updates', 'update', 'windows', 'files')]
    else:
        names = []
    return '' if any(n in t.lower() for n in names) or re.search(r'https?:|www\.|@|paneless', t, re.I) else t


def offer():
    """the newest release that is offered, {} when it is not newer than this computer's"""
    place = source(); k = kind(place)
    if not k:
        return {}
    if k == 'github':
        files = {}
        for a in obj(small(place, MAX_JSON)).get('assets') or ():
            if isinstance(a, dict) and isinstance(a.get('name'), str) and isinstance(a.get('browser_download_url'), str) and good_url(a['browser_download_url']):
                files[a['name']] = a['browser_download_url']
        where = files.get
    else:
        where = lambda name: inside(place, name)    # noqa: E731
    if not where('latest.json'):
        raise No('no latest.json')
    j = obj(small(where('latest.json'), MAX_JSON)); n, size, sha = j.get('release'), j.get('size'), j.get('sha256')
    if type(n) is not int or type(size) is not int or not 1 < n < 10000 or not 0 < size <= MAX_FILE or not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{64}', sha):
        raise No('latest.json makes no sense')
    name = 'Windows2000-Update-%d.deb' % n          # made here: a name from outside could be a path or an option
    if j.get('file') != name or not where(name) or not where(name + '.sig'):
        raise No('latest.json names another file')
    if n <= paneless_release.release():
        return {}
    return {'release': n, 'name': paneless_release.name(n), 'size': size, 'sha256': sha, 'changes': words(j.get('changes'), place), 'url': where(name), 'sig': where(name + '.sig')}


def cache():
    return os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'paneless', 'service-pack.json')


def remember(o):
    """for the daily check. Only that an answer came, and which release it named"""
    try:
        os.makedirs(os.path.dirname(cache()), exist_ok=True)
        with open(cache() + '.new', 'w') as f:
            json.dump({'when': int(time.time()), 'release': o.get('release', 0)}, f)
        os.replace(cache() + '.new', cache())
    except OSError:
        pass


def look():
    try:
        o = offer()
    except No as e:
        print('service pack:', e, file=sys.stderr)
        if not isinstance(e, Away):                 # it answered (404: a private project): that was today's question
            remember({})
        return {}
    remember(o)
    return o


def daily():
    try:
        with open(AUTO, encoding='utf-8') as f:
            if 'mode: off ' in f.read():
                return {}
    except OSError:
        pass
    try:
        with open(cache()) as f:
            c = json.load(f)
        if 0 <= time.time() - c['when'] < DAY:
            return {'release': c['release'], 'name': paneless_release.name(c['release'])} if int(c['release']) > paneless_release.release() else {}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return look()


def get(place, offset, limit):
    out = sys.stdout.buffer
    try:
        at, f = opened(place, offset)
        out.write(b'OFFSET %d\n' % at); out.flush(); left = limit - at
        while left > 0:
            b = f.read1(min(left, 1 << 16)) if hasattr(f, 'read1') else f.read(min(left, 1 << 16))
            if not b:
                break
            out.write(b); out.flush(); left -= len(b)
    except BrokenPipeError:
        os._exit(1)
    except (No, OSError, http.client.HTTPException) as e:
        print('service pack:', e, file=sys.stderr)
        return 1
    return 0


def main(a):
    if a == ['offer'] or a == ['daily']:
        print(json.dumps(look() if a == ['offer'] else daily()))
    elif a[:1] == ['get'] and len(a) == 4 and a[2].isdigit() and a[3].isdigit():
        return get(a[1], int(a[2]), int(a[3]))
    else:
        sys.exit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
