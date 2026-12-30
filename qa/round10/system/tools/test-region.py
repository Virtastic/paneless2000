"""python3 test-region.py ROOTFS-OF-CPL2: the regional formats without a desktop"""
import sys, os, tempfile, time, json
root = sys.argv[1]; sys.path.insert(0, root + '/usr/lib/python3/dist-packages'); sys.dont_write_bytecode = True
import paneless_region as r
r.DATA = root + '/usr/share/paneless/regional.json'; d = tempfile.mkdtemp(); r.OWN = d + '/own.json'; r.ENV = d + '/env'
T = time.struct_time((2026, 12, 4, 16, 5, 7, 4, 338, 0)); bad = 0
def env(l): open(r.ENV, 'w').write('LC_TIME=%s.UTF-8\n' % l); r._now = None
def eq(a, b):
    global bad
    if a != b: bad += 1
    print('ok  ' if a == b else 'BAD ', repr(a), '' if a == b else 'expected ' + repr(b))
env('en_US')
eq(r.stamp(T), '12/4/2026 4:05 PM'); eq(r.full(T), 'Friday, December 04, 2026, 4:05:07 PM'); eq(r.dos_date(T), '12/04/2026'); eq(r.number(1234567), '1,234,567')
eq(r.number(-0.5, 2), '-0.50'); eq(r.strftime_of(r.no_seconds(r.get()['time'])), '%-I:%M %p'); eq(r.clock(T), '4:05:07 PM')
assert {k: v for k, v in r.US.items()} == json.load(open(r.DATA))['0409']
env('nl_NL')
eq(r.stamp(T), '4-12-2026 16:05'); eq(r.full(T), 'vrijdag 4 december 2026, 16:05:07'); eq(r.dos_date(T), '04-12-2026'); eq(r.number(1234567.25, 2), '1.234.567,25'); eq(r.is_12h(), False)
r.save({'sdate': 'yyyy-MM-dd', 'dsep': '-', 'tho': ' ', 'time': 'H.mm', 'grp': '3;0'}); eq(r.stamp(T), '2026-12-04 16.05'); eq(r.dos_date(T), '2026-12-04'); eq(r.number(1234567), '1 234 567')
eq(sorted(json.load(open(r.OWN))), ['locale', 'sdate', 'tho', 'time'])
env('de_DE'); eq(r.stamp(T), '04.12.2026 16:05'); eq(r.long_date(T), 'Freitag, 4. Dezember 2026')
env('hi_IN'); eq(r.number(123456789), '12,34,56,789'); env('sv_SE'); eq(r.long_date(T), 'den 4 december 2026')
env('nb_NO'); print(r.get()['name'], r.stamp(T)); env('he_IL'); print(r.get()['name'], r.stamp(T)); env('ga_IE'); print(r.get()['name'], r.stamp(T))
env('en_GB'); eq(r.stamp(T), '04/12/2026 16:05'); r.save({}); eq(os.path.exists(r.OWN), False); env('en_US'); eq(r.parse_date('1/2/29'), (2029, 1, 2)); eq(r.parse_date('1/2/30'), (1930, 1, 2)); eq(r.parse_date('1/2/79', 2079), (2079, 1, 2)); eq(r.parse_date('1/2/80', 2079), (1980, 1, 2)); eq(r.parse_date('13/1/2000'), None); eq(r.parse_time('4:05 PM'), (16, 5, 0)); eq(r.parse_time('12:00 AM'), (0, 0, 0)); eq(r.parse_time('16:05:09'), (16, 5, 9)); eq(r.parse_time('25:00'), None); print('BAD', bad); sys.exit(bad > 0)
