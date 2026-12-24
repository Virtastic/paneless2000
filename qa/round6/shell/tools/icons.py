# icons.py QDIR OUT file... : contact sheet of all 32x32 icon groups
import sys,struct,io; q,out,*fs=sys.argv[1:]; sys.path.insert(0,q); sys.argv=["x",fs[0]]
from PIL import Image,ImageDraw
import peres
def get(r,k,w,top=8):
    b=r[14][k]; n=struct.unpack_from("<H",b,4)[0]; c=[]
    for j in range(n):
        e=b[6+14*j:20+14*j]; c.append((e[0] or 256,struct.unpack_from("<H",e,6)[0],struct.unpack_from("<H",e,12)[0],e))
    c=[x for x in c if x[0]==w and x[1]<=top and x[2] in r[3]]
    if not c: return None
    x=max(c,key=lambda x:x[1]); m=Image.open(io.BytesIO(struct.pack("<HHH",0,1,1)+x[3][:12]+struct.pack("<I",22)+r[3][x[2]])); m.load(); return m.convert("RGBA")
if __name__=="__main__":
    L=[]
    for f in fs:
        r=peres.PE(f).res
        for k in sorted(r.get(14,{}),key=str):
            m=get(r,k,32)
            if m: L.append((f.split("/")[-1][:8],k,m))
    n=16; im=Image.new("RGB",(n*76,(len(L)+n-1)//n*66),(212,208,200)); d=ImageDraw.Draw(im)
    for i,(f,k,m) in enumerate(L):
        x,y=i%n*76+4,i//n*66+4; im.paste(m.resize((48,48),0),(x,y),m.resize((48,48),0)); d.text((x,y+49),"%s %s"%(f[:6],k),fill=(0,0,0))
    im.save(out)
