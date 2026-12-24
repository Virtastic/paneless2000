import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB'); k=int(sys.argv[2]) if len(sys.argv)>2 else 2
W,H=im.size; bg=im.getpixel((W//2*0+ 10*k, H-60*k)) if False else (58,110,165)
# icon image column band: centre of first column
xs=None
rows=[]
for y in range(H):
    n=sum(1 for x in range(0,120*k) if sum(abs(a-b) for a,b in zip(im.getpixel((x,y)),bg))>40)
    rows.append(n)
# blocks of non-empty rows
bl=[];inb=False
for y,n in enumerate(rows):
    if n and not inb: s=y; inb=True
    if not n and inb: bl.append((s,y)); inb=False
print([(a/k,b/k) for a,b in bl])
