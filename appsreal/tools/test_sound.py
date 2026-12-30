#!/usr/bin/python3
"""Runs in the harness after audio-test.sh: Sound Recorder records the virtual microphone's 440 Hz tone, edits, saves and plays."""
import array, os, shutil, stat, subprocess, sys, time, wave
os.environ.pop('PULSE_SERVER', None)
sys.path.insert(0, '/usr/lib/paneless-accessories')
from w2k import sndrec32 as sr
from w2k.common import Gtk
ok = bad = 0
def t(name, got, want=True):
    global ok, bad
    g = got == want; ok += g; bad += not g
    print('PASS' if g else 'FAIL', name, '' if g else 'got %r want %r' % (got, want))
def spin(s=.05):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
def freq(a, ch, rate):
    m = a[::ch]; m = m[len(m) // 4: len(m) * 3 // 4]
    return round(sum((x < 0) != (y < 0) for x, y in zip(m, m[1:])) / 2 / (len(m) / rate))
D = '/tmp/t/snd'; shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
said = []; answer = ['Yes']
sr.message = lambda w, ti, tx, *a: (said.append(tx), 'OK' if 'deleted' in tx else answer[0])[1]
r = sr.SoundRecorder(); spin(.3)
r.record(); spin(2.5); r.stop(); n = r.length
t('records about 2 s', 1.5 < n / r.snd.rate < 2.7); t('no error message', said, [])
fn = D + '/Mes sons é.wav'; r.file_dialog = lambda *a, **k: fn
t('Save As', r.save()); w = wave.open(fn); a = array.array('h', w.readframes(w.getnframes()))
print('     file:', w.getparams()); f = freq(a, w.getnchannels(), w.getframerate()); t('the file holds the 440 Hz tone (%d)' % f, 435 <= f <= 445)
print('     ' + subprocess.run(['file', fn], capture_output=True, text=True).stdout.strip())
r.effect(r.snd.faster); t('Increase Speed halves it', abs(r.length - n // 2) <= 1); r.effect(r.snd.slower); t('Decrease Speed', abs(r.length - n) <= 2)
b4 = max(map(abs, a)); r.revert(); r.effect(r.snd.volume, 1.25); r.save(); w = wave.open(fn); a2 = array.array('h', w.readframes(w.getnframes())); t('Increase Volume by 25%', round(max(map(abs, a2)) / b4, 2), 1.25)
r.pos = 0; r.record(); spin(1); r.stop(); t('recording over the start keeps the length', r.length, n); t('changed', r.dirty)
r.pos = r.length; r.record(); spin(1.2); r.stop(); t('recording at the end makes it longer', r.length > n)
r.save(); k = r.length; r.pos = k // 2; r.delete_after(); t('Delete After', r.length, k // 2); k = r.length
r.pos = 0; r.insert_file(); t('Insert File', r.length > k); r.copy(); spin(.1); k = r.length; r.pos = 0; r.paste_insert(); t('Paste Insert', r.length, 2 * k); r.paste_mix(); 
r.dirty = False; r.load(fn); r.pos = 0; r.play(); spin(1.0); t('plays', (r.mode, r.pos > 0), ('play', True))
sink = subprocess.run("pw-dump | grep -c Stream/Output/Audio", shell=True, capture_output=True, text=True).stdout.strip(); t('playing stream at the sound server', int(sink) >= 2)
e = time.time() + r.length / r.snd.rate + 6; [spin(.2) for _ in range(99) if r.mode == 'play' and time.time() < e]; print('     end after', round(time.time() - e + 6 + 1.0, 1), 's of extra time'); t('stops at the end', (r.mode, r.pos), ('stop', r.length))
os.chmod(fn, 0o444); r.effect(r.snd.reverse); said.clear(); t('read-only file not saved', (r.save(), bool(said), r.dirty), (False, True, True)); print('     says', said)
os.chmod(fn, 0o644); answer[0] = 'Cancel'; t('Cancel keeps it open', r.confirm(), False)
for c, want in (('adpcm.wav', True), ('a.mp3', False), ('broken.avi', False)):
    said.clear(); s = r.read('/tmp/t/media/' + c); t('open %s' % c, s is not None, want); said and print('     says', said)
print(ok, 'passed', bad, 'failed')
