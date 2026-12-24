#!/usr/bin/env python3
"""make-clips.py FRAMES-DIR OUTDIR: the animation clips of shell32.dll and shdocvw.dll (AVI resources, frames already taken
apart as f<id>/NNN.png) as strips: frames below each other, the clip's background colour (first pixel) transparent, as
SysAnimate32 does. Frame count and time are in the file name: NAME.<width>x<height>.<ms>.png"""
import glob, os, sys
from PIL import Image
src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
for i, name, ms in ((160, 'move', 100), (161, 'copy', 100), (162, 'recycle', 100), (163, 'empty', 100), (164, 'delete', 100),
                    (165, 'attributes', 100), (256, 'download', 67), (150, 'shortcut-search', 167), (151, 'find-files', 100),
                    (152, 'find-computers', 100)):
    fr = [Image.open(f).convert('RGBA') for f in sorted(glob.glob('%s/f%d/*.png' % (src, i)))]
    w, h = fr[0].size; key = fr[0].getpixel((0, 0)); s = Image.new('RGBA', (w, h * len(fr)))
    for k, f in enumerate(fr):
        f.putdata([(0, 0, 0, 0) if p[:3] == key[:3] else p for p in f.getdata()]); s.paste(f, (0, h * k))
    s = s.quantize(255) if len(s.getcolors(100000)) <= 255 else s
    s.save('%s/%s.%dx%d.%d.png' % (out, name, w, h, ms), optimize=True); print(name, len(fr), w, h, ms, os.path.getsize('%s/%s.%dx%d.%d.png' % (out, name, w, h, ms)))
