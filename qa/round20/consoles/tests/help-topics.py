"""In the machine, in the user's session: every item of every console leads to a topic of Windows Help that exists and is in its contents."""
import os, re, sys
sys.path.insert(0, '/usr/local/lib/paneless/admintools')
import gi
for x in ('Gtk', 'Gdk'): gi.require_version(x, '3.0')
import mmc, snap_certs, snap_compmgmt, snap_events, snap_gpedit, snap_perf, snap_secpol, snap_services, snap_sysinfo
H = '/usr/share/paneless/help/'
listed = set(re.findall(r'(?m)^[^#|]*\|(\S+\.htm)', open(H + 'contents.txt').read()))
bad = n = 0
def topic(x):
    while x is not None:
        if x.icon in mmc.TOPICS: return mmc.TOPICS[x.icon] + '.htm'
        x = x.parent
def walk(x, depth=0):
    global bad, n
    n += 1; t = topic(x)
    if t not in listed or not os.path.exists(H + 'topics/' + str(t)): bad += 1; print('NO TOPIC', x.path_titles(), t)
    elif depth < 3: print('  ' * depth + x.title, '->', t)
    for c in x.children(): walk(c, depth + 1)
for m in (snap_compmgmt.make_tree, snap_secpol.make_node, snap_gpedit.make_node, snap_certs.make_node): walk(m())
walk(snap_perf.SysmonNode(None))
for f in listed | {'mmc.htm'}:
    for l in re.findall(r'href="([^":]+\.htm)"', open(H + 'topics/' + f).read()):
        if not os.path.exists(H + 'topics/' + l): bad += 1; print('dead link', f, l)
print(n, 'items,', bad, 'without a topic'); sys.exit(bad > 0)
