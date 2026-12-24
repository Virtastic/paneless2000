import sys
from PIL import Image,ImageDraw,ImageFont
P,T="/path/to/paneless2000/",sys.argv[1]+"/"
F=ImageFont.load_default()
def row(out,items):
    ims=[(t,Image.open(f).convert("RGB").crop(b)) for t,f,b in items]
    W=sum(max(i.width,len(t)*7)+12 for t,i in ims)+12; H=max(i.height for _,i in ims)+36
    o=Image.new("RGB",(W,H),(255,255,255)); d=ImageDraw.Draw(o); x=12
    for t,i in ims:
        d.text((x,6),t,(0,0,0),font=F); o.paste(i,(x,24)); x+=max(i.width,len(t)*7)+12
    o.save(P+"taskbar2/"+out); print(out,o.size)
R=P+"qa/refs/toasty_w2kfademenus.png"
row("compare-menu-paint-1x.png",[("real (fading in)",R,(80,45,325,325)),("ours",T+"paint.png",(80,45,325,325))])
U=P+"wmpolish/refs/win2k-en-sysmenu-unixwiz.gif"; J=P+"wmpolish/refs/win2k-ja-sysmenu-edit-submenu.gif"
row("compare-taskbutton-menu-1x.png",[("real system menu (window caption)",U,(0,0,170,210)),("ours: normal",T+"tm/normal.png",(140,430,360,600)),("ours: maximized",T+"tm/maximized.png",(140,430,360,600)),("ours: minimized",T+"tm/minimized.png",(140,430,360,600)),("ours: fixed size",T+"tm/second.png",(300,430,520,600))])
row("compare-taskbutton-menu-2x.png",[("ours at 2x",T+"tm2/inactive.png",(200,880,900,1200))])
row("compare-console-menu-1x.png",[("real",U,(0,0,180,210)),("real (Japanese)",J,(0,0,330,250)),("ours",T+"con2.png",(60,115,400,365))])
C=P+"startmenu/refs/toasty-startmenu-cascade.png"
row("compare-empty-1x.png",[("real: 25 px right of the widest name",C,(200,170,535,480)),("ours: (Empty), 25 px",T+"ex1/startup.png",(170,320,485,580)),("ours: Network, 25 px",T+"ex1/settings2.png",(170,395,550,500)),("ours: Printers, 25 px",T+"ex1/settings3.png",(170,395,500,500))])
row("compare-empty-2x.png",[("ours at 2x: (Empty), 50 px",T+"ex2/startup.png",(340,640,970,1160)),("ours at 2x: Printers, 50 px",T+"ex2/settings3.png",(340,790,1000,1000))])
row("compare-desktop-menu-2x.png",[("ours at 2x",T+"ot2/desk2.png",(580,180,1280,580))])
