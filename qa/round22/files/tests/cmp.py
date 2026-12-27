"""cmp.py OUT PIC DLL ID [dx dy]: our window next to the original's template of the CD: every control's rectangle and text at the place it has there"""
import sys; sys.path.insert(0,'p/qa/round10/look/tools')
import dlgs
from PIL import Image, ImageDraw, ImageFont
import numpy as np
out,pic,dll,ident=sys.argv[1:5]; off=[int(v) for v in sys.argv[5:7]]
im=Image.open(pic).convert('RGB'); a=np.asarray(im).astype(int)
t=next(dlgs.parse(m) for i,m in dlgs.res(open('cd/%s.dll'%dll,'rb').read(),5) if str(i)==ident)
m=(abs(a-np.array([10,36,106])).sum(2)<14)
rows=[(int(m[y].sum()),y) for y in range(a.shape[0])]; best=None
for y in range(a.shape[0]-18):
    xs=np.nonzero(m[y:y+18,:].all(0))[0]
    if len(xs) and (best is None or xs.min()<0): best=(int(xs.min()),y); break
x0,y0=best; cx,cy=(x0,y0+19) if not off else (x0+off[0],y0+off[1])
W,H=round(t['w']*1.5),round(t['h']*1.625); print('client',cx,cy,W,H)
box=(cx-3,y0-3,cx+W+3,cy+H+3) if not off else (x0-3,y0-3,cx+W+12,cy+H+45)
our=im.crop(box); ref=our.copy(); d=ImageDraw.Draw(ref); wire=Image.new('RGB',our.size,(212,208,200)); w=ImageDraw.Draw(wire)
f=ImageFont.truetype('/usr/share/fonts/TTF/DejaVuSans.ttf',9)
for k,n,x,y,cw,ch,s,e,tx in t['ctrls']:
    r=[round(cx+x*1.5)-box[0],round(cy+y*1.625)-box[1]]; r+= [r[0]+round(cw*1.5)-1,r[1]+(round(ch*1.625) if k!='COMBOBOX' else 20)-1]
    d.rectangle(r,outline='red'); w.rectangle(r,outline='red'); w.text((r[0]+2,r[1]),str(tx).replace('&','')[:70],fill='black',font=f)
o=Image.new('RGB',(our.width*3+32,our.height+22),'white'); D=ImageDraw.Draw(o)
for i,(l,p) in enumerate((('Ours',our),('Template of the CD (%s.dll %s)'%(dll,ident),wire),('Both',ref))): D.text((8+i*(our.width+8),5),l,fill='black',font=f); o.paste(p,(8+i*(our.width+8),20))
o.save(out)
