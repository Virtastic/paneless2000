#!/usr/bin/python3
"""Event Viewer's readers and Save: run in a test machine as an administrator's user.  Without a window."""
import csv, os, subprocess, sys, tempfile, time
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
sys.path.insert(0, '/usr/local/lib/paneless/admintools')
import evtfile, snap_events as s
d = tempfile.mkdtemp()
for log in ('sys', 'sec', 'app'):
    t = time.time(); until = time.time()
    a = list(s.Reader(log, until=until)); t1 = time.time() - t
    b = list(s.Reader(log, newest=False, until=until))
    key = lambda e: (e.ts, e.event, e.message)
    assert sorted(map(key, a)) == sorted(map(key, b)), log
    assert [e.ts for e in a] == sorted((e.ts for e in a), reverse=True) or log != 'sec'
    for ext in ('.evt', '.csv', '.txt'):
        f = os.path.join(d, log + ext)
        n = s.save(log, None, f, ext, until)
        assert n == len(a), (n, len(a))
    back = list(s.FileReader(d + '/%s.evt' % log))
    assert [(int(e.ts), e.event, e.message.replace('\0', ' '), e.source, e.type) for e in back] == [(int(e.ts), e.event, e.message, e.source, e.type) for e in reversed(b)], log
    assert sum(1 for _ in csv.reader(open(d + '/%s.csv' % log, newline=''))) == n
    if log != 'sec':
        w = [e for e in s.Reader(log, worst=4, until=until)]
        assert len(w) == sum(e.type in ('Error', 'Warning') for e in a), log
    if a:
        mid = int(a[len(a) // 2].ts)
        assert len(list(s.Reader(log, since=mid, until=until))) == sum(e.ts >= mid for e in a)
        r = s.Reader(log); i = iter(r); next(i); r.stop(); assert not list(i)
    print(log, len(a), 'events, all in %.1f s' % t1, os.path.getsize(d + '/%s.evt' % log), 'bytes')
# a full disk and a damaged journalctl leave the old file as it was
if os.path.isdir('/mnt/small'):
    open('/mnt/small/x.evt', 'w').write('old')
    try:
        s.save('sys', None, '/mnt/small/x.evt', '.evt'); sys.exit('no error on a full disk')
    except OSError as e:
        print('full disk:', e.strerror)
    assert open('/mnt/small/x.evt').read() == 'old' and os.listdir('/mnt/small') == ['x.evt']
fake = tempfile.mkdtemp()
open(fake + '/journalctl', 'w').write('#!/bin/sh\n/usr/bin/journalctl "$@" | head -c 200000\nexit 1\n'); os.chmod(fake + '/journalctl', 0o755)
os.environ['PATH'] = fake + ':' + os.environ['PATH']
try:
    s.save('sys', None, d + '/sys.evt', '.evt'); sys.exit('no error for a broken journal')
except OSError as e:
    print('broken journal:', e)
assert len(evtfile.Log(d + '/sys.evt')) and not [x for x in os.listdir(d) if x.startswith('.~')]
b = bytearray(open(d + '/sec.evt', 'rb').read()); b[len(b) // 2] ^= 1; open(d + '/bad.evt', 'wb').write(b)
n = len(evtfile.Log(d + '/sec.evt'))
assert not evtfile.complete(d + '/bad.evt', n, b'')
print('ok')
