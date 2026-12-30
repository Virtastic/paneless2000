# Reference label crops from a genuine Win2K 800x600 @96DPI screenshot (PANELESS repo: Screenshots/win2k.png)
from PIL import Image
import os
REF=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','research','win2k.png')
LABELS=[("My Documents",(0,37,76,53),(255,255,255)),
        ("My Computer",(0,112,76,128),(255,255,255)),
        ("My Network",(0,187,76,202),(255,255,255)),
        ("Places",(0,201,76,215),(255,255,255)),
        ("Recycle Bin",(0,262,76,278),(255,255,255)),
        ("Internet",(0,337,76,352),(255,255,255)),
        ("Explorer",(0,351,76,365),(255,255,255)),
        ("Connect to",(0,412,76,427),(255,255,255)),
        ("the Internet",(0,426,76,441),(255,255,255)),
        ("12:12 PM",(730,579,792,596),(0,0,0)),
]
def mask(img, fg=None):
    img=img.convert('RGB'); px=img.load(); w,h=img.size; s=set()
    for y in range(h):
        for x in range(w):
            p=px[x,y]
            if (p==fg) if fg is not None else (sum(p)<384): s.add((x,y))
    return s
def ref_masks():
    im=Image.open(REF).convert('RGB')
    return [(t,im.crop(b),mask(im.crop(b),fg)) for t,b,fg in LABELS]
def norm(s):
    mx=min(x for x,y in s); my=min(y for x,y in s); return {(x-mx,y-my) for x,y in s}
def best_xor(a,b,r=3):
    a=norm(a); b=norm(b); best=None
    for dx in range(-r,r+1):
        for dy in range(-r,r+1):
            d=len(a^{(x+dx,y+dy) for x,y in b})
            if best is None or d<best[0]: best=(d,dx,dy)
    return best
def bbox(s):
    xs=[x for x,y in s]; ys=[y for x,y in s]; return (min(xs),min(ys),max(xs)+1,max(ys)+1)
