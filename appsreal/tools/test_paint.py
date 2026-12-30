#!/usr/bin/python3
"""Runs in the harness: Paint's files, colour depths, Clipboard, from inside its process; other programs read the files."""
import os, shutil, stat, struct, sys, time
sys.path.insert(0, '/usr/lib/paneless-accessories')
from w2k import mspaint, filetools
from w2k.common import Gtk, Gdk, GLib
from gi.repository import GdkPixbuf
from PIL import Image
ok = bad = 0
def check(name, cond, info=''):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond); print('PASS' if cond else 'FAIL', name, info if not cond else '')
def spin(t=.15):
    e = time.time() + t
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
shutil.rmtree('/tmp/pt', True); D = '/tmp/pt/é dir'; os.makedirs(D); said, reply = [], ['Yes']
mspaint.message = lambda p, t, text, kind='info', buttons=("OK",), default=None: (said.append(text), reply[0] if len(buttons) > 1 else 'OK')[1]
P = mspaint.Paint
def head(p): b = open(p, 'rb').read(); return struct.unpack_from('<H', b, 28)[0]
def px(p, x, y): return Image.open(p).convert('RGB').getpixel((x, y))
def dot(w, x, y, c):
    cr = w.ctx(); cr.set_source_rgb(*(v / 255 for v in c)); cr.rectangle(x, y, 1, 1); cr.fill(); w.dirty = True
im = Image.new('RGB', (30, 20), (255, 255, 255))
for i in range(200): im.putpixel((i % 30, i // 30), (i, 255 - i, 77))
im.save(D + '/24.bmp'); im.quantize(256).save(D + '/8.bmp'); im.quantize(256).save(D + '/8.gif'); im.save(D + '/p.png'); im.save(D + '/p.jpg', quality=95)
im4 = im.quantize(16); im4.save(D + '/x.gif'); im.convert('1').save(D + '/1.bmp')
b = Image.new('P', (16, 16)); b.putpalette([200, 10, 10, 10, 10, 200] + [0] * 762); [b.putpixel((k, k), 1) for k in range(16)]; b.save(D + '/own8.bmp')
for n, bits in (('24.bmp', 24), ('8.bmp', 8), ('1.bmp', 1), ('own8.bmp', 8)):
    before = Image.open(D + '/' + n).convert('RGB').tobytes(); w = P(D + '/' + n); check(n + ' depth seen', w.bits == bits and w.mono == (bits == 1), (w.bits, w.mono)); w.dirty = True; w.save()
    check(n + ' saved: same depth, same picture', head(D + '/' + n) == bits and Image.open(D + '/' + n).convert('RGB').tobytes() == before, head(D + '/' + n)); w.win.destroy()
for n, f in (('8.gif', 'GIF'), ('p.png', 'PNG'), ('p.jpg', 'JPEG')):
    w = P(D + '/' + n); dot(w, 25, 15, (0, 0, 0)); w.save(); q = Image.open(D + '/' + n); check(n + ' stays ' + f, q.format == f and max(px(D + '/' + n, 25, 15)) < 90, (q.format, px(D + '/' + n, 25, 15))); w.win.destroy()
Image.new('RGB', (5, 5)).save(D + '/w.webp') if 'webp' in str(Image.registered_extensions()) else None
p = D + '/24.bmp'; os.chmod(p, 0o444); w = P(p); dot(w, 1, 1, (1, 2, 3)); said.clear(); check('read-only refused', w.save() is False and px(p, 1, 1) != (1, 2, 3) and 'read-only' in said[0], said); w.dirty = False; w.win.destroy(); os.chmod(p, 0o640)
w = P(p); dot(w, 1, 1, (1, 2, 3)); w.save(); check('permissions kept', stat.S_IMODE(os.stat(p).st_mode) == 0o640 and px(p, 1, 1) == (1, 2, 3))
# Save As through the real dialog class with a stand-in for the person
def pick(name, kind):
    class D_(Gtk.FileChooserDialog):
        def run(self): self.set_filter(self.list_filters()[kind]); return Gtk.ResponseType.OK
        def get_filename(self): return D + '/' + name
    mspaint.Gtk = type('G', (), {'__getattr__': lambda s, k: D_ if k == 'FileChooserDialog' else getattr(Gtk, k)})()
for name, kind, want, f in (('a.bmp', 6, 'a.png', 'PNG'), ('b.bmp', 5, 'b.gif', 'GIF'), ('c', 4, 'c.jpg', 'JPEG'), ('d', 3, 'd.bmp', 'BMP'), ('e.png', 3, 'e.png', 'PNG'), ('f.bmp', 1, 'f.bmp', 'BMP'), ('g.bmp', 0, 'g.bmp', 'BMP')):
    pick(name, kind); w.bits = 24; r = w.save_as(); q = os.path.exists(D + '/' + want) and Image.open(D + '/' + want); check('Save As %s as type %d -> %s' % (name, kind, want), r and q and q.format == f and w.path.endswith(want), (w.path, q and q.format))
check('4 and 1 bit files', head(D + '/f.bmp') == 4 and head(D + '/g.bmp') == 1, (head(D + '/f.bmp'), head(D + '/g.bmp')))
mspaint.Gtk = Gtk; w.dirty = False; w.win.destroy()
# clipboard
w = P(D + '/p.png'); w.select_all(); w.copy(); spin(); q = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_image(); check('copy', q and q.get_width() == 30)
big = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 90, 70); big.fill(0x00ff00ff); reply[0] = 'Cancel'; n = len(w.undo_stack); w.paste_pixbuf(big); check('large picture: Cancel', w.float is None and w.img.get_width() == 30 and len(w.undo_stack) == n)
reply[0] = 'No'; w.paste_pixbuf(big); w.commit_float(); check('large picture: No', w.img.get_width() == 30); reply[0] = 'Yes'; w.paste_pixbuf(big); w.commit_float(); check('large picture: Yes', (w.img.get_width(), w.img.get_height()) == (90, 70)); 
for _ in range(9): w.undo()
check('undo back to the start', w.img.get_width() == 30)
w.print_preview(); spin(.4); check('preview', w.view and w.sw.get_mapped() is False); w.view.close(); spin(.2); check('preview closed', w.sw.get_mapped()); w.dirty = False; w.win.destroy()
print(ok, 'passed', bad, 'failed')
