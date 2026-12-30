"""make-osk-data.py WORK OUT PROJECT: makes keys.json and the small pictures of the On-Screen Keyboard (share/paneless-accessories/osk) from the CD's osk.exe.
WORK holds what was taken out of osk.exe: tables.json (its four key tables by address: 128 records each, as numbers), res/*.bmp (its bitmaps by name),
MENUKEYUP.png and MENUKEYDN.png (its two icons). The finished files are in the project; this is only needed to make them again."""
import json, cairo, os, re, struct, sys
S=sys.argv[1]+'/'; O=sys.argv[2]+'/'
t=json.load(open(S+'tables.json'))
names={'101':'0x10076ef','102':'0x10101a5','106':'0x100bbb1','block':'0x1003238'}
out={}
for k,v in names.items():
    rows=[]
    for r in t[v][:118]:
        if r[11]==4 or r[8]==0: continue
        # lower, upper, pic, y, x, h, w, kind, show, letter, scan codes
        rows.append([r[0],r[1],r[3],r[5],r[6],r[7],r[8],r[10],r[11],r[13],[c for c in r[14:18]]])
    out[k]=rows
with open(O+'keys.json','w') as f:
    f.write('{'+',\n'.join('"%s": [\n%s]'%(k,',\n'.join(json.dumps(r) for r in v)) for k,v in out.items())+'}\n')
def bmp(n):
    import subprocess
    p=subprocess.run(['magick',S+'res/%s.bmp'%n,'-depth','8','ppm:-'],stdout=-1).stdout
    h=p.split(b'\n',3); w,hh=map(int,h[1].split()); return w,hh,h[3]
def mask(n,name,on):
    w,h,px=bmp(n); s=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h); d=s.get_data(); st=s.get_stride()
    c=0
    for y in range(h):
        for x in range(w):
            v=px[3*(y*w+x):3*(y*w+x)+3]
            if on(v): struct.pack_into('<I',d,y*st+4*x,0xffffffff); c+=1
    s.mark_dirty(); s.write_to_png(O+name+'.png'); print(n,name,w,h,c)
w=lambda v:min(v)>230
for n,m in (('IDB_UP','up'),('IDB_DOWN','down'),('IDB_LEFT','left'),('IDB_RIGHT','right'),('IDB_KANJI','kanji'),('IDB_KANA','kana'),('IDB_HENKAN','henkan'),('IDB_MHENKAN','mhenkan'),('IDB_BITMAP7','eisu')): mask(n,m,w)
flag=eval(re.search(r'FLAG = (\[.*?\])',open('%s/popups/tools/build_osk.py'%sys.argv[3]).read(),re.S)[1])
W=max(map(len,flag)); s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,len(flag)); d=s.get_data()
C=dict(k=0xff000000,r=0xffff0000,g=0xff00ff00,b=0xff0000ff,y=0xffffff00)
for y,l in enumerate(flag):
    for x,c in enumerate(l):
        if c in C: struct.pack_into('<I',d,y*s.get_stride()+4*x,C[c])
s.mark_dirty(); s.write_to_png(O+'flag.png')
for src,m in (('MENUKEYUP','menu'),('MENUKEYDN','menu-dn')):
    import subprocess; subprocess.run(['magick',S+src+'.png','-trim','+repage','PNG32:'+O+m+'.png'])
