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
from gi.repository import Gdk, Gtk, Pango, PangoCairo  # noqa: E402

import diskops  # noqa: E402
import mmc  # noqa: E402
import volumes  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

HELP = ('Disk Management\n\nShows the disks and partitions of this computer. '
        'Drive C: is the volume that Windows is installed on. '
        'Right-click a partition or free space of another disk to format, delete or create a partition. The '
        'disk that Windows is installed on cannot be changed here.')

COLS = [('Volume', 110), ('Layout', 70), ('Type', 50), ('File System', 75), ('Status', 120),
        ('Capacity', 80), ('Free Space', 80), ('% Free', 50), ('Fault Tolerance', 90),
        ('Overhead', 60)]
PRIMARY = (0, 0, 0.5)       # dark blue header: primary partition
LOGICAL = (0, 0, 1.0)       # blue: logical drive
EXTENDED = (0, 0.5, 0)      # green frame: extended partition
UNALLOC = (0, 0, 0)         # black: unallocated
ROW_H = 68
LABEL_W = 96


class DiskGraph(Gtk.DrawingArea):
    def __init__(self, view):
        super().__init__()
        self.view = view
        self.hits = []
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)

    def set_disks(self, disks):
        self.disks = disks
        self.set_size_request(-1, max(1, len(disks)) * (ROW_H + 4) + 4)
        self.queue_draw()

    def _text(self, cr, x, y, w, text, bold=False):
        lay = PangoCairo.create_layout(cr)
        fd = Pango.FontDescription('Tahoma 8')
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        lay.set_font_description(fd)
        lay.set_text(text, -1)
        lay.set_width(int(max(1, w) * Pango.SCALE))
        lay.set_ellipsize(Pango.EllipsizeMode.END)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        return lay.get_pixel_size()[1]

    def _bevel(self, cr, x, y, w, h, raised=True):
        lt, rb = ((1, 1, 1), (0.5, 0.5, 0.5)) if raised else ((0.5, 0.5, 0.5), (1, 1, 1))
        cr.set_line_width(1)
        cr.set_source_rgb(*lt)
        cr.move_to(x + 0.5, y + h)
        cr.line_to(x + 0.5, y + 0.5)
        cr.line_to(x + w, y + 0.5)
        cr.stroke()
        cr.set_source_rgb(*rb)
        cr.move_to(x + w - 0.5, y)
        cr.line_to(x + w - 0.5, y + h - 0.5)
        cr.line_to(x, y + h - 0.5)
        cr.stroke()

    def _draw(self, w, cr):
        W = w.get_allocated_width()
        cr.set_source_rgb(0.831, 0.816, 0.784)
        cr.paint()
        self.hits = []
        y = 2
        sel = self.view.sel_volume
        for disk in getattr(self, 'disks', []):
            # label box
            self._bevel(cr, 2, y, LABEL_W, ROW_H, True)
            icon = w2kicons.surface('disk-cd' if disk['cdrom'] else 'disk')
            cr.set_source_surface(icon, 6, y + 4)
            cr.paint()
            cr.set_source_rgb(0, 0, 0)
            self._text(cr, 24, y + 5, LABEL_W - 26, disk['title'], bold=True)
            yy = y + 22
            for line in disk['lines']:
                cr.set_source_rgb(0, 0, 0)
                yy += self._text(cr, 6, yy, LABEL_W - 8, line)
            # partition area
            ax, aw = LABEL_W + 6, W - LABEL_W - 10
            self._bevel(cr, ax - 1, y, aw + 2, ROW_H, False)
            parts = disk['parts']
            total = sum(p['size'] for p in parts) or 1
            minw = 64
            free_w = max(0, aw - minw * len(parts))
            x = ax + 2
            for p in parts:
                pw = int(minw + free_w * p['size'] / total)
                if p is parts[-1]:
                    pw = ax + aw - 2 - x
                bx, by, bw, bh = x, y + 3, pw - 3, ROW_H - 6
                color = {'primary': PRIMARY, 'logical': LOGICAL,
                         'unalloc': UNALLOC}.get(p['kind'], PRIMARY)
                cr.set_source_rgb(*color)
                cr.rectangle(bx, by, bw, 9)
                cr.fill()
                cr.set_source_rgb(1, 1, 1)
                cr.rectangle(bx, by + 9, bw, bh - 9)
                cr.fill()
                cr.set_source_rgb(0, 0, 0)
                cr.set_line_width(1)
                cr.rectangle(bx + 0.5, by + 0.5, bw - 1, bh - 1)
                cr.stroke()
                if p['kind'] == 'unalloc':
                    cr.set_source_rgb(0, 0, 0)
                ty = by + 13
                if (p.get('vol') or p.get('free')) is (sel or self.view.sel_free) is not None:
                    # Win2K marks the selected region with grey diagonal hatching
                    cr.save()
                    cr.rectangle(bx + 1, by + 10, bw - 2, bh - 11)
                    cr.clip()
                    cr.set_source_rgb(0.5, 0.5, 0.5)
                    cr.set_line_width(1)
                    for k in range(-bh, bw + bh, 4):
                        cr.move_to(bx + k + 0.5, by + bh)
                        cr.line_to(bx + k + bh + 0.5, by)
                    cr.stroke()
                    cr.restore()
                for i, line in enumerate(p['lines']):
                    cr.set_source_rgb(0, 0, 0)
                    ty += self._text(cr, bx + 4, ty, bw - 8, line, bold=(i == 0 and p['bold']))
                self.hits.append((bx, by, bw, bh, p.get('vol'), p.get('free')))
                x += pw
            y += ROW_H + 4
        return False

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

    def __init__(self, win, node):
        super().__init__(win, node)
        self.sel_volume = self.sel_free = None
        self.busy = False
        self.list = mmc.ListView(win, node, COLS)
        self.list.selection_changed = self._list_sel
        self.list.activate = lambda payload: self.properties()
        self.list.tv.connect('button-press-event', self._list_button)
        self.graph = DiskGraph(self)
        gsw = Gtk.ScrolledWindow()
        gsw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        gsw.set_shadow_type(Gtk.ShadowType.IN)
        gsw.add(self.graph)
        legend = Gtk.Box(spacing=4)
        legend.set_margin_start(4)
        for color, text in (('#000000', 'Unallocated'), ('#000080', 'Primary Partition')):
            sw = Gtk.DrawingArea()
            sw.set_size_request(11, 11)
            sw.set_valign(Gtk.Align.CENTER)
            c = Gdk.RGBA()
            c.parse(color)

            def d(w, cr, c=c):
                cr.set_source_rgb(0, 0, 0)
                cr.rectangle(0, 0, 11, 11)
                cr.fill()
                cr.set_source_rgba(c.red, c.green, c.blue, 1)
                cr.rectangle(1, 1, 9, 9)
                cr.fill()
            sw.connect('draw', d)
            legend.pack_start(sw, False, False, 0)
            legend.pack_start(Gtk.Label(label=text), False, False, 4)
        lf = Gtk.Frame()
        lf.set_shadow_type(Gtk.ShadowType.IN)
        lf.add(legend)
        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        bottom.pack_start(gsw, True, True, 0)
        bottom.pack_start(lf, False, False, 0)
        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        paned.pack1(self.list.widget, False, False)
        paned.pack2(bottom, True, False)
        paned.set_position(96)
        self.widget = paned
        self.refresh()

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
            rows.append(('volume', [v.volname, 'Partition', 'Basic', v.fs_display, v.status,
                                    w2kui.fmt_size(v.size),
                                    w2kui.fmt_size(v.free) if v.free is not None else '',
                                    '%d %%' % round(100.0 * v.free / v.size)
                                    if v.free is not None and v.size else '',
                                    'No', '0%'], v))
        self.list.set_rows(rows)
        self.graph.set_disks(disks)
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
            volumes.VolumeProperties(self.win, self.sel_volume)

    def actions(self):
        v, f = self.sel_volume, self.sel_free
        mounted = bool(v and v.mount)
        part = v is not None and os.path.exists('/sys/class/block/%s/partition' % v.name)
        can, new = not self.busy and diskops.allowed(v), not self.busy and diskops.allowed(f)
        if f is not None:
            return [('_Create Partition...', lambda: diskops.create_partition(self, f), new), mmc.SEP, ('Rescan Dis_ks', self.refresh, True)]
        return [('_Open', lambda: volumes.open_mount(v), mounted),
                ('E_xplore', lambda: volumes.open_mount(v), mounted),
                mmc.SEP,
                ('_Mark Partition Active', lambda: diskops.mark_active(self, v), can and part and v.pttype == 'dos'),
                ('Change Drive _Letter and Path...', None, False),
                ('_Format...', lambda: diskops.format_volume(self, v), can),
                mmc.SEP,
                ('_Delete Partition...', lambda: diskops.delete_partition(self, v), can and part),
                mmc.SEP,
                ('Rescan Dis_ks', self.refresh, True)]

    def toolbar(self):
        return []

    def view_menu(self):
        return [('_Top', [('_Disk List', None, False, 'radio'),
                          ('_Volume List', None, True, 'radio-on'),
                          ('_Graphical View', None, False, 'radio')], True),
                ('_Bottom', [('_Disk List', None, False, 'radio'),
                             ('_Volume List', None, False, 'radio'),
                             ('_Graphical View', None, True, 'radio-on'), mmc.SEP,
                             ('_Hidden', None, False, 'radio')], True),
                mmc.SEP, ('_Settings...', None, False), ('A_ll Drive Paths...', None, False)]

    def export_rows(self):
        return self.list.export_rows()


def make_node(standalone=False):
    return mmc.Node('Disk Management', 'disk', children=[], view=DiskView, help_text=HELP)


def main():
    node = make_node(True)
    win = mmc.MMCWindow('Disk Management', 'diskmgmt-app', [node], show_tree=False,
                        size=(640, 480), help_text=HELP)
    mmc.run_console(win)
