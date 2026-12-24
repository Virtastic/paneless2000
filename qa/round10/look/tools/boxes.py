#!/usr/bin/env python3
"""boxes.py OURS REF : rectangles with a white/grey 3D edge (raised or sunken), ours and real, x,y,w,h."""
import sys
from PIL import Image
def boxes(p):
    im=Image.open(p).convert('RGB'); px=im.load(); W,H=im.size; out=[]
    def near(a,b): return all(abs(i-j)<9 for i,j in zip(a,b))
    WH,SH=(255,255,255),(128,128,128)
    for name,c in (('up',WH),('down',SH)):
        used=set()
        for y in range(20,H-6):
            x=3
            while x<W-6:
                if near(px[x,y],c) and near(px[x,y+1],c) and near(px[x+1,y],c) and not near(px[x-1,y],c) and not near(px[x,y-1],c):
                    w=0
                    while x+w<W and near(px[x+w,y],c): w+=1
                    h=0
                    while y+h<H and near(px[x,y+h],c): h+=1
                    if w>8 and h>5: out.append((name,x,y,w,h))
                    x+=w
                x+=1
    return out
a,b=boxes(sys.argv[1]),boxes(sys.argv[2])
print('ours',*['%s:%d,%d,%d,%d'%t for t in a]); print('real',*['%s:%d,%d,%d,%d'%t for t in b])
