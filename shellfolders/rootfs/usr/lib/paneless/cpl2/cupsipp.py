"""Read-only questions to CUPS over its local socket (IPP). No GTK.

python-cups does not send who is asking, so CUPS hides the names and owners of all documents from it. This asks as the
logged-on user ("PeerCred": the kernel tells CUPS who holds the other end of the socket, no password is involved) and gets
exactly what CUPS lets that user see. The one change made here is set_job: no command line tool can keep a document's own hours.
"""
import http.client
import pwd
import os
import socket
import struct
from urllib.parse import quote

SOCKET = '/run/cups/cups.sock'
GET_JOBS, GET_PRINTER, GET_JOB, SET_JOB = 0x000A, 0x000B, 0x0009, 0x0014
NOT_FOUND = 0x0406


class Unreachable(Exception):
    """CUPS does not answer"""


class IppError(Exception):
    def __init__(self, status):
        super().__init__('IPP status 0x%04x' % status)
        self.status = status


class _Conn(http.client.HTTPConnection):
    def __init__(self, timeout):
        super().__init__('localhost', timeout=timeout)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCKET)


def _attr(tag, name, value):
    n = name.encode()
    v = struct.pack('>i', value) if isinstance(value, int) else value.encode()
    return struct.pack('>BH', tag, len(n)) + n + struct.pack('>H', len(v)) + v


def _value(tag, v):
    if tag in (0x21, 0x23) and len(v) == 4:                 # integer, enum
        return struct.unpack('>i', v)[0]
    if tag == 0x22:                                         # boolean
        return v != b'\0'
    if 0x10 <= tag < 0x20:                                  # no-value, unknown
        return None
    if tag in (0x35, 0x36) and len(v) >= 2:                 # text or name with a language in front
        n = struct.unpack_from('>H', v)[0]
        return v[4 + n:].decode('utf-8', 'replace')
    if tag >= 0x40:
        return v.decode('utf-8', 'replace')
    return v


def _parse(b):
    """-> (status, [(group tag, {name: [values]})])"""
    status = struct.unpack_from('>H', b, 2)[0]
    o, groups, last, inside = 8, [], None, []                # inside: collections that are open, [dict, current member]
    while o < len(b):
        tag = b[o]
        o += 1
        if tag == 3:
            break
        if tag < 0x10:
            groups.append((tag, {}))
            last, inside = None, []
            continue
        n = struct.unpack_from('>H', b, o)[0]
        name = b[o + 2:o + 2 + n].decode('utf-8', 'replace')
        o += 2 + n
        n = struct.unpack_from('>H', b, o)[0]
        v = b[o + 2:o + 2 + n]
        o += 2 + n
        if name:
            last = groups[-1][1].setdefault(name, [])
        if last is None:
            continue
        put = last.append if not inside else inside[-1][0].setdefault(inside[-1][1], []).append
        if tag == 0x34:
            inside.append([{}, ''])
            put(inside[-1][0])
        elif tag == 0x37:
            inside and inside.pop()
        elif tag == 0x4A and inside:
            inside[-1][1] = v.decode('utf-8', 'replace')
        else:
            put(_value(tag, v))
    return status, groups


def request(op, target, attrs, group, timeout=8):
    """one question -> [{name: [values]}] of the answer's groups of that kind"""
    user = pwd.getpwuid(os.getuid()).pw_name
    body = struct.pack('>BBHI', 2, 0, op, 1) + b'\1' + _attr(0x47, 'attributes-charset', 'utf-8') + \
        _attr(0x48, 'attributes-natural-language', 'en') + target + _attr(0x42, 'requesting-user-name', user) + attrs + b'\3'
    c = _Conn(timeout)
    try:
        c.request('POST', '/', body, {'Content-Type': 'application/ipp', 'Authorization': 'PeerCred ' + user})
        r = c.getresponse()
        data = r.read()
        if r.status != 200 or len(data) < 8:
            raise Unreachable('HTTP %d' % r.status)
    except (OSError, http.client.HTTPException) as e:
        raise Unreachable(str(e))
    finally:
        c.close()
    try:
        status, groups = _parse(data)
    except (struct.error, IndexError) as e:
        raise Unreachable('bad answer: %s' % e)
    if status > 0xFF:
        raise IppError(status)
    return [g for t, g in groups if t == group]


def _wanted(names):
    return b''.join(_attr(0x44, 'requested-attributes' if k == 0 else '', n) for k, n in enumerate(names))


def _printer_uri(queue):
    return _attr(0x45, 'printer-uri', 'ipp://localhost/printers/' + quote(queue))


def printer(queue, names=('printer-state', 'printer-state-reasons', 'printer-state-message', 'device-uri', 'printer-is-shared')):
    g = request(GET_PRINTER, _printer_uri(queue), _wanted(names), 4)
    return g[0] if g else {}


JOB = ('job-id', 'job-name', 'job-state', 'job-state-reasons', 'job-originating-user-name', 'job-k-octets', 'job-k-octets-processed',
       'job-impressions', 'job-impressions-completed', 'job-media-sheets-completed', 'time-at-creation', 'job-priority', 'job-hold-until',
       'document-format', 'job-printer-state-message', 'paneless-only', 'paneless-wait')


def jobs(queue):
    """documents that are not finished, oldest first"""
    g = request(GET_JOBS, _printer_uri(queue), _attr(0x44, 'which-jobs', 'not-completed') + _wanted(JOB), 2)
    return sorted((j for j in g if j.get('job-id')), key=lambda j: j['job-id'][0])


def set_job(job, **values):
    """a document's own attributes; CUPS lets its owner and the administrators do it"""
    target = _attr(0x45, 'printer-uri', 'ipp://localhost/') + _attr(0x21, 'job-id', job)
    request(SET_JOB, target, b'\2' + b''.join(_attr(0x42, k, v) for k, v in values.items()), 2)


def _get(path, timeout, **headers):
    """a file CUPS serves; None when it refuses or does not answer"""
    c = _Conn(timeout)
    try:
        c.request('GET', path, headers=headers)
        r = c.getresponse()
        data = r.read(4 << 20)
        return data.decode('latin-1') if r.status == 200 else None
    except (OSError, http.client.HTTPException):
        return None
    finally:
        c.close()


def ppd(queue, timeout=8):
    """the printer's driver description (PPD), which CUPS hands out to everybody; '' when it has none"""
    return _get('/printers/%s.ppd' % quote(queue), timeout) or ''


def config(timeout=8):
    """CUPS's settings (cupsd.conf), which it shows to print administrators only; None for others"""
    return _get('/admin/conf/cupsd.conf', timeout, Authorization='PeerCred ' + pwd.getpwuid(os.getuid()).pw_name)
