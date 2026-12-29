import os,sys,time; os.environ['NO_AT_BRIDGE']='1'
import gi; gi.require_version('Atspi','2.0'); from gi.repository import Atspi,GLib
Atspi.init(); d=Atspi.get_desktop(0); got=[]
def ev(e): got.append((e.type,e.source.get_name(),e.detail1))
l=Atspi.EventListener.new(ev)
for t in ('object:state-changed','object:property-change','object:children-changed','object:announcement','object:active-descendant-changed','object:value-changed'): l.register(t)
def w(a,k=0):
    c=a.get_component_iface(); e=a.get_extents(Atspi.CoordType.SCREEN)
    print(' '*k,a.get_role_name(),a.get_name(),(e.x,e.y,e.width,e.height),a.get_action_iface() and [a.get_action_name(i) for i in range(a.get_n_actions())], a.get_value_iface() and a.get_current_value())
    for i in range(a.get_child_count()): w(a.get_child_at_index(i),k+1)
for i in range(d.get_child_count()):
    a=d.get_child_at_index(i)
    print('app', a.get_name())
    if a.get_name()=='t-module.py':
        w(a); b=a.get_child_at_index(0).get_child_at_index(0); m=b.get_child_at_index(1); e=m.get_extents(Atspi.CoordType.SCREEN)
        print('at point:',m.get_accessible_at_point(e.x+30,e.y+4,Atspi.CoordType.SCREEN).get_name())
        b.get_child_at_index(0).do_action(0); m.get_child_at_index(0).do_action(0)
        GLib.timeout_add(1500,Atspi.event_quit); Atspi.event_main(); w(m); print(*got,sep='\n')
