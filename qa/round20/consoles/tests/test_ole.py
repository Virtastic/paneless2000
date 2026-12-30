#!/usr/bin/python3
"""Runs in the machine's session: objects in WordPad (packages, sounds): bytes, round trip, refusals."""
import os, shutil, struct, sys, tempfile, time
sys.path[:0] = ['/usr/lib/paneless-accessories', '/usr/lib/paneless-wordpad']
from w2kwordpad import wordpad, rtf, rich, ole
from w2k.common import Gtk
ok = bad = 0
def check(n, c, info=''):
    global ok, bad
    ok, bad = ok + bool(c), bad + (not c); print('PASS' if c else 'FAIL', n, info if not c else '')
def spin(t=.2):
    e = time.time() + t
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
D = tempfile.mkdtemp(prefix='oletest-')
def f(n, b):
    p = os.path.join(D, n); open(p, 'wb').write(b); return p
blob = bytes(range(256)) * 300 + b'}{\\'
o = ole.from_file(f('Größe 1.zip', blob)); g = ole.group(o); r = ole.read(g)
check('package round trip', (r.cls, r.name, r.label, r.data) == ('Package', 'Größe 1.zip', 'Größe 1.zip', blob))
r = ole.read(ole.group(ole.from_file(f('中.txt', b'x')))); check('name outside cp1252', r.name == '中.txt', r.name)
import io, wave
b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b'\1\2' * 900); w.close()
snd = f('ding.wav', b.getvalue()); r = ole.read(ole.group(ole.from_file(snd))); check('sound round trip', r.kind == 'Wave Sound' and r.data == b.getvalue())
for n in ('../../x', 'C:\\a\\..\\b.txt', '.bashrc', '..', 'a\u202etxt.exe', '\0'):
    s = ole.safe_name(n); check('safe name %r' % n, s and '/' not in s and '\\' not in s and not s.startswith('.') and '\u202e' not in s, s)
evil = ole.package('x', 'x', b'1'); evil = evil.replace(b'x\0x\0', b'x\0../../../home/test/evil\0', 1)
p = ole.lay_out(ole.Obj('Package', *ole._unpack(evil))); check('hostile name stays in its folder', os.path.basename(p) == 'evil' and p.startswith('/tmp/paneless-package-') and os.stat(p).st_mode & 0o777 == 0o600, p); shutil.rmtree(os.path.dirname(p))
cmd = struct.pack('<H', 2) + b'x\0x\0' + struct.pack('<HH', 0, 1) + b'calc.exe\0'
check('a command line is not read', ole._unpack(cmd + b'\0' * 20) is None)
for cut in (0, 5, 20, 60, 200): check('damaged data %d' % cut, ole.read(g[:cut] + '}}}') is None or cut == 0)
for n, d, want in (('a.exe', b'MZ', 1), ('a.txt', b'hello', 0), ('a.txt', b'#!/bin/sh\n', 1), ('a.bat', b'dir', 1), ('noext', b'\x7fELF', 1), ('a.desktop', b'[Desktop Entry]', 1),
                   ('a.pdf', b'%PDF-1.4', 0), ('a.zip', b'PK\3\4', 0), ('a.reg', b'REGEDIT4', 1), ('a.TXT.VBS', b'x', 1), ('a.html', b'<html>', 0)):
    check('program? %s %r' % (n, d), bool(ole.is_program(ole.Obj('Package', n, n, d))) == bool(want))
# in a document
said, reply = [], ['No']
wordpad.message = lambda p, t, text, kind='info', buttons=("OK",), default=None: (said.append(text), reply[0] if len(buttons) > 1 else 'OK')[1]
ran = []
class P:
    pid = os.getpid()
    def __init__(self, a, **k): ran.append(a)
    def poll(self): return 0 if done else None
done = False
wordpad.subprocess = type('S', (), {'Popen': P}); wordpad.GLib.child_watch_add = lambda *a: 0
w = wordpad.WordPad(); w.buf.insert_at_cursor('A'); w.insert_file(f('Größe 1.zip', blob)); w.buf.insert_at_cursor('B'); w.insert_file(snd); w.buf.insert_at_cursor('C')
doc = os.path.join(D, 'doc.rtf'); w.path = doc; w.kind = 'rtf'; w.save(); spin()
w2 = wordpad.WordPad(doc); spin()
def at(w, i):
    s = w.buf.get_iter_at_offset(i); e = s.copy(); e.forward_char(); w.buf.select_range(s, e); return w.selected_picture()
check('document has both', ole.read(at(w2, 1).raw).data == blob and ole.read(at(w2, 3).raw).data == b.getvalue())
check('verbs', w2.object_verbs(at(w2, 1))[0] == 'Package' and w2.object_verbs(at(w2, 3))[0] == 'Wave Sound')
at(w2, 1); w2.open_object(); check('opens without a warning', ran and ran[-1][0] == 'xdg-open' and open(ran[-1][1], 'rb').read() == blob and not said, (ran, said))
time.sleep(.05); open(ran[-1][1], 'wb').write(b'changed'); spin(2.2)
check('saved change comes back', ole.read(at(w2, 1).raw).data == b'changed'); w2.save(); w3 = wordpad.WordPad(doc); check('and is in the file', ole.read(at(w3, 1).raw).data == b'changed')
w3.insert_file(f('setup.exe', b'MZ123')); n = len(ran); at(w3, 1); w3.open_object(); check('program: warned, not opened', len(ran) == n and said and 'setup.exe' in said[-1], (said, ran[n:]))
said.clear(); check('missing file', w3.insert_file(D + '/none') is False and said)
print(ok, 'passed', bad, 'failed'); shutil.rmtree(D)
