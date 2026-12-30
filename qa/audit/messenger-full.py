"""One user cannot stop the Messenger (review of 2026-12-28). As a normal user, service paneless-messenger running."""
import json, socket, time
P = '/run/paneless-messenger/socket'
def one():
    s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(P); return s
many = []
for i in range(200):
    try: many.append(one())
    except OSError: time.sleep(.05)
    if i % 8 == 7: time.sleep(.1)                 # let it accept them
time.sleep(1)
for s in many: s.close()
time.sleep(1)
try:
    s = one(); s.sendall(b'{"do": "names"}\n'); a = json.loads(s.recv(9999) or b'{}')
except OSError as e:
    a = {'error': str(e)}
print('ok   it still answers after %d silent connections' % len(many) if a.get('answer') == 0 else 'FAIL', a)
s = one(); t = time.monotonic()
try:
    while time.monotonic() - t < 12: s.sendall(b' '); time.sleep(1)
except OSError: pass
print('ok   a slow line is cut off' if time.monotonic() - t < 9 else 'FAIL slow line', round(time.monotonic() - t, 1))
