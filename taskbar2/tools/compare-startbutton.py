from PIL import Image,ImageDraw
P="/path/to/paneless2000/"; T="/tmp/paneless-scratch/t3/"
R=P+"startmenu/refs/"
its=[("real, up",R+"gbg-desktop-firstrun-start-raised.png"),("ours, up",T+"m1/file.png"),("real, menu open",R+"gbg-startmenu-logoff-highlight.png"),("ours, menu open",T+"ot/start.png")]
o=Image.new("RGB",(4*150+12,70),(255,255,255)); d=ImageDraw.Draw(o)
ims=[Image.open(f).convert("RGB") for _,f in its]; ims=[i.crop((0,i.height-26,60,i.height)) for i in ims]
for n,((t,_),i) in enumerate(zip(its,ims)): d.text((12+n*150,6),t,(0,0,0)); o.paste(i,(12+n*150,26))
o.save(P+"taskbar2/compare-startbutton-1x.png")
df=lambda a,b:sum(a.getpixel((x,y))!=b.getpixel((x,y)) for x in range(60) for y in range(26)); print("up",df(ims[0],ims[1]),"open",df(ims[2],ims[3]))
