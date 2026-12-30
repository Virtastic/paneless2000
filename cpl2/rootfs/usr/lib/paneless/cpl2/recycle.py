"""Recycle Bin Properties: Global (shell32 dialog 1045) and a page for each hard disk (1046).

Kept in ~/.config/paneless/recyclebin.json, read by Explorer (fileops.bin_setting): global, nuke, confirm, drives {letter: nuke}.
The size of the bin is not limited here, so its slider is grey."""
import json
import os
import sys

from cplbase import GLib, Sheet
import w2kdlg

sys.path.append('/usr/lib/paneless-explorer')
CONF = os.path.join(GLib.get_user_config_dir(), 'paneless', 'recyclebin.json')
PAGE = (212, 188)


def load():
    try:
        with open(CONF, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def size_text(n):
    for unit, d in (('GB', 1 << 30), ('MB', 1 << 20)):
        if n >= d:
            v = n / d
            return ('%.2f' if v < 10 else '%.1f' if v < 100 else '%d') % v + ' ' + unit
    return '%d KB' % (n >> 10)


class RecycleBin(Sheet):
    def __init__(self, *_):
        super().__init__('Recycle Bin Properties', 'user-trash', width=w2kdlg.mx(PAGE[0]) + 16, apply_cb=self.save)
        self.conf = load()
        g = self.glob = self.page_of('1045')
        self.drives = {}
        import shellns
        old = self.conf.get('drives') if isinstance(self.conf.get('drives'), dict) else {}
        w2kdlg.add_page(self, g, 'Global')
        for letter, name, root, _icon, kind, _obj in shellns.DRIVES.list():
            p = root.get_path() if root is not None else '/' if letter == 'C' else None
            if not p or letter != 'C' and kind != 'Local Disk':
                continue
            pg = self.drives[letter] = self.page_of('1046')
            for cid in (1003, 1004):
                pg.move_ctrl(cid, w=w2kdlg.mx(80))
            try:
                st = os.statvfs(p)
                pg.text(1003, size_text(st.f_blocks * st.f_frsize))
            except OSError:
                pass
            pg.text(1004, 'Not limited')
            pg.check(1006, bool(old.get(letter, False)))
            w2kdlg.add_page(self, pg, name)
        g.check(1009, not self.conf.get('global', True))
        g.check(1010, self.conf.get('global', True))
        g.check(1006, self.conf.get('nuke', False))
        g.check(1012, self.conf.get('confirm', True))
        self.sync()
        g.w[1010].connect('toggled', lambda *_: self.sync())
        for pg in [g] + list(self.drives.values()):
            pg.watch(self.changed)
        self.show_all()

    @staticmethod
    def page_of(did):
        pg = w2kdlg.DlgPage('shell32', did)
        pg.dw, pg.dh = PAGE
        pg.set_size_request(w2kdlg.mx(PAGE[0]), w2kdlg.my(PAGE[1]))
        for cid in (1007, 1008, 1011):
            pg.sensitive(cid, False)
        return pg

    def sync(self):
        one = self.glob.check(1010)
        self.glob.sensitive(1006, one)
        for pg in self.drives.values():
            pg.sensitive(1006, not one)

    def save(self):
        d = dict(load())
        d.pop('percent', None)
        drives = d.get('drives') if isinstance(d.get('drives'), dict) else {}
        drives.update({k: pg.check(1006) for k, pg in self.drives.items()})
        d.update({'global': self.glob.check(1010), 'nuke': self.glob.check(1006), 'confirm': self.glob.check(1012), 'drives': drives})
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        with open(CONF + '.new', 'w', encoding='utf-8') as f:
            json.dump(d, f)
        os.replace(CONF + '.new', CONF)
