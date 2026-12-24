"""Truth table of pixelbook-tablet's class Hinge:  python3 -I -B hinge-test.py"""
import importlib.machinery, importlib.util, os
f=os.path.join(os.path.dirname(os.path.abspath(__file__)),'rootfs/usr/local/bin/pixelbook-tablet')
l=importlib.machinery.SourceFileLoader('pt',f); m=importlib.util.module_from_spec(importlib.util.spec_from_loader('pt',l)); l.exec_module(m)
N=None
# steps: ('s0', on) = switch state at start, ('s', on) = switch event, ('k',) = key, angle or None = decide; expected result
CASES=[('open laptop, switch right',[('s0',0),120],0),('open laptop, switch stuck on tablet',[('s0',1),120],0),
 ('stuck on tablet, no angle sensor',[('s0',1),N],0),('wrong switch event, angle says laptop',[('s0',0),120,('s',1),120],0),
 ('folded: switch, then angle 355',[('s0',0),120,('s',1),355],1),('folded, hinge upright (angle unknown)',[('s0',0),120,('s',1),355,N],1),
 ('folded, volume key while the angle is unknown',[('s0',0),120,('s',1),355,N,('k',),N],1),
 ('wrong event without angle, then typing',[('s0',0),N,('s',1),N,('k',),N],0),('event without angle',[('s0',0),N,('s',1),N],1),
 ('unfolded again',[('s0',0),('s',1),355,('s',0),355],0),('stuck, but really folded at logon',[('s0',1),340],1),
 ('no switch: by angle',[210],1),('no switch: 170 on the way there',[120,170],0),('no switch: 170 on the way back',[210,170],1),
 ('no switch: unfolded',[210,170,150],0),('stuck on tablet, tent then laptop',[('s0',1),300,140],0)]
bad=0
for name,steps,want in CASES:
    h=m.Hinge()
    for s in steps:
        if isinstance(s,tuple): h.on_key() if s[0]=='k' else h.on_switch(bool(s[1]),first=s[0]=='s0')
        else: h.decide(s)
    ok=h.tablet==bool(want); bad+=not ok; print('ok  ' if ok else 'BAD ',name,'->','tablet' if h.tablet else 'laptop','(%s)'%h.why)
raise SystemExit(bad)
