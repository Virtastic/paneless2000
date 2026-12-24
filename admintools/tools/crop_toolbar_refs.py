from PIL import Image
import sys
def snap(c):
    pal=[(0,0,0),(128,0,0),(0,128,0),(128,128,0),(0,0,128),(128,0,128),(0,128,128),(128,128,128),(192,192,192),(255,0,0),(0,255,0),(255,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,255)]
    return min(pal,key=lambda p:sum((a-b)**2 for a,b in zip(p,c)))
def cell(img,cx,cy,face):
    out=Image.new('RGBA',(16,16),(0,0,0,0))
    for y in range(16):
        for x in range(16):
            p=img.getpixel((cx-8+x,cy-8+y))
            if p!=face: out.putpixel((x,y),snap(p)+(255,))
    return out
a=Image.open('../refs/w2kadmin.png').convert('RGB'); face=(214,214,206)
# find vertical center: rows with non-face in props col range
def vc(img,x0,x1,y0,y1):
    rows=[y for y in range(y0,y1) if any(img.getpixel((x,y)) not in (face,) for x in range(x0,x1+1))]
    return rows
print(vc(a,227,242,27,48)); 
b=Image.open('../refs/w2kdevicemgr.png').convert('RGB')
print(vc(b,523,537,188,214))
import os
os.makedirs('tb',exist_ok=True)
for n,cx in (('back_dis',127),('fwd_dis',150),('up_dis',182),('showtree_on',205),('properties',235),('export',258),('help',289)):
    cell(a,cx,38,face).save('tb/%s.png'%n)
# devmgr scan: rows 195..209 → cy=202? cell 194..209 => cy=202
cell(b,531,202,face).save('tb/scan.png')
cell(b,461,202,face).save('tb/showtree_dm.png')
cell(b,492,202,face).save('tb/help_dm.png')
ims=sorted(os.listdir('tb'))
s=Image.new('RGBA',(len(ims)*18*8,16*8),(212,208,200,255))
for i,n in enumerate(ims):
    im=Image.open('tb/'+n).resize((128,128),Image.NEAREST); s.alpha_composite(im,(i*144,0))
s.save('tbsheet.png'); print(ims)
