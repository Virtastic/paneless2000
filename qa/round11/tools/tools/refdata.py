#!/usr/bin/env python3
"""refdata.py services|msinfo32|devmgmt|regedit : our own consoles with the CONTENTS of the Resource Kit's pictures (for measuring only, never
shipped). What still differs then is drawing, not contents. Runs in the test machine, against the installed modules."""
import sys, os
sys.path[:0] = ['/usr/local/lib/paneless/admintools', '/usr/lib/python3/dist-packages']
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk
import mmc, w2kui, w2kicons
what = sys.argv[1]
if os.environ.get('DBGW'):
    def dbg():
        for w in Gtk.Window.list_toplevels():
            def walk(x):
                if isinstance(x, Gtk.TreeView): print(type(x), [c.get_width() for c in x.get_columns()], x.get_allocated_width(), x.get_allocated_height(), x.get_preferred_height(), x.get_preferred_width(), file=open('/tmp/dbgw','a'))
                if isinstance(x, Gtk.Container): x.forall(walk)
            walk(w)
    GLib.timeout_add(1500, dbg)
SVC = '''RunAs Service|Enables starting processes under alternate credentials|Started|Automatic
Security Accounts Manager|Stores security information for local user accounts.|Started|Automatic
Server|Provides RPC support and file, print, and named pipe sharing.|Started|Automatic
Smart Card|Manages and controls access to a smart card inserted into a smart card reader attached to the computer.||Manual
Smart Card Helper|Provides support for legacy smart card readers attached to the computer.||Manual
System Event Notification|Tracks system events such as Windows logon, network, and power events.|Started|Automatic
Task Scheduler|Enables a program to run at a designated time.|Started|Automatic
TCP/IP NetBIOS Helper Service|Enables support for NetBIOS over TCP/IP (NetBT) service and NetBIOS name resolution.||Automatic
Telephony|Provides Telephony API (TAPI) support for programs that control telephony devices.|Started|Manual
Telnet|Allows a remote user to log on to the system and run console programs using the command line.||Manual
Uninterruptible Power Supply|Manages an uninterruptible power supply (UPS) connected to the computer.||Manual
Utility Manager|Starts and configures accessibility tools from one window||Manual
Windows Installer|||Manual
Windows Management Instrumentation|Provides system management information.|Started|Manual
Windows Management Instrumentation Driver Extensions|Provides systems management information to and from drivers.|Started|Manual
Windows Time|Sets the computer clock.|Started|Automatic
Workstation|Provides network connections and communications.|Started|Automatic'''
if what == 'serviceprops':
    import snap_services as s, systemd, procnames
    class R:
        pass
    r = R(); r.display, r.description, r.startup, r.unit, r.exec, r.name, r.status, r.logon, r.active = 'TCP/IP NetBIOS Helper Service', 'Enables support for NetBIOS over TCP/IP (NetBT) service and NetBIOS name resolution.', 'Automatic', 'ssh.service', '', 'LmHosts', '', 'LocalSystem', ''
    systemd.unit_props = lambda u: {'ActiveState': 'inactive', 'LoadState': 'loaded'}
    systemd.exec_line = lambda p: 'x'; procnames.program = lambda x: 'C:\\WINNT\\System32\\services.exe'
    w2kui.init_css(); d = s.ServiceProperties(None, None, r); d.connect('destroy', Gtk.main_quit); Gtk.main(); sys.exit()
if what == 'services':
    import snap_services as s
    import systemd
    class R:
        pass
    rows = []
    for k in range(int(sys.argv[2]) if len(sys.argv) > 2 else 48):
        r = R(); r.display, r.description, r.status, r.startup, r.logon, r.unit, r.active, r.name = 'A%03d' % k, '', '', 'Manual', 'LocalSystem', 'a%d.service' % k, '', ''; rows.append(r)
    for l in SVC.splitlines():
        a = l.split('|'); r = R(); r.display, r.description, r.status, r.startup, r.logon, r.unit, r.active, r.name = a[0], a[1], a[2], a[3], 'LocalSystem', 'ssh.service', '', a[0]; rows.append(r)
    s.ServicesView._list = staticmethod(lambda: rows)
    s.ServicesView._sens = lambda self: {'start': True, 'stop': False, 'pause': False, 'resume': False, 'restart': False}
    node = s.make_node(True)
    win = mmc.MMCWindow('Services', 'services', [node], show_tree=False, size=(640, 480), help_text='')
    def go():
        v = win.view
        n = len(v.store)
        if n:
            i = next(j for j, row in enumerate(v.store) if row[1].startswith('TCP/IP'))
            v.tv.set_cursor(Gtk.TreePath(i), None, False); v.tv.grab_focus()
            a = v.widget.get_vadjustment(); a.set_value(a.get_upper())
        return False
    GLib.timeout_add(1500, go)
elif what == 'msinfo32':
    import snap_sysinfo as s
    s.summary = lambda: [tuple(l.split('|')) for l in '''OS Name|Microsoft Windows 2000 Professional
Version|5.0.2195  Build 2195
OS Manufacturer|Microsoft Corporation
System Name|RIX-TEXT-PC
System Manufacturer|Dell Computer Corporation
System Model|OptiPlex GX1 450MTbr+
System Type|X86-based PC
Processor|x86 Family 6 Model 5 Stepping 2 GenuineIntel ~450 Mhz
BIOS Version|Phoenix ROM BIOS PLUS Version 1.10 A04
Windows Directory|C:\\WINNT
Locale|United States
Time Zone|Pacific Standard Time
Total Physical Memory|130,616 KB
Available Physical Memory|52,704 KB
Total Virtual Memory|442,544 KB
Available Virtual Memory|297,456 KB
Page File Space|311,928 KB'''.splitlines()]
    s.main()
    sys.exit()
elif what == 'regedit':
    import regedit as r
    K = r.Key
    def leaf(*n): return [K(x, [K('a')] if x[0] != '-' else [], []) if x[0] != '-' else K(x[1:], [], []) for x in n]
    ms = K('Microsoft', [K('a')], [r.sz('', None)]); ms._vals = [r.sz('', '(value not set)')]
    soft = K('SOFTWARE', leaf('Classes', 'Clients', 'INTEL') + [ms] + leaf('ODBC', 'Policies', '-Program Groups', '-Secure', 'Voice', 'Windows 3.1 Migration Status'))
    hklm = K('HKEY_LOCAL_MACHINE', leaf('HARDWARE', 'SAM', '-SECURITY') + [soft] + leaf('SYSTEM'))
    root = K('My Computer', leaf('HKEY_CLASSES_ROOT', 'HKEY_CURRENT_USER') + [hklm] + leaf('HKEY_USERS', 'HKEY_CURRENT_CONFIG'))
    r.build_root = lambda: root
    w = r.RegEdit(); w.connect('destroy', Gtk.main_quit); w.show_all()
    def go():
        def find(it, name):
            m = w.tstore
            c = m.iter_children(it)
            while c is not None:
                if m[c][1] == name: return c
                c = m.iter_next(c)
        it = w.tstore.get_iter_first()
        for n in ('HKEY_LOCAL_MACHINE', 'SOFTWARE', 'Microsoft'):
            w.tree.expand_row(w.tstore.get_path(it), False); it = find(it, n)
        w.tree.set_cursor(w.tstore.get_path(it), None, False); w.tree.grab_focus()
        return False
    GLib.timeout_add(1200, go); Gtk.main(); sys.exit()
elif what == 'devmgmt':
    import snap_devmgr as s
    import devices
    CL = ('Computer', 'Disk drives', 'Display adapters', 'DVD/CD-ROM drives', 'Floppy disk controllers', 'Floppy disk drives', 'IDE ATA/ATAPI controllers', 'Keyboards',
          'Mice and other pointing devices', 'Monitors', 'Network adapters', 'Ports (COM & LPT)', 'Sound, video and game controllers', 'System devices', 'Universal Serial Bus controllers')
    def populate(self):
        self.store.clear()
        root = self.store.append(None, [w2kicons.surface('devmgr'), 'Computer1', None])
        for c in CL:
            it = self.store.append(root, [w2kicons.surface(devices.CLASS_ICONS.get(c, 'dev-unknown')), c, ('class', c)]); self.store.append(it, [None, 'x', None])
        self.tv.expand_row(self.store.get_path(root), False)
    s.DevMgrView.populate = populate
    s.main(); sys.exit()
mmc.run_console(win)
