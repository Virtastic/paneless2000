"""CUPS administration for the Add Printer wizard and the printer property sheets. No GTK.

Everything goes through the CUPS command line tools. A command first runs as the user. Only when CUPS itself asks for
authorisation is the same command started again through pkexec, so polkit shows the password box (pkginstall/'s
"Run As" agent) and nothing here ever sees a password. An address that contains a password is refused: it would be
readable in the process list and in printers.conf.
"""
import os
import re
import socket
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit

import paneless_region as region
import cupsinfo
import cupsipp
from cupsinfo import DRY, _run

BANNERS = '/usr/share/cups/banners'
REFUSED = re.compile(r'forbidden|unauthori[sz]ed|not authori[sz]ed|denied|password', re.I)
SECRET = re.compile(r'^[A-Za-z][A-Za-z0-9+.-]*:/*[^/@\s]*:[^/@\s]*@')
DENIED = 'Access is denied.'


class Refused(Exception):
    pass


def has_password(uri):
    return bool(SECRET.match(uri))


def _exe(name):
    """only from the system's directories: the same path may be started as root"""
    return next((d + name for d in ('/usr/sbin/', '/usr/bin/') if os.access(d + name, os.X_OK)), None)


def _call(argv, timeout, text=None):
    env = dict(os.environ, LC_ALL='C')
    try:
        # no terminal: lpadmin must not wait for a password there
        return subprocess.run(argv, capture_output=True, text=True, errors='replace', timeout=timeout, env=env,
                              start_new_session=True, **({'stdin': subprocess.DEVNULL} if text is None else {'input': text}))
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(argv, 1, '', 'The operation timed out.')
    except OSError as e:
        return subprocess.CompletedProcess(argv, 1, '', e.strerror or str(e))


def admin(argv, timeout=120, ask=True):
    """-> (output, error text). ask=False never opens the password box."""
    if any(has_password(a) for a in argv):
        return '', 'The address contains a password.'
    exe = _exe(argv[0])
    if exe is None:
        return '', "Windows cannot find '%s'." % argv[0]
    argv = [exe] + list(argv[1:])
    r = _call(argv, timeout)
    if r.returncode and REFUSED.search(r.stderr + r.stdout):
        if not ask or not os.access('/usr/bin/pkexec', os.X_OK):
            return '', DENIED
        r = _call(['/usr/bin/pkexec'] + argv, timeout + 300)          # the user may take a while to type
        if r.returncode in (126, 127):                       # box closed, or the password was wrong
            return '', DENIED
    if r.returncode == 0:
        return r.stdout, ''
    err = (r.stderr or r.stdout).strip().splitlines()
    text = re.sub(r'^(\S*/)?[a-z]+: ', '', err[-1]) if err else 'The operation could not be completed.'
    return '', DENIED if REFUSED.search(text) else text


def change(argv, timeout=120):
    """a changing command -> error text or ''"""
    if DRY or cupsinfo.MOCK is not None:
        print('printadmin: would run', ' '.join(argv), flush=True)
        return ''
    return admin(argv, timeout)[1]


# ------------------------------------------------------------------------------------------ ports
class Port:
    def __init__(self, uri, name, desc, cls='', model='', ident='', info=''):
        self.uri, self.name, self.desc, self.cls = uri, name, desc, cls
        self.model, self.ident, self.info = model, ident, info


def port_name(uri, info=''):
    """Win2K's port name and description for a CUPS device address"""
    scheme, _, rest = uri.partition(':')
    s = urlsplit(uri if '://' in uri else 'x://')
    try:
        host, port = s.hostname or '', s.port
    except ValueError:
        host, port = s.netloc, None
    path = unquote(s.path).strip('/')
    if scheme == 'parallel':
        m = re.search(r'(\d+)$', rest)
        return 'LPT%d:' % (int(m.group(1)) + 1 if m else 1), 'Printer Port'
    if scheme == 'serial':
        m = re.search(r'(\d+)(\?|$)', rest)
        return 'COM%d:' % (int(m.group(1)) + 1 if m else 1), 'Serial Port'
    if scheme == 'usb' or (scheme in ('hp', 'gutenprint53+usb') and rest.startswith('/usb')):
        return 'USB001', 'Virtual printer port for USB'
    if scheme == 'socket':
        return 'IP_' + host + ('' if port in (None, 9100) else ':%d' % port), 'Standard TCP/IP Port'
    if scheme == 'lpd':
        return '%s:%s' % (host, path), 'LPR Port'
    if scheme in ('smb', 'paneless-domain'):
        return '\\\\%s\\%s' % (host, path.replace('/', '\\')), 'Local Port'
    if scheme in ('ipp', 'ipps', 'http', 'https'):
        return '%s://%s%s/%s' % ('https' if scheme.endswith('s') else 'http', host, ':%d' % port if port else '', path), 'Internet Port'
    if scheme == 'dnssd':
        name = unquote(s.netloc).split('._')[0]
        return name or info, 'Network printer'
    if scheme == 'file':
        return 'FILE:', 'Print to File'
    if scheme == 'panelessfax':
        return 'MSFAX:', 'Fax Monitor Port'
    return (info or uri), 'Local Port'


def _number_usb(ports):
    """several USB printers: USB001, USB002 ..."""
    n = 0
    for p in ports:
        if p.name == 'USB001' and p.desc.startswith('Virtual'):
            n += 1
            p.name = 'USB%03d' % n
    return ports


def parse_devices(out):
    """lpinfo -l -v"""
    res, cur = [], None
    for line in out.splitlines():
        m = re.match(r'^Device: uri = (.*)$', line)
        if m:
            cur = {'uri': m.group(1).strip()}
            res.append(cur)
            continue
        m = re.match(r'^\s+(class|info|make-and-model|device-id|location) = ?(.*)$', line)
        if m and cur is not None:
            cur[m.group(1)] = m.group(2).strip()
    ports = []
    for d in res:
        if ':' not in d['uri']:                 # a backend without a device
            continue
        model = d.get('make-and-model', '')
        name, desc = port_name(d['uri'], d.get('info', ''))
        ports.append(Port(d['uri'], name, desc, d.get('class', ''), '' if model.lower() == 'unknown' else model,
                          d.get('device-id', ''), d.get('info', '')))
    return _number_usb(ports)


def devices(timeout=10, ask=True):
    """-> ([Port], error): what the CUPS backends find"""
    out, err = admin(['lpinfo', '--timeout', str(timeout), '-l', '-v'], timeout + 40, ask)
    return parse_devices(out), err


def port_users():
    """{device address: [queue]}"""
    res = {}
    for line in _run(['lpstat', '-v'], 8).splitlines():
        m = re.match(r'^device for (\S+): (\S.*)$', line)
        if m:
            res.setdefault(m.group(2).strip(), []).append(m.group(1))
    return res


def local_ports():
    """parallel and serial ports of this computer that a driver answers for"""
    res = []
    for k in range(3):
        if os.path.exists('/dev/lp%d' % k):
            res.append(Port('parallel:/dev/lp%d' % k, 'LPT%d:' % (k + 1), 'Printer Port', 'direct'))
    return res


def all_ports(found, users):
    """found devices, this computer's own ports and the ports printers already use, once each"""
    ports = {}
    for p in local_ports() + found:
        ports.setdefault(p.uri, p)
    extra = [Port(u, *port_name(u)) for u in users if u not in ports]
    ports.update((p.uri, p) for p in extra)
    rank = {'Printer Port': 0, 'Serial Port': 1, 'Virtual printer port for USB': 2}
    return _number_usb([_renamed(p) for p in sorted(ports.values(), key=lambda p: (rank.get(p.desc, 3), p.name.casefold()))])


def _renamed(p):
    if p.desc.startswith('Virtual'):
        p.name = 'USB001'
    return p


HOST = re.compile(r'^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$|^\[?[0-9A-Fa-f:]+(%[\w.-]+)?\]?$')


def valid_host(h):
    return bool(HOST.match(h)) and len(h) < 254


def _host(h):
    return '[%s]' % h.strip('[]') if ':' in h else h


def tcp_uri(host, port=9100):
    return 'socket://%s:%d' % (_host(host), port)


def lpr_uri(host, queue):
    return 'lpd://%s/%s' % (_host(host), quote(queue, safe='/'))


def typed_uri(s):
    r"""What the user typed as a printer: \\server\printer, http://server/printers/x, or a CUPS address -> (address, error)"""
    s = s.strip()
    if has_password(s):
        return '', 'A password cannot be part of the address, because other users could read it.\n\nType the address without it.'
    m = re.match(r'^\\\\([^\\/]+)\\([^\\/]+)$', s)
    if m:
        return 'smb://%s/%s' % (quote(m.group(1)), quote(m.group(2))), ''
    scheme = s.split(':', 1)[0].lower() if ':' in s else ''
    if scheme in ('http', 'https'):                     # CUPS talks IPP at the same address
        u = urlsplit(s)
        try:
            port = u.port or (443 if scheme == 'https' else 80)
        except ValueError:
            port = None
        if port and u.hostname and valid_host(u.hostname):
            return '%s://%s:%d%s' % ('ipps' if scheme == 'https' else 'ipp', _host(u.hostname), port, u.path or '/'), ''
    elif scheme in ('ipp', 'ipps', 'socket', 'lpd', 'smb', 'dnssd', 'usb', 'hp', 'parallel', 'serial') and not re.search(r'\s', s) \
            and len(s) > len(scheme) + 2:
        return s, ''
    return '', 'Windows cannot connect to the printer. The printer name is invalid.'


# ------------------------------------------------------------------------------------------ drivers
TWO_WORDS = ('Konica Minolta', 'Fuji Xerox', 'IPP Everywhere', 'Raw Queue', 'Texas Instruments', 'QMS-PS', 'Oce ')
ALIAS = {'hewlett-packard': 'HP', 'hp': 'HP', 'epson': 'Epson', 'canon': 'Canon', 'brother': 'Brother', 'xerox': 'Xerox',
         'samsung': 'Samsung', 'lexmark': 'Lexmark', 'ricoh': 'Ricoh', 'kyocera': 'Kyocera', 'oki': 'Oki', 'okidata': 'Okidata',
         'konica minolta': 'Konica Minolta', 'konica': 'Konica', 'minolta': 'Minolta', 'dell': 'Dell', 'zebra': 'Zebra',
         'dymo': 'Dymo', 'apple': 'Apple', 'panasonic': 'Panasonic', 'sharp': 'Sharp', 'toshiba': 'Toshiba', 'nec': 'NEC',
         'ibm': 'IBM', 'infotec': 'Infotec', 'gestetner': 'Gestetner', 'nrg': 'NRG', 'savin': 'Savin', 'lanier': 'Lanier', 'kodak': 'Kodak', 'utax': 'UTAX',
         'okipage': 'Oki'}
SAME = {}                                                   # model id left out of the lists -> the one that stands for it


def split_make(mm, name=''):
    """'HP LaserJet 4000 Series' -> ('HP', 'HP LaserJet 4000 Series'), as in Win2K's two lists; some makers leave their name out
    ('2506ci (KPDL)'): there it is the folder of the description file"""
    if re.match(r'\S*\d', mm):
        m = re.search(r'/openprinting/([^/]+)/', name)
        if m:
            make = ALIAS.get(m.group(1).lower(), m.group(1))
            return make, mm if mm.lower().startswith(make.lower()) else '%s %s' % (make, mm)
    if mm.startswith(('IPP Everywhere', 'Raw Queue', 'Generic')) or mm.startswith('Local '):
        return 'Generic', mm
    for t in TWO_WORDS:
        if mm.lower().startswith(t.lower()):
            return ALIAS.get(t.lower(), t), mm
    make = re.split(r'[\s,]', mm.strip(), maxsplit=1)[0]
    return ALIAS.get(make.lower(), make), mm


def parse_models(out):
    """lpinfo -m -> [(model id, make and model)]"""
    res = []
    for line in out.splitlines():
        name, _, mm = line.partition(' ')
        if name and mm.strip():
            res.append((name, mm.strip()))
    return res


def _natural(s):
    return [(0, int(t), '') if t.isdigit() else (1, 0, t) for t in re.split(r'(\d+)', s.casefold()) if t]


def drivers():
    """-> ({make: [(text, model id)]}, error)"""
    out, err = admin(['lpinfo', '-m'], 120)
    res, seen = {}, {}
    # the same printer comes once for every language and region of its description file: one line each, the English one
    for name, mm in sorted(parse_models(out), key=lambda t: 0 if '/English/' in t[0] or '/en/' in t[0] else 1):
        make, text = split_make(mm, name)
        if (make, text) in seen:
            SAME[name] = seen[make, text]
            continue
        seen[make, text] = name
        res.setdefault(make, []).append((text, name))
    for v in res.values():
        v.sort(key=lambda t: _natural(t[0]))
    return res, err


def best_driver(ident='', model=''):
    """model id CUPS ranks first for a detected device, or ''"""
    for opt, val in (('--device-id', ident), ('--make-and-model', model)):
        if val:
            m = parse_models(admin(['lpinfo', opt, val, '-m'], 60)[0])
            if m:
                return m[0][0]
    return ''


# ------------------------------------------------------------------------------------------ printers
def queue_name(name):
    """CUPS name for a printer name, '' when nothing usable is left"""
    q = re.sub(r'[\x00-\x20\x7f/\\?\'"#]+', '_', name.strip()).strip('_').lstrip('-')
    return q[:127]


def unique_name(name, taken):
    taken = {t.casefold() for t in taken}
    n, base = 1, name
    while queue_name(name).casefold() in taken:
        n += 1
        name = '%s (Copy %d)' % (base, n)
    return name


def _signed_on(uri):
    """True when the print server knows the user from his logon to the domain: nobody has to type a password for a document then"""
    sys.path.append('/usr/local/lib/paneless/domain')
    try:
        import w2kdomain
        tkt = w2kdomain.member() and w2kdomain.is_domain(w2kdomain.me()) and w2kdomain.ticket()
        r = tkt and w2kdomain.samba(['smbclient', '-g', '-L', '//' + (urlsplit(uri).hostname or '')], tkt, 15)
        return bool(r and r.returncode == 0)
    except Exception:
        return False
    finally:
        sys.path.remove('/usr/local/lib/paneless/domain')


def add_printer(name, uri, model, ppd='', location='', comment='', shared=False):
    q = queue_name(name)
    argv = ['lpadmin', '-p', q, '-v', uri, '-D', comment or name, '-L', location,
            '-o', 'printer-is-shared=%s' % ('true' if shared else 'false')]
    if uri.startswith('smb:') and _signed_on(uri):
        argv[4] = 'paneless-domain:' + uri[4:]   # /usr/lib/cups/backend/paneless-domain: with the ticket of whoever CUPS knows to be the sender
        argv += ['-o', 'auth-info-required=negotiate', '-o', 'printer-op-policy=authenticated']
    elif uri.startswith('smb:'):               # CUPS asks for the user name and password when a document needs them
        argv += ['-o', 'auth-info-required=username,password']
    argv += ['-P', ppd] if ppd else ['-m', model]
    return change(argv + ['-E'], 180)


def attributes(q, system=False):
    """printer attributes and option defaults (system=True: without the user's own choices)"""
    return cupsinfo._options(q) if not system else _parse_words(_sys(['lpoptions', '-p', q]))


def _parse_words(text):
    import shlex
    try:
        return dict(w.partition('=')[::2] for w in shlex.split(text))
    except ValueError:
        return {}


def _sys(argv):
    env = dict(os.environ, LC_ALL='C', HOME='/nonexistent', XDG_CONFIG_HOME='/nonexistent')
    try:
        return subprocess.run(argv, capture_output=True, text=True, errors='replace', timeout=20, env=env,
                              stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


class Option:
    def __init__(self, key, text, choices, value):
        self.key, self.text, self.choices, self.value = key, text, choices, value


def parse_options(out):
    """lpoptions -l: Key/Text: choice *default choice"""
    res = {}
    for line in out.splitlines():
        m = re.match(r'^([^/\s:]+)(?:/([^:]*))?: (.*)$', line)
        if not m:
            continue
        words = m.group(3).split()
        value = next((w[1:] for w in words if w.startswith('*')), '')
        choices = [w.lstrip('*') for w in words]
        if choices:
            res[m.group(1)] = Option(m.group(1), (m.group(2) or m.group(1)).strip(), choices, value)
    return res


def options(q, system=False):
    argv = ['lpoptions', '-p', q, '-l']
    return parse_options(_sys(argv) if system else _run(argv, 30))


def set_printer(q, args):
    return change(['lpadmin', '-p', q] + args)


def set_options(q, values, system):
    """values {option: value}: for this user, or as the printer's defaults. PPD options keep their name there, all others
    are called <name>-default."""
    if not values:
        return ''
    args = []
    if not system:
        for k, v in values.items():
            args += ['-o', '%s=%s' % (k, v)]
        return change(['lpoptions', '-p', q] + args)
    ppd = options(q, True)
    for k, v in values.items():
        args += ['-o', '%s=%s' % (k if k in ppd else k + '-default', v)]
    return set_printer(q, args)


def sharing_on():
    """does this computer share printers at all? Its settings say so when CUPS would not without a password"""
    out, err = admin(['cupsctl'], 15, ask=False)
    m = re.search(r'^_share_printers=(\d)', out, re.M)
    return cupsinfo.server_shares() if err or not m else m.group(1) == '1'


def turn_sharing_on(keep=()):
    """keep: the printers the user shares. CUPS marks every queue as shared from the start, so the others, which were shown as "Not shared" until
    now, lose that mark first: they must not appear in the network by this."""
    for qs in port_users().values():
        for q in qs:
            if q not in keep and _parse_words(_sys(['lpoptions', '-p', q])).get('printer-is-shared') == 'true':
                err = set_printer(q, ['-o', 'printer-is-shared=false'])
                if err:
                    return err
    return change(['cupsctl', '--share-printers'])


def set_hours(q):
    """after the hours of a printer were changed: open or closed as they say now -> error text"""
    try:
        at = cupsipp.printer(q)
    except (cupsipp.IppError, cupsipp.Unreachable):
        return ''
    state, mine = (at.get('printer-state') or [3])[0], (at.get('printer-state-message') or [''])[0] == cupsinfo.CLOSED
    if state == 3 and not cupsinfo.open_now(q) or state == 5 and mine and cupsinfo.open_now(q):    # a document that is being printed is finished first
        return change(cupsinfo.cmd_pause(q, False))
    return ''


def set_job(job, **values):
    """-> error text"""
    if DRY or cupsinfo.MOCK is not None:
        print('printadmin: would set', job, values, flush=True)
        return ''
    try:
        cupsipp.set_job(job, **values)
        return ''
    except cupsipp.IppError as e:
        return DENIED if e.status in (0x0401, 0x0402, 0x0403) else 'The document does not exist any more, or it is being printed.'
    except cupsipp.Unreachable as e:
        return DENIED if '40' in str(e) else 'The print spooler service is not running.'


def banners():
    try:
        return sorted(f for f in os.listdir(BANNERS) if not f.startswith('.'))
    except OSError:
        return []


# ------------------------------------------------------------------------------------------ test page
def test_page(q, name, model, port):
    """a page like Win2K's, drawn here; printed as a PDF through lp -> error text"""
    import tempfile
    import time
    import cairo
    fd, path = tempfile.mkstemp(prefix='testpage-', suffix='.pdf')
    os.close(fd)
    try:
        s = cairo.PDFSurface(path, 612, 792)
        cr = cairo.Context(s)
        cr.set_source_rgb(0, 0, 0)

        def line(t, y, size=10, bold=False, x=72):
            cr.select_font_face('Arial', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(size)
            cr.move_to(x, y)
            cr.show_text(t)
        line('Windows 2000', 90, 24, True)
        line('Printer Test Page', 118, 16)
        cr.set_line_width(1)
        cr.move_to(72, 130); cr.line_to(540, 130); cr.stroke()
        line('Congratulations!', 160, 12, True)
        line('If you can read this information, you have correctly installed your %s' % model, 180)
        line('on %s.' % socket.gethostname().split('.')[0].upper(), 194)
        line('The information below describes your printer driver and port settings.', 218)
        y = 246
        for k, v in (('Submitted Time:', '%s %s' % (region.clock(), region.short_date())), ('Computer name:', socket.gethostname().split('.')[0].upper()),
                     ('Printer name:', name), ('Printer model:', model), ('Port name(s):', port), ('Data format:', 'PDF')):
            line(k, y); line(v, y, x=180); y += 16
        for k in range(16):                                    # grey steps and colours show missing inks at a glance
            cr.set_source_rgb(k / 15, k / 15, k / 15); cr.rectangle(72 + 29 * k, y + 20, 29, 24); cr.fill()
        for k, c in enumerate(((0, 1, 1), (1, 0, 1), (1, 1, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))):
            cr.set_source_rgb(*c); cr.rectangle(72 + 78 * k, y + 52, 74, 24); cr.fill()
        cr.set_source_rgb(0, 0, 0)
        line('This is the end of the printer test page.', y + 106)
        s.finish()
        return change(['lp', '-d', q, '-t', 'Test Page', '--', path], 60)
    finally:
        try:
            os.unlink(path)                                    # lp has sent its contents to CUPS by now
        except OSError:
            pass
