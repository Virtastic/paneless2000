"""four.py NAME...   the whole screens side by side, in work/shots/s3.png"""
import sys, os
from PIL import Image
B=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/work/shots/'; n=sys.argv[1:]
o=Image.new('RGB',(2*810,(len(n)+1)//2*510),'white')
for i,a in enumerate(n): o.paste(Image.open(B+a+'.png').convert('RGB').resize((800,500)),(i%2*810,i//2*510))
o.save(B+'s3.png')
