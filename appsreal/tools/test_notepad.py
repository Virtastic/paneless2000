#!/usr/bin/python3
"""Runs in the harness: drives the real Notepad window from inside its process and checks the files it leaves on disk."""
import importlib.machinery, importlib.util, os, stat, sys, time
sys.argv = ['paneless-notepad']
l = importlib.machinery.SourceFileLoader('np', '/usr/local/bin/paneless-notepad')
np = importlib.util.module_from_spec(importlib.util.spec_from_loader('np', l)); l.exec_module(np)
from gi.repository import Gtk, GLib
from w2k import filetools
ok = bad = 0
def check(name, cond, info=''):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print('PASS' if cond else 'FAIL', name, info if not cond else '')
def spin(t=.15):
    e = time.time() + t
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
import shutil; shutil.rmtree('/tmp/npt', True); D = '/tmp/npt/é dir'; os.makedirs(D, exist_ok=True)
said = []
np.message = lambda p, text, *a, **k: (said.append(text), Gtk.ResponseType.YES)[1]
answers = []
def fd(parent, save, filters, **k):
    a = answers.pop(0)
    return a and filetools.Answer(a[0], a[1], dict({c[0]: c[2] for c in k.get('choices', ())}, **a[2]))
filetools.file_dialog = fd
def rt(name, raw, edit='X'):
    """open, type at the end, save: the bytes must be raw + X in the same encoding"""
    p = os.path.join(D, name); open(p, 'wb').write(raw)
    w = np.Notepad(p); spin(.05)
    w.buf.insert(w.buf.get_end_iter(), edit); w.on_save(); r = open(p, 'rb').read(); enc = w.encoding; w.destroy(); return r, enc
r, e = rt('ansi crlf.txt', b'a\r\nb\r\n', 'c\nd'); check('CRLF kept, new lines CRLF', r == b'a\r\nb\r\nc\r\nd', r)
r, e = rt('lf.txt', b'a\nb\n', 'c\nd'); check('LF file stays LF', r == b'a\nb\nc\nd', r)
r, e = rt('mixed.txt', b'a\r\nb\nc\r\n'); check('mixed line ends untouched', r == b'a\r\nb\nc\r\nX', r)
r, e = rt('cp1252.txt', 'caf\xe9 \u20ac\r\n'.encode('cp1252')); check('Windows-1252 kept', r == b'caf\xe9 \x80\r\nX', r)
r, e = rt('cp1252b.txt', b'caf\xe9 \x81\r\n'); check('Windows-1252 undefined byte kept', r == b'caf\xe9 \x81\r\nX', r)
r, e = rt('cp1252c.txt', b'caf\xe9\r\n', '\u4e2d'); check('Windows-1252 + Chinese: nothing lost', r.decode('utf-8') == 'caf\xe9\r\n\u4e2d', r)
r, e = rt('utf8.txt', 'caf\xe9 \u4e2d\r\n'.encode()); check('UTF-8 without mark kept', r == 'caf\xe9 \u4e2d\r\nX'.encode(), r)
r, e = rt('utf8bom.txt', b'\xef\xbb\xbfcaf\xc3\xa9\r\n'); check('UTF-8 with mark kept', r == b'\xef\xbb\xbfcaf\xc3\xa9\r\nX', r)
r, e = rt('uni.txt', b'\xff\xfe' + 'h\xe9\r\n'.encode('utf-16-le')); check('Unicode kept', r == b'\xff\xfe' + 'h\xe9\r\nX'.encode('utf-16-le'), r)
r, e = rt('unibe.txt', b'\xfe\xff' + 'h\xe9\r\n'.encode('utf-16-be')); check('Unicode big endian kept', r == b'\xfe\xff' + 'h\xe9\r\nX'.encode('utf-16-be'), r)
# new file, Save As with each encoding
for enc, want in (('ansi', b'A\r\nB'), ('utf-16-le', b'\xff\xfeA\0\r\0\n\0B\0'), ('utf-16-be', b'\xfe\xff\0A\0\r\0\n\0B'), ('utf-8-sig', b'\xef\xbb\xbfA\r\nB')):
    w = np.Notepad(); w.buf.insert_at_cursor('A\nB'); answers.append((D + '/new ' + enc, 0, {'encoding': enc}))
    w.on_save(); p = D + '/new ' + enc + '.txt'
    check('Save As ' + enc, os.path.exists(p) and open(p, 'rb').read() == want, os.path.exists(p) and open(p, 'rb').read())
    check('title without extension', w.get_title() == 'new ' + enc + ' - Notepad', w.get_title()); w.destroy()
# read only, permissions, link, missing folder
p = D + '/ro.txt'; open(p, 'w').write('keep'); os.chmod(p, 0o444); w = np.Notepad(p); w.buf.insert_at_cursor('zz'); said.clear()
check('read-only refused', w.on_save() is False and open(p).read() == 'keep' and 'Cannot create' in said[0], said); check('still marked changed', w.buf.get_modified()); w.buf.set_modified(False); w.destroy()
p = D + '/secret.txt'; open(p, 'w').write('keep'); os.chmod(p, 0o600); w = np.Notepad(p); w.buf.insert_at_cursor('zz'); w.on_save()
check('permissions kept', stat.S_IMODE(os.stat(p).st_mode) == 0o600 and open(p).read() == 'zzkeep', oct(os.stat(p).st_mode)); w.destroy()
os.path.lexists(D + '/link.txt') and os.unlink(D + '/link.txt'); os.symlink('secret.txt', D + '/link.txt'); w = np.Notepad(D + '/link.txt'); w.buf.insert_at_cursor('L'); w.on_save()
check('link stays a link', os.path.islink(D + '/link.txt') and open(p).read() == 'Lzzkeep'); w.destroy()
p = D + '/noread.txt'; open(p, 'w').write('x'); os.chmod(p, 0); said.clear(); w = np.Notepad(p); check('no permission to read', said and 'permission to open' in said[0] and w.path is None, said); w.destroy()
said.clear(); w = np.Notepad(D + '/brand new.txt'); check('missing file: asks, then creates', 'Cannot find' in said[0] and os.path.exists(D + '/brand new.txt')); w.destroy()
# undo
w = np.Notepad(); b = w.buf
for c in 'hello': b.insert_at_cursor(c)
w.on_undo(); check('undo typing', w.text() == '', w.text()); w.on_undo(); check('undo again = redo', w.text() == 'hello', w.text())
b.place_cursor(b.get_end_iter()); i = b.get_end_iter(); j = i.copy(); j.backward_chars(2); b.delete(j, i); w.on_undo(); check('undo delete', w.text() == 'hello', w.text())
w.finder.update(text='l', repl='LL', case=False); w.replace_all(); check('Replace All', w.text() == 'heLLLLo', w.text()); w.on_undo(); check('undo Replace All', w.text() == 'hello', w.text())
b.place_cursor(b.get_start_iter()); w.finder.update(text='L', case=False, down=True); check('find ignores case', w.find() and b.get_selection_bounds()[0].get_offset() == 2)
w.finder.update(case=True); said.clear(); check('Match case', not w.find() and said == ['Cannot find "L"'], said)
w.finder.update(text='h', case=False, down=False); b.place_cursor(b.get_end_iter()); check('find up', w.find())
b.select_range(b.get_iter_at_offset(0), b.get_iter_at_offset(4)); b.delete_selection(True, True); b.insert_at_cursor('J'); check('typing over a selection', w.text() == 'Jo'); w.on_undo(); check('... is one undo step', w.text() == 'hello', w.text())
b.set_modified(False); w.destroy()
# large file
p = D + '/big.txt'; open(p, 'wb').write(b'0123456789 the quick brown fox jumps over the lazy dog\r\n' * 500000); t = time.time(); w = np.Notepad(p); spin(.5); t1 = time.time() - t
t = time.time(); [b.insert_at_cursor('x') for b in [w.buf] for _ in range(50)]; t2 = time.time() - t; t = time.time(); w.on_save(); t3 = time.time() - t
check('28 MB file', os.path.getsize(p) == 28000050, os.path.getsize(p)); print('   open %.1f s, 50 keys %.3f s, save %.1f s' % (t1, t2, t3)); w.destroy()
# settings
w = np.Notepad(); w.show_all(); spin(.3); w.resize(500, 300); w.move(90, 70); spin(.4); w.set_wrap(True); w.apply_font('Courier New Bold 12'); w.save_conf(); w.destroy()
w = np.Notepad(); spin(.5); check('size, wrap, font kept', w.get_size() == (500, 300) and w.view.get_wrap_mode() != Gtk.WrapMode.NONE and w.font == 'Courier New Bold 12', (w.get_size(), w.font)); print('   position', w.get_position())
w.set_wrap(False); w.apply_font('Lucida Console 10'); w.save_conf()
# printing: export the same job to PDF
from w2k import notepad_dlg
page = w.setup(); txt = '\n'.join('line %d %s' % (i, 'w' * (200 if i % 10 == 0 else 5)) for i in range(120))
op = notepad_dlg.print_operation(txt, w.font, page, '&l&f&r&d', 'Page &p', 'doc.txt', 'doc.txt - Notepad'); op.set_export_filename('/tmp/t/np.pdf'); op.run(Gtk.PrintOperationAction.EXPORT, w)
print(notepad_dlg.codes('&lA&c&f&rPage &p of &&', 'n.txt', 3, time.localtime()))
print(ok, 'passed', bad, 'failed')
