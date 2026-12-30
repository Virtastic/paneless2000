"""Active Desktop: which web pages and pictures are on the desktop (~/.config/paneless/activedesktop.json), and what xfdesktop has to draw.

The pages are never open on the desktop: paneless-webdesk has Firefox draw each one in a closed box (webshot.py) and the desktop shows the
picture, with its links. Off in a fresh system, as in Windows 2000. Read by Display Properties, Folder Options, the desktop's right-click
menu (paneless-webdesk.h in deskmenu/) and paneless-webdesk."""
import json
import os
import subprocess
import tempfile
import time
import urllib.parse

HOME = os.path.expanduser('~')
CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or HOME + '/.config', 'paneless', 'activedesktop.json')
CACHE = os.path.join(os.environ.get('XDG_CACHE_HOME') or HOME + '/.cache', 'paneless', 'webdesk')
LAYOUT = os.path.join(CACHE, 'desktop.ini')
STATE = os.path.join(CACHE, 'state.json')                       # what is known of each picture: {id: {url, w, h, scale, file, links, title, result, synced, bytes}}
HOMEPAGE = 'home'                                               # the id of "My Current Home Page"
PICTURES = ('.bmp', '.gif', '.jpg', '.jpeg', '.dib', '.png')
PAGES = ('.htm', '.html')


def fresh():
    return {'on': False, 'lock': False, 'wallpaper': '', 'items': [
        {'id': HOMEPAGE, 'name': 'My Current Home Page', 'url': '', 'shown': True}], 'schedules': []}


def load():
    try:
        with open(CONF, encoding='utf-8') as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError
    except (OSError, ValueError):
        return fresh()
    out = fresh()
    out.update({k: d[k] for k in ('on', 'lock', 'wallpaper') if k in d and isinstance(d[k], type(out[k]))})
    items = [i for i in d.get('items', []) if isinstance(i, dict) and isinstance(i.get('id'), str) and isinstance(i.get('url', ''), str)]
    out['items'] = items if 'items' in d else out['items']
    out['schedules'] = [s for s in d.get('schedules', []) if isinstance(s, dict) and isinstance(s.get('name'), str)]
    return out


def state():
    try:
        with open(STATE, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write(path, text):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.new-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def save(d):
    write(CONF, json.dumps(d, indent=1, ensure_ascii=False) + '\n')


def update():
    """what has been changed becomes visible: the desktop first, new pages after they have been drawn"""
    subprocess.Popen(['/usr/local/bin/paneless-webdesk', 'update'], stdin=subprocess.DEVNULL, start_new_session=True)


def switch(on):
    d = load()
    if d['on'] != on:
        d['on'] = on
        save(d)
        update()


def item(d, ident):
    return next((i for i in d['items'] if i['id'] == ident), None)


def home_page():
    """the first page of Internet Explorer"""
    import sys
    sys.path.append('/usr/lib/paneless/inetcpl')
    try:
        import store
        url = store.read_prefs_js(store.profile_dir()).get('browser.startup.homepage') or store.HOME_PAGE
        return url.split('|')[0]
    except Exception:                                            # noqa: BLE001 - without Internet Options: its own page
        return 'file:///WINNT/Web/home.htm'
    finally:
        sys.path.pop()


def address(i):
    return home_page() if i['id'] == HOMEPAGE else i.get('url', '')


def local(url):
    """the file behind a file: address, or None"""
    u = urllib.parse.urlsplit(url)
    if u.scheme != 'file':
        return None
    p = urllib.parse.unquote(u.path)                             # /WINNT, where Internet Explorer's own page lies, is a link
    return os.path.realpath(p)


def is_picture(url):
    return os.path.splitext(urllib.parse.urlsplit(url).path)[1].lower() in PICTURES


def typed(text):
    """what somebody writes into Location: an address, C:\\..., or a path -> address or None"""
    t = text.strip().strip('"')
    if not t:
        return None
    if t.startswith('/') and os.path.isfile(t):
        return 'file://' + urllib.parse.quote(os.path.realpath(t))
    if t[1:3] in (':\\', ':/') or t.startswith('\\\\'):
        try:
            import sys
            sys.path.append('/usr/lib/paneless-explorer')
            import shellns
            p = local(shellns.parse_address(t) or '')
        except Exception:                                        # noqa: BLE001
            p = None
        return 'file://' + urllib.parse.quote(os.path.realpath(p)) if p and os.path.isfile(p) else None
    s = urllib.parse.urlsplit(t if '://' in t else 'http://' + t)
    if s.scheme == 'file':
        p = local(t)
        return t if p and os.path.isfile(p) else None
    if s.scheme not in ('http', 'https') or not s.hostname or ' ' in t:
        return None
    return s.geturl()


def new_id(d):
    have = {i['id'] for i in d['items']}
    n = 1
    while 'item%d' % n in have:
        n += 1
    return 'item%d' % n


def add(d, url, name=''):
    i = {'id': new_id(d), 'name': name or url, 'url': url, 'shown': True}
    d['items'].append(i)
    return i


def schedules(d, i):
    """the schedules that are ticked for an item"""
    on = i.get('schedules') if i.get('auto') and isinstance(i.get('schedules'), list) else []
    return [s for s in d['schedules'] if s.get('name') in on]


def due(d, i, last=0, now=None):
    """seconds until the page is to be fetched again; None: only when Synchronize is chosen. last: when it was fetched"""
    now, best = now or time.time(), None
    for s in schedules(d, i):
        try:
            days, (h, m) = max(1, int(s['days'])), s['at']
            t = time.localtime(last or now)
            n = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, h, m, 0, 0, 0, -1))
            while n <= (last or now):                            # the first time the clock shows that hour after the last visit, then every so many days
                t = time.localtime(n)
                n = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + (days if last else 1), h, m, 0, 0, 0, -1))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        best = min(best, max(0, n - now)) if best is not None else max(0, n - now)
    return best


def rect(d, i, W, H, work):
    """where an item is on a screen of W x H (work: without the taskbar); a new one leaves the icons on the left free"""
    full = i.get('full')
    if full == 'cover':
        return 0, 0, W, work
    if full == 'split':
        x = min(max(75, int(i.get('split', 75))), W // 2)
        return x, 0, W - x, work
    r = i.get('rect')
    if not (isinstance(r, list) and len(r) == 4 and all(isinstance(v, int) for v in r)):
        n = d['items'].index(i)
        w, h = W * 2 // 5, work * 3 // 5
        r = [W - w - 30 - 24 * (n % 6), 30 + 24 * (n % 6), w, h]
    x, y, w, h = r
    w, h = min(max(w, 32), W), min(max(h, 32), H)
    return min(max(x, 24 - w), W - 24), min(max(y, 0), work - 16), w, h        # after a change to a smaller screen it can still be reached
