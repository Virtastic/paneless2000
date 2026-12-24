"""menus.py FILE.dll: prints all menu resources of a Windows file with their letters and command numbers."""
import struct,sys
def res(d,want):
    pe=struct.unpack_from("<I",d,60)[0]; n=struct.unpack_from("<H",d,pe+6)[0]; opt=struct.unpack_from("<H",d,pe+20)[0]
    rva=struct.unpack_from("<I",d,pe+24+96+16)[0]; secs=[struct.unpack_from("<IIII",d,pe+24+opt+40*i+8) for i in range(n)]
    off=lambda r:next(r-va+ro for vs,va,rs,ro in secs if va<=r<va+max(vs,rs)); b=off(rva)
    def ent(o):
        a,c=struct.unpack_from("<HH",d,o+12)
        return [struct.unpack_from("<II",d,o+16+8*i) for i in range(a+c)]
    for t,o in ent(b):
        if t!=want: continue
        for i,o2 in ent(b+(o&0x7fffffff)):
            for l,o3 in ent(b+(o2&0x7fffffff)):
                r,s=struct.unpack_from("<II",d,b+o3); yield i,d[off(r):off(r)+s]
def s16(d,p):
    e=p
    while d[e:e+2]!=b"\0\0": e+=2
    return d[p:e].decode("utf-16le"),e+2
def std(d,p,ind):
    while True:
        f=struct.unpack_from("<H",d,p)[0]; p+=2; i=None
        if not f&0x10: i=struct.unpack_from("<H",d,p)[0]; p+=2
        t,p=s16(d,p); print("  "*ind+(t or "---").replace("\t","  [")+("" if i is None else "   #%d"%i)+(" >" if f&0x10 else ""))
        if f&0x10: p=std(d,p,ind+1)
        if f&0x80: return p
def ex(d,p,ind):
    while True:
        ty,st,i,f=struct.unpack_from("<IIIH",d,p); p+=14; t,p=s16(d,p); p=(p+3)&~3
        print("  "*ind+(t or "---").replace("\t","  [")+"   #%d"%i+(" >" if f&1 else ""))
        if f&1: p+=4; p=ex(d,p,ind+1)
        if f&0x80: return p
d=open(sys.argv[1],"rb").read()
for i,m in res(d,4):
    print("MENU",i&0x7fffffff)
    try:
        v,h=struct.unpack_from("<HH",m,0)
        (ex(m,4+h,1) if v==1 else std(m,4,1))
    except Exception as e: print("  !!",e)
