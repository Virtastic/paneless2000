import sys,glob
from PIL import Image
S="/tmp/paneless-scratch/t3/"; P=sys.argv[1]; K=int(sys.argv[3]) if len(sys.argv)>3 else 1
fs=sorted(glob.glob(S+sys.argv[2]+"/*.ppm"))
B=(0,574,60,600)
def bx(im): h=im.height; return im.convert("RGB").crop((0,h-26*K,60*K,h))
def diff(a,b):
    d=[(x,y) for y in range(a.height) for x in range(a.width) if a.getpixel((x,y))!=b.getpixel((x,y))]
    return "%d px"%len(d)+(str((min(x for x,y in d),min(y for x,y in d),max(x for x,y in d),max(y for x,y in d))) if d else "")
real=bx(Image.open(P+"/startmenu/refs/gbg-startmenu-logoff-highlight.png")); realup=bx(Image.open(P+"/startmenu/refs/gbg-desktop-firstrun-start-raised.png"))
if K>1: real=real.resize((60,26)); 
if K>1:
    real=Image.open(P+"/startmenu/refs/gbg-startmenu-logoff-highlight.png").convert("RGB").crop(B).resize((60*K,26*K),0); realup=Image.open(P+"/startmenu/refs/gbg-desktop-firstrun-start-raised.png").convert("RGB").crop(B).resize((60*K,26*K),0)
ims=[bx(Image.open(f)) for f in fs]; Z=6//K
for f,i in zip(fs,ims): print(f[-9:-4],"vs real down",diff(real,i)," vs real up",diff(realup,i))
o=Image.new("RGB",((60*6+8)*(len(ims)+2),26*6),"white")
for n,i in enumerate([realup,real]+ims): o.paste(i.resize((360,156),0),(n*368,0))
o.save(S+"btn.png")
