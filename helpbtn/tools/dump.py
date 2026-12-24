# dump.py IMG X0 Y0 W H [scale]: ASCII pixel grid (W=#fff .=#d4d0c8 g=#808080 d=#404040 #=#000)
import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB'); x0,y0,w,h=map(int,sys.argv[2:6])
m={(255,255,255):'W',(212,208,200):'.',(128,128,128):'g',(64,64,64):'d',(0,0,0):'#'}
for y in range(y0,y0+h):
    print('%3d '%y+''.join(m.get(im.getpixel((x,y)),'?') for x in range(x0,x0+w)))
