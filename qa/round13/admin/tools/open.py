"""open.py WHAT: shows one window of the consoles by itself, for measuring (test machine). WHAT: svc | setpw | newuser | results | advanced | user [N] | group | newgroup | logon | stopother | restartother (N = tab)"""
import sys, types
sys.argv, what, tab = [sys.argv[0]], sys.argv[1], int((sys.argv[2:] or ['0'])[0])
sys.path.insert(0, '/usr/local/lib/paneless/admintools')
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
    elif what in ('user', 'group', 'newgroup'):
        import snap_users as u, grp
        v = types.SimpleNamespace(win=win, refresh=lambda: None, job=lambda *a, **k: None)
        if what == 'user':
            u.UserProperties(v, next(p for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000)).nb.set_current_page(tab)
        elif what == 'group':
            u.GroupProperties(v, grp.getgrnam('sudo'))
        else:
            u.NewGroup(v)
    elif what in ('logon', 'stopother', 'restartother'):
        import snap_services as s
        n = s.make_node(True)
        import mmc
        w2 = mmc.MMCWindow('Services', 'services', [n], show_tree=False, size=(640, 480), help_text='')
        w2.show_all()
        def later():                                            # the console fills its list a moment after it opens
            v = w2.view
            if v is None:
                return True
            svc = next(r[-2] for r in v.store if r[-2].unit in ('avahi-daemon.service', 'cron.service'))
            if what == 'logon':
                s.ServiceProperties(w2, v, svc).nb.set_current_page(tab)
            else:
                print(v.ask_others(svc, what[:-5], ['Print Spooler', 'Fax Service', 'Task Scheduler']))
            return False
        GLib.timeout_add(1000, later)
    else:
        import sigverif as g
        m = g.Main.__new__(g.Main)
        g.Main.__init__(m)
        m.d.show()
        if what == 'advanced': m.advanced()
        else: m.results(12, [('/usr/bin/a%d.dll' % i, 5000, 1.7e9) for i in range(3)] + [('/usr/lib/paneless/word', 1, 1.6e9)], [])
    return False
GLib.timeout_add(500, go)
Gtk.main()
