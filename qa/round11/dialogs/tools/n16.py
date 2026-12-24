"""n16.py OURS REAL : the difference once ours has the 16 colours of the real picture (dark shadow is black there), without the title bar"""
import sys
from PIL import Image
a,b=[Image.open(p).convert('RGB') for p in sys.argv[1:3]]
pal=sorted({b.getpixel((x,y)) for x in range(b.size[0]) for y in range(b.size[1])}); print(len(pal),'colours')
W,H=min(a.size[0],b.size[0]),min(a.size[1],b.size[1]); m={}
def q(c):
    if c==(0x40,0x40,0x40): return (0,0,0)
    if c==(0xf5,0xdb,0x95): return (255,255,0)
    return c
pts=[(x,y) for y in range(22,H) for x in range(W) if q(a.getpixel((x,y)))!=b.getpixel((x,y))]
print(len(pts),'px differ'); 
left=set(pts); 
while left:
    todo=[left.pop()]; g=[]
    while todo:
        p=todo.pop(); g.append(p)
        for dx in range(-6,7):
            for dy in range(-3,4):
                n=(p[0]+dx,p[1]+dy)
                if n in left: left.discard(n); todo.append(n)
    xs=[p[0] for p in g]; ys=[p[1] for p in g]; print('  %d px at (%d, %d, %d, %d)'%(len(g),min(xs),min(ys),max(xs)+1,max(ys)+1), a.getpixel(g[0]),b.getpixel(g[0]))
