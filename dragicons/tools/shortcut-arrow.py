import struct,sys,os
sys.argv=['x']; src=open('dragicons/tools/make-drag-cursors.py').read().split("raw = {")[0]; exec(src)
from PIL import Image
R=res('/var/tmp/paneless-anim/cd/shell32.dll')
g={k[1]:v for k,v in R.items() if k[0]==14}; ic={k[1]:v for k,v in R.items() if k[0]==3}
def dib(d):
    hs,w,h,pl,bpp=struct.unpack_from('<IiiHH',d); h//=2; n=struct.unpack_from('<I',d,32)[0] or (1<<bpp if bpp<=8 else 0)
    pal=[d[hs+4*i:hs+4*i+3] for i in range(n)]; o=hs+4*n; st=(w*bpp+31)//32*4; ms=(w+31)//32*4; mo=o+st*h
    im=Image.new('RGBA',(w,h))
    for y in range(h):
        for x in range(w):
            r=(h-1-y); 
            if bpp==4: p=d[o+r*st+x//2]>>(0 if x&1 else 4)&15
            elif bpp==8: p=d[o+r*st+x]
            elif bpp==1: p=d[o+r*st+x//8]>>(7-x%8)&1
            b=pal[p]; m=d[mo+r*ms+x//8]>>(7-x%8)&1
            im.putpixel((x,y),(b[2],b[1],b[0],0 if m else 255))
    return im
for gid in (29,30,31):
    d=g[gid]; n=struct.unpack_from('<H',d,4)[0]
    for i in range(n):
        w,h,c,_,p,b,sz,i_=struct.unpack_from('<BBBBHHIH',d,6+14*i); print(gid,w,h,c,b,i_)
        im=dib(ic[i_]); im.save('%s/lnk-%d-%d-%d.png'%(os.environ['O'],gid,w,b)); print(im.getbbox())
