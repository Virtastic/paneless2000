"""The user's regional formats for our own programs, as Windows 2000 gives them to its own (GetDateFormat, GetTimeFormat, GetNumberFormat).

Regional Options stores the locale in ~/.config/environment.d/90-paneless-formats.conf and what the user changed on the pages Numbers, Time and
Date in ~/.config/paneless/regional.json. The formats of each locale are the CD's own (/usr/share/paneless/regional.json, from locale.nls).
Both files are looked at every time, so a change counts at once, as in Windows. T is seconds, a struct_time, a datetime, or None = now."""
import datetime
import json
import os
import re
import subprocess
import time

DATA = '/usr/share/paneless/regional.json'
OWN = os.path.expanduser('~/.config/paneless/regional.json')
ENV = os.path.expanduser('~/.config/environment.d/90-paneless-formats.conf')
US = {'lang': 'en', 'ctry': 'US', 'name': 'English', 'country': 'United States', 'list': ',', 'dec': '.', 'tho': ',', 'grp': '3;0', 'cur': '$', 'mdec': '.', 'mtho': ',',
      'mgrp': '3;0', 'neg': '-', 'times': ['h:mm:ss tt', 'hh:mm:ss tt', 'H:mm:ss', 'HH:mm:ss'], 'tsep': ':', 'am': 'AM', 'pm': 'PM',
      'sdates': ['M/d/yyyy', 'M/d/yy', 'MM/dd/yy', 'MM/dd/yyyy', 'yy/MM/dd', 'yyyy-MM-dd', 'dd-MMM-yy'], 'dsep': '/',
      'ldates': ['dddd, MMMM dd, yyyy', 'MMMM dd, yyyy', 'dddd, dd MMMM, yyyy', 'dd MMMM, yyyy'],
      'days': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'], 'sdays': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
      'months': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
      'smonths': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
      'measure': '1', 'digits': '2', 'lzero': '1', 'negnum': '1', 'cdig': '2', 'icur': '0', 'ineg': '0'}
YEAR2 = '2029'                          # "When a two-digit year is entered, interpret as a year between 1930 and 2029"
OWNABLE = {'dec', 'tho', 'grp', 'neg', 'list', 'measure', 'digits', 'lzero', 'negnum', 'time', 'tsep', 'am', 'pm', 'sdate', 'dsep', 'ldate', 'year2',
           'cur', 'mdec', 'mtho', 'mgrp', 'icur', 'ineg', 'cdig'}
_seen, _now = None, None


def name():
    """The locale of the formats: 'en_US'."""
    try:
        with open(ENV, encoding='utf-8') as f:
            m = re.search(r'^LC_TIME=(\S+)$', f.read(), re.M)
    except OSError:
        m = None
    n = m.group(1) if m else os.environ.get('LC_ALL') or os.environ.get('LC_TIME') or os.environ.get('LANG') or 'en_US'
    return n.split('.')[0]


def _stamp(p):
    try:
        s = os.stat(p)
        return s.st_mtime_ns, s.st_size
    except OSError:
        return None


def of(loc):
    """The CD's formats for a locale: first language and country, then the language. Nothing known: the United States."""
    if loc in ('en_US', 'C', 'POSIX', ''):
        return dict(US)
    lang, _, rest = loc.partition('_')
    ctry, _, mod = rest.partition('@')
    lang = {'nb': 'no', 'nn': 'no', 'he': 'iw', 'iw': 'iw', 'yi': 'ji'}.get(lang, lang)
    try:
        with open(DATA, encoding='utf-8') as f:
            all_ = json.load(f)
    except (OSError, ValueError):
        return dict(US)
    langs = {lang} | ({'he'} if lang == 'iw' else {'nb', 'nn'} if lang == 'no' else set())
    same = [(k, v) for k, v in sorted(all_.items()) if v['lang'].lower() in langs]
    hit = [v for _k, v in same if v['ctry'] == ctry] or [v for k, v in same if k.startswith('04')] or [v for _k, v in same] \
        or [v for _k, v in sorted(all_.items(), key=lambda kv: (kv[1]['lang'] != 'en', kv[0])) if ctry and v['ctry'] == ctry]   # Irish: Ireland's
    return dict(hit[0]) if hit else dict(US)


def chosen(loc):
    """A locale's own formats, with 'time', 'sdate' and 'ldate' as the pictures in use"""
    loc = loc.split('.')[0]
    r = of(loc)
    r.update(time=r['times'][0], sdate=r['sdates'][0], ldate=r['ldates'][0], year2=YEAR2, locale=loc)
    return r


def get():
    """All formats that hold now; 'time', 'sdate' and 'ldate' are the chosen pictures."""
    global _seen, _now
    s = (_stamp(ENV), _stamp(OWN), os.environ.get('LC_TIME'), os.environ.get('LANG'))
    if s != _seen or _now is None:
        loc = name()
        r = chosen(loc)
        try:
            with open(OWN, encoding='utf-8') as f:
                own = json.load(f)
            if own.pop('locale', None) == loc:                  # another locale: its own formats count again, as in Windows
                r.update({k: v for k, v in own.items() if k in OWNABLE and isinstance(v, str) and len(v) < 80})
                r['own_cur'] = 'cur' in own
        except (OSError, ValueError, AttributeError):
            pass
        _seen, _now = s, r
    return _now


def money(r=None):
    """The currency sign: the user's own, else the system's for the locale, newer than the CD's (the euro)"""
    r = r or get()
    if r.get('own_cur'):
        return r['cur']
    try:
        s = subprocess.run(['locale', 'currency_symbol'], capture_output=True, text=True, timeout=5, env=dict(os.environ, LC_ALL=r['locale'] + '.UTF-8')).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        s = ''
    return s or r['cur']


def save(own):
    """Keep what differs from the locale's own formats."""
    base = chosen(name())
    base['cur'] = money(base)
    own = {k: v for k, v in own.items() if k in OWNABLE and base.get(k) != v}
    if not own:
        if os.path.exists(OWN):
            os.unlink(OWN)
        return
    os.makedirs(os.path.dirname(OWN), exist_ok=True)
    with open(OWN + '.new', 'w', encoding='utf-8') as f:
        json.dump(dict(own, locale=name()), f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(OWN + '.new', OWN)


def _tm(t):
    if t is None:
        return time.localtime()
    if isinstance(t, (int, float)):
        return time.localtime(t)
    return t if isinstance(t, time.struct_time) else t.timetuple()


TOKEN = re.compile(r"'((?:[^']|'')*)'|d{1,4}|M{1,4}|y{1,4}|h{1,2}|H{1,2}|m{1,2}|s{1,2}|t{1,2}|g{1,2}")


def picture(pic, t=None, r=None):
    """A Windows date or time picture ("dddd, MMMM dd, yyyy") filled in."""
    r, t = r or get(), _tm(t)
    h12 = t.tm_hour % 12 or 12
    ampm = r['pm'] if t.tm_hour > 11 else r['am']

    def one(m):
        k = m.group(0)
        if k[0] == "'":
            return m.group(1).replace("''", "'") or ("'" if k == "''''" else '')
        c, n = k[0], len(k)
        if c == 'd':
            return ('%d' % t.tm_mday, '%02d' % t.tm_mday, r['sdays'][t.tm_wday], r['days'][t.tm_wday])[n - 1]
        if c == 'M':
            return ('%d' % t.tm_mon, '%02d' % t.tm_mon, r['smonths'][t.tm_mon - 1], r['months'][t.tm_mon - 1])[n - 1]
        if c == 'y':
            return '%04d' % t.tm_year if n > 2 else ('%d' if n == 1 else '%02d') % (t.tm_year % 100)
        if c == 't':
            return ampm if n == 2 else ampm[:1]
        if c == 'g':
            return 'A.D.' if r['lang'] == 'en' else ''
        v = {'h': h12, 'H': t.tm_hour, 'm': t.tm_min, 's': t.tm_sec}[c]
        return ('%02d' if n == 2 else '%d') % v
    return TOKEN.sub(one, pic).strip()


def short_date(t=None):
    return picture(get()['sdate'], t)


def long_date(t=None):
    return picture(get()['ldate'], t)


def no_seconds(pic):
    """TIME_NOSECONDS: the seconds go, with the separator in front of them."""
    return re.sub(r"[^hHmst' ]*s{1,2}", '', pic)


def clock(t=None, seconds=True):
    r = get()
    return picture(r['time'] if seconds else no_seconds(r['time']), t, r)


def stamp(t=None, seconds=False):
    """'12/22/2026 4:15 PM', as Explorer writes it."""
    return short_date(t) + ' ' + clock(t, seconds)


def full(t=None):
    """'Tuesday, December 22, 2026, 4:15:07 PM', as in Properties."""
    return long_date(t) + ', ' + clock(t)


def is_12h():
    return 'h' in re.sub(r"'[^']*'", '', get()['time'])


def dos_date(t=None):
    """dir, date: day and month always with two digits, four for the year, in the order of the short date."""
    r = get()
    order = date_order(r)
    return picture(r['dsep'].join({'d': 'dd', 'M': 'MM', 'y': 'yyyy'}[c] for c in order).replace("'", ''), t, r)


def group(digits, r=None):
    """'1234567' -> '1,234,567' the way this locale groups ('3;0', '3;2;0', '0')."""
    r = r or get()
    g = [int(x) for x in r['grp'].split(';') if x.isdigit()]
    if not g or not g[0] or not r['tho']:
        return digits
    again = len(g) > 1 and g[-1] == 0
    g = [x for x in g if x]
    out, i = [], 0
    while digits:
        n = g[i] if i < len(g) else g[-1] if again else len(digits)
        out.append(digits[-n:])
        digits = digits[:-n]
        i += 1
    return r['tho'].join(reversed(out))


def number(n, places=0, grouped=True):
    """1234567.5 -> '1,234,567.50'"""
    r = get()
    whole, _, part = ('%.*f' % (places, abs(n)) if places or isinstance(n, float) else '%d' % abs(n)).partition('.')
    s = (group(whole, r) if grouped else whole) + (r['dec'] + part if part else '')
    if r['lzero'] == '0' and whole == '0' and part:
        s = r['dec'] + part
    if n >= 0:
        return s
    return {'0': '(%s)' % s, '2': r['neg'] + ' ' + s, '3': s + r['neg'], '4': s + ' ' + r['neg']}.get(r['negnum'], r['neg'] + s)


def strftime_of(pic):
    """A picture for programs that want strftime's marks (the taskbar clock)."""
    def plain(s):
        return s.replace('%', '%%')

    def one(m):
        k = m.group(0)
        if k[0] == "'":
            return '\0' + plain(m.group(1).replace("''", "'")) + '\0'
        if k in ('t', 'tt'):
            return '%p'
        return {'d': '%-d', 'dd': '%d', 'ddd': '%a', 'dddd': '%A', 'M': '%-m', 'MM': '%m', 'MMM': '%b', 'MMMM': '%B', 'h': '%-I', 'hh': '%I', 'H': '%-H', 'HH': '%H',
                'm': '%-M', 'mm': '%M', 's': '%-S', 'ss': '%S'}.get(k, '%Y' if len(k) > 2 else '%y' if k[0] == 'y' else '')
    return TOKEN.sub(one, pic).replace('\0', '').strip()


def date_order(r=None):
    return ''.join(dict.fromkeys(re.findall('[dMy]', re.sub(r"'[^']*'", '', (r or get())['sdate'])))) or 'Mdy'


def parse_date(text, last=None):
    """What a user types as a date, in the order of the short date: (year, month, day) or None. Two digits: a year of the hundred up to LAST."""
    m = re.fullmatch(r'\s*(\d{1,4})\s*[-/. ]\s*(\d{1,2})\s*[-/. ]\s*(\d{1,4})\.?\s*', text)
    if not m:
        return None
    v = dict(zip(date_order() if len(m.group(1)) < 3 else 'yMd', (int(x) for x in m.groups())))
    y, last = v['y'], last or int(get()['year2'])
    if y < 100:
        y += last - last % 100 - (100 if y > last % 100 else 0)
    try:
        return datetime.date(y, v['M'], v['d']).timetuple()[:3]
    except (ValueError, KeyError):
        return None


def parse_time(text):
    """'4:05:07 PM', '16.05': (hour, minute, second) or None"""
    r = get()
    m = re.fullmatch(r'\s*(\d{1,2})(?:\D(\d{1,2}))?(?:\D(\d{1,2}))?\s*(\D*)', text)
    if not m:
        return None
    h, mi, s = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    half = m.group(4).strip().lower()
    if half:
        late = half in (r['pm'].lower(), 'p', 'pm')
        if h > 12 or not (late or half in (r['am'].lower(), 'a', 'am')):
            return None
        h = h % 12 + (12 if late else 0)
    return (h, mi, s) if h < 24 and mi < 60 and s < 60 else None
