#!/usr/bin/env python3
"""zoom.py OUT OURS REF x0,y0,x1,y1 [scale]: the same part of both, enlarged, one above the other (ours first)"""
import sys
from PIL import Image
o,a,b,bx=sys.argv[1:5]; s=int(sys.argv[5]) if len(sys.argv)>5 else 6; bx=tuple(int(v) for v in bx.split(','))
A,B=[Image.open(p).convert('RGB').crop(bx) for p in (a,b)]; w,h=A.size
W=Image.new('RGB',(w*s,h*s*2+8),(255,0,255)); W.paste(A.resize((w*s,h*s),0),(0,0)); W.paste(B.resize((w*s,h*s),0),(0,h*s+8)); W.save(o)
