"""What the fax programs share: the conversation with the Fax Service (org.paneless.Fax), the user's own settings, and the way from a document
and a cover page to the picture that is faxed."""
import io
import json
import os
import re
import subprocess
import tempfile

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib  # noqa: E402

NAME, PATH = 'org.paneless.Fax', '/org/paneless/Fax'
CONFIG = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'fax.json')
FAXES = '/var/lib/paneless-fax/My Faxes'
COMMON = '/usr/share/paneless/fax/Common Coverpages'
# Status Monitor as faxocm.dll sets it up for every user: the window and the icon, no sound
MONITOR = {'monitor': True, 'top': False, 'icon': True, 'sound': False, 'manual': False}
MM = 1728 / 8.5                                                   # dots per inch across the page


class FaxError(Exception):
    pass


_con = []


def bus():
    if not _con:
        _con.append(Gio.bus_get_sync(Gio.BusType.SYSTEM, None))
    return _con[0]


def call(method, args=None, fds=None, start=True, timeout=30000):
    try:
        r, back = bus().call_with_unix_fd_list_sync(NAME, PATH, NAME, method, args, None, 0 if start else Gio.DBusCallFlags.NO_AUTO_START, timeout, fds, None)
        return r.unpack(), back
    except GLib.Error as e:
        name = Gio.DBusError.get_remote_error(e) or ''
        Gio.DBusError.strip_remote_error(e)
        raise FaxError(e.message if name.startswith('org.paneless.') else
                       'The Fax Service is not running. It may have been disabled in Services.') from e


def running():
    try:
        return bus().call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'NameHasOwner', GLib.Variant('(s)', (NAME,)), None, 0, 3000, None).unpack()[0]
    except GLib.Error:
        return False


def status(start=True):
    return json.loads(call('Status', start=start)[0][0])


def queue(start=True):
    return json.loads(call('Queue', start=start)[0][0])


def control(n, what):
    return call('Control', GLib.Variant('(us)', (n, what)))[0][0]


def submit(info, tiff):
    """info: see the service's do_submit; tiff: bytes"""
    fds = Gio.UnixFDList()
    with tempfile.TemporaryFile() as f:
        f.write(tiff)
        f.flush()
        i = fds.append(f.fileno())
    return call('Submit', GLib.Variant('(sh)', (json.dumps(info), i)), fds, timeout=120000)[0][0]


def on_change(cb):
    return bus().signal_subscribe(NAME, NAME, 'Changed', PATH, None, 0, lambda _c, _s, _p, _i, _n, a: cb(a.unpack()[0]))


# ------------------------------------------------------------------------------------------------ the user's own settings
def load():
    try:
        with open(CONFIG, encoding='utf-8') as f:
            d = json.load(f)
        d = d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        d = {}
    d['monitor'] = dict(MONITOR, **d.get('monitor', {}))
    d.setdefault('user', {})
    return d


def save(d):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    tmp = CONFIG + '.new'
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, CONFIG)


def settings():
    """the service's settings with its defaults (fax.json is written by the administrator's helper)"""
    d = {'retries': 3, 'delay': 10, 'days': 30, 'cheap_start': '20:00', 'cheap_stop': '07:00', 'banner': True, 'tsid_device': True, 'local_covers': False,
         'archive': True, 'sent': 'Sent Faxes', 'log': {'init': 2, 'out': 2, 'in': 2, 'unknown': 2}, 'devices': {}, 'rights': [{'who': 'Everyone', 'allow': 13}]}
    try:
        with open('/etc/paneless/fax.json', encoding='utf-8') as f:
            new = json.load(f)
        d.update({k: v for k, v in new.items() if k in d and type(v) is type(d[k])})
    except (OSError, ValueError, AttributeError):
        pass
    d['log'] = dict({'init': 2, 'out': 2, 'in': 2, 'unknown': 2}, **d['log'])
    return d


DEVICE = {'send': True, 'receive': False, 'rings': 2, 'tsid': 'Fax', 'csid': 'Fax', 'priority': 0, 'store': True, 'folder': 'Received Faxes', 'print': False, 'printer': ''}


def printers():
    """the fax printers of the Printers folder"""
    try:
        out = subprocess.run(['lpstat', '-v'], capture_output=True, text=True, timeout=10, env=dict(os.environ, LC_ALL='C')).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return re.findall(r'^device for ([^:]+): panelessfax:', out, re.M)


def personal():
    """the folder of the personal cover pages"""
    from gi.repository import GLib as G
    docs = G.get_user_special_dir(G.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser('~/Documents')
    return os.path.join(docs, 'Fax', 'Personal Coverpages')


def covers():
    """[(name, path, is common)]"""
    out = []
    for folder, common in ((COMMON, True), (personal(), False)):
        if common or not settings()['local_covers']:
            try:
                out += [(n[:-4], os.path.join(folder, n), common) for n in sorted(os.listdir(folder)) if n.lower().endswith('.cov')]
            except OSError:
                pass
    return out


# ------------------------------------------------------------------------------------------------ documents
def pages_of(pdf):
    """how many pages; 0 when it cannot be read"""
    try:
        r = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True, timeout=30, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        return int((re.search(r'^Pages:\s*(\d+)', r.stdout, re.M) or [0, 0])[1])
    except (OSError, subprocess.SubprocessError):
        return 0


def render(files, fine=True, landscape=False):
    """TIFF bytes of these PDF files one after the other: 1728 dots a line, 196 or 98 lines an inch, black and white"""
    from PIL import Image
    out = []
    with tempfile.TemporaryDirectory(prefix='fax-') as d:
        for n, f in enumerate(files):
            name = os.path.join(d, '%d-%%04d.tif' % n)
            r = subprocess.run(['gs', '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=tiffg4', '-r204x%d' % (196 if fine else 98), '-dFitPage', '-dFIXEDMEDIA',
                                '-dDEVICEWIDTHPOINTS=609.88', '-dDEVICEHEIGHTPOINTS=%d' % (842 if a4() else 792), '-dAdjustWidth=0', '-sOutputFile=' + name, f],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600, cwd=d)
            mine = sorted(x for x in os.listdir(d) if x.startswith('%d-' % n))
            if r.returncode or not mine:
                raise FaxError('The document could not be prepared for the fax.')
            for x in mine:
                with Image.open(os.path.join(d, x)) as im:
                    im = im.convert('1')
                    if im.size[0] != 1728:
                        page = Image.new('1', (1728, im.size[1]), 1)
                        page.paste(im, ((1728 - im.size[0]) // 2, 0))
                        im = page
                    out.append(im.copy())
    buf = io.BytesIO()
    out[0].save(buf, 'TIFF', compression='group4', save_all=True, append_images=out[1:], dpi=(204, 196 if fine else 98))
    return buf.getvalue(), len(out)


def a4():
    try:
        with open('/etc/papersize') as f:
            return f.read().strip().lower().startswith('a4')
    except OSError:
        return False


def size_text(n):
    for unit, d in (('bytes', 1), ('KB', 1 << 10), ('MB', 1 << 20), ('GB', 1 << 30)):
        if n < d * 1024 or unit == 'GB':
            return '%s %s' % (('%.1f' % (n / d)).rstrip('0').rstrip('.') if d > 1 else n, unit)


DOING = {'initializing': 1045, 'dialing': 1029, 'connected': 1030, 'sent': 1030, 'answered': 1051, 'received': 1031}
WHY = {'busy': 1035, 'noanswer': 1036, 'nodialtone': 1038, 'nocarrier': 1042, 'nofax': 1042, 'delayed': 1043, 'blacklisted': 1044, 'modem': 1034, 'error': 1040}


def watch():
    """the program behind the Fax Monitor, its icon, the sounds and the wizard after printing; it is there once a modem is installed"""
    try:
        subprocess.Popen(['/usr/local/bin/paneless-faxwatch'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def book():
    """[(name, business fax, home fax, business phone, home phone, company)] of the Address Book, whose data are Outlook Express's.  Only read."""
    import configparser
    import shutil
    import sqlite3
    out, seen = [], set()
    for base in ('~/.thunderbird', '~/snap/thunderbird/common/.thunderbird', '~/.var/app/org.mozilla.Thunderbird/.thunderbird'):
        base = os.path.expanduser(base)
        ini = configparser.ConfigParser(interpolation=None)
        try:
            ini.read(os.path.join(base, 'profiles.ini'), encoding='utf-8')
        except (configparser.Error, UnicodeError):
            continue
        for s in ini.sections():
            if not ini.has_option(s, 'Path'):
                continue
            d = ini.get(s, 'Path') if ini.get(s, 'IsRelative', fallback='1') == '0' else os.path.join(base, ini.get(s, 'Path'))
            try:
                names = [n for n in os.listdir(d) if re.fullmatch(r'abook(-\d+)?\.sqlite', n)]
            except OSError:
                continue
            for n in names:
                with tempfile.TemporaryDirectory(prefix='wab-') as t:       # a copy: the program may have it open
                    try:
                        for x in ('', '-wal'):
                            if os.path.exists(os.path.join(d, n + x)):
                                shutil.copyfile(os.path.join(d, n + x), os.path.join(t, n + x))
                        con = sqlite3.connect(os.path.join(t, n))
                        rows = con.execute('select card, name, value from properties').fetchall()
                        con.close()
                    except (OSError, sqlite3.Error):
                        continue
                cards = {}
                for card, k, v in rows:
                    cards.setdefault(card, {})[k] = str(v or '')
                for card, v in cards.items():
                    if card not in seen:
                        seen.add(card)
                        c = _card(v)
                        if c[0]:
                            out.append(c)
    return sorted(out, key=lambda c: c[0].casefold())


def _card(v):
    name = v.get('DisplayName') or ' '.join(x for x in (v.get('FirstName'), v.get('LastName')) if x) or v.get('PrimaryEmail', '')
    got = {'fax': [v.get('FaxNumber', ''), ''], 'tel': [v.get('WorkPhone', ''), v.get('HomePhone', '')], 'org': v.get('Company', '')}
    for line in re.sub(r'\r?\n[ \t]', '', v.get('_vCard', '')).splitlines():
        m = re.match(r'(?i)(?:[\w-]+\.)?(TEL|FN|ORG)((?:;[^:]*)?):(.*)', line)
        if not m:
            continue
        what, par, val = m.group(1).upper(), m.group(2).lower(), re.sub(r'\\([,;\\])', r'\1', m.group(3)).strip()
        if what == 'FN':
            name = name or val
        elif what == 'ORG':
            got['org'] = got['org'] or val.split(';')[0]
        else:
            val = re.sub(r'(?i)^tel:', '', val)
            kind = 'fax' if 'fax' in par else 'tel'
            i = 1 if 'home' in par else 0
            got[kind][i] = got[kind][i] or val
    clean = lambda s: re.sub(r'[\x00-\x1f\x7f]', ' ', s).strip()[:120]                 # noqa: E731
    return tuple(clean(x) for x in (name, got['fax'][0], got['fax'][1], got['tel'][0], got['tel'][1], got['org']))
