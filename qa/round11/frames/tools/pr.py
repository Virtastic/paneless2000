#!/usr/bin/env python3
"""pr.py OURS REF x0,y0,x1,y1 : both cut-outs as letters, ours left, real right"""
import sys; from PIL import Image
m={(255,255,255):'W',(212,208,200):'.',(128,128,128):'s',(64,64,64):'d',(0,0,0):'#',(10,36,106):'N'}
B=[int(v) for v in sys.argv[3].split(',')]; I=[Image.open(p).convert('RGB') for p in sys.argv[1:3]]
for y in range(B[1],B[3]):
    r=[''.join(m.get(i.getpixel((x,y)),'?') if x<i.width and y<i.height else ' ' for x in range(B[0],B[2])) for i in I]
    print('%4d'%y,r[0],r[1],'' if r[0]==r[1] else '<')
