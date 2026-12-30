"""Disk Management: Change Drive Letter and Path, All Drive Paths, View > Settings (dmdskres.dll) and what they keep.

The letters are those of My Computer (branding/ drive-letter gives them out through udev). paneless-admintools-helper drive-letter
writes a volume's own letter into /etc/paneless/drive-letters.conf, so it has it again whenever it comes back.
"""
import json
import math
import os
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import privileged  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

RUN = '/run/paneless-drives'
FILE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'diskmgmt.json')
TITLE = 'Disk Management'
COLORS = (('Black', '#000000'), ('Dark Blue', '#000080'), ('Dark Green', '#008000'), ('Dark Cyan', '#008080'), ('Dark Red', '#800000'),
          ('Dark Magenta', '#800080'), ('Dark Yellow', '#808000'), ('Dark Gray', '#808080'), ('Light Gray', '#C0C0C0'), ('Blue', '#0000FF'),
          ('Green', '#00FF00'), ('Cyan', '#00FFFF'), ('Red', '#FF0000'), ('Magenta', '#FF00FF'), ('Yellow', '#FFFF00'), ('White', '#FFFFFF'))
REGIONS = (('unalloc', 'Unallocated', 'Black'), ('primary', 'Primary Partition', 'Dark Blue'), ('extended', 'Extended Partition', 'Dark Green'),
           ('free', 'Free Space', 'Green'), ('logical', 'Logical Drive', 'Blue'))
PATTERNS = ('Solid', 'Horizontal', 'Vertical', 'Forward Diagonal', 'Backward Diagonal', 'Cross', 'Diagonal Cross')
START = {'top': 'volumes', 'bottom': 'graph', 'disks': 'same', 'regions': 'log', 'look': {}}


def load():
    try:
        with open(FILE, encoding='utf-8') as f:
            got = json.load(f)
        return {k: got[k] if type(got.get(k)) is type(v) else v for k, v in START.items()}
    except (OSError, ValueError, AttributeError):
        return dict(START, look={})


def save(o):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE + '.new', 'w', encoding='utf-8') as f:
        json.dump(o, f, indent=1)
    os.replace(FILE + '.new', FILE)


def look(o, kind):
    """(name of the colour, pattern) of a kind of region"""
    std = next((c for k, _t, c in REGIONS if k == kind), 'Dark Blue')
    name, pat = (list(o['look'].get(kind) or ()) + [std, 'Solid'])[:2]
    return name if name in dict(COLORS) else std, pat if pat in PATTERNS else 'Solid'


def fill(cr, x, y, w, h, o, kind):
    """The coloured bar of a region"""
    name, pat = look(o, kind)
    c = Gdk.RGBA()
    c.parse(dict(COLORS)[name])
    color = (c.red, c.green, c.blue)
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    cr.set_source_rgb(*(color if pat == 'Solid' else (1, 1, 1)))
    cr.paint()
    if pat != 'Solid':
        cr.set_antialias(1)
        cr.set_source_rgb(*color)
        cr.set_line_width(1)
        x, y, w, h = int(x), int(y), int(w) + 1, int(h) + 1
        if pat in ('Horizontal', 'Cross'):
            for i in range(0, h, 3):
                cr.rectangle(x, y + i, w, 1)
        if pat in ('Vertical', 'Cross'):
            for i in range(0, w, 4):
                cr.rectangle(x + i, y, 1, h)
        cr.fill()
        for i in range(-h, w + h, 4):
            if pat in ('Forward Diagonal', 'Diagonal Cross'):
                cr.move_to(x + i, y)
                cr.line_to(x + i + h, y + h)
            if pat in ('Backward Diagonal', 'Diagonal Cross'):
                cr.move_to(x + i, y + h)
                cr.line_to(x + i + h, y)
        cr.stroke()
    cr.restore()


def shares(sizes, how):
    """What part of the width each of `sizes` gets"""
    if not sizes or how == 'same':
        return [1.0 / len(sizes)] * len(sizes) if sizes else []
    v = [max(1.0, math.log2(max(s, 1) / 1048576 + 2)) if how == 'log' else max(s, 1) for s in sizes]
    return [x / sum(v) for x in v]


# ---------------------------------------------------------------- View > Settings
class Settings(w2kui.PropertySheet):
    def __init__(self, view):
        super().__init__(view.win, 'Settings', width=-1)
        import tpl
        self.set_modal(True)
        self.view, self.quiet = view, False
        self.look = {k: list(look(view.opt, k)) for k, _t, _c in REGIONS}
        a = self.a = tpl.page(self, 'dmdskmgr', 347)
        b = self.b = tpl.page(self, 'dmdskmgr', 139)
        self.tv, _m = tpl.listbox(a, 306, [t for _k, t, _c in REGIONS])
        for cid, names in ((146, [c for c, _h in COLORS]), (148, PATTERNS)):
            a.combo(cid, list(names), 0)
            a.w[cid].connect('changed', self.chosen, cid)
        self.tv.get_selection().connect('changed', self.item)
        self.tv.set_cursor(Gtk.TreePath(0))
        self.radio = {'disks': {'log': 141, 'linear': 1194, 'same': 140}, 'regions': {'log': 144, 'linear': 1195, 'same': 143}}
        for what, ids in self.radio.items():
            b.check(ids.get(view.opt[what], ids['same']), True)
            for i in ids.values():
                b.w[i].connect('toggled', self.changed)
        self.on_apply = self.store
        self.show_all()

    def kind(self):
        p, _c = self.tv.get_cursor()
        return REGIONS[p.get_indices()[0] if p else 0][0]

    def item(self, *_):
        _m, it = self.tv.get_selection().get_selected()
        if it is None:
            return
        self.quiet = True
        c, p = self.look[REGIONS[_m.get_path(it)[0]][0]]
        self.a.w[146].set_active([n for n, _h in COLORS].index(c))
        self.a.w[148].set_active(PATTERNS.index(p))
        self.quiet = False

    def chosen(self, w, cid):
        i = w.get_active()
        if not self.quiet and i >= 0:
            self.look[self.kind()][0 if cid == 146 else 1] = COLORS[i][0] if cid == 146 else PATTERNS[i]
            self.changed()

    def store(self):
        o = self.view.opt
        o['look'] = {k: list(v) for k, v in self.look.items()}
        for what, ids in self.radio.items():
            o[what] = next((k for k, i in ids.items() if self.b.check(i)), 'same')
        save(o)
        self.view.relook()
        return True


# ---------------------------------------------------------------- letters
def taken():
    """The letters that something has: drives, and the network drives of this user"""
    out = {'A', 'B', 'C'}
    try:
        for l in os.listdir(RUN):
            if len(l) == 1:
                with open(os.path.join(RUN, l)) as f:
                    if os.path.exists('/sys/class/block/' + (f.read().strip() or '-')):
                        out.add(l)
    except OSError:
        pass
    try:
        sys.path.append('/usr/lib/paneless-explorer')
        import netdrives
        out |= {str(d['letter'])[:1].upper() for d in netdrives.load()['drives']}
    except Exception:                                # no network drives, or a damaged list of them
        pass
    return out


def can_change(v):
    return v is not None and bool(v.letter) and v.letter != 'C' and v.mount != '/' and not (v.mount or '').startswith('/boot')


def _list(tv, titles, rows):
    m = Gtk.ListStore(object, *[str] * len(titles))
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_model(m)
    tv.set_headers_visible(len(titles) > 1)
    for i, (t, w) in enumerate(titles):
        c = Gtk.TreeViewColumn(t)
        if i == 0:
            pb = Gtk.CellRendererPixbuf()
            c.pack_start(pb, False)
            w2kui.surface_attr(c, pb, 0)
        r = Gtk.CellRendererText()
        c.pack_start(r, True)
        c.add_attribute(r, 'text', i + 1)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(w)
        tv.append_column(c)
    for r in rows:
        m.append([w2kicons.surface('drive-cd' if r[0].rom else 'drive-removable' if r[0].removable else 'drive-hd')] + list(r[1:]))
    if len(m):
        tv.set_cursor(Gtk.TreePath(0))
    return m


def change(view, v):
    """Change Drive Letter and Path"""
    import tpl
    name = v.volname or v.path
    d = tpl.dlg(view.win, 'dmdskmgr', 363, 'Change Drive Letter and Paths for %s' % name)
    p, now = d.page, [v.letter]

    def show():
        _list(p.w[306], (('Path', 330),), [(v, now[0] + ':')])

    def edit():
        e = tpl.dlg(d, 'dmdskmgr', 361, 'Edit Drive Letter or Path')
        q = e.page
        q.text(263, 'Edit the drive letter or drive path for %s.' % name)
        used = taken()
        free = [l for l in 'DEFGHIJKLMNOPQRSTUVWXYZ' if l not in used or l == now[0]]
        q.combo(266, [l + ':' for l in free], free.index(now[0]) if now[0] in free else 0)
        q.check(1160, True)
        for i in (1104, 1102, 1103):                 # folders as paths of a volume are set up by the system itself here
            q.sensitive(i, False)
        e.show_all()
        q.w[266].grab_focus()
        ok, new = e.run() == tpl.OK, free[q.w[266].get_active()]
        e.destroy()
        if not ok or new == now[0]:
            return
        if w2kui.msgbox(d, 'Changing the drive letter of a volume may cause programs to no longer run. Are you sure you want to change this '
                        'drive letter?', 'Confirm', 'warning', ('_Yes', '_No'), 1) != 0:
            return
        done, err = privileged.run('drive-letter', v.path, new)
        if done:
            now[0] = new
            view.refresh()
            d.set_title('Change Drive Letter and Paths for %s' % name.replace('(%s:)' % v.letter, '(%s:)' % new))
            show()
        elif err:
            w2kui.msgbox(d, err, TITLE, 'error')
    p.click(1091, edit)
    p.w[306].connect('row-activated', lambda *_: edit())
    p.sensitive(1090, False)                         # it has its letter, and folders cannot be added
    p.sensitive(1093, False)                         # without a letter a drive could not be opened any more
    show()
    d.show_all()
    d.run()
    d.destroy()


def all_paths(view):
    """View > All Drive Paths"""
    import tpl
    d = tpl.dlg(view.win, 'dmdskmgr', 398)
    p = d.page
    rows = [(v, '%s:' % v.letter, v.volname or v.path) for v in view.vols if v.letter]
    _list(p.w[1164], (('Drive Paths', 150), ('Volumes', 240)), rows)
    p.sensitive(1093, False)
    d.show_all()
    d.run()
    d.destroy()
