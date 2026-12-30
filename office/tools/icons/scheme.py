#!/usr/bin/python3
"""scheme.py CONFIG-FOLDER: images_office2000[_svg].zip in the button colours of the dark colour schemes, as Windows maps its button pictures (black = the
button's text, light grey = its face): images_office2000white[_svg].zip (High Contrast Black, High Contrast #1) and images_office2000green[_svg].zip (#2).
Run it again after every change of the two zips.  /usr/local/bin/paneless-office chooses."""
import re
import sys
import zipfile
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, GLib  # noqa: E402

FACE = b'#000000'


def png(data, new):
    p = GdkPixbuf.PixbufLoader.new_with_type('png')
    p.write(data)
    p.close()
    p = p.get_pixbuf()
    if not p.get_has_alpha():
        return data
    d, w, h, rs = bytearray(p.get_pixels()), p.get_width(), p.get_height(), p.get_rowstride()
    swap = {bytes.fromhex(k[1:].decode()): bytes.fromhex(v[1:].decode()) for k, v in new.items()}
    for y in range(h):
        for i in range(y * rs, y * rs + 4 * w, 4):
            if d[i + 3] and bytes(d[i:i + 3]) in swap:
                d[i:i + 3] = swap[bytes(d[i:i + 3])]
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(d)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, rs).save_to_bufferv('png', [], [])[1]


for name, text in (('white', b'#ffffff'), ('green', b'#00ff00')):
    new = {b'#000000': text, b'#c0c0c0': FACE, b'#d4d0c8': FACE}
    for kind in ('', '_svg'):
        with zipfile.ZipFile('%s/images_office2000%s.zip' % (sys.argv[1], kind)) as a, \
                zipfile.ZipFile('%s/images_office2000%s%s.zip' % (sys.argv[1], name, kind), 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as b:
            for i in a.infolist():
                d = a.read(i)
                if i.filename.startswith('cmd/'):
                    d = png(d, new) if i.filename.endswith('.png') else re.sub(rb'#[0-9a-f]{6}', lambda m: new.get(m[0], m[0]), d)
                b.writestr(zipfile.ZipInfo(i.filename, (2000, 1, 1, 0, 0, 0)), d, zipfile.ZIP_DEFLATED)
