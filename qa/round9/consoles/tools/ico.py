"""ico.py OUTDIR FILE... : every icon group as .ico and every bitmap as .bmp"""
import sys,struct,os
sys.path.insert(0,'whatsthis/tools')
from pe import PE
out=sys.argv[1]
for f in sys.argv[2:]:
    p=PE(f); res={}
    b0=os.path.basename(f)
    for t,n,l,b in p.resources(): res[(t,n)]=b
    for (t,n),b in res.items():
        if t==14:
            cnt=struct.unpack_from('<H',b,4)[0]; hdr=struct.pack('<HHH',0,1,cnt); off=6+16*cnt; body=b''
            for i in range(cnt):
                w,h,c,r,pl,bc,sz,iid=struct.unpack_from('<BBBBHHIH',b,6+14*i); d=res[(3,iid)]
                hdr+=struct.pack('<BBBBHHII',w,h,c,r,pl,bc,len(d),off+len(body)); body+=d
            open('%s/%s_%s.ico'%(out,b0,n),'wb').write(hdr+body)
        if t==2:
            hs,w,h,pl,bc,comp,si,_,_,cu,_=struct.unpack_from('<IiiHHIIiiII',b,0)
            if hs!=40: continue
            pal=(cu or (1<<bc if bc<=8 else 0))*4
            open('%s/%s_bmp%s.bmp'%(out,b0,n),'wb').write(b'BM'+struct.pack('<IHHI',14+len(b),0,0,14+hs+pal)+b)
