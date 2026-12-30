"""Telephony (what tapisrv.dll and unimodem do in Windows 2000): dialing locations, area code rules, calling cards, the modems of this
computer and the conversation with one.  Used by Phone and Modem Options, Fax, Phone Dialer, HyperTerminal and dial-up connections.

A telephone number is text from outside: only the characters a modem dials ever reach it (dialable()), and nothing of it reaches a shell.
Locations and calling cards belong to the user: ~/.config/paneless/tapi.json, which only the owner can read (it holds the PIN)."""
import collections
import errno
import glob
import json
import os
import re
import subprocess
import termios
import threading
import time

SHARE = os.environ.get('PANELESS_CPL2_SHARE', '/usr/share/paneless/cpl2')
STORE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'tapi.json')
MODEMS = '/etc/paneless/modems.json'                               # the modems set up here; written by the administrator's helper only
WAITING = ('*70,', '70#,', '1170,')                              # HKLM\...\Telephony\Locations: DisableCallWaiting0 to 2

Country = collections.namedtuple('Country', 'name id code same far abroad')
Dialed = collections.namedtuple('Dialed', 'dial shown')          # what the modem gets; the same for people, without the PIN
_countries = []


def countries():
    if not _countries:
        try:
            with open(os.path.join(SHARE, 'countries.tsv'), encoding='utf-8') as f:
                for line in f:
                    c = line.rstrip('\n').split('\t')
                    if not line.startswith('#') and len(c) == 6:
                        _countries.append(Country(c[0], int(c[1]), c[2], c[3], c[4], c[5]))
        except OSError:
            pass
        if not _countries:
            _countries.append(Country('United States of America', 1, '1', 'G', '1FG', '011EFG'))
    return _countries


def country(cid):
    return next((c for c in countries() if c.id == cid), None) or next(c for c in countries() if c.id == 1 or c is countries()[-1])


def home_country():
    """the country of the user's language setting"""
    m = re.match(r'[a-z]+_([A-Z]{2})', os.environ.get('LC_TELEPHONE') or os.environ.get('LC_ALL') or os.environ.get('LANG') or '')
    iso = m.group(1) if m else 'US'
    names = {'US': 'United States of America', 'GB': 'United Kingdom', 'KR': 'Korea (South)', 'RU': 'Russia', 'CZ': 'Czech Republic'}
    name = names.get(iso)
    if not name:
        try:
            with open('/usr/share/zoneinfo/iso3166.tab', encoding='utf-8') as f:
                name = next((x.split('\t')[1].strip() for x in f if x.startswith(iso + '\t')), '')
        except OSError:
            name = ''
    return next((c.id for c in countries() if c.name.lower() == (name or '').lower()), 1)


# ------------------------------------------------------------------------------------------------ what is kept
def _cards():
    out = []
    try:
        with open(os.path.join(SHARE, 'cards.tsv'), encoding='utf-8') as f:
            for line in f:
                c = line.rstrip('\n').split('\t')
                if not line.startswith('#') and len(c) == 7:
                    out.append({'id': len(out), 'name': c[0], 'account': '', 'pin': '', 'local': c[1], 'far': c[2], 'abroad': c[3],
                                'local_no': c[4], 'far_no': c[5], 'abroad_no': c[6]})
    except OSError:
        pass
    return out or [{'id': 0, 'name': 'None (Direct Dial)', 'account': '', 'pin': '', 'local': '', 'far': '', 'abroad': '', 'local_no': '',
                    'far_no': '', 'abroad_no': ''}]


def load():
    """{'current': ID of the location, 'locations': [...], 'cards': [...]}; no location until the user has made one"""
    try:
        with open(STORE, encoding='utf-8') as f:
            d = json.load(f)
        d['locations'] = [new_location(**x) for x in d['locations']]
        d.setdefault('cards', _cards())
        d.setdefault('current', 0)
        return d
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {'current': 0, 'locations': [], 'cards': _cards()}


def save(d):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + '.new'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(d, f, indent=1)
    os.replace(tmp, STORE)


def new_location(**kw):
    loc = {'id': 0, 'name': '', 'country': 1, 'area': '', 'local': '', 'far': '', 'wait_on': False, 'wait': '', 'tone': True, 'card': 0, 'rules': []}
    loc.update({k: v for k, v in kw.items() if k in loc})
    return loc


def current(d=None):
    d = d or load()
    return next((x for x in d['locations'] if x['id'] == d['current']), d['locations'][0] if d['locations'] else None)


# ------------------------------------------------------------------------------------------------ numbers
def dialable(text, limit=100):
    """the characters of a number that a modem dials; everything else is left out"""
    return re.sub(r'[^0-9A-DTPW*#!@$,]', '', str(text).upper())[:limit]


def digits(text):
    return re.sub(r'\D', '', str(text))


def parse(text):
    """'+1 (425) 555-1212' -> (country code, area code, number); None if it is not written that way"""
    m = re.fullmatch(r'\s*\+\s*(\d{1,4})\s*(?:\((\d{0,8})\))?\s*([0-9 .\-/]{1,30}).*', str(text))
    if not m:
        return None
    cc, area, num = m.group(1), m.group(2), m.group(3).strip()
    if area is None and not re.match(r'\+\s*\d{1,4}[\s(.-]', str(text).strip()):          # +4420...: the longest code there is
        alln = digits(text)
        cc = max((c.code for c in countries() if alln.startswith(c.code)), key=len, default=cc)
        num = alln[len(cc):]
    return cc, area or '', num


def canonical(cc, area, num):
    return '+%s %s%s' % (digits(cc), '(%s) ' % digits(area) if digits(area) else '', str(num).strip())


def rule_for(loc, area, num):
    """the area code rule of the location that applies to this number, the ones with prefixes first"""
    n = digits(num)
    mine = [r for r in loc['rules'] if r.get('area', '') == area]
    return next((r for r in mine if not r.get('all') and any(n.startswith(p) for p in r.get('prefixes', []))), None) or \
        next((r for r in mine if r.get('all')), None)


def _fill(rule, cc, area, num, card=None, access=''):
    dial, shown = [], []
    for ch in rule:
        d = {'E': cc, 'F': area, 'I': area, 'G': num, 'J': access, 'K': card and card['account'], 'H': card and card['pin'], '?': ''}.get(ch, ch) or ''
        if ch == ' ' or not d:
            continue
        dial.append(dialable(d))
        s = '[PIN]' if ch == 'H' else d.strip()
        if ch in 'EFIGJKH' or not shown or shown[-1][1]:
            shown.append([s, ch in 'EFIGJKH'])
        else:
            shown[-1][0] += s                                      # digits of the rule that belong together
    return ''.join(dial), ' '.join(s for s, _n in shown)


def translate(number, loc=None, cards=None, use_card=True):
    """what is dialled from this location.  number: '+1 (425) 555-1212' or (country code, area code, number); anything else is dialled as it
    is typed, as Windows 2000 does it"""
    where = parse(number) if isinstance(number, str) else number
    if loc is None:
        return Dialed(dialable(number if where is None or isinstance(number, str) else ''.join(where)), str(number) if isinstance(number, str) else ' '.join(where))
    pulse = 'T' if loc['tone'] else 'P'
    if where is None:
        n = dialable(number)
        return Dialed(n if n[:1] in ('T', 'P') else pulse + n if n else '', str(number).strip())
    cc, area, num = digits(where[0]), digits(where[1]), where[2]
    c = country(loc['country'])
    card = next((k for k in (cards if cards is not None else load()['cards']) if k['id'] == loc['card'] and k['id']), None) if use_card else None
    kind = 'abroad' if cc != c.code else 'local' if area == loc['area'] else 'far'
    far = kind != 'local'
    rule = None if kind == 'abroad' else rule_for(loc, area, num)
    if rule is not None:                                          # an area code rule decides whether the call is a local one
        text = (rule.get('dial', '') if rule.get('dial_on') else '') + ('F' if rule.get('with_area') else '') + 'G'
        far = area != loc['area'] and bool(rule.get('dial_on')) and rule.get('dial', '').startswith(re.match(r'\d*', c.far).group() or '\0')
        kind = 'far' if far else 'local'
    else:
        text = {'local': c.same, 'far': c.far or 'FG', 'abroad': c.abroad}[kind]
    access = ''
    if card and card.get(kind):
        text, access = card[kind], card.get(kind + '_no', '')
    dial, shown = _fill(text, cc, area, num, card, access)
    before = [loc['wait'].rstrip(',') + ','] if loc['wait_on'] and loc['wait'] else []
    line = loc['far' if far else 'local']
    before += [line] if line else []
    return Dialed(pulse + ''.join(dialable(b) for b in before) + dial, ' '.join([b.rstrip(',') if b is not line else b for b in before] + [shown]).strip())


# ------------------------------------------------------------------------------------------------ calling card steps
def steps(rule):
    """'J,,T0FG' -> [(kind, letters)]: number, account, pin, access, tone, voice, wait, digits"""
    out = []
    for m in re.finditer(r'[EFGI]+|J|K|H|[W$]|@|,+|[^EFGIJKHW$@,]+', rule):
        s = m.group().strip()
        if not s:
            continue
        kind = {'J': 'access', 'K': 'account', 'H': 'pin', 'W': 'tone', '$': 'tone', '@': 'voice', ',': 'wait'}.get(s[0]) or ('number' if s[0] in 'EFGI' else 'digits')
        out.append((kind, s))
    return out


# ------------------------------------------------------------------------------------------------ modems
def _read(path, default=''):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read().strip()
    except OSError:
        return default


def ports():
    """[(COM1, /dev/...)]: counted as in HyperTerminal and Device Manager, the built-in ports by their number, then the USB ones from COM3 on"""
    built = sorted((int(re.sub(r'\D', '', os.path.basename(p)) or 0), os.path.basename(p)) for p in glob.glob('/sys/class/tty/ttyS*')
                   if _read(p + '/type', '0') not in ('', '0'))
    out = [('COM%d' % (n + 1), '/dev/' + t) for n, t in built]
    used, n = {n + 1 for n, _t in built}, 3
    for t in sorted(glob.glob('/dev/ttyUSB*')) + sorted(glob.glob('/dev/ttyACM*')):
        while n in used:
            n += 1
        used.add(n)
        out.append(('COM%d' % n, t))
    return out


def com_name(dev):
    return next((c for c, d in ports() if d == dev), '')


def usb_of(dev):
    """the USB device and interface a port belongs to (paths in /sys)"""
    p = os.path.realpath('/sys/class/tty/%s/device' % os.path.basename(dev))
    iface = ''
    while len(p) > 5:
        if os.path.exists(p + '/bInterfaceNumber'):
            iface = p
        if os.path.exists(p + '/idVendor'):
            return p, iface
        p = os.path.dirname(p)
    return '', ''


def identity(dev):
    """a name of the port that stays when the numbers change: maker, model and serial number of the USB device, or where it is plugged in"""
    usb, iface = usb_of(dev)
    if not usb:
        return os.path.basename(dev)
    serial = _read(usb + '/serial')
    return 'usb:%s:%s:%s:%s' % (_read(usb + '/idVendor'), _read(usb + '/idProduct'), re.sub(r'[^\w.-]', '_', serial) if serial else '@' + os.path.basename(usb),
                                _read(iface + '/bInterfaceNumber', '00'))


DEFAULTS = {'speed': 115200, 'volume': 1, 'dialtone': True, 'init': '', 'classes': None, 'voice': False, 'manual': False, 'idle': 0,
            'timeout': 60, 'flow': 'hard', 'term_before': False, 'term_after': False}


def records():
    try:
        with open(MODEMS, encoding='utf-8') as f:
            d = json.load(f)
        return [dict(DEFAULTS, **m) for m in d['modems'] if isinstance(m, dict) and re.fullmatch(r'[\w:.@-]{1,120}', str(m.get('id', '')))]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def mobile_ports():
    """the ports of the mobile broadband cards; the modem service keeps those for itself"""
    out = []
    try:
        s = subprocess.run(['mmcli', '-L'], capture_output=True, text=True, timeout=5).stdout
        for n in re.findall(r'/Modem/(\d+)', s):
            t = subprocess.run(['mmcli', '-m', n, '-K'], capture_output=True, text=True, timeout=5).stdout
            out += re.findall(r'(tty\w+) \(', t)
    except (OSError, subprocess.SubprocessError):
        pass
    return out


def modems(mobile=None):
    """[{id, name, dev, com, ...}]: the telephone line modems.  A USB modem that says it takes AT commands is there by itself (Plug and Play);
    one behind a serial port or an adapter is there once Add... has found it.  dev is '' while it is unplugged."""
    there = {identity(d): (c, d) for c, d in ports()}
    out = []
    for r in records():
        c, d = there.get(r['id'], ('', ''))
        if not r.get('removed'):
            out.append(dict(r, com=c or r.get('com', ''), dev=d))
    known = {r['id'] for r in records()}
    acm = [(i, x) for i, x in there.items() if os.path.basename(x[1]).startswith('ttyACM') and i not in known]
    if acm:
        mobile = mobile_ports() if mobile is None else mobile
        for i, (c, d) in acm:
            usb, iface = usb_of(d)
            if _read(iface + '/bInterfaceSubClass') == '02' and _read(iface + '/bInterfaceProtocol') in ('01', '02', '03', '04', '05', '06') \
                    and os.path.basename(d) not in mobile:
                name = ' '.join(x for x in (_read(usb + '/manufacturer'), _read(usb + '/product')) if x) or 'Standard Modem'
                out.append(dict(DEFAULTS, id=i, name=re.sub(r'[^\x20-\x7e]', '', name)[:80], com=c, dev=d, pnp=True))
    return out


def modem(mid):
    return next((m for m in modems() if m['id'] == mid), None)


def waiting(dev):
    """the mark of a Phone Dialer of this user that waits for calls at the port"""
    return os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/run/user/%d' % os.getuid(), 'paneless-dialer-' + os.path.basename(dev))


def release(dev):
    """Phone Dialer waiting for calls lets another program have the port; it waits again a while later"""
    try:
        with open(waiting(dev)) as f:
            pid = int(f.read())
        if pid != os.getpid():
            import signal
            with open('/proc/%d/cmdline' % pid, 'rb') as f:
                if b'paneless-cpl2' not in f.read():
                    return
            os.kill(pid, signal.SIGUSR1)
            end = time.time() + 3
            while os.path.exists(waiting(dev)) and time.time() < end:
                time.sleep(.05)
    except (OSError, ValueError):
        pass


def borrow(dev):
    """Ask the fax service to let go of the port while this program uses it; keep the answer for as long.  None: it does not run."""
    release(dev)
    if not os.path.exists('/run/paneless-fax/' + os.path.basename(dev)):       # it only listens where receiving is turned on
        return None
    try:
        import gi
        gi.require_version('Gio', '2.0')
        from gi.repository import Gio, GLib
        addr = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SYSTEM, None)
        con = Gio.DBusConnection.new_for_address_sync(addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
                                                      | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        con.set_exit_on_close(False)
        ok = con.call_sync('org.paneless.Fax', '/org/paneless/Fax', 'org.paneless.Fax', 'Borrow', GLib.Variant('(s)', (dev,)), None,
                           Gio.DBusCallFlags.NO_AUTO_START, 8000, None).unpack()[0]
        return con if ok else None
    except Exception:                                                # noqa: BLE001: no fax service, no reason to wait
        return None


# ------------------------------------------------------------------------------------------------ the conversation with a modem
RESULTS = ('OK', 'ERROR', 'BUSY', 'NO CARRIER', 'NO DIALTONE', 'NO DIAL TONE', 'NO ANSWER', 'CONNECT', 'DELAYED', 'BLACKLISTED', 'VOICE', '+FCERROR')
SAID = {'BUSY': 'busy', 'NO CARRIER': 'nocarrier', 'NO DIALTONE': 'nodialtone', 'NO DIAL TONE': 'nodialtone', 'NO ANSWER': 'noanswer', 'ERROR': 'error',
        'DELAYED': 'delayed', 'BLACKLISTED': 'blacklisted', 'OK': 'ok', 'CONNECT': 'connect', 'VOICE': 'ok'}
SPEEDS = {n: getattr(termios, 'B%d' % n) for n in (300, 1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600) if hasattr(termios, 'B%d' % n)}


class NoModem(Exception):
    pass


class Line:
    """a modem on its port.  Made and used in a thread of its own; stop() may be called from any."""

    def __init__(self, dev, speed=115200, log=None, flow='hard', own=False):
        if not re.fullmatch(r'/dev/[\w./-]+', dev):
            raise NoModem(dev)
        self.log, self.stopped, self.rest = log, threading.Event(), b''
        self.lent = None if own else borrow(dev)                   # own: the Fax Service itself, which has nobody to ask
        try:
            self.fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as e:
            raise NoModem(os.strerror(e.errno)) from e
        try:
            import fcntl
            fcntl.ioctl(self.fd, termios.TIOCEXCL)                 # one program at a time, as in Windows
            a = termios.tcgetattr(self.fd)
            b = SPEEDS.get(speed, termios.B115200)
            a[1], a[3] = 0, 0
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL | termios.HUPCL | (termios.CRTSCTS if flow == 'hard' else 0)
            a[0] = termios.IXON | termios.IXOFF if flow == 'soft' else 0
            a[4] = a[5] = b
            a[6][termios.VMIN], a[6][termios.VTIME] = 0, 0
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            termios.tcflush(self.fd, termios.TCIOFLUSH)
        except (OSError, termios.error) as e:
            self.close()
            raise NoModem(str(e)) from e

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                termios.tcflush(fd, termios.TCIOFLUSH)             # else close() waits for a modem that is not there
            except (OSError, termios.error):
                pass
            os.close(fd)
        self.lent = None

    def detach(self):
        """hand the open port over; the caller closes it"""
        fd, self.fd = self.fd, None
        return fd

    def stop(self):
        self.stopped.set()

    def write(self, data):
        end = time.time() + 5
        while data and time.time() < end:
            try:
                data = data[os.write(self.fd, data):]
            except BlockingIOError:
                time.sleep(.02)
            except OSError as e:
                raise NoModem(str(e)) from e
        if data:
            raise NoModem(os.strerror(errno.ETIMEDOUT))

    def lines(self, timeout):
        """what the modem says, line by line, until the time is up or stop()"""
        import select
        end = time.time() + timeout
        while not self.stopped.is_set():
            m = re.search(rb'[\r\n]+', self.rest)
            if m:
                line, self.rest = self.rest[:m.start()], self.rest[m.end():]
                line = line.decode('latin-1').strip()
                if line:
                    if self.log:
                        self.log('<', line)
                    yield line
                continue
            left = end - time.time()
            if left <= 0:
                return
            if select.select([self.fd], [], [], min(left, .2))[0]:
                try:
                    d = os.read(self.fd, 4096)
                except BlockingIOError:
                    continue
                except OSError as e:
                    raise NoModem(str(e)) from e
                if not d:
                    raise NoModem('gone')
                self.rest = (self.rest + d)[-20000:]

    def command(self, text, timeout=3):
        """(result, [other lines]); result '' when the modem does not answer"""
        if self.log:
            self.log('>', re.sub(r'(?i)^(ATD).*', r'\1...', text))
        self.write(text.encode('ascii', 'ignore') + b'\r')
        out = []
        for line in self.lines(timeout):
            if line == text:                                       # its echo
                continue
            r = next((r for r in RESULTS if line == r or r == 'CONNECT' and line.startswith(r)), None)
            if r:
                self.said = line
                return r, out
            out.append(line)
        return '', out

    def setup(self, m):
        """what a call needs; False when nobody answers"""
        for _ in range(3):
            if self.command('ATE0Q0V1', 1.5)[0] == 'OK':
                break
            if self.stopped.is_set():
                return False
        else:                                                     # a program that ended in the middle of a call left it on the line
            self.hangup()
            if self.command('ATE0Q0V1', 1.5)[0] != 'OK':
                return False
        self.command('AT+FCLASS=0')                               # a fax before this call may have left it in fax mode; ERROR from a modem without
        self.command('ATX%d' % (4 if m.get('dialtone', True) else 3))
        v = max(0, min(3, int(m.get('volume', 1))))
        self.command('ATM%dL%d' % (1 if v else 0, v))
        init = clean_init(m.get('init', ''))
        if init:
            self.command('AT' + init)
        return True

    def dial(self, number, timeout=60, voice=False):
        """one of SAID's words, '' for no answer from the modem in time, 'stopped' after stop().  voice: the modem dials for a telephone at the same line"""
        n = dialable(number)
        if not digits(n):
            return 'error'
        r = self.command('ATD' + n + (';' if voice else ''), timeout)[0]
        if self.stopped.is_set():
            self.stopped.clear()
            self.write(b'\r')                                     # any character ends the dialling
            self.command('ATH')
            return 'stopped'
        return SAID.get(r, '')

    def hangup(self):
        try:
            if self.command('ATH', 2)[0] != 'OK':
                time.sleep(1.1)
                self.write(b'+++')
                time.sleep(1.1)
                self.command('ATH', 3)
        except NoModem:
            pass


def clean_init(text):
    """extra initialization commands: only words that set something; nothing at all when one of them would dial (D) or answer (A, S0)"""
    t = re.sub(r"^AT", "", str(text).replace(" ", "").upper())[:120]
    words = r"(?:&[A-Z]\d*|[%\\*-][A-CE-Z]\d*|[BCEFLMNQVWXY]\d*|S0=0|S0*[1-9]\d{0,2}=\d{1,3}|\+(?!VT|FCLASS)[A-Z]{1,8}(?:=[\dV,.]{1,30})?(?:;|$))*"
    return t if re.fullmatch(words, t) else ""


def probe(dev, speed=115200):
    """{'name', 'classes', 'voice', 'answers'} of the modem on this port, None when there is none"""
    line = Line(dev, speed)
    try:
        if not any(line.command(c, 1)[0] == 'OK' for c in ('AT', 'ATE0Q0V1', 'AT')):
            return None
        line.command('ATE0Q0V1')
        first = lambda c: next((x for x in line.command(c, 2)[1]), '')  # noqa: E731
        asked = [(c, line.command(c, 2)) for c in ('ATI0', 'ATI1', 'ATI2', 'ATI3', 'ATI4', 'ATI5', 'ATI6', 'ATI7', 'AT+GMM', 'AT+FCLASS=?')]
        what = {c: ' '.join(o).strip() for c, (_r, o) in asked}
        name = next((what[c] for c in ('AT+GMM', 'ATI3', 'ATI6', 'ATI4') if re.search(r'[A-Za-z]{3}', what[c]) and what[c] != 'ERROR'), '')
        cl = re.findall(r'\d(?:\.\d)?', what['AT+FCLASS=?'])
        speeds = first('AT+GCAP')
        return {'name': re.sub(r'[^\x20-\x7e]', '', name)[:80] or 'Standard Modem', 'classes': [c for c in cl if c in ('1', '2', '2.0', '2.1')],
                'voice': '8' in cl, 'answers': [(c, r, ' '.join(o)) for c, (r, o) in asked] + [('AT+GCAP', '', speeds)]}
    finally:
        line.close()


def open_line(m):
    """the Line of a modem of modems(), with the log its Diagnostics page asks for (telephone numbers are left out of it)"""
    log = None
    if m['id'] in load().get('logs', []):
        d = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'paneless')
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, 'ModemLog_%s.txt' % re.sub(r'[^\w .-]', '_', m['name'])[:60])

        def log(way, text):
            with open(path, 'a', encoding='utf-8') as f:
                f.write('%s - %s: %s\r\n' % (time.strftime('%m-%d-%Y %H:%M:%S'), 'Send' if way == '>' else 'Recv', text))
    if not m.get('dev'):
        raise NoModem('gone')
    return Line(m['dev'], m['speed'], log, m.get('flow', 'hard'))
