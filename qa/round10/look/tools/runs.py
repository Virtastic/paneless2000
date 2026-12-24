#!/usr/bin/env python3
"""runs.py OURS REF x0,y0,x1,y1 [gap] : where each word starts and ends (columns), ours and real."""
import sys
from PIL import Image
def runs(p,b,gap):
    im=Image.open(p).convert('RGB').crop(b); px=im.load(); bg=px[0,0]; cols=[any(px[x,y]!=bg for y in range(im.height)) for x in range(im.width)]
    ys=[y for y in range(im.height) if any(px[x,y]!=bg for x in range(im.width))]
    r=[];s=None;last=None
    for x,c in enumerate(cols):
        if c:
            if s is None: s=x
            elif x-last>gap: r.append((s+b[0],last+b[0])); s=x
            last=x
    if s is not None: r.append((s+b[0],last+b[0]))
    return r,(ys[0]+b[1],ys[-1]+b[1]) if ys else None
b=tuple(int(v) for v in sys.argv[3].split(',')); g=int(sys.argv[4]) if len(sys.argv)>4 else 5
for n,p in (('ours',sys.argv[1]),('real',sys.argv[2])): print(n,*runs(p,b,g))
