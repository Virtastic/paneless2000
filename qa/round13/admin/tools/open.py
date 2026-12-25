"""open.py WHAT: shows one window of the consoles by itself, for measuring (test machine). WHAT: svc | setpw | newuser | results | advanced"""
import sys, types
sys.argv, what = [sys.argv[0]], sys.argv[1]
sys.path.insert(0, '/usr/local/lib/ment2k/admintools')
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk
import pwd, w2kui
w2kui.init_css()
win = Gtk.Window(title='Owner', default_width=700, default_height=520); win.connect('destroy', Gtk.main_quit); win.show_all()
def go():
    if what == 'svc':
        import snap_services as s, systemd
        systemd.call_async = lambda *a: None                    # nothing is started: the box only stands there
        s.ServiceControl(win, types.SimpleNamespace(unit='cron.service', display='Task Scheduler'), 'start', lambda ok: None)
    elif what == 'setpw':
        import snap_users as u
        v = types.SimpleNamespace(win=win, selected=lambda: pwd.getpwnam('test'), job=lambda *a, **k: None)
        u.UsersView.set_password(v)
    elif what == 'newuser':
        import snap_users as u
        u.NewUser(types.SimpleNamespace(win=win, job=lambda *a, **k: None))
    else:
        import sigverif as g
        m = g.Main.__new__(g.Main)
        g.Main.__init__(m)
        m.d.show()
        if what == 'advanced': m.advanced()
        else: m.results(12, [('/usr/bin/a%d.dll' % i, 5000, 1.7e9) for i in range(3)] + [('/usr/lib/ment2k/word', 1, 1.6e9)], [])
    return False
GLib.timeout_add(500, go)
Gtk.main()
