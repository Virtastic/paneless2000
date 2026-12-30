#!/usr/bin/python3 -I
"""f8.py QMP-SOCKET ENTRY [PICTURE]: right after `t.sh NAME start`: opens the boot menu, presses F8 like a person, chooses the ENTRY
(safe, safenet, safecmd, bootlog, vga, lkg, debug; none: only the menu; normal: without F8) and starts it. PICTURE: folder for pictures of the two menus."""
import json, os, socket, sys, time
from PIL import Image
ROWS = {'safe': 0, 'safenet': 1, 'safecmd': 2, 'bootlog': 4, 'vga': 5, 'lkg': 6, 'dsrm': 7, 'debug': 8}
sock, entry, out = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None
for _ in range(100):
    try: s = socket.socket(socket.AF_UNIX); s.connect(sock); break
    except OSError: time.sleep(.05)
f = s.makefile('rw')


def send(ex, **a):
    f.write(json.dumps({'execute': ex, 'arguments': a}) + '\n'); f.flush()
    while True:
        m = json.loads(f.readline())
        if 'event' not in m: return m


def key(k, wait=.25): send('send-key', keys=[{'type': 'qcode', 'data': k}]); time.sleep(wait)


def look(name=None):
    """True if the picture shows a menu of ours: the grey bar on the first row"""
    p = os.path.join(out or '/var/tmp/paneless-update/shots', name or 'f8-look.png')
    send('screendump', filename=p, format='png'); time.sleep(.15)
    with Image.open(p) as i:
        i = i.convert('L'); w, h = i.size
        return any(sum(v == 170 for v in i.crop((0, y, w, y + 1)).tobytes()) > w * .35 for y in range(0, h // 2, 4))


f.readline(); send('qmp_capabilities')
end = time.time() + 60
while time.time() < end and not look():
    for _ in range(3): key('esc', .05)
if time.time() > end: sys.exit('no boot menu')
if entry == 'normal': time.sleep(1); key('ret'); sys.exit(0)
time.sleep(2); key('f8', 2.5)
if entry == 'none': sys.exit(0)
for _ in range(ROWS[entry]): key('down')
if out: look('menu-f8-%s.png' % entry)
key('ret', 6)
if out: look('menu-chosen-%s.png' % entry)
key('ret'); print('started', entry)
