# check2x.py A1x.png B2x.png : caption-button area (right 44x24 at 1x) must be exact 2x2 pixel doubling
import sys
from PIL import Image
a=Image.open(sys.argv[1]).convert('RGB'); b=Image.open(sys.argv[2]).convert('RGB')
W1=a.size[0]; W2=b.size[0]
bad=blk=0
for y in range(3,22):
    for x in range(W1-44, W1-2):
        pa=a.getpixel((x,y)); X=W2-(W1-x)*2; Y=y*2
        q=[b.getpixel((X+i,Y+j)) for i in (0,1) for j in (0,1)]
        if len(set(q))!=1 and pa in [(255,255,255),(212,208,200),(128,128,128),(64,64,64),(0,0,0)]: blk+=1
        # ignore the title gradient (differs with width); compare only button grays/black/white
        if pa in [(255,255,255),(212,208,200),(128,128,128),(64,64,64),(0,0,0)] and q[0]!=pa: bad+=1
print(sys.argv[1].split('/')[-1], 'mismatch', bad, 'non-uniform 2x2 blocks on button pixels', blk)
