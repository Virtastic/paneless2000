import sys, os
from PIL import Image
from refs import *
refs=ref_masks()
def load(d,i,scale=1):
    im=Image.open(f'{d}/{i}.png')
    if scale!=1: pass
    return mask(im)
def down2(s):  # 2x -> 1x: does the 2x render equal a nearest-doubled 1x? return (is_exact_double, halved mask)
    h={(x//2,y//2) for x,y in s}
    dbl={(2*x+a,2*y+b) for x,y in h for a in (0,1) for b in (0,1)}
    return dbl==s, h
for d in sys.argv[1:]:
    tot=0; totref=0; line=[]
    for i,(t,c,rm) in enumerate(refs):
        m=load(d,i)
        if d.endswith('_2x'):
            exact,m1=down2(m)
            # compare 2x against reference doubled
            rm2={(2*x+a,2*y+b) for x,y in rm for a in (0,1) for b in (0,1)}
            r=best_xor(rm2,m,6); tot+=r[0]; totref+=len(rm2)
            line.append(f"{t}:{r[0]}{'' if not exact else '(dbl)'}")
        else:
            r=best_xor(rm,m); tot+=r[0]; totref+=len(rm)
            rb=bbox(rm); mb=bbox(m)
            line.append(f"{t}:{r[0]} w{rb[2]-rb[0]}/{mb[2]-mb[0]}")
    print(f"{d:28s} mismatch {tot:5d}/{totref} px ({100*tot/totref:.1f}%)")
    print("    "+"  ".join(line))
