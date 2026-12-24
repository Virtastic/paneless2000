#!/usr/bin/env python3
"""heads.py PNG y [x0] : where the columns of a list header end (its dark edge), read along row y; and their widths."""
import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB'); y=int(sys.argv[2]); x0=int(sys.argv[3]) if len(sys.argv)>3 else 0
D=((0,0,0),(64,64,64)); e=[x for x in range(x0,im.width-1) if im.getpixel((x,y)) in D and im.getpixel((x-1,y))==(128,128,128) and im.getpixel((x+1,y))==(255,255,255)]
print(sys.argv[1].split('/')[-1],e,[b-a for a,b in zip(e,e[1:])])
