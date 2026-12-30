#!/usr/bin/python3
"""Runs in the harness after audio-test.sh: Media Player with one short file per format; a 1000 Hz tone must reach the (null) speaker."""
import array, os; os.environ["PATH"] = "/tmp/t/bin:" + os.environ["PATH"]
import signal, subprocess, sys, time
os.environ.pop('PULSE_SERVER', None)
sys.path.insert(0, '/usr/lib/paneless-accessories')
try: os.kill(int(open('/tmp/t/tone.pid').read()), signal.SIGTERM)
except (OSError, ValueError): pass
from w2k import mplayer2 as mp
from w2k.common import Gtk
said = []; mp.message = lambda w, ti, tx, *a: (said.append(tx.replace('\n', ' ')), 'OK')[1]
def spin(s=.05):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
m = mp.MediaPlayer(); spin(.3)
def hears(sec):
    p = subprocess.Popen(['pw-record', '-P', '{ stream.capture.sink=true }', '--target', 'nullspk', '--rate', '48000', '--channels', '1', '--format', 's16', '--raw', '/tmp/t/hear.raw'], stderr=subprocess.DEVNULL)
    spin(sec); p.send_signal(signal.SIGINT); p.wait(); a = array.array('h'); d = open('/tmp/t/hear.raw', 'rb').read(); a.frombytes(d[:len(d) // 2 * 2])
    a = a[len(a) // 3:]
    return (max(map(abs, a), default=0), round(sum((x < 0) != (y < 0) for x, y in zip(a, a[1:])) / 2 / max(1, len(a)) * 48000))
names = sys.argv[1:] or sorted(os.listdir('/tmp/t/media'))
for f in names:
    said.clear(); m.load(mp.to_uri('/tmp/t/media/' + f)); spin(.4); lv, hz = hears(1.6); m.poll(); pos = m.position / 1e9; st, dur, vid = m.state, m.duration / 1e9, m.has_video
    if st == 'playing': m.pause(); spin(.15); m.poll(); a = m.position; spin(.3); m.poll(); pz = a == m.position; m.play(); m.seek_abs(int(3e9)); spin(2.2); end = m.state + (' clip %d of %d' % (m.clip + 1, len(m.clips)) if len(m.clips) > 1 else '')
    else: pz = end = '-'
    print('%-10s %-8s at %.1f of %.1f s picture %-5s speaker level %5d %5d Hz pause %s end %s %s' % (f, st, pos, dur, vid, lv, hz, pz, end, said or ''))
