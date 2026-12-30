#!/usr/bin/env python3
"""make-help-start.py CHMDIR HH.EXE CDFONTS OUTROOT HHCTRLUI.DLL : the parts of Help's first page and window from the Windows 2000 CD
  CHMDIR   ntdef_w.chm unpacked: pro_type_R.gif (logo), people.gif (the three photographs), arrowpro.gif (the line to "Start Here")
  HH.EXE   the viewer's window icon (icon group 101): the page with the yellow "?"
  CDFONTS  folder with arialbd.ttf, verdanab.ttf, verdana.ttf from the CD; becomes pixel fonts with winupdate-text's make-page-font.py
  OUTROOT  gets everyday/rootfs/... (pictures, fonts) and apps2/rootfs/... (icon hh)"""
import importlib.util, io, os, struct, sys
from PIL import Image
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..')
sys.path.insert(0, P + '/accessories2/tools')
from pe import PE
spec = importlib.util.spec_from_file_location('mpf', P + '/winupdate-text/tools/make-page-font.py'); mpf = importlib.util.module_from_spec(spec); spec.loader.exec_module(mpf)
chm, exe, fonts, out = sys.argv[1:5]
img = out + '/everyday/rootfs/usr/share/paneless/help/topics/images'; os.makedirs(img, exist_ok=True)
for src, dst in (('pro_type_R', 'start-logo'), ('people', 'start-people'), ('arrowpro', 'start-line')):
    im = Image.open('%s/%s.gif' % (chm, src)); im.convert('RGBA').save('%s/%s.png' % (img, dst), optimize=True); print(dst, im.size)
d = out + '/everyday/rootfs/usr/share/fonts/truetype/paneless'; os.makedirs(d, exist_ok=True)
for src, n, fam, style in (('arialbd', 19, 'Heading', 'Bold'), ('verdanab', 11, 'Links', 'Bold'), ('verdana', 9, 'Small', 'Regular')):
    mpf.build('%s/%s.ttf' % (fonts, src), n, 'PANELESS Help ' + fam, style, '%s/PANELESS-Help%s.ttf' % (d, fam))
icons = {n: b for t, n, _l, b in PE(exe).resources() if t == 3}
for t, n, _l, b in PE(exe).resources():
    if t != 14: continue
    for i in range(struct.unpack_from('<H', b, 4)[0]):
        w, _h, _c, _r, _p, bpp, _s, k = struct.unpack_from('<BBBBHHIH', b, 6 + 14 * i); x = icons[k]
        im = Image.open(io.BytesIO(struct.pack('<HHHBBBBHHII', 0, 1, 1, w, w, 0, 0, 1, bpp, len(x), 22) + x)).convert('RGBA')
        for suf, z in (('', 1), ('@2', 2)):
            o = '%s/apps2/rootfs/usr/share/icons/Win2K/%dx%d%s/apps' % (out, w, w, suf); os.makedirs(o, exist_ok=True)
            im.resize((w * z, w * z), Image.NEAREST).save(o + '/paneless-hh.png', optimize=True)
# toolbar and tree: the strips of hhctrlui.dll. hhctrl.ocx (used until round 10) has the same ones, but with stray pixels in wrong
# colours and an older "Web Help"; every pixel of the real window is in hhctrlui.dll's
TB = 'back forward stop refresh home search favorites print jump locate options notes hide show up jump2 font help webhelp history'.split()
h = out + '/everyday/rootfs/usr/share/paneless/help/'
for t, n, _l, b in PE(sys.argv[5]).resources():
    if t != 2 or n not in (512, 513, 108): continue
    hs, w, _h, _p, bpp = struct.unpack_from('<IiiHH', b); used = struct.unpack_from('<I', b, 32)[0]
    im = Image.open(io.BytesIO(b'BM' + struct.pack('<IHHI', 14 + len(b), 0, 0, 14 + hs + (used or 1 << bpp) * 4) + b)).convert('RGBA')
    im.putdata([(0, 0, 0, 0) if p[:3] == (255, 0, 255) else p for p in im.getdata()])
    if n == 108: os.makedirs(h + 'tree', exist_ok=True); im.crop((320, 0, 336, 16)).save(h + 'tree/home.png'); continue     # the open book of a topic at the top level
    os.makedirs(h + 'tb', exist_ok=True)
    for i, name in enumerate(TB): im.crop((i * 20, 0, i * 20 + 20, 20)).save('%stb/%s%s.png' % (h, name, '-hot' if n == 513 else ''))
