#!/usr/bin/env python3
"""rows.py OURS REF x0,y0,x1,y1 : groups of rows that hold dark points, with their first and last column."""
import sys
from PIL import Image
box=tuple(map(int,sys.argv[3].split(',')))
for n,p in (('ours',sys.argv[1]),('real',sys.argv[2])):
    im=Image.open(p).convert('L').crop(box); W,H=im.size; px=im.load(); g=[]
    for y in range(H):
        xs=[x for x in range(W) if px[x,y]<70]
        if xs:
            if g and g[-1][1]==y+box[1]-1: g[-1][1]=y+box[1]; g[-1][2]=min(g[-1][2],xs[0]+box[0]); g[-1][3]=max(g[-1][3],xs[-1]+box[0])
            else: g.append([y+box[1],y+box[1],xs[0]+box[0],xs[-1]+box[0]])
    print(n,*['%d-%d:%d..%d'%tuple(t) for t in g])
