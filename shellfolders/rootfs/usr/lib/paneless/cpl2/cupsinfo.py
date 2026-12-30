"""CUPS queues as Windows 2000 printers. No GTK: used by Explorer's Printers folder and by cpl2/printers.py.

Everything goes through the CUPS command line tools, so CUPS does its own authorisation.
PANELESS_PRINTERS_MOCK=a,b fakes the list (the first one is the default); PANELESS_CPL_DRYRUN=1 changes nothing.
"""
import os
import re
import shlex
import shutil
import subprocess
import time

from printhours import CLOSED, inside, parse

OFFLINE = 'Offline'          # reason given to cupsdisable by "Use Printer Offline"
DRY = os.environ.get('PANELESS_CPL_DRYRUN') == '1'
MOCK = os.environ.get('PANELESS_PRINTERS_MOCK')


def _env():
    return dict(os.environ, LC_ALL='C')


def _run(argv, timeout=8):
    if not shutil.which(argv[0]):
        return ''
    try:
        return subprocess.run(argv, capture_output=True, text=True, errors='replace', timeout=timeout,
                              env=_env(), stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def cups_printers():
    """queue names"""
    if MOCK is not None:
        return [p for p in MOCK.split(',') if p]
    return [l.strip() for l in _run(['lpstat', '-e'], 5).splitlines() if l.strip()]


def default_printer():
    if MOCK is not None:
        return (MOCK.split(',') + [''])[0]
    m = re.search(r':\s*(\S+)', _run(['lpstat', '-d'], 5))
    return m.group(1) if m else ''


class Printer:
    def __init__(self, queue):
        self.queue = queue
        self.name = queue.replace('_', ' ')
        self.default = self.paused = self.offline = self.network = self.shared = False
        self.status, self.comment, self.location, self.model = 'Ready', '', '', ''
        self.jobs = 0
        self.uri = ''


def _options(queue):
    out = {}
    try:
        words = shlex.split(_run(['lpoptions', '-p', queue]))
    except ValueError:
        return out
    for w in words:
        k, s, v = w.partition('=')
        out[k] = v
    return out


# printer-state-reasons -> the words of the Win2K Status column
REASONS = (('media-jam', 'Paper Jam'), ('media-empty', 'Out of Paper'), ('media-needed', 'Out of Paper'),
           ('cover-open', 'Door Open'), ('door-open', 'Door Open'), ('toner-empty', 'Toner/Ink Out'),
           ('marker-supply-empty', 'Toner/Ink Out'), ('toner-low', 'Toner/Ink Low'),
           ('marker-supply-low', 'Toner/Ink Low'), ('offline', OFFLINE), ('connecting-to-device', 'Initializing'))


def server_shares():
    """Does CUPS answer other computers at all? Every new queue is marked as shared, which means nothing while it does not."""
    try:
        with open('/etc/cups/cupsd.conf') as f:
            conf = f.read()
    except OSError:
        return False
    at = re.findall(r'^\s*(?:SSL)?(?:Listen|Port)\s+(\S+)', conf, re.M | re.I)
    return any(not re.match(r'/|localhost(:|$)|127\.|\[::1\]', a, re.I) for a in at)


def open_now(q):
    """are these the hours when the printer is available?"""
    import cupsipp
    try:
        return inside(parse((cupsipp.printer(q, ('paneless-hours-default',)).get('paneless-hours-default') or [''])[0]))
    except (cupsipp.IppError, cupsipp.Unreachable):
        return True


def printers():
    """[Printer], sorted by name"""
    if MOCK is not None:
        res = []
        for k, q in enumerate(cups_printers()):
            p = Printer(q)
            p.default, p.model = k == 0, p.name
            res.append(p)
        return res
    dflt, here = default_printer(), server_shares()
    res = {q: Printer(q) for q in cups_printers()}
    if not res:
        return []
    cur = None
    for line in _run(['lpstat', '-l', '-p']).splitlines():
        m = re.match(r'^printer (\S+) (.*)$', line)
        if m:
            cur = res.get(m.group(1))
            if cur is not None:
                st = m.group(2)
                if 'disabled since' in st:
                    cur.paused, cur.status = True, 'Paused'
                elif 'now printing' in st:
                    cur.status = 'Printing'
            continue
        if cur is None:
            continue
        s = line.strip()
        if cur.paused and s == OFFLINE:
            cur.offline, cur.status = True, OFFLINE
        elif cur.paused and s == CLOSED:                    # its hours are over: documents wait, nobody paused it
            cur.paused, cur.status = False, 'Ready'
        elif s.startswith('Description:'):
            cur.comment = s.split(':', 1)[1].strip()
        elif s.startswith('Location:'):
            cur.location = s.split(':', 1)[1].strip()
    for line in _run(['lpstat', '-o']).splitlines():
        q = line.split(' ', 1)[0].rsplit('-', 1)[0]
        if q in res:
            res[q].jobs += 1
    for q, p in res.items():
        o = _options(q)
        p.default = q == dflt
        p.model = o.get('printer-make-and-model', '')
        p.comment = p.comment or o.get('printer-info', '')
        p.location = p.location or o.get('printer-location', '')
        p.shared = here and o.get('printer-is-shared') == 'true'
        p.uri = o.get('device-uri', '')
        p.network = p.uri.split(':', 1)[0] in ('ipp', 'ipps', 'http', 'https', 'smb', 'lpd', 'socket', 'dnssd', 'implicitclass')
        if p.comment.replace('_', ' ') == p.name:     # CUPS repeats the queue name: no comment on Win2K
            p.comment = ''
        if p.status == 'Ready':
            for key, word in REASONS:
                if key in o.get('printer-state-reasons', ''):
                    p.status = word
                    break
    return sorted(res.values(), key=lambda p: p.name.casefold())


# ------------------------------------------------------------------- commands: argv lists, all of them safe to log
def cmd_set_default(q):
    return ['lpoptions', '-d', q]


def cmd_pause(q, on, offline=False):
    if not on and not open_now(q):                       # no longer paused, but it waits for its hours
        return ['cupsdisable', '-r', CLOSED, q]
    return (['cupsdisable'] + (['-r', OFFLINE] if offline else []) if on else ['cupsenable']) + [q]


def cmd_cancel_all(q):
    return ['cancel', '-a', q]


def cmd_delete(q):
    return ['lpadmin', '-x', q]


def cmd_jobs(q):
    return _applet('printqueue', 'printqueue', [q], ['system-config-printer', '--show-jobs', q])


def cmd_server(tab=None):
    return _applet('printserver', 'printserver', [tab] if tab else [], ['system-config-printer'])


def _applet(name, module, args, other):
    """our own window when its program and module are there, else the printer tool"""
    here = os.path.dirname(os.path.abspath(__file__))
    if shutil.which('paneless-cpl2') and os.path.exists(os.path.join(here, module + '.py')):
        return ['paneless-cpl2', name] + args
    return other


def cmd_properties(q, tab=None):
    return _applet('printerprops', 'printerprops', [q] + ([tab] if tab else []), ['system-config-printer', '--configure-printer', q])


def cmd_preferences(q):
    return _applet('printerprefs', 'printerprops', [q], ['system-config-printer', '--configure-printer', q])


def cmd_add():
    return _applet('addprinter', 'addprinter', [], ['system-config-printer'])


def reason_lost(argv):
    """'cupsdisable -r Offline' while a document is being printed: CUPS clears the reason again when it stops that document.
    -> True when the command has to be given once more"""
    if argv[:2] != ['cupsdisable', '-r']:
        return False
    for k in range(8):
        time.sleep(0.4)
        if argv[2] not in [l.strip() for l in _run(['lpstat', '-l', '-p', argv[-1]]).splitlines()]:
            return True
    return False


def do(argv, timeout=30, again=True):
    """Run a changing command. -> '' or the error text (CUPS refuses what the user may not do)."""
    if DRY or MOCK is not None:
        print('cupsinfo: would run', ' '.join(argv), flush=True)
        return ''
    exe = shutil.which(argv[0]) or next((d + argv[0] for d in ('/usr/sbin/', '/sbin/') if os.access(d + argv[0], os.X_OK)), None)
    if exe is None:
        return "'%s' is not installed." % argv[0]
    try:
        r = subprocess.run([exe] + argv[1:], capture_output=True, text=True, errors='replace', timeout=timeout,
                           env=_env(), stdin=subprocess.DEVNULL, start_new_session=True)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    if r.returncode == 0:
        return do(argv, timeout, False) if again and reason_lost(argv) else ''
    err = (r.stderr or r.stdout).strip().splitlines()
    text = re.sub(r'^\S+: ', '', err[-1]) if err else 'The operation could not be completed.'
    return 'Access is denied.' if re.search(r'forbidden|unauthorized|not authorized|denied', text, re.I) else text
