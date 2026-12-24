# rightgap.py: right-hand space of Start menu submenus: last ink column of the widest name -> the menu's outer right edge
import sys
from PIL import Image
def m(name, f, y0, y1, xa, xb, dark, K=1):      # rows y0..y1, search between xa and xb; dark = test for ink
    im=Image.open(f).convert("RGB"); w=[max(x for x in range(xa,xb) if dark(im.getpixel((x,y)))) if any(dark(im.getpixel((x,y))) for x in range(xa,xb)) else -1 for y in range(y0,y1)]
    return max(w)
def edge(f,y,x,K=1):                            # outer right edge: the last #404040 (or black) column right of x in row y
    im=Image.open(f).convert("RGB")
    for i in range(x,im.width):
        a=im.getpixel((i,y))
        if max(a)<=80 and max(a)-min(a)<8 and all(im.getpixel((i,y+d))==a for d in (-3,-2,-1,1,2,3)): return i
black=lambda c: max(c)<70
grey=lambda c: c==(128,128,128)
for name,f,y0,y1,xa,xb,ink,K in eval(sys.argv[1]):
    r=m(name,f,y0,y1,xa,xb,ink); e=None
    im=Image.open(f).convert("RGB")
    # menu edge: right of the text, first column that is dark over the whole row height
    for x in range(r+2*K,min(im.width,r+60*K)):
        col=[im.getpixel((x,y)) for y in range(y0,y1)]
        if all(max(c)<=80 for c in col): e=x; break
    while e is not None and max(im.getpixel((e+1,(y0+y1)//2)))<=80: e+=1
    print(name,"last ink",r,"outer edge",e,"gap",None if e is None else e-r)
