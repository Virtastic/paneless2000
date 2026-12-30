import re, os, time
OUT="/path/to/paneless2000/qa/round11/tools/ours2x"; FULL="/tmp/paneless-scratch/r11-tools/full"
def wins():
    o=sh("wmctrl -lG"); r={}
    for l in o.splitlines():
        p=l.split(None,7)
        if p[1]=="-1": continue
        r[p[0]]=p[7] if len(p)>7 else ""
    return r
def geo(i):
    o=sh("xwininfo -id %s; xprop -id %s _NET_FRAME_EXTENTS _GTK_FRAME_EXTENTS"%(i,i))
    x=int(re.search(r"Absolute upper-left X:\s+(-?\d+)",o)[1]);y=int(re.search(r"Absolute upper-left Y:\s+(-?\d+)",o)[1])
    w=int(re.search(r"Width: (\d+)",o)[1]);h=int(re.search(r"Height: (\d+)",o)[1])
    m=re.search(r"_NET_FRAME_EXTENTS\(CARDINAL\) = (\d+), (\d+), (\d+), (\d+)",o); l,rr,tt,b=[int(v) for v in m.groups()] if m else (0,0,0,0)
    return x-l,y-tt,w+l+rr,h+tt+b
def grab(name,i=None,park=(2300,1450),wait=0.6):
    if park: t.m.move(*park)
    time.sleep(wait); im=t.m.screen(FULL+"/"+name+".png")
    if i is None: i=sh("xprop -root _NET_ACTIVE_WINDOW").split()[-1]
    x,y,w,h=geo(i) if isinstance(i,str) else i
    im.crop((x,y,x+w,y+h)).save(OUT+"/"+name+".png"); print(name,(x,y,w,h)); return x,y,w,h
def run(cmd,title=None,to=25):
    old=set(wins()); sh("(setsid %s >/dev/null 2>&1 &)"%cmd); e=time.time()+to
    while time.time()<e:
        n=[(i,v) for i,v in wins().items() if i not in old and (not title or re.search(title,v))]
        if n: time.sleep(1.2); return n[-1][0]
        time.sleep(0.4)
    print("no window for",cmd,wins()); return None
def closeall():
    for k in range(3):
        for i in wins(): sh("wmctrl -i -c "+i)
        time.sleep(0.8)
        if not wins(): return
    print("left",wins())
def size(i,w,h):
    x,y,ow,oh=geo(i); sh("wmctrl -i -r %s -e 0,-1,-1,%d,%d"%(i,w-(ow-int(re.search(r"Width: (\d+)",sh("xwininfo -id "+i))[1])),h-(oh-int(re.search(r"Height: (\d+)",sh("xwininfo -id "+i))[1])))); time.sleep(.8); return geo(i)
def upd():
    print(sh("cd / && curl -s http://10.0.2.2:8175/t.tgz | tar xzf - -C / 2>&1 | tail -3",False))
def menu(i,keys,name,wait=1.5):
    sh("wmctrl -i -a "+i); time.sleep(.5); old=set(wins())
    for k in keys:
        t.m.key(*(k if isinstance(k,tuple) else (k,))); time.sleep(.45)
    time.sleep(wait); n=[j for j in wins() if j not in old]
    if n: grab(name,n[-1]); return n[-1]
    print("no dialog",name,wins()); t.m.move(2300,1450); t.m.screen(FULL+"/"+name+".png")
def runr(cmd,to=25):
    """through Start > Run: the program then belongs to the logged-on session (polkit)"""
    t.m.key("meta_l","r"); time.sleep(1.8); t.m.key("ctrl","a"); t.m.type(cmd); time.sleep(.4); old=set(wins()); t.m.key("ret"); e=time.time()+to
    while time.time()<e:
        n=[k for k,v in wins().items() if k not in old and v!="Run"]
        if n: time.sleep(1.5); return n[-1]
        time.sleep(.4)
    print("no window for",cmd,wins()); t.m.screen(FULL+"/runr.png")
