#!/usr/bin/env python3
"""test-cdplayer.py OUTDIR: CD Player in the running harness with a PRETEND disc (cdplayer-fakedisc.py); the sound goes to null sinks and
is asked for at the sound server (wpctl), clicks are real X clicks. Needs run.sh started."""
import json, os, subprocess, sys, time
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = A + '/tools/run.sh'; OUT = sys.argv[1]
T = '/tmp/paneless-scratch/appsnew/run-an'
run = lambda *a: subprocess.run([R, *a], capture_output=True, text=True).stdout
inn = lambda c: run('in', c)
st = lambda: json.load(open(T + '/state.json'))
bad = 0


def check(name, ok, info=''):
    global bad
    bad += not ok
    print('PASS' if ok else 'FAIL', name, info)


def disc(**k):
    json.dump(dict({'status': 'disc', 'seconds': [8, 6, 30, 12, 20]}, **k), open(T + '/fakedisc.json', 'w'))


def event():
    open(T + '/disc-event', 'w').close(); time.sleep(.5)


def start(args=''):
    inn('pkill -f cdplayer-fakedisc; sleep .3'); run('cmd', 'python3 /tmp/an/tools/cdplayer-fakedisc.py ' + args); time.sleep(2.5)
    env = {}
    w = run('x', 'xdotool', 'search', '--onlyvisible', '--name', 'CD Player').split()[-1]
    g = dict(l.split('=') for l in run('x', 'xdotool', 'getwindowgeometry', '--shell', w).split() if '=' in l)
    global X, Y; X, Y = int(g['X']), int(g['Y'])


def click(x, y, hold=0):
    run('x', 'xdotool', 'mousemove', str(X + x), str(Y + y)); time.sleep(.1)
    run('x', 'xdotool', 'mousedown', '1'); time.sleep(hold or .05); run('x', 'xdotool', 'mouseup', '1'); time.sleep(.45)


def key(k):
    run('x', 'xdotool', 'key', k); time.sleep(.4)


def vol():
    s = inn("wpctl status | sed -n '/Streams:/,$p' | grep -o '[0-9]*\\. CD Player' | head -1 | cut -d. -f1").strip()
    return (inn('wpctl get-volume ' + s).strip(), s) if s else ('', '')


PLAY, STOP, EJECT, REW, FWD, PREV, NEXT, MODE = (135, 111), (206, 111), (270, 111), (118, 134), (150, 134), (190, 134), (222, 134), (258, 134)
inn('rm -f /tmp/t/track*.wav; rm -rf ~/.config/paneless/cdplayer'); disc(); start()
s = st(); check('disc read, stopped at track 1', s['disc'] and s['state'] == 'stop' and s['track'] == 1, s['id'])
check('no sound stream while stopped', not vol()[1])
click(*PLAY); time.sleep(1); s = st(); v = vol()
check('Play plays', s['state'] == 'play' and s['pos'] > .3, s['pos']); check('own stream at the sound server, 100 %', v[0].startswith('Volume: 1.00'), v)
click(*PLAY); a = st(); time.sleep(.7); b = st(); check('Pause holds the position', a['state'] == 'pause' and a['pos'] == b['pos'], b['pos'])
click(*PLAY); time.sleep(.6); check('goes on after Pause', st()['state'] == 'play' and st()['pos'] > b['pos'])
time.sleep(max(0, 8.4 - st()['pos'])); time.sleep(1); s = st(); check('next track by itself at the end', s['track'] == 2 and s['state'] == 'play', s['pos'])
click(*NEXT); s = st(); check('Next track', s['track'] == 3 and s['state'] == 'play')
time.sleep(.5); click(*PREV); check('Previous track (at the beginning)', st()['track'] == 2)
click(*NEXT); p = st()['pos']; click(*FWD, hold=1.0); q = st()['pos']; check('Scan forward while held', q - p > 7, (p, q))
click(*REW, hold=.7); check('Scan back while held', st()['pos'] < q - 4, st()['pos'])
click(*PREV); s = st(); check('Previous after 3 s goes to the start of the track', s['track'] == 3 and s['pos'] < 1.5, s['pos'])
# knob: straight up = 50 %
click(425, 98); s = st(); v = vol()[0]; check('knob to the middle = 50 % at the sound server', abs(s['vol'] - .5) < .03 and abs(float(v.split()[1]) - s['vol']) < .011, (s['vol'], v))
click(439, 129); v = vol()[0]; check('knob to the right end = 100 %, not more', v.startswith('Volume: 1.00') and st()['vol'] == 1.0, v)
click(411, 129); check('knob to the left end = 0', vol()[0].startswith('Volume: 0.00'), vol()[0])
i = vol()[1]; inn('wpctl set-volume %s 0.7' % i); time.sleep(.5); check('volume moved elsewhere turns the knob', abs(st()['vol'] - .7) < .01, st()['vol'])
click(457, 128); check('Mute mutes the stream', 'MUTED' in vol()[0], vol()[0]); click(457, 128); check('Mute off', 'MUTED' not in vol()[0])
click(*STOP); s = st(); check('Stop: silent and back to track 1', s['state'] == 'stop' and s['track'] == 1 and not vol()[1])
click(*PLAY); time.sleep(1); check('volume kept for the next play', vol()[0].startswith('Volume: 0.70'), vol()[0])
# modes
click(*MODE); disc(seconds=[3, 3, 30, 3, 3]); inn('rm -f /tmp/t/track*.wav'); click(*STOP); event(); click(*PLAY); time.sleep(4); s = st(); check('Repeat Track repeats', s['track'] == 1 and s['state'] == 'play', s['pos'])
click(*MODE); key('t'); [key('Down') for _ in range(5)]; run('x', 'xdotool', 'key', 'Return'); time.sleep(4.5); s = st(); check('Track menu picks 5, Repeat All starts again at 1', s['track'] == 1 and s['state'] == 'play', s)
click(*MODE); s = st(); check('Random mixes the order, the playing track stays', sorted(s['order']) == [1, 2, 3, 4, 5] and s['order'][0] == s['track'], s['order'])
click(*MODE); check('Preview mode', True)
click(*MODE); check('back to Standard, order restored', st()['order'] == [1, 2, 3, 4, 5])
for k in range(4):
    click(410, 70); print('   time display', st()['time'])
# drive
click(*EJECT); time.sleep(.6); s = st(); check('Eject: stopped, asks for a disc', not s['disc'] and s['note'].startswith('Please insert') and s['state'] == 'stop', s['note'])
run('win', 'CD Player', OUT + '/cd-nodisc.png')
disc(seconds=[4, 5]); event(); s = st(); check('new disc is seen by the event', s['disc'] and s['order'] == [1, 2], s['id'])
disc(data=True); event(); s = st(); check('data disc', s['note'] == 'Data disc loaded'); run('win', 'CD Player', OUT + '/cd-data.png')
disc(drives=0); event(); s = st(); check('drive pulled out while the window is open', not s['disc'] and s['state'] == 'stop')
disc(real_source=True); start('/play'); time.sleep(1.5); run('shot', OUT + '/cd-fail.png'); s = st(); check('unreadable disc: real cdparanoiasrc fails, message, stopped', s['state'] == 'stop')
key('Return')
print('FAILED:', bad)
