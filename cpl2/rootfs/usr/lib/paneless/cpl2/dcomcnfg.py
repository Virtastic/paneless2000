"""Distributed COM Configuration (dcomcnfg.exe), to look at only.  The servers are those Windows programs have registered in Wine; Wine starts them on this
computer and has no Distributed COM over the network, so nothing about that can be set."""
import os
import re

import w2kdlg
from cplbase import Gdk, Gtk, cpl

M = 'dcomcnfg'


def T(n):
    return w2kdlg.S(M, n)


def servers():
    """[(name, type, path)] of the registered applications (HKEY_CLASSES_ROOT\\AppID and the classes that name one)"""
    keys, now = {}, None
    base = os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine')
    for name in ('system.reg', 'user.reg'):
        try:
            with open(os.path.join(base, name), encoding='utf-8', errors='replace') as f:
                for line in f:
                    if line.startswith('['):
                        m = re.match(r'\[Software\\\\Classes\\\\(?:Wow6432Node\\\\)?((?:AppID|CLSID)\\\\.*)\]', line, re.I)
                        now = keys.setdefault(m.group(1).replace('\\\\', '\\').lower(), {}) if m else None
                    elif now is not None:
                        m = re.match(r'(?:@|"([^"]*)")=(?:str\(\d\):)?"(.*)"$', line.rstrip('\n'))
                        if m:
                            now[(m.group(1) or '').lower()] = m.group(2).replace('\\\\', '\\').replace('\\"', '"')
        except OSError:
            continue
    out = {}
    for k, v in keys.items():
        if k.startswith('appid\\{') and k.count('\\') == 1:
            out[k[6:]] = [v.get('', ''), T(322) if v.get('localservice') else '', v.get('localservice', '')]
    for k, v in keys.items():
        if k.startswith('clsid\\') and k.count('\\') == 1 and v.get('appid', '').lower() in out:
            row, path = out[v['appid'].lower()], keys.get(k + '\\localserver32', {}).get('', '')
            row[0] = row[0] or v.get('', '')
            if path and not row[1]:
                row[1:] = [T(321), path]
    return sorted((n or i.upper(), t or T(320), p) for i, (n, t, p) in out.items() if n or p)


class Configuration(cpl.Sheet):
    def __init__(self):
        super().__init__('Distributed COM Configuration Properties', 'paneless-dcomcnfg', apply_cb=lambda: True)
        self.set_type_hint(Gdk.WindowTypeHint.NORMAL)
        p = self.apps = w2kdlg.DlgPage(M, 104)
        w2kdlg.add_page(self, p)
        q = w2kdlg.DlgPage(M, 105)
        w2kdlg.add_page(self, q)
        for c in (1006, 1059, 1007, 1025, 1026):
            q.sensitive(c, False)
        q.combo(1025, [T(308)], 0)
        q.combo(1026, [T(314)], 0)
        self.rows = servers()
        tv = p.w[1003]
        tv = tv if isinstance(tv, Gtk.TreeView) else tv.get_child()
        self.list = Gtk.ListStore(str)
        for r in self.rows:
            self.list.append([r[0]])
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        tv.set_headers_visible(False)
        tv.set_model(self.list)
        tv.get_selection().connect('changed', lambda s: p.sensitive(1000, s.get_selected()[1] is not None))
        tv.connect('row-activated', lambda *_: self.look())
        p.sensitive(1000, False)
        p.click(1000, self.look)
        self.tv = tv
        w2kdlg.fit_sheet(self)
        self.show_all()
        if self.rows:
            tv.set_cursor(Gtk.TreePath(0))

    def look(self):
        it = self.tv.get_selection().get_selected()[1]
        if it is None:
            return
        name, kind, path = self.rows[self.list.get_path(it)[0]]
        s = cpl.Sheet(name + ' Properties', 'paneless-dcomcnfg', parent=self, apply_cb=lambda: True)
        g = w2kdlg.DlgPage(M, 111)
        for c, t in ((1037, name), (1039, kind), (1040, path)):
            g.text(c, t)
        for c in (1042, 1044):
            if c in g.w:
                g.hide(c)
        if not path:
            g.hide(1043)
        g.combo(1025, [T(307)], 0)
        g.sensitive(1025, False)
        w2kdlg.add_page(s, g)
        w2kdlg.fit_sheet(s)
        s.show_all()
        s.present()
