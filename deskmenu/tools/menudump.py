import sys,struct,os
def parse(d):
    ver,off=struct.unpack_from('<HH',d,0)
    if ver==1: return parse_ex(d)
    p=4+off; out=[]
    def items(p,depth):
        while p<len(d):
            fl,=struct.unpack_from('<H',d,p); p+=2
            if fl&0x10: idv=None
            else: idv,=struct.unpack_from('<H',d,p); p+=2
            e=d.index(b'\0\0',p)
            while (e-p)%2: e=d.index(b'\0\0',e+1)
            s=d[p:e].decode('utf-16le'); p=e+2
            sep = (s=='' and not fl&0x10 and idv==0) or fl&0x800
            print('  '*depth+('----' if sep else f'{s!r} id={idv} fl={fl:#x}'))
            if fl&0x10: p=items(p,depth+1)
            if fl&0x80: return p
        return p
    items(p,0)
def parse_ex(d):
    ver,off,hid=struct.unpack_from('<HHI',d,0); p=4+off
    def items(p,depth):
        while p<len(d):
            typ,st,idv,res=struct.unpack_from('<IIIH',d,p); p+=14
            e=p
            while d[e:e+2]!=b'\0\0': e+=2
            s=d[p:e].decode('utf-16le'); p=e+2
            p=(p+3)&~3
            sep = typ&0x800
            print('  '*depth+('----' if sep else f'{s!r} id={idv} st={st:#x}'))
            if res&1: p+=4; p=items(p,depth+1)
            if res&0x80: return p
        return p
    items(p,0)
for f in sys.argv[1:]:
    print('=== MENU',os.path.basename(f)); 
    try: parse(open(f,'rb').read())
    except Exception as ex: print('ERR',ex)
