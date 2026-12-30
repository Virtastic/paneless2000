"""The hours of a printer ("Available from ... to ...", Advanced) and of one document ("Only from ... to ...", Schedule). No GTK.

Both are "from-to" in minutes after midnight on this computer's clock; to before from reaches over midnight, no value or from = to is always.

Printer: kept by CUPS as its option paneless-hours. Outside the hours the queue is stopped with CLOSED as the reason, which every CUPS program
shows. (A default of job-hold-until is not enough: programs that send "no-hold" themselves, as GTK's print window does, print past it.)
Document: its attribute paneless-only; while it has to wait, job-hold-until is the time it may start and paneless-wait is "yes". CUPS forgets that time
when it is started again and never tells it to anybody, so the mark is what counts.
/usr/local/libexec/paneless-printhours keeps both true as time goes by."""
import re
import time

CLOSED = 'Outside the hours when this printer is available.'
RANGE = re.compile(r'(\d{1,4})-(\d{1,4})')


def parse(v):
    """'480-1020' -> (480, 1020), None = always"""
    m = RANGE.fullmatch(v if isinstance(v, str) else '')
    r = m and (int(m.group(1)), int(m.group(2)))
    return r if r and max(r) < 1440 and r[0] != r[1] else None


def text(r):
    return '%d-%d' % r if r else '0-0'


def minute(hhmm):
    h, m = hhmm.split(':')
    return int(h) * 60 + int(m)


def hhmm(m):
    return '%02d:%02d' % divmod(m, 60)


def inside(r, now=None):
    if r is None:
        return True
    t = time.localtime(now)
    m = t.tm_hour * 60 + t.tm_min
    return r[0] <= m < r[1] if r[0] < r[1] else m >= r[0] or m < r[1]


def hold(r, now=None):
    """the start of the hours as job-hold-until wants it: HH:MM in UTC"""
    t = time.localtime(now)
    start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, r[0] // 60, r[0] % 60, 0, 0, 0, -1))
    return time.strftime('%H:%M', time.gmtime(start))
