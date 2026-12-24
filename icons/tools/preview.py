import sys, os, glob
from PIL import Image, ImageDraw
t=sys.argv[1]; out=sys.argv[2]
files=sorted(p for p in glob.glob(f'{t}/32x32/*/*.png') if not os.path.islink(p))
cols=12; cw,ch=100,110; rows=(len(files)+cols-1)//cols
sh=Image.new('RGB',(cols*cw,rows*ch),(0,128,128)); d=ImageDraw.Draw(sh)
for i,f in enumerate(files):
    x,y=(i%cols)*cw,(i//cols)*ch; n=os.path.basename(f)[:-4]; ctx=f.split('/')[-2]
    a=Image.open(f).convert('RGBA'); sh.paste(a,(x+2,y+2),a)
    b=Image.open(f'{t}/16x16/{ctx}/{n}.png').convert('RGBA'); sh.paste(b,(x+38,y+2),b)
    c=Image.open(f'{t}/16x16@2/{ctx}/{n}.png').convert('RGBA'); sh.paste(c,(x+58,y+2),c)
    p48=f'{t}/48x48/{ctx}/{n}.png'
    if os.path.exists(p48): e=Image.open(p48).convert('RGBA'); sh.paste(e,(x+2,y+38),e)
    g=Image.open(f'{t}/24x24/{ctx}/{n}.png').convert('RGBA'); sh.paste(g,(x+58,y+40),g)
    d.text((x+2,y+90),n[:16],fill=(255,255,255))
sh.save(out); print(len(files))
