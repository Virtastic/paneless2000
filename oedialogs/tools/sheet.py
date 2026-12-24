# contact sheet of dialog screenshots cropped to a WxH window centred on the screen. usage: sheet.py out.png W H cols shot...
import sys
from PIL import Image
out,W,H,n=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]); f=sys.argv[5:]
s=Image.new("RGB",(n*(W+6),((len(f)+n-1)//n)*(H+6)),"white")
for k,p in enumerate(f):
    i=Image.open(p).convert("RGB"); x=(i.width-W)//2; y=(i.height-H)//2; s.paste(i.crop((x,y,x+W,y+H)),((k%n)*(W+6),(k//n)*(H+6)))
s.save(out); print(s.size)
