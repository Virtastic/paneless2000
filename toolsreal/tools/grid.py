"""grid.py PREFIX COUNT COLUMNS X,Y,W,H SCALE   crops work/shots/PREFIXnn.png into one sheet, work/shots/s3.png"""
import sys, os
from PIL import Image
B=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/work/shots/'; p,n,c=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); x,y,w,h=[int(v) for v in sys.argv[4].split(',')]; f=float(sys.argv[5])
W,H=int(w*f),int(h*f); o=Image.new('RGB',(c*(W+6),(n+c-1)//c*(H+6)),'white')
for i in range(n):
    if os.path.exists(B+'%s%02d.png'%(p,i)): o.paste(Image.open(B+'%s%02d.png'%(p,i)).convert('RGB').crop((x,y,x+w,y+h)).resize((W,H)),(i%c*(W+6),i//c*(H+6)))
o.save(B+'s3.png')
