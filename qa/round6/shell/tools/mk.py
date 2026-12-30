# mk.py QDIR CDX CDX2 OUT : finished pictures from the CD's icon groups, sizes like the other paneless-* icons
import sys,os; q,X,X2,OUT=sys.argv[1:]; sys.path.insert(0,q); sys.argv=["x",X+"/shell32.dll"]
_a=sys.argv; import peres
from PIL import Image
sys.argv=["x",q,"y",X+"/shell32.dll"]; from icons import get
T=[("apps/paneless-ncpa-folder",X+"/netshell.dll","0"),("apps/paneless-wab",X2+"/wab.exe",None),("apps/paneless-mobsync",X2+"/mobsync.exe",None),("apps/paneless-osk",X+"/osk.exe","APP_OSK"),("apps/paneless-utilman",X+"/utilman.exe",None),
 ("categories/applications-administration",X+"/main.cpl",500),("places/preferences-desktop-font",X+"/main.cpl",400),("apps/paneless-folder-options",X+"/appwiz.cpl",1504),
 ("apps/paneless-history-day",X+"/shdocvw.dll",20783),("apps/paneless-history-site",X+"/shdocvw.dll",20785),("apps/paneless-history-site-open",X+"/shdocvw.dll",20784)]
nn=lambda im,f: im.resize((im.width*f,im.height*f),Image.NEAREST)
def pad(im,s):
    c=Image.new("RGBA",(s,s),(0,0,0,0)); c.paste(im,((s-im.width)//2,(s-im.height)//2)); return c
def sv(im,*p):
    p=os.path.join(OUT,*p); os.makedirs(os.path.dirname(p),exist_ok=True); im.save(p,optimize=True)
for name,f,k in T:
    r=peres.PE(f).res; k=sorted(r[14],key=str)[0] if k is None else next(x for x in r[14] if str(x).strip("#'")==str(k)); g={w:get(r,k,w,4 if "osk" in name else 8) for w in (16,32,48)}; print(name,k,[w for w in g if g[w]])
    a=g[16] or g[32].resize((16,16),Image.LANCZOS); b=g[32] or nn(a,2); c=g[48] or (nn(g[16],3) if g[16] else pad(b,48))
    for s,im in ((16,a),(32,b),(48,c),(22,pad(a,22)),(24,pad(a,24))):
        sv(im,"usr/share/icons/Win2K/%dx%d"%(s,s),name+".png"); sv(nn(im,2),"usr/share/icons/Win2K/%dx%d@2"%(s,s),name+".png")
r=peres.PE(X+"/explorer.exe").res
for n,k in (("startmenu-customize",107),("startmenu-clear",108)):
    b=get(r,k,32); a=get(r,k,16) or b.resize((16,16),Image.NEAREST)
    for im,s in ((b,""),(a,"-16")):
        sv(im,"usr/share/paneless/shell2",n+s+".png"); sv(nn(im,2),"usr/share/paneless/shell2",n+s+"@2.png")
