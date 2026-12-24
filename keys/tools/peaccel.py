#!/usr/bin/python3 -I
"""List RT_ACCELERATOR tables of a PE file (used on the Windows 2000 SP4 binaries already in the tree)."""
import sys, struct
VK = {8:'Backspace',9:'Tab',13:'Enter',19:'Pause',27:'Esc',32:'Space',33:'PgUp',34:'PgDn',35:'End',36:'Home',37:'Left',38:'Up',39:'Right',
      40:'Down',45:'Insert',46:'Delete',0x6a:'Num*',0x6b:'Num+',0x6d:'Num-',0xbb:'=',0xbd:'-'}
VK.update({0x6f+i:'F%d'%i for i in range(1,25)})
def main(path):
    d = open(path,'rb').read()
    pe = struct.unpack_from('<I',d,0x3c)[0]; n = struct.unpack_from('<H',d,pe+6)[0]; osz = struct.unpack_from('<H',d,pe+20)[0]
    secs = [struct.unpack_from('<IIII',d,pe+24+osz+40*i+8) for i in range(n)]
    off = lambda rva: next(p+rva-va for vs,va,rs,p in secs if va<=rva<va+max(vs,rs))
    root = off(struct.unpack_from('<I',d,pe+24+96+16)[0])
    def ents(o):
        a,b = struct.unpack_from('<HH',d,o+12)
        for i in range(a+b): yield struct.unpack_from('<II',d,o+16+8*i)
    for t,o in ents(root):
        if t != 9: continue
        for name,o2 in ents(root+(o&0x7fffffff)):
            for lang,o3 in ents(root+(o2&0x7fffffff)):
                rva,size = struct.unpack_from('<II',d,root+o3)
                p = off(rva); out=[]
                nm = name
                if name & 0x80000000:
                    q = root+(name&0x7fffffff); l=struct.unpack_from('<H',d,q)[0]; nm=d[q+2:q+2+2*l].decode('utf-16le')
                for i in range(size//8):
                    fl,key,cmd,_ = struct.unpack_from('<HHHH',d,p+8*i)
                    k = VK.get(key) if fl&1 else None
                    k = k or (chr(key) if 32<=key<127 else hex(key))
                    out.append('%s%s%s%s=%d' % ('Ctrl+'*bool(fl&8),'Alt+'*bool(fl&16),'Shift+'*bool(fl&4),k,cmd))
                print('%s accel %s lang %x: %s' % (path.split('/')[-1],nm,lang,', '.join(out)))
main(sys.argv[1])
