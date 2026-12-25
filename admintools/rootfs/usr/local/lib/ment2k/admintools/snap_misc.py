"""Smaller Computer Management snap-ins: Local Users and Groups, Shared Folders, Logical
Drives, Disk Defragmenter, and the stubs (Performance Logs and Alerts, Removable Storage,
Indexing Service)."""
import os

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import mmc  # noqa: E402
import volumes  # noqa: E402
import w2kui  # noqa: E402


# ---------------------------------------------------------------- Local Users and Groups, Shared Folders
def users_node():
    import snap_users
    return snap_users.make_node()


def shares_node():
    import snap_shares
    return snap_shares.make_node()


# ---------------------------------------------------------------- Logical Drives
class LogicalDrivesView(mmc.ListView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 150), ('Type', 120)])
        self.refresh()

    def refresh(self):
        w2kui.bg(volumes.scan, self._done)

    def _done(self, res):
        if isinstance(res, Exception):
            return
        rows = []
        for v in res[1]:
            if not v.letter:
                continue
            kind = 'CD-ROM Drive' if v.rom else ('Removable Disk' if v.removable else
                                                 'Local Disk')
            icon = 'drive-cd' if v.rom else ('drive-removable' if v.removable else 'drive-hd')
            rows.append((icon, ['%s (%s:)' % (v.label, v.letter) if v.label else
                                '(%s:)' % v.letter, kind], v))
        self.set_rows(rows)

    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None

    def properties(self):
        if self.selected() is not None:
            volumes.properties(self.win, self.selected())


# ---------------------------------------------------------------- Disk Defragmenter
class DefragView(mmc.ResultView):
    """Win2K Disk Defragmenter layout; Analyze tells the truth about Linux file systems."""

    def __init__(self, win, node):
        super().__init__(win, node)
        self.list = mmc.ListView(win, node, [('Volume', 110), ('Session Status', 100),
                                             ('File System', 80), ('Capacity', 80),
                                             ('Free Space', 80), ('% Free Space', 80)])
        self.list.activate = lambda payload: self.analyze()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.list.widget.set_size_request(-1, 100)
        box.pack_start(self.list.widget, False, False, 0)
        self.bars = []
        for t in ('Analysis display:', 'Defragmentation display:'):
            box.pack_start(w2kui.label(t), False, False, 2)
            area = Gtk.DrawingArea()
            area.set_size_request(-1, 34)
            area.connect('draw', self._draw_bar)
            area.state = None
            fr = Gtk.Frame()
            fr.set_shadow_type(Gtk.ShadowType.IN)
            fr.add(area)
            box.pack_start(fr, False, False, 0)
            self.bars.append(area)
        row = Gtk.Box(spacing=6)
        self.b_an = w2kui.button('_Analyze', self.analyze)
        row.pack_start(self.b_an, False, False, 0)
        for t in ('_Defragment', '_Pause', '_Stop', 'View _Report'):
            b = w2kui.button(t)
            b.set_sensitive(False)
            row.pack_start(b, False, False, 0)
        box.pack_start(row, False, False, 4)
        legend = Gtk.Box(spacing=10)
        for col, t in (((1, 0, 0), 'Fragmented files'), ((0, 0, 1), 'Contiguous files'),
                       ((0, 1, 0), 'System files'), ((1, 1, 1), 'Free space')):
            legend.pack_start(volumes._swatch(col), False, False, 0)
            legend.pack_start(Gtk.Label(label=t), False, False, 0)
        box.pack_start(legend, False, False, 0)
        ev = Gtk.ScrolledWindow()
        # the lower half must not force the console tree narrower (Win2K clips it)
        ev.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.AUTOMATIC)
        ev.add(box)
        box.set_margin_start(4)
        box.set_margin_end(4)
        box.set_margin_top(2)
        self.widget = ev
        w2kui.bg(volumes.scan, self._done)

    def _draw_bar(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        # the defragmentation display stays grey: Linux file systems are never defragmented
        cr.set_source_rgb(*((1, 1, 1) if w is self.bars[0] else (0.5, 0.5, 0.5)))
        cr.paint()
        v = getattr(w, 'state', None)
        if v is None or not v.size:
            return False
        used = (v.size - (v.free or 0)) / v.size
        cr.set_source_rgb(0, 0, 1)
        cr.rectangle(0, 0, int(W * used), H)
        cr.fill()
        return False

    def _done(self, res):
        if isinstance(res, Exception):
            return
        rows = []
        for v in res[1]:
            if v.letter and not v.rom and v.size:
                rows.append(('drive-hd', ['%s (%s:)' % (v.label, v.letter) if v.label else
                                          '(%s:)' % v.letter, '', v.fs_display,
                                          w2kui.fmt_size(v.size),
                                          w2kui.fmt_size(v.free) if v.free is not None else '',
                                          '%d %%' % round(100.0 * v.free / v.size)
                                          if v.free is not None else ''], v))
        self.list.set_rows(rows)

    def analyze(self):
        v = self.list.selected()
        if v is None:
            w2kui.msgbox(self.win, 'Select a volume first.', 'Disk Defragmenter', 'info')
            return
        self.bars[0].state = v
        self.bars[0].queue_draw()
        fs = v.fs or 'unknown'
        w2kui.msgbox(self.win, 'Analysis is complete for: %s\n\nYou do not need to defragment '
                     'this volume. The %s file system places files to avoid fragmentation%s.'
                     % (self.list.selected_iter() and v.volname, fs.upper(),
                        ', and SSDs do not benefit from defragmentation' if fs in
                        ('btrfs', 'ext4', 'xfs', 'f2fs') else ''),
                     'Disk Defragmenter', 'info')


# ---------------------------------------------------------------- stubs
def stub(title, icon, text, children=None):
    return mmc.Node(title, icon, children=children or [],
                    view=lambda w, n: mmc.MessageView(w, n, text))


def perflogs_node():
    import snap_perflogs
    return snap_perflogs.make_node()


def removable_node():
    t = ('Removable Storage manages tape and optical media libraries. Removable drives on '
         'this computer appear in Disk Management and Logical Drives.')
    return stub('Removable Storage', 'removable', t)


def indexing_node():
    """plocate's daily index of all file names; Search > Search Options > Indexing Service switches it (shell2/search.py)."""
    if os.path.islink('/etc/systemd/system/timers.target.wants/plocate-updatedb.timer'):
        t = 'The Indexing Service is running. It keeps an index of the file names on this computer.'
    elif os.path.exists('/usr/bin/plocate'):
        t = 'The Indexing Service is not running.'
    else:
        t = 'The Indexing Service is not installed on this computer.'
    return stub('Indexing Service', 'indexing', t + ' To change this, click Search on the Start menu, then '
                'Search Options, then Indexing Service.')


def defrag_node():
    """systools/ ships the working Disk Defragmenter (Analyze via e4defrag -c + block map, Defragment via
    e4defrag, TRIM on SSDs) as a reusable snap-in; use it when installed, else the layout-only view."""
    lib = '/usr/lib/ment2k-systools'
    if os.path.isfile(os.path.join(lib, 'defrag.py')):
        import sys
        if lib not in sys.path:
            sys.path.append(lib)          # appended: mmc/w2kui/w2kicons stay the admintools modules
        try:
            import defrag
            return defrag.make_node()
        except Exception:                 # keep Computer Management alive
            pass
    return mmc.Node('Disk Defragmenter', 'defrag', children=[], view=DefragView)


def logical_node():
    return mmc.Node('Logical Drives', 'logdrives', children=[], view=LogicalDrivesView)
