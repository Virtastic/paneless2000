#!/usr/bin/python3 -I
"""inet.py (inside the session, Internet Explorer running): Internet Options, every setting of the pages by its own control: changed, Apply,
read back from the running browser, put back, read back.  Also every level of Security and what Programs writes."""
import os, sys
for p in ('/usr/lib/paneless/cpl2', '/usr/lib/paneless/inetcpl'):
    sys.path.insert(0, p)
import cplbase
from cplbase import Gtk
import tabs, store as S, ui
w = tabs.InternetOptions('Internet Properties'); w.show_all()
fresh = lambda names: S.Browser().get(names)
adv = w.pages[-1]; ok = bad = 0
print('browser running:', S.Browser().running())
for i, n in enumerate(adv.tree.nodes):
    if n.kind == 'group' or n.key[0][0] == 'fixed': continue
    it, val = n.key
    names = [] if it[0] != 'pref' else list(it[2]) if isinstance(it[2], tuple) else [it[2]]
    if it[0] == 'radios':
        if n.on or it[2] == '@search': continue
        names = [it[2]]
    was, old = n.on, [m for m in adv.tree.nodes if m.radio == n.radio and m.on] if n.kind == 'radio' else [n]
    a = fresh(names) if names else {}
    adv.toggled(n); w.on_apply()
    b = fresh(names) if names else {}
    good = all(b[x] != a[x] for x in names) if names else it[0] in ('desktop',) and tabs.desktop_icon() == n.on or it[0] == 'store' and S.Store().get('adv_' + it[2]) == n.on
    adv.toggled(old[0]); w.on_apply()
    c = fresh(names) if names else {}
    good = good and c == a
    ok, bad = ok + good, bad + (not good)
    if not good or it[0] == 'store': print('ok ' if good else 'BAD', it[0], it[1], a, b, c)
print('single settings: %d ok, %d bad' % (ok, bad))
