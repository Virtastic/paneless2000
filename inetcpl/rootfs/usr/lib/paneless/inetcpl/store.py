"""Where Internet Options keeps its settings.

Browser settings belong to Firefox and only Firefox writes them (see section 4 of
/usr/lib/firefox/paneless.cfg): while it runs we talk to it over a Unix socket; while it is closed the
changes wait in ~/.config/paneless/internet-options.pending.json and are applied when it starts.
Settings without a browser equivalent are kept in ~/.config/paneless/internet-options.json.
"""
import configparser
import fcntl
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile

CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless')
STORE = os.path.join(CONF, 'internet-options.json')
PENDING = os.path.join(CONF, 'internet-options.pending.json')
DEFAULTS = os.path.join(CONF, 'internet-options.defaults.json')
HOME_PAGE = 'file:///WINNT/Web/home.htm'

# Defaults until the browser has written its own list (first start)
FALLBACK = {
    'browser.startup.homepage': HOME_PAGE,
    'browser.cache.check_doc_frequency': 3, 'browser.cache.disk.capacity': 256000,
    'browser.cache.disk.smart_size.enabled': True, 'browser.cache.disk.parent_directory': None,
    'browser.cache.disk_cache_ssl': True,
    'browser.display.foreground_color': '#000000', 'browser.display.background_color': '#FFFFFF',
    'browser.anchor_color': '#0000FF', 'browser.visited_color': '#800080',
    'browser.display.document_color_use': 1, 'browser.display.use_document_fonts': 1,
    'intl.accept_languages': 'en-US, en',
    'paneless.ie.hover_color': '', 'paneless.ie.underline': 'always', 'paneless.ie.ignore_sizes': False,
    'paneless.ie.user_sheet': '', 'paneless.ie.history_days': -1, 'paneless.ie.go_button': True, 'paneless.ie.check_default': False,
    'browser.urlbar.autoFill': True, 'browser.urlbar.suggest.history': True, 'browser.formfill.enable': True,
    'signon.rememberSignons': True, 'signon.autofillForms': True,
    'network.proxy.type': 5, 'network.proxy.autoconfig_url': '', 'network.proxy.http': '', 'network.proxy.http_port': 0,
    'network.proxy.ssl': '', 'network.proxy.ssl_port': 0, 'network.proxy.socks': '', 'network.proxy.socks_port': 0,
    'network.proxy.share_proxy_settings': False, 'network.proxy.no_proxies_on': '',
    'general.smoothScroll': False, 'keyword.enabled': True, 'permissions.default.image': 1,
    'browser.display.show_image_placeholders': True, 'image.animation_mode': 'normal', 'media.autoplay.default': 1,
    'media.volume_scale': '1.0', 'print.print_bgcolor': None, 'print.print_bgimages': None,
    'browser.link.open_newwindow.override.external': 2, 'browser.download.alwaysOpenPanel': True,
    'network.http.version': '1.1', 'network.http.proxy.version': '1.1',
    'font.default.x-western': 'serif', 'font.name.serif.x-western': 'Times New Roman',
    'font.name.sans-serif.x-western': 'Arial', 'font.name.monospace.x-western': 'Courier New',
    'font.size.variable.x-western': 16, 'font.size.monospace.x-western': 13,
    'paneless.ie.zones': '', 'accessibility.browsewithcaret': False, 'browser.send_pings': False,
    'browser.http.blank_page_with_error_response.enabled': False, 'paneless.ie.alt_text': False, 'paneless.ie.close_folders': True,
    'paneless.ie.no_script_debug': True, 'paneless.ie.script_errors': False, 'paneless.ie.friendly_urls': False, 'paneless.ie.html_editor': '',
    '@empty_cache_on_exit': False,
}


def load_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            o = json.load(f)
        return o if isinstance(o, dict) else {}
    except (OSError, ValueError):
        return {}


def save_json(path, o):
    """Atomic, private to the user."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.' + os.path.basename(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(o, f, indent=1, sort_keys=True)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


# ----------------------------------------------------------------------------- the browser's profile
def profile_dir():
    """The default Firefox profile, or None before the browser's first start."""
    home = os.path.expanduser('~')
    for base in (os.path.join(os.environ.get('XDG_CONFIG_HOME') or home + '/.config', 'mozilla/firefox'),
                 os.path.join(home, '.mozilla/firefox')):
        ini = configparser.RawConfigParser(strict=False)
        try:
            ini.read(os.path.join(base, 'profiles.ini'), encoding='utf-8')
        except (configparser.Error, OSError, UnicodeDecodeError):
            continue
        inst = [ini.get(s, 'Default') for s in ini.sections() if s.startswith('Install') and ini.has_option(s, 'Default')]
        old = [ini.get(s, 'Path') for s in ini.sections() if s.startswith('Profile') and ini.has_option(s, 'Path')
               and ini.get(s, 'Default', fallback='') == '1']
        for p in inst + old:
            d = p if os.path.isabs(p) else os.path.join(base, p)
            if os.path.isdir(d):
                return d
    return None


def cache_dir(profile):
    """Where Firefox keeps the disk cache of this profile."""
    if not profile:
        return None
    parent = Browser.peek(profile, 'browser.cache.disk.parent_directory')
    if parent:
        return os.path.join(parent, 'cache2')
    home = os.path.expanduser('~')
    for base, cache in ((os.path.join(os.environ.get('XDG_CONFIG_HOME') or home + '/.config', 'mozilla'),
                         os.path.join(os.environ.get('XDG_CACHE_HOME') or home + '/.cache', 'mozilla')),
                        (os.path.join(home, '.mozilla'), os.path.join(os.environ.get('XDG_CACHE_HOME') or home + '/.cache', 'mozilla'))):
        if profile.startswith(base + '/'):
            return os.path.join(cache, os.path.relpath(profile, base), 'cache2')
    return os.path.join(profile, 'cache2')


_PREF = re.compile(r'^user_pref\("((?:[^"\\]|\\.)*)",\s*(.*)\);\s*$')


def read_prefs_js(profile):
    """prefs.js, read only. Values are JSON literals (strings may also use \\x escapes)."""
    out = {}
    try:
        with open(os.path.join(profile, 'prefs.js'), encoding='utf-8', errors='replace') as f:
            for line in f:
                m = _PREF.match(line)
                if m:
                    try:
                        out[m.group(1)] = json.loads(re.sub(r'\\x([0-9a-fA-F]{2})', r'\\u00\1', m.group(2)))
                    except ValueError:
                        pass
    except (OSError, TypeError):
        pass
    return out


def locked(profile):
    """True while a browser has this profile open (Firefox holds an fcntl lock on .parentlock)."""
    try:
        fd = os.open(os.path.join(profile, '.parentlock'), os.O_RDWR)
    except OSError:
        return False
    try:
        fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.lockf(fd, fcntl.LOCK_UN)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


class Browser:
    """get / set / delete, whether or not the browser is running."""

    def __init__(self):
        self.profile = profile_dir()

    @staticmethod
    def peek(profile, name):
        v = (load_json(PENDING).get('prefs') or {}).get(name)
        return v if v is not None else read_prefs_js(profile).get(name)

    # -- running
    def ask(self, rq, timeout=30):
        """One request to the running browser, or None if there is none to talk to."""
        d = os.environ.get('XDG_RUNTIME_DIR')
        self.profile = self.profile or profile_dir()
        if not d or not self.profile:
            return None
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(timeout)
        try:
            s.connect(os.path.join(d, 'paneless-ie-%s.sock' % os.path.basename(self.profile)))
            s.sendall(json.dumps(rq).encode() + b'\n')
            b = b''
            while not b.endswith(b'\n'):
                part = s.recv(65536)
                if not part:
                    return None
                b += part
            return json.loads(b)
        except (OSError, ValueError):
            return None
        finally:
            s.close()

    def running(self):
        return self.ask({'op': 'get', 'names': []}, 3) is not None

    # -- settings
    def get(self, names):
        names = list(names)
        r = self.ask({'op': 'get', 'names': names})
        if r and r.get('ok'):
            out = {n: r['prefs'].get(n) for n in names}
        else:
            user = read_prefs_js(self.profile) if self.profile else {}
            dflt = dict(FALLBACK)
            dflt.update(load_json(DEFAULTS).get('prefs') or {})
            out = {n: user.get(n, dflt.get(n)) for n in names}
            if '@empty_cache_on_exit' in out:
                out['@empty_cache_on_exit'] = bool(user.get('privacy.sanitize.sanitizeOnShutdown') and
                                                   user.get('privacy.clearOnShutdown_v2.cache', True))
        for n, v in (load_json(PENDING).get('prefs') or {}).items():
            if n in out:
                out[n] = dflt_of(n) if v is None else v
        return out

    def set(self, prefs):
        """Change settings (None = back to the default). Returns the names that were refused."""
        if not prefs:
            return []
        r = self.ask({'op': 'set', 'prefs': prefs})
        if r is not None:
            return r.get('bad') or []
        self.queue(prefs=prefs)
        return []

    @staticmethod
    def queue(prefs=None, delete=(), reset_search=False):
        p = load_json(PENDING)
        p['prefs'] = dict(p.get('prefs') or {}, **(prefs or {}))
        p['delete'] = sorted(set(p.get('delete') or []) | set(delete))
        p['reset_search'] = bool(p.get('reset_search') or reset_search)
        save_json(PENDING, p)

    # -- deleting. Returns 'done', 'later' (happens when the browser is next started) or 'failed'
    def delete(self, *what, reset_search=False):
        r = self.ask({'op': 'delete', 'what': list(what)}, 120) if what else {'ok': True}
        if r is not None and reset_search:
            r = self.ask({'op': 'reset-search'}) or ({'ok': False} if self.running() else None)
        if r is not None:
            return 'done' if r.get('ok') else 'failed'
        self.profile = self.profile or profile_dir()
        if not self.profile:
            return 'done'                                    # the browser has never been started: nothing stored
        if what == ('cache',) and not locked(self.profile):  # plain files, and nobody has them open
            d = cache_dir(self.profile)
            if d and os.path.basename(d) == 'cache2' and os.path.isdir(d) and not os.path.islink(d):
                shutil.rmtree(d, ignore_errors=True)
            return 'failed' if d and os.path.isdir(d) and os.listdir(d) else 'done'
        self.queue(delete=what, reset_search=reset_search)
        if locked(self.profile):                             # a browser we cannot talk to (started before an update)
            return 'later'
        env = dict(os.environ, PANELESS_IE_WORKER='1', MOZ_HEADLESS='1')
        try:                                                 # let Firefox itself do it, without a window
            subprocess.run(['firefox', '--headless', '--no-remote', '--profile', self.profile], env=env, timeout=60,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass
        return 'later' if load_json(PENDING).get('delete') or load_json(PENDING).get('reset_search') else 'done'

    def cache_size(self):
        """Bytes in the Temporary Internet Files folder."""
        n = 0
        for d, _, files in os.walk(cache_dir(self.profile) or ''):
            for f in files:
                try:
                    n += os.lstat(os.path.join(d, f)).st_size
                except OSError:
                    pass
        return n


def dflt_of(name):
    d = load_json(DEFAULTS).get('prefs') or {}
    return d[name] if name in d else FALLBACK.get(name)


class Store:
    """Settings with nothing behind them: remembered, so the dialog shows what was chosen."""

    def __init__(self):
        self.d = load_json(STORE)

    def get(self, key, default=None):
        return self.d.get(key, default)

    def put(self, **kv):
        self.d = load_json(STORE)
        self.d.update(kv)
        save_json(STORE, self.d)

    def drop(self, keys):
        self.d = load_json(STORE)
        for k in keys:
            self.d.pop(k, None)
        save_json(STORE, self.d)
