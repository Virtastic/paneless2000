"""ln.py PICTURE x0,x1 y0-y1[,y..] : rows of a picture as letters (W white, . face, s shadow, d dark, # black, N navy)"""
import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB'); m={(255,255,255):'W',(212,208,200):'.',(128,128,128):'s',(64,64,64):'d',(0,0,0):'#',(10,36,106):'N'}
x0,x1=map(int,sys.argv[2].split(','))
for part in sys.argv[3].split(','):
    a=part.split('-')
    for y in range(int(a[0]),int(a[-1])+1): print('%3d'%y,''.join(m.get(im.getpixel((x,y)),'?') for x in range(x0,min(x1,im.width))))
