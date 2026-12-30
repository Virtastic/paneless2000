"""tabs.py: presses Tab through the new windows and prints the numbers of the controls in that order (test machine)"""
import sys, types
sys.argv = sys.argv[:1]; sys.path.insert(0, '/usr/local/lib/paneless/admintools')
import gi; gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk
import pwd, w2kui; w2kui.init_css()
win = Gtk.Window(title='Owner'); win.show_all()
def walk(d, g, name):
    out = []
    for _ in range(25):
        f = d.get_focus(); c = next((c for c, w in g.w.items() if w is f or isinstance(w, Gtk.ComboBox) and f and f.is_ancestor(w)), None)
        if out and c == out[0]: break
        out.append(c); d.child_focus(Gtk.DirectionType.TAB_FORWARD)
    print(name, out, flush=True)
def spin():
    for _ in range(40):
        while Gtk.events_pending(): Gtk.main_iteration()
        GLib.usleep(10000)
import snap_users as u, snap_events as e, snap_services as s, regedit, systemd, tpl
v = types.SimpleNamespace(win=win, job=lambda *a: None)
x = u.SetPassword(v, pwd.getpwnam('test')); spin(); walk(x.d, x.d.page, 'Set Password'); x.d.destroy()
x = u.NewUser(v); x.e[0].set_text('a'); spin(); walk(x.d, x.g, 'New User'); x.d.destroy()
systemd.call_async = lambda *a: None
x = s.ServiceControl(win, types.SimpleNamespace(unit='cron.service', display='x'), 'start', lambda ok: None); spin(); walk(x.d, x.d.page, 'Service Control'); x._close()
box = Gtk.Box(); win.add(box); w = Gtk.Label(label='x'); box.add(w)
x = e.FindDialog(win, types.SimpleNamespace(node=types.SimpleNamespace(title='System Log'), events=[], widget=w)); spin(); walk(x, x.g, 'Event Viewer Find'); x.destroy()
real = tpl.dlg
def dlg(*a, **k):
    d = real(*a, **k)
    if a[2] == 106:
        d.run = lambda: (d.page.w[1150].set_text('a'), spin(), walk(d, d.page, 'Registry Find'), 0)[3]
    return d
tpl.dlg = dlg
r = regedit.RegEdit(); r.show_all(); spin(); r.find()
