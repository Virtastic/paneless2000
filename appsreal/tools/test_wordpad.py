#!/usr/bin/python3
"""Runs in the harness: drives the real WordPad window from inside its process and checks files, Clipboard and undo."""
import os, shutil, stat, subprocess, sys, time
sys.path[:0] = ['/usr/lib/paneless-accessories', '/usr/lib/paneless-wordpad']
from w2kwordpad import wordpad, rtf, rich
from w2k import filetools
from w2k.common import Gtk, Gdk, GLib
from gi.repository import GdkPixbuf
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
shutil.rmtree('/tmp/wpt', True); D = '/tmp/wpt/é dir'; os.makedirs(D)
said, reply = [], ['Yes']
wordpad.message = lambda p, t, text, kind='info', buttons=("OK",), default=None: (said.append(text), reply[0] if len(buttons) > 1 else 'OK')[1]
answers = []
filetools.file_dialog = lambda *a, **k: (lambda x: x and filetools.Answer(x[0], x[1], {}))(answers.pop(0))
W = wordpad.WordPad
def text(w): return w.buf.get_slice(w.buf.get_start_iter(), w.buf.get_end_iter(), True)
def rt(name, raw, edit='X', at_end=True):
    p = os.path.join(D, name); open(p, 'wb').write(raw); w = W(p); spin(.05)
    w.buf.insert(w.buf.get_end_iter(), edit); w.save(); r = open(p, 'rb').read(); w.win.destroy(); return r
# ---- text files
for n, raw, want in (('crlf.txt', b'a\r\nb\r\n', b'a\r\nb\r\nX'), ('lf.txt', b'a\nb\n', b'a\nb\nX'), ('mixed.txt', b'a\r\nb\nc', b'a\r\nb\ncX'),
                     ('1252.txt', b'caf\xe9\r\n', b'caf\xe9\r\nX'), ('bom.txt', b'\xef\xbb\xbfa\r\n', b'\xef\xbb\xbfa\r\nX'),
                     ('uni.txt', b'\xff\xfea\0\r\0\n\0', b'\xff\xfea\0\r\0\n\0X\0'), ('utf8.txt', 'é中\r\n'.encode(), 'é中\r\nX'.encode())):
    r = rt(n, raw); check('text file ' + n, r == want, r)
p = D + '/ro.rtf'; open(p, 'w').write('{\\rtf1 keep\\par}'); os.chmod(p, 0o444); w = W(p); w.buf.insert_at_cursor('zz'); said.clear()
check('read-only refused', w.save() is False and 'keep' in open(p).read() and 'zz' not in open(p).read() and said, said); w.win.destroy()
p = D + '/sec.rtf'; open(p, 'w').write('{\\rtf1 keep\\par}'); os.chmod(p, 0o600); os.symlink('sec.rtf', D + '/l.rtf'); w = W(D + '/l.rtf'); w.buf.insert_at_cursor('zz'); w.save()
check('permissions and link kept', stat.S_IMODE(os.stat(p).st_mode) == 0o600 and os.path.islink(D + '/l.rtf') and 'zz' in open(p).read()); w.win.destroy()
# ---- RTF: tabs, bullets, pictures, objects
pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 60, 40); pb.fill(0xff0000ff)
ok_, bmp = pb.save_to_bufferv('bmp', [], []); ok_, png = pb.save_to_bufferv('png', [], [])
dib = bmp[14:]; import struct
rec = struct.pack('<IHIHHHHHHHHH', (28 + len(dib) + 1) // 2, 0x0F43, 0xCC0020, 0, 40, 60, 0, 0, 40, 60, 0, 0); rec += dib + b'\0' * (len(rec + dib) % 2)
wmf = struct.pack('<HHHIHIH', 1, 9, 0x300, 9 + len(rec) // 2 + 3, 0, len(rec) // 2, 0) + rec + struct.pack('<IH', 3, 0)
obj = '{\\object\\objemb\\objw900\\objh600{\\*\\objclass PBrush}{\\*\\objdata 0105}{\\result{\\pict\\wmetafile8\\picw1587\\pich1058\\picwgoal900\\pichgoal600 ' + wmf.hex() + '}}}'
pics = {'png': '{\\pict\\pngblip\\picwgoal900\\pichgoal600 ' + png.hex() + '}', 'dib': '{\\pict\\dibitmap0\\picwgoal900\\pichgoal600 ' + dib.hex() + '}',
        'wmf': '{\\pict\\wmetafile8\\picw1587\\pich1058\\picwgoal1800\\pichgoal1200 ' + wmf.hex() + '}', 'object': obj, 'odd': '{\\object\\objemb\\objw900\\objh600{\\*\\objdata 01}}'}
for k, g in pics.items():
    p = D + '/pic %s.rtf' % k; open(p, 'w').write('{\\rtf1\\ansi{\\fonttbl{\\f0 Arial;}}\\pard\\tx1000\\tx3000\\fs20 A' + g + 'B\\tab C\\par}'); w = W(p)
    it = w.buf.get_iter_at_offset(1); q = it.get_pixbuf(); px = q and bytes(q.get_pixels()[:3]); sz = q and (q.get_width(), q.get_height())
    check('picture %s shown' % k, q and sz == ((120, 80) if k == 'wmf' else (60, 40)) and (k == 'odd' or px == b'\xff\0\0'), (sz, px))
    check('  tab stops read', w.para_fmt(w.buf.get_start_iter())[5] == (1000, 3000)); w.buf.insert_at_cursor('new '); said.clear(); w.save(); s = open(p).read()
    check('  written back unchanged', g in s and '\\tx1000\\tx3000' in s and 'new ' in s and not said, said); w.win.destroy()
w = W(); w.buf.insert_at_cursor('one\ntwo\nthree'); b = w.buf
b.select_range(b.get_iter_at_line(0), b.get_iter_at_line(1)); w.set_bullet(True); check('bullets on', [w.para_fmt(b.get_iter_at_line(i))[1:4] for i in range(3)] == [(True, 720, -720), (True, 720, -720), (False, 0, 0)], [w.para_fmt(b.get_iter_at_line(i)) for i in range(3)])
w.set_bullet(False); check('bullets off', w.para_fmt(b.get_iter_at_line(0)) == wordpad.PF0); w.undo(); w.undo(); check('undo twice', w.para_fmt(b.get_iter_at_line(0)) == wordpad.PF0 and text(w) == 'one\ntwo\nthree'); w.redo(); check('redo', w.para_fmt(b.get_iter_at_line(0))[1])
b.select_range(b.get_iter_at_offset(0), b.get_iter_at_offset(3)); w.apply_char(bold=True, color=(255, 0, 0)); w.format_paras(tabs=(1440, 2880), align='center'); doc = w.to_doc(); again = rtf.parse(rtf.write(doc))
check('RTF round trip', [(p.align, p.bullet, p.li, p.fi, p.tabs, p.runs) for p in doc.paras] == [(p.align, p.bullet, p.li, p.fi, p.tabs, p.runs) for p in again.paras])
b.delete(b.get_iter_at_offset(1), b.get_iter_at_offset(6)); w.undo(); check('undo delete across lines keeps formats', [p.runs for p in w.to_doc().paras] == [p.runs for p in doc.paras] and w.para_fmt(b.get_iter_at_line(0))[5] == (1440, 2880), [p.runs for p in w.to_doc().paras])
# ---- Clipboard inside WordPad and from / to others
w.select_all(); w.copy(); spin(); w2 = W(); w2.paste(); spin()
check('copy and paste keeps formats', [(p.align, p.bullet, p.tabs, p.runs) for p in w2.to_doc().paras] == [(p.align, p.bullet, p.tabs, p.runs) for p in w.to_doc().paras], [p.runs for p in w2.to_doc().paras])
w2.undo(); check('paste is one undo step', text(w2) == '', text(w2)); w2.dirty = False
cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); check('other programs get the text', cb.wait_for_text() == 'one\ntwo\nthree', cb.wait_for_text())
check('other programs get RTF', (cb.wait_for_contents(Gdk.Atom.intern('text/rtf', False)).get_data() or b'')[:5] == b'{\\rtf')
cb.set_image(pb); spin(); w2.paste(); check('picture from Paint pasted', b'\xff\0\0' == bytes(w2.buf.get_iter_at_offset(0).get_pixbuf().get_pixels()[:3])); w2.buf.insert_at_cursor('tail')
i = w2.buf.get_start_iter(); j = i.copy(); j.forward_char(); w2.buf.select_range(i, j); w2.copy(); spin(); q = cb.wait_for_image(); check('picture to Paint', q is not None and (q.get_width(), q.get_height()) == (60, 40))
check('Paint sees a picture', cb.wait_is_image_available()); answers.append((D + '/withpic', 1)); check('Save As adds .rtf', w2.save_as() and os.path.exists(D + '/withpic.rtf')); w2.win.destroy()
w3 = W(D + '/withpic.rtf'); check('picture saved and read', w3.buf.get_start_iter().get_pixbuf() is not None and text(w3) == '\ufffctail', text(w3))
check('recent files', w3.recent[0].endswith('withpic.rtf') and len(w3.recent) == 4, w3.recent)
answers.append((D + '/x.doc', 0)); w3.save_as(); check('.doc title', w3.win.get_title() == 'x - WordPad'); answers.append((D + '/dos.txt', 3)); w3.buf.insert_at_cursor('é\n'); said.clear(); w3.save_as(); check('MS-DOS text', open(D + '/dos.txt', 'rb').read() == b'\x82\r\ntail' and 'Text-Only' in said[0], open(D + '/dos.txt', 'rb').read()); w3.win.destroy()
reply[0] = 'Cancel'; w.dirty = True; check('unsaved: Cancel keeps the window', w.on_close() is True); reply[0] = 'Yes'
# ---- find, replace all undo, options, big file
w = W(); w.buf.insert_at_cursor('cat Cat concat'); w.buf.place_cursor(w.buf.get_start_iter()); w.find_text, w.find_word = 'cat', True; w.find_next(); w.find_next(); check('find whole word', w.buf.get_selection_bounds()[0].get_offset() == 4); 
w.set_opt('Rich Text', 'wrap', 2); w.format_options(); spin(.2); check('wrap to ruler', w.tv.get_right_margin() >= 4); w.sec['units'] = '1'; check('centimetres', w._inch(1440) == '2.54 cm' and w._parse_inch('2.54') == 1443 and w._parse_inch('1"') == 1440, (w._inch(1440), w._parse_inch('2.54'))); w.sec['units'] = '0'; w.set_opt('Rich Text', 'wrap', 1); check('inches', w._inch(720) == '0.5"', w._inch(720))
p = D + '/big.txt'; open(p, 'wb').write(b'0123456789 the quick brown fox jumps over the lazy dog\r\n' * 200000); t = time.time(); w = W(p); spin(.3); t1 = time.time() - t; t = time.time(); [w.buf.insert_at_cursor('x') for _ in range(20)]; t2 = time.time() - t; t = time.time(); w.save(); print('   11 MB text: open %.1f s, 20 keys %.2f s, save %.1f s' % (t1, t2, time.time() - t)); check('big text file', os.path.getsize(p) == 56 * 200000 + 20, os.path.getsize(p))
# ---- printing
w = W(); w.buf.insert_at_cursor('Head\n' + '\n'.join('para %d ' % i + 'word ' * (i % 40) for i in range(70)) + '\n'); w.set_para_fmt(3, 6, bullet=True, li=720, fi=-720); w.buf.insert_at_cursor('a\tb\n'); w.insert_picture(pb)
op = w._print_op(); op.set_export_filename('/tmp/t/wp.pdf'); op.run(Gtk.PrintOperationAction.EXPORT, w.win); check('printed to PDF', os.path.getsize('/tmp/t/wp.pdf') > 1000)
w.preview(); spin(.5); check('preview has the same pages', len(w.view.pages) == op.get_property('n-pages'), (len(w.view.pages), op.get_property('n-pages'))); w.view.go(1); spin(.1); w.view.close(); spin(.1); check('preview closed', w.sw.get_visible() and w.view is None)
print(ok, 'passed', bad, 'failed')
