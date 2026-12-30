#!/usr/bin/env python3
"""test-narrator.py OUTDIR: Narrator in the running harness, reading narrator-target.py. What was said is taken from its own log
(PANELESS_NARRATOR_LOG) and, for the voice settings, from speech-dispatcher; the sound goes to a null sink."""
import os, subprocess, sys, time
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = A + '/tools/run.sh'; OUT = sys.argv[1]
T = '/tmp/paneless-scratch/appsnew/run-an'
run = lambda *a: subprocess.run([R, *a], capture_output=True, text=True).stdout
inn = lambda c: run('in', c)
said = lambda: open(T + '/said.log').read().split('\n')[:-1] if os.path.exists(T + '/said.log') else []
bad = 0


def check(name, ok, info=''):
    global bad
    bad += not ok
    print('PASS' if ok else 'FAIL', name, info, flush=True)


def key(*k, t=.7):
    n = len(said())
    for x in k:
        run('x', 'xdotool', 'key', x); time.sleep(t)
    return said()[n:]


def titles():
    ids = run('x', 'xdotool', 'search', '--onlyvisible', '--name', '.').split()
    return [x for x in (run('x', 'xdotool', 'getwindowname', i).strip() for i in ids) if x]


def raise_(t):
    n = len(said()); run('x', 'xdotool', 'search', '--onlyvisible', '--name', '^%s$' % t, 'windowactivate'); time.sleep(1); return said()[n:]


run('cmd', 'LC_ALL=C PANELESS_NARRATOR_LOG=/tmp/t/said.log narrator'); time.sleep(4)
run('shot', OUT + '/nr-notice.png')
check('first start: the notice', 'Microsoft Narrator' in titles(), titles())
key('Return'); run('win', 'Narrator', OUT + '/nr.png')
s = inn("wpctl status | sed -n '/Streams:/,$p' | grep speech")
check('the voice is a stream at the sound server', 'speech' in s.lower() or 'espeak' in s.lower(), ' '.join(s.split())[:200])
n = len(said()); run('cmd', 'env -u NO_AT_BRIDGE python3 /tmp/an/tools/narrator-target.py'); time.sleep(3)
new = said()[n:]; check('a new window is announced', any('Target window' in x for x in new), new)
new = key('Tab'); check('moving with Tab reads the item', new and ('Loud' in new[-1] or 'Name' in new[-1]), new)
seen = new + key('Tab', 'Tab', 'Tab', 'Tab', 'Tab')
check('check box with its state', any('Loud, check box, unchecked' in x for x in seen), seen); check('field with its label and text', any('Name:, editable text, contains Ada' in x for x in seen))
check('password field without its contents', any(x.startswith('Secret:, password') and 'contains' not in x for x in seen))
key('alt+n'); new = key('z'); check('typed characters', 'z' in new, new)
key('alt+s'); new = key('q', 'w'); check('nothing typed in a password field is said', not any('q' in x or 'w' in x for x in new), new)
for _ in range(8):
    new = key('Tab')
    if new and 'Loud' in new[-1]: break
new = key('space'); check('ticking it says checked', 'checked' in new, new)
new = key('alt+f', 'Down'); check('menus are read', any('Apple, menu item' in x for x in new), new); key('Escape', 'Escape')
new = key('ctrl+shift+space', t=1.5); check('Ctrl+Shift+Space reads the window', any('Please choose' in x and 'Go, button' in x for x in new), new)
key('alt+n'); new = key('ctrl+shift+Return', t=1); check('Ctrl+Shift+Enter reads the item', any('Name:' in x for x in new), new)
raise_('Narrator'); key('alt+m'); raise_('Target window'); key('alt+n', t=1)
g = dict(l.split('=') for l in run('x', 'xdotool', 'getwindowgeometry', '--shell', run('x', 'xdotool', 'search', '--name', '^Target window$').split()[-1]).split() if '=' in l)
m = dict(l.split('=') for l in run('x', 'xdotool', 'getmouselocation', '--shell').split() if '=' in l)
check('mouse pointer moved to the item', int(g['X']) < int(m['X']) < int(g['X']) + int(g['WIDTH']) and int(g['Y']) < int(m['Y']) < int(g['Y']) + int(g['HEIGHT']), (g, m))
raise_('Narrator'); key('alt+r'); raise_('Target window'); key('alt+n'); new = key('k'); check('Read typed characters off', 'k' not in new, new)
raise_('Narrator'); key('alt+a'); raise_('Target window'); new = key('Tab', 'Tab'); check('Announce events off', new == [], new)
raise_('Narrator'); key('alt+a', 'alt+r'); key('alt+v', t=2); run('shot', OUT + '/nr-voice.png'); check('Voice Settings', 'Voice Settings' in titles())
key('alt+s'); key('Up'); key('Return'); s = open(T + '/home/.config/paneless/narrator/narrator.json').read()
check('voice settings kept', '"speed": 6' in s, s.split())
key('alt+x', t=1); run('shot', OUT + '/nr-exit.png'); check('asks before it ends', 'Exit Narrator' in titles(), titles()); key('Return', t=1)
check('ended', not inn('pgrep -f local/bin/narrator').strip())
run('cmd', 'LC_ALL=C PANELESS_NARRATOR_LOG=/tmp/t/said2.log narrator'); time.sleep(3)
before = inn('pgrep -fc bin/narrator').strip(); run('cmd', 'narrator'); time.sleep(2.5); after = inn('pgrep -fc bin/narrator').strip()
check('a second start ends by itself', before == after, (before, after))
st = "gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus --method org.freedesktop.DBus.Properties.Get org.a11y.Status IsEnabled"
on = inn(st).strip(); inn('pkill -TERM -f bin/narrator'); time.sleep(1.5)
check('Stop from outside ends it, accessibility switch put back', 'true' in on and 'false' in inn(st) and inn('pgrep -fc bin/narrator').strip() == '0', (on, inn(st).strip(), inn('pgrep -af bin/narrator').strip()))
err = [l for l in run('log').split('\n') if 'Traceback' in l or 'Error:' in l]
check('no Python errors', not err, err[-3:])
print('FAILED:', bad)
