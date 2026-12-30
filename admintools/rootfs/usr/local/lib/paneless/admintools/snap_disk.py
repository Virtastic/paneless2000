"""Disk Management snap-in (diskmgmt.msc): shows `lsblk -J -b`, changes disks through diskops.py (UDisks).

Drive letters are presentation only: the root file system is C:, other mounted file
systems get D:, E:, ... in disk order, then CD-ROM drives.  (Same rule as
volumes.drive_letters(), shared with Logical Drives.)
"""
import os
import subprocess

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402

import diskops  # noqa: E402
import paneless_a11y as a11y  # noqa: E402
import diskpages  # noqa: E402
import mmc  # noqa: E402
import volumes  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

HELP = ('Disk Management\n\nShows the disks and partitions of this computer. '
        'Drive C: is the volume that Windows is installed on. '
        'Right-click a partition or free space of another disk to format, delete or create a partition. The '
        'disk that Windows is installed on cannot be changed here.')

COLS = [(t, 100) for t in ('Volume', 'Layout', 'Type', 'File System', 'Status', 'Capacity', 'Free Space', '% Free', 'Fault Tolerance', 'Overhead')]
DISK_COLS = [('Disk', 90), ('Type', 80), ('Capacity', 80), ('Unallocated Space', 105), ('Status', 90)]
ROW_H, LABEL_W = 71, 100                  # measured on real pictures
SILVER = 192 / 255


class DiskGraph(Gtk.DrawingArea):
    def __init__(self, view):
        super().__init__()
        self.view = view
        self.hits = []
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        a11y.items(self, self.parts, self.pick, 'list', 'Disks')

    def parts(self):
        """for a screen reader: each disk with its lines and each region with what stands in it"""
        out, sel = [], self.view.sel_volume or self.view.sel_free
        regions = iter(enumerate(self.hits))
        for n, d in enumerate(getattr(self, 'disks', [])):
            out.append(a11y.item('d%d' % n, 'label', ', '.join([d['title']] + [t for t in d['lines'] if t]), 0, n * ROW_H, LABEL_W, ROW_H))
            for p in d['parts']:
                k, (x, y, w, h, vol, free) = next(regions, (0, (0, 0, 0, 0, None, None)))
                out.append(a11y.item('r%d' % k, 'list item', ', '.join(t.strip() for t in ([vol.volname] if vol else []) + (p['lines'][1:] if p['bold'] else p['lines']) if t.strip()), x, y, w, h,
                                     'ps' + ('S' if sel is not None and (vol or free) is sel else '')))
        return out

    def pick(self, key):
        if key[:1] == 'r' and int(key[1:]) < len(self.hits):
            self.view.select_volume(*self.hits[int(key[1:])][4:])

    def set_disks(self, disks):
        self.disks = disks
        self.set_size_request(-1, max(1, len(disks)) * ROW_H)
        self.queue_draw()

    def _text(self, cr, x, y, w, text, bold=False, paper=False):
        lay = PangoCairo.create_layout(cr)
        fd = Pango.FontDescription('Tahoma 8')
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        lay.set_font_description(fd)
        lay.set_text(text, -1)
        lay.set_width(int(max(1, w) * Pango.SCALE))
        lay.set_ellipsize(Pango.EllipsizeMode.END)
        if paper and text:                          # the letters of a selected region stand on white
            cr.set_source_rgb(1, 1, 1)
            cr.rectangle(x, y, *lay.get_pixel_size())
            cr.fill()
            cr.set_source_rgb(0, 0, 0)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        return lay.get_pixel_size()[1]

    def _draw(self, w, cr):
        W = w.get_allocated_width()
        cr.set_source_rgb(SILVER, SILVER, SILVER)
        cr.paint()
        self.hits = []

        def bar(x, y, wd, h, c):
            cr.set_source_rgb(c, c, c)
            cr.rectangle(x, y, wd, h)
            cr.fill()
        sel = self.view.sel_volume or self.view.sel_free
        opt, disks = self.view.opt, getattr(self, 'disks', [])
        wide = diskpages.shares([sum(p['size'] for p in d['parts']) for d in disks], opt['disks'])
        for n, disk in enumerate(disks):
            y = n * ROW_H
            bar(0, y, W, 1, 1)
            bar(0, y, 1, ROW_H, 1)
            bar(LABEL_W, y, 1, ROW_H, 1)
            bar(LABEL_W + 2, y + 1, 1, ROW_H - 1, 0)
            bar(0, y + ROW_H - 1, W, 1, 0)
            icon = w2kicons.surface('disk-cd' if disk['cdrom'] else 'volume')
            cr.set_source_surface(icon, 9, y + 5)
            cr.paint()
            cr.set_source_rgb(0, 0, 0)
            self._text(cr, 26, y + 8, LABEL_W - 28, disk['title'], bold=True)
            for k, line in enumerate(disk['lines']):
                self._text(cr, 8, y + 21 + 13 * k, LABEL_W - 8, line)
            parts = disk['parts']
            x0, aw = LABEL_W + 4, W - LABEL_W - 6
            if opt['disks'] != 'same':
                aw = max(min(aw, 70 * max(1, len(parts))), int(aw * wide[n] / max(wide)))
            part = diskpages.shares([p['size'] for p in parts], opt['regions'])
            inside = [i for i, p in enumerate(parts) if p.get('ext')]
            minw = 55
            free_w = max(0, aw - minw * len(parts) - (6 if inside else 0))
            x, frame = x0, None
            for i, p in enumerate(parts):
                pw = int(minw + free_w * part[i])
                if inside and i == inside[0]:
                    frame = x
                    x += 3
                if p is parts[-1]:
                    pw = x0 + aw - x - (3 if inside and i == inside[-1] else 0)
                self.region(cr, bar, x, y + 4, pw, p, opt, sel is not None and (p.get('vol') or p.get('free')) is sel)
                self.hits.append((x, y + 4, pw, ROW_H - 8, p.get('vol'), p.get('free')))
                x += pw
                if inside and i == inside[-1]:      # the extended partition: a frame of 3 px
                    for r in ((frame, y + 1, x + 3 - frame, 3), (frame, y + 67, x + 3 - frame, 3), (frame, y + 1, 3, 69), (x, y + 1, 3, 69)):
                        diskpages.fill(cr, *r, opt, 'extended')
                    x += 3
        return False

    def region(self, cr, bar, x, y, w, p, opt, sel):
        """One region, 63 px high: a coloured bar of 11 px and below it a sunken white field; the selected one is hatched and pressed in"""
        bar(x, y, w, 63, SILVER)
        bar(x, y, w - 1, 1, 1)
        bar(x, y, 1, 63, 1)
        diskpages.fill(cr, x + 1, y + 1, w - 3, 11, opt, p['kind'])
        bar(x + w - 2, y + 1, 1, 12, 0)
        bar(x + w - 1, y, 1, 63, 0)
        bar(x, y + 12, w, 1, 0)
        if sel:
            bar(x, y + 13, 1, 49, 0)
            bar(x + 1, y + 13, w - 2, 49, 128 / 255)
            bar(x + w - 1, y + 1, 1, 62, 1)
            bar(x, y + 62, w, 1, 1)
        else:
            bar(x, y + 62, w, 1, 0)
        ix, iy, iw, ih = x + 4, y + 15, w - 8, 44
        bar(ix, iy, iw, ih, 0)
        bar(ix + 1, iy + 1, iw - 2, ih - 2, 1)
        if sel:                                     # a line every 8 px, as Windows' own hatched brush
            cr.set_source_rgb(SILVER, SILVER, SILVER)
            for py in range(iy + 1, iy + ih - 1):
                for px in range(ix + 1 + (2 - (ix + 1 + py)) % 8, ix + iw - 1, 8):
                    cr.rectangle(px, py, 1, 1)
            cr.fill()
        else:
            bar(ix, iy + ih - 1, iw, 1, 1)
            bar(ix + iw - 1, iy, 1, ih, 1)
        cr.save()
        cr.rectangle(ix + 1, iy + 1, iw - 2, ih - 2)
        cr.clip()
        name = [p['vol'].volname.join(('  ', '') if p['vol'].volname.startswith('(') else ('', ''))] if p.get('vol') else ['']
        lines = (name + p['lines'][1:]) if p['bold'] else [''] + p['lines']
        cr.set_source_rgb(0, 0, 0)
        for k, line in enumerate(lines):
            self._text(cr, x + 8, y + 19 + 13 * k, 2000, line, bold=k == 0, paper=sel)     # cut at the edge, no dots
        cr.restore()

    def _press(self, w, ev):
        self.grab_focus()
        for (x, y, ww, hh, vol, free) in self.hits:
            if x <= ev.x <= x + ww and y <= ev.y <= y + hh:
                self.view.select_volume(vol, free)
                if ev.type == Gdk.EventType._2BUTTON_PRESS and vol:
                    self.view.properties()
                elif ev.button == 3:
                    self.view.win.popup_action_menu(ev)
                return True
        return False


class DiskView(mmc.ResultView):
    can_refresh = True
    can_export = True

    own_popup = True

    def __init__(self, win, node):
        super().__init__(win, node)
        self.sel_volume = self.sel_free = None
        self.busy = False
        self.opt = diskpages.load()
        self.vols, self.disks = [], []
        self.list = mmc.ListView(win, node, COLS)
        self.dlist = mmc.ListView(win, node, DISK_COLS)
        self.list.selection_changed = self._list_sel
        self.list.activate = lambda payload: self.properties()
        self.list.tv.connect('button-press-event', self._list_button)
        self.graph = DiskGraph(self)
        gsw = Gtk.ScrolledWindow()
        gsw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        gsw.set_shadow_type(Gtk.ShadowType.IN)
        gsw.add(self.graph)
        legend = self.legend = Gtk.DrawingArea()
        legend.set_size_request(-1, 20)
        legend.connect('draw', self._legend)
        a11y.live(legend, lambda: ('label', 'Legend: ' + ', '.join(t for k, t, _c in diskpages.REGIONS if k in self.kinds()), ''))
        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        bottom.pack_start(gsw, True, True, 0)
        bottom.pack_start(legend, False, False, 0)
        self.parts = {'disks': self.dlist.widget, 'volumes': self.list.widget, 'graph': bottom}
        self.widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.paned = None
        self.arrange()
        self.refresh()
        self.watch()

    def kinds(self):
        return {k for d in self.disks for p in d['parts'] for k in (p['kind'], 'extended' if p.get('ext') else '')} or {'unalloc', 'primary'}

    def _legend(self, w, cr):
        """the kinds of region that are there, each with its colour"""
        cr.set_source_rgb(SILVER, SILVER, SILVER)
        cr.paint()
        for c, y in ((1, 0), (0, 19)):
            cr.set_source_rgb(c, c, c)
            cr.rectangle(0, y, w.get_allocated_width(), 1)
            cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(0, 0, 1, 19)
        cr.fill()
        there = self.kinds()
        x = 4
        for kind, text, _c in diskpages.REGIONS:
            if kind in there:
                for c, r in ((1, (x, 3, 12, 14)), (0, (x, 3, 11, 13))):
                    cr.set_source_rgb(c, c, c)
                    cr.rectangle(*r)
                    cr.fill()
                diskpages.fill(cr, x + 1, 4, 10, 12, self.opt, kind)
                cr.set_source_rgb(0, 0, 0)
                lo = w.create_pango_layout(text)
                cr.move_to(x + 17, 2)
                PangoCairo.show_layout(cr, lo)
                x += 17 + lo.get_pixel_size()[0] + 4
        return True

    def watch(self):
        """A disk that comes or goes shows by itself, as in Windows"""
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        except GLib.Error:
            return
        soon = [0]

        def later(*_):
            if not soon[0]:
                soon[0] = GLib.timeout_add(1000, now)

        def now():
            if Gtk.grab_get_current() is not None:             # not under an open menu or dialog
                return True
            soon[0] = 0
            self.refresh()
            return False

        def stop(_w):
            bus.signal_unsubscribe(sub)
            if soon[0]:
                GLib.source_remove(soon[0])
                soon[0] = 0
        sub = bus.signal_subscribe('org.freedesktop.UDisks2', 'org.freedesktop.DBus.ObjectManager', None, None, None, Gio.DBusSignalFlags.NONE, later)
        self.widget.connect('destroy', stop)

    def arrange(self):
        """View > Top and Bottom"""
        for w in list(self.parts.values()):
            if w.get_parent():
                w.get_parent().remove(w)
        if self.paned:
            self.paned.destroy()
        top, low = self.parts[self.opt['top']], self.parts.get(self.opt['bottom'])
        if low is None or low is top:
            self.paned = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            self.paned.pack_start(top, True, True, 0)
        else:
            self.paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
            self.paned.pack1(top, False, False)
            self.paned.pack2(low, True, False)
            self.paned.set_position(96 if self.opt['top'] != 'graph' else 190)
        self.widget.pack_start(self.paned, True, True, 0)
        self.widget.show_all()

    def put(self, where, what):
        o = self.opt
        old, o[where] = o[where], what
        other = 'bottom' if where == 'top' else 'top'
        if o['top'] == o['bottom']:                # both halves never show the same: they change places
            o[other] = old if old else 'volumes'
        diskpages.save(o)
        self.arrange()

    def relook(self):
        self.widget.queue_draw()

    def refresh(self):
        w2kui.bg(volumes.scan, self._loaded)

    def _loaded(self, res):
        if isinstance(res, Exception):
            w2kui.msgbox(self.win, str(res), 'Disk Management', 'error')
            return
        disks, vols = res
        self.vols, self.disks = vols, disks
        self.sel_volume = self.sel_free = None
        self.busy = False
        rows = []
        for v in vols:
            rows.append(('disk-cd' if v.fs_display == 'CDFS' else 'disk', [(' ' if v.volname.startswith('(') else '') + v.volname.replace('  (', ' ('), 'Partition', 'Basic', v.fs_display, v.status,
                                    w2kui.fmt_size(v.size),
                                    w2kui.fmt_size(v.free) if v.free is not None else '',
                                    '%d %%' % round(100.0 * v.free / v.size)
                                    if v.free is not None and v.size else '',
                                    'No', '0%'], v))
        self.list.set_rows(rows)
        out = []
        for d in disks:
            whole = sum(p['size'] for p in d['parts'])
            free = sum(p['size'] for p in d['parts'] if p['kind'] == 'unalloc')
            out.append(('disk-cd' if d['cdrom'] else 'disk', [
                d['title'], d['lines'][0], w2kui.fmt_size(whole) if whole else '', w2kui.fmt_size(free) if whole and not d['cdrom'] else '',
                d['lines'][-1]], None))
        self.dlist.set_rows(out)
        self.graph.set_disks(disks)
        self.legend.queue_draw()
        self.win.update_ui()

    def show_status(self, v):
        """While a change runs: its name in the Status column and in the graph; no second change at the same time."""
        self.busy = True
        for row in self.list.store:
            if row[len(COLS) + 1] is v:
                row[5] = v.status
        for d in self.disks:
            for p in d['parts']:
                if v in (p.get('vol'), p.get('free')):
                    p['lines'][-1] = v.status
        self.graph.queue_draw()
        self.win.update_ui()

    def _list_sel(self):
        self.sel_volume = self.list.selected()
        if self.sel_volume is not None:
            self.sel_free = None
        self.graph.queue_draw()
        self.win.update_ui()

    def _list_button(self, tv, ev):
        return False

    def select_volume(self, vol, free=None):
        self.sel_volume, self.sel_free = vol, None if vol else free
        if vol is None:
            self.list.tv.get_selection().unselect_all()
        else:
            for row in self.list.store:
                if row[len(COLS) + 1] is vol:
                    self.list.tv.get_selection().select_iter(row.iter)
        self.graph.queue_draw()
        self.win.update_ui()

    def has_properties(self):
        return True

    def can_properties(self):
        return self.sel_volume is not None

    def properties(self):
        if self.sel_volume is not None:
            volumes.properties(self.win, self.sel_volume)

    def actions(self):
        v, f = self.sel_volume, self.sel_free
        mounted = bool(v and v.mount)
        part = v is not None and os.path.exists('/sys/class/block/%s/partition' % v.name)
        rescan = [] if self.win.popped else [mmc.SEP, ('_Rescan Disks', self.refresh, True)]
        can, new = not self.busy and diskops.allowed(v), not self.busy and diskops.allowed(f)
        if f is not None:
            return [('Create _Partition...', lambda: diskops.create_partition(self, f), new)] + rescan
        return [('_Open', lambda: volumes.open_mount(v), mounted),
                ('_Explore', lambda: volumes.open_mount(v), mounted),
                mmc.SEP,
                ('_Mark Partition Active', lambda: diskops.mark_active(self, v), can and part and v.pttype == 'dos'),
                ('Ch_ange Drive Letter and Path...', lambda: diskpages.change(self, v), diskpages.can_change(v)),
                ('_Format...', lambda: diskops.format_volume(self, v), can),
                mmc.SEP,
                ('_Delete Partition...', lambda: diskops.delete_partition(self, v), can and part)] + rescan

    def toolbar(self):
        return []

    def view_menu(self):
        def items(where):
            kinds = (('disks', '_Disk List' if where == 'top' else 'Di_sk List'), ('volumes', '_Volume List'), ('graph', '_Graphical View'), ('', 'Hidde_n'))[:3 if where == 'top' else 4]
            return [(t, lambda k=k: self.put(where, k), True, 'radio-on' if self.opt[where] == k else 'radio') for k, t in kinds]
        return [('T_op', items('top'), True), ('Botto_m', items('bottom'), True), mmc.SEP,
                ('S_ettings...', lambda: diskpages.Settings(self), True), ('_All Drive Paths...', lambda: diskpages.all_paths(self), True)]

    def export_rows(self):
        return self.list.export_rows()


def make_node(standalone=False):
    return mmc.Node('Disk Management', 'disk', children=[], view=DiskView, help_text=HELP)


def main():
    node = make_node(True)
    win = mmc.MMCWindow('Disk Management', 'diskmgmt-app', [node], show_tree=False,
                        size=(640, 480), help_text=HELP)
    mmc.run_console(win)
