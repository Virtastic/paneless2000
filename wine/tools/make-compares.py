import sys
from PIL import Image, ImageDraw, ImageFont
def font(sz):
    for f in ('/usr/share/fonts/TTF/DejaVuSans.ttf','/usr/share/fonts/dejavu/DejaVuSans.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        try: return ImageFont.truetype(f, sz)
        except Exception: pass
    return ImageFont.load_default()
F=font(13)
def panel(img, label, note):
    w,h=img.size; W=max(w, 360)
    out=Image.new('RGB',(W+20,h+64),(255,255,255)); d=ImageDraw.Draw(out)
    d.text((10,6),label,fill=(0,0,0),font=font(15)); d.text((10,26),note,fill=(80,80,80),font=F)
    out.paste(img,(10,50)); return out
def compare(out, left, right):
    H=max(left.size[1],right.size[1]); W=left.size[0]+right.size[0]+10
    o=Image.new('RGB',(W,H),(255,255,255)); o.paste(left,(0,0)); o.paste(right,(left.size[0]+10,0))
    ImageDraw.Draw(o).line([(left.size[0]+4,0),(left.size[0]+4,H)],fill=(160,160,160),width=2); o.save(out)
def crop(p,box): return Image.open(p).convert('RGB').crop(box)
S='/var/tmp/paneless-wine/shots/'; Q=sys.argv[1]; O=sys.argv[2]
compare(O+'compare-wait-box.png',
  panel(Image.open(Q+'win2k-setup-progress-guidebook.png').convert('RGB'),'Real Windows 2000 (GUIdebook)','Setup progress page: same Installer icon, wording style, bar'),
  panel(crop(S+'r2-wait-b.png',(450,315,835,482)),'PANELESS: first start of a Windows program','"Please wait while Windows configures <program>"'))
compare(O+'compare-error-box.png',
  panel(Image.open(Q+'win2k-message-box-guidebook.png').convert('RGB'),'Real Windows 2000 (GUIdebook)','Win2K message box: icon, text, centred 75x23 OK'),
  panel(crop(S+'r2-netmiss6.png',(326,335,960,462)),'PANELESS: .NET program, Wine Mono missing','Win2K loader wording (KB 316091 / 326019)'))
compare(O+'compare-explorer-icons.png',
  panel(Image.open(Q+'win2k-explorer-guidebook.png').convert('RGB'),'Real Windows 2000 (GUIdebook)','Explorer, Large Icons'),
  panel(crop(S+'r2-exp1.png',(336,152,944,620)),'PANELESS: Explorer with the programs\' own icons','hello.exe, hello.ico, nsistest-setup.exe: from the files'))
