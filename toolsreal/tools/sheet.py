"""sheet.py OUT COLUMNS X,Y,W,H NAME...   crops work/shots/NAME.png and puts them side by side"""
import sys, os
from PIL import Image
B=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/work/shots/'
out, n, box = sys.argv[1], int(sys.argv[2]), [int(v) for v in sys.argv[3].split(',')]
im=[Image.open(B+a+'.png').convert('RGB').crop((box[0],box[1],box[0]+box[2],box[1]+box[3])) for a in sys.argv[4:]]
w,h=box[2],box[3]; s=Image.new('RGB',(n*(w+6),((len(im)+n-1)//n)*(h+6)),'white')
for i,p in enumerate(im): s.paste(p,(i%n*(w+6),i//n*(h+6)))
s.save(B+out+'.png')
