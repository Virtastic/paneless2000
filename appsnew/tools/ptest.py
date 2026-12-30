import sys; sys.path.insert(0,'/usr/lib/paneless-accessories')
from w2k.common import Gtk, GLib
from w2k.pulse import Pulse
n=[0]
def ch():
    n[0]+=1; print('change',n[0],'def',p.default_sink,p.default_source)
    for d in (p.sinks,p.sources,p.inputs):
        for l in d.values(): print('  ',l.kind,l.index,l.name,'%.1f'%l.volume,'%.2f'%l.balance,l.mute,l.can_balance,getattr(l,'description',getattr(l,'app','')),getattr(l,'port',''),getattr(l,'monitor',''),hex(getattr(l,'card',0)),l.map.channels)
p=Pulse(ch)
def a(): s=[x for x in p.sinks.values() if x.name==p.default_sink][0]; p.set_volume(s,150,-0.5); return False
GLib.timeout_add(1000,a); GLib.timeout_add(1800,Gtk.main_quit); Gtk.main()
