"""CPU of GTK module hooks: init, first window, and show+realize+map of 3000 widgets, per GTK3_MODULES value (in harness)."""
import os, statistics, subprocess, sys
SRC = '''
import time,sys
t0=time.process_time()
import gi; gi.require_version("Gtk","3.0")
from gi.repository import Gtk
t1=time.process_time()
def win(n):
    w=Gtk.Window(); g=Gtk.Grid(); w.add(g)
    for i in range(n):
        c=(Gtk.Button,Gtk.Label,Gtk.Entry,Gtk.CheckButton,Gtk.EventBox)[i%5]() ; g.attach(c,i%60,i//60,1,1)
    a=time.process_time(); w.show_all()
    while Gtk.events_pending(): Gtk.main_iteration()
    b=time.process_time()-a; w.destroy(); return b
a=win(5); b=win(3000)
print(t1-t0,a,b)
'''
mods = os.environ['PF_MODS'].split(':')
sets = [('none', '')] + [(os.path.basename(m).replace('libpaneless-', '')[:12], m) for m in mods] + [('all', ':'.join(mods))]
res = {k: [] for k, _ in sets}
for r in range(int(sys.argv[1])):
    for k, m in sets:
        e = dict(os.environ, GTK3_MODULES=m); o = subprocess.run([sys.executable, '-c', SRC], env=e, capture_output=True, text=True).stdout.split()
        res[k].append([float(x) * 1000 for x in o])
for k, v in res.items():
    print('%-14s import+init %6.1f ms  first small window %6.1f ms  3000 widgets %7.1f ms' % ((k,) + tuple(statistics.median(x[i] for x in v) for i in range(3))))
