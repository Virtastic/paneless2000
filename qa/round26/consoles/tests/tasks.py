#!/usr/bin/python3
"""Scheduled Tasks without a logon: crontab lines and missed runs. Run as a user in a test machine; the crontab is put back."""
import datetime as dt, subprocess, sys, time
sys.path[:0] = ['/usr/lib/paneless']
import schedtasks as st
sh = lambda *a, i=None: subprocess.run(a, input=i, capture_output=True, text=True).stdout
before = sh('crontab', '-l')
sh('crontab', '-', i='# mine\n5 4 * * * echo own line %\n')
T = lambda **k: dict(st.DEFAULTS, made=1, **k)
L = lambda s: [l.split(' /usr/bin')[0] for l in st.cron_lines('paneless-task-x', s)]
assert L(T(away=False)) == [] and L(T(away=True, enabled=False)) == []
assert L(T(away=True, time='09:05')) == ['5 9 * * *']
assert L(T(away=True, kind='startup')) == ['@reboot']
assert L(T(away=True, kind='logon')) == [] and L(T(away=True, kind='idle')) == []
assert L(T(away=True, time='23:30', repeat=20, span=60)) == ['30,50 23 * * *', '10 0 * * *'] or L(T(away=True, time='23:30', repeat=20, span=60)) == ['10 0 * * *', '30,50 23 * * *']
assert L(T(away=True, time='00:00', repeat=15, span=1440)) == ['0,15,30,45 * * * *']
s = T(away=True, name='Cron test', run='/usr/bin/true')
unit, err = st.save(s); assert not err, err
t = sh('crontab', '-l'); assert t.startswith('# mine\n5 4 * * * echo own line %\n') and unit in t
st.save(dict(s, enabled=False), unit); assert unit not in sh('crontab', '-l')
st.save(s, unit); assert not st.delete(next(x for x in st.own_tasks() if x.unit == unit))
assert sh('crontab', '-l') == '# mine\n5 4 * * * echo own line %\n'
now = dt.datetime(2026, 12, 29, 12)
d = lambda *a: dt.datetime(*a).timestamp()
s = T(time='09:00', start='2026-12-01'); s['made'] = d(2026, 12, 20)
assert st.missed(s, {'last': d(2026, 12, 28, 9, 0, 2)}, now) == dt.datetime(2026, 12, 29, 9)
assert st.missed(s, {'last': d(2026, 12, 29, 9, 0, 1)}, now) is None
assert st.missed(s, {'last': d(2026, 12, 28, 9), 'checked': d(2026, 12, 29, 9, 1)}, now) is None
assert st.missed(T(kind='logon'), {'last': 5}, now) is None
sh('crontab', '-', i=before) if before else sh('crontab', '-r')
print('ok')
