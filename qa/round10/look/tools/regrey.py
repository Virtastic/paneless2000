"""regrey.py REF OUT [x0,y0,w,h]: the Resource Kit's pictures were taken with the Windows Classic colours (grey 192, title 000080): the same window in Windows
Standard colours, so that the comparison counts places and shapes, not the colour scheme. Exact colours only, nothing is blended."""
import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB')
if len(sys.argv)>3:
    x,y,w,h=map(int,sys.argv[3].split(',')); im=im.crop((x,y,x+w,y+h))
c=sorted(im.getcolors(1<<20),reverse=True)[:8]; print(c)
M={(192,192,192):(212,208,200),(0,0,128):(10,36,106),(0,0,132):(10,36,106),(198,195,198):(212,208,200),(132,130,132):(128,128,128),(223,223,223):(212,208,200)}
px=im.load()
for y in range(im.height):
    for x in range(im.width):
        v=px[x,y]
        if v in M: px[x,y]=M[v]
im.save(sys.argv[2])
