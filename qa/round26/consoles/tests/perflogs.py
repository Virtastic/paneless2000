#!/usr/bin/python3
"""Counter logs go on after a crash: run as a user in a test machine (about 3 minutes: cron looks every minute)."""
import json, os, signal, sys, tempfile, time
sys.path[:0] = ['/usr/local/lib/paneless/admintools']
import perflogd as p
f = tempfile.mkdtemp()
d = p.clean({'name': 'r26 test', 'counters': ['\\Processor(_Total)\\% Processor Time'], 'interval': 2, 'folder': f, 'file': 'r26'})
p.save(d)
assert p.start(d) == ''; time.sleep(5)
assert p.running([d]) == {'r26 test'}
fn = p.state('r26 test')['file']; assert os.path.exists(fn)
os.kill(p.owner('r26 test'), signal.SIGKILL); time.sleep(1)
with open(fn, 'a') as g: g.write('"half a li')
assert not p.running([d]); t = time.time()
while not p.owner('r26 test') and time.time() - t < 65: time.sleep(1)
time.sleep(6)
assert p.running([d]); assert p.state('r26 test')['file'] == fn
rows = open(fn, newline='').read().split('\r\n'); assert rows[-1] == '' and 'half' not in ''.join(rows) and len(rows) > 5, rows
assert p.stop(d) == '' and not p.running([d]) and p.state('r26 test') is None
time.sleep(62); assert not p.running([d])                                  # stopped: cron does not bring it back
d.update(limit_kb=1, interval=1); p.save(d); assert p.start(d) == ''; t = time.time()
while p.state('r26 test') and time.time() - t < 60: time.sleep(1)
assert p.state('r26 test') is None and os.path.getsize(max((os.path.join(f, x) for x in os.listdir(f)), key=os.path.getmtime)) < 1200
p.delete(d); assert not [x for x in os.listdir(p.STORE) if 'r26' in x]
print('ok')
