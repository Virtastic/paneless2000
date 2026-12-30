"""Disk Defragmenter (dfrg.msc) for PANELESS, as a standalone MMC console and as a reusable snap-in.

Reusable API (also used by Computer Management > Storage > Disk Defragmenter, see INTEGRATION.md):

    sys.path.append('/usr/lib/paneless-systools'); import defrag
    defrag.make_node()                 -> mmc.Node('Disk Defragmenter', ...) for an MMCWindow tree
    defrag.DefragView(win, node)       -> mmc.ResultView whose .widget is the whole Win2K result pane
    defrag.DefragPanel(get_parent, set_status, set_progress)   -> the bare Gtk.Box (any container)

Backends (root through pkexec + /usr/libexec/paneless-systools-helper, simulated with PANELESS_SYSTOOLS_MOCK=1):
  Analyze    ext2/3/4: dumpe2fs block-group map (real used/free/metadata layout) + `e4defrag -c`
             (read-only fragmentation score); other file systems: statvfs only (approximate display).
  Defragment SSD/NVMe: `fstrim -v <mnt>` (optimize, nothing is moved); rotating ext4: `e4defrag -v <mnt>`,
             then a fresh analysis draws the Defragmentation display.  Other file systems: explained, nothing run.
The bars are drawn from the block-group map: each pixel column covers a run of block groups and gets the
colour of what dominates it (white free, green metadata, red/blue used split by the measured excess-extent
ratio).  Positions of free/used/system space are real; which used columns are red is an approximation.
"""
import os
import re
import time
import zlib

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

import st_common as st  # noqa: E402
import sticons  # noqa: E402
import mmc  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Disk Defragmenter'
RED, BLUE, GREEN, WHITE = (1, 0, 0), (0, 0, 1), (0, 1, 0), (1, 1, 1)
EMPTY = (0x80 / 255., 0x80 / 255., 0x80 / 255.)
HELP = ('Disk Defragmenter\n\nAnalyzes volumes and consolidates fragmented files. On solid-state '
        'drives it optimizes the volume (TRIM) instead of moving files, so the drive is not worn '
        'needlessly.')


class Analysis:
    def __init__(self, vol):
        self.vol = vol
        self.bpg = 32768
        self.total = 0
        self.groups = []            # [(free, sys)]
        self.extents = None         # (now, best)
        self.score = None
        self.frag_files = []        # [(fragments, size, name)]
        self.approx = True
        self.raw = []
        self.when = time.time()
        self.trimmed = None
        self.defrag_ok = self.defrag_fail = None

    @property
    def frag_ratio(self):
        r = 0.0
        if self.extents and self.extents[0]:
            r = max(0.0, (self.extents[0] - self.extents[1]) / float(self.extents[0]))
        if self.score is not None:
            r = max(r, self.score / 100.0)
        return min(1.0, r)

    def needs_defrag(self):
        return self.score is not None and self.score > 30 and not self.vol.ssd

    def parse(self, line):
        self.raw.append(line)
        if line.startswith('MAP '):
            _, bpg, total = line.split()
            self.bpg, self.total = int(bpg), int(total)
            self.approx = False
        elif line.startswith('G '):
            _, free, sysb = line.split()
            self.groups.append((int(free), int(sysb)))
        elif line.startswith('E '):
            t = line[2:]
            m = re.search(r'Total/best extents\s+(\d+)/(\d+)', t)
            if m:
                self.extents = (int(m.group(1)), int(m.group(2)))
            m = re.search(r'Fragmentation score\s+(\d+)', t)
            if m:
                self.score = int(m.group(1))
            m = re.match(r'\s*\d+\.\s+(\S.*?)\s+(\d+)/(\d+)\s+(\d+)\s*KB', t)
            if m:
                self.frag_files.append((int(m.group(2)), int(m.group(4)) * 1024, m.group(1)))

    def columns(self, width):
        """Colour per pixel column."""
        g = self.groups
        if not g or width <= 0:
            return []
        out = []
        n = len(g)
        fr = self.frag_ratio
        for x in range(width):
            a = x * n // width
            b = max(a + 1, (x + 1) * n // width)
            free = sum(gg[0] for gg in g[a:b])
            sysb = sum(gg[1] for gg in g[a:b])
            tot = self.bpg * (b - a)
            used = max(0, tot - free - sysb)
            if free >= tot * 0.6:
                out.append(WHITE)
            elif sysb >= used or sysb >= tot * 0.15:
                out.append(GREEN)
            else:
                h = (zlib.crc32(b'c%d' % a) & 0xffff) / 65535.0
                out.append(RED if h < fr else BLUE)
        return out


class Bar(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.analysis = None
        self.set_size_request(-1, 38)
        self.connect('draw', self._draw)

    def set(self, analysis):
        self.analysis = analysis
        self.queue_draw()

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        if self.analysis is None:
            cr.set_source_rgb(*EMPTY)
            cr.paint()
            return False
        cr.set_source_rgb(*WHITE)
        cr.paint()
        cols = self.analysis.columns(W)
        x = 0
        while x < len(cols):
            c = cols[x]
            x2 = x
            while x2 + 1 < len(cols) and cols[x2 + 1] == c:
                x2 += 1
            if c != WHITE:
                cr.set_source_rgb(*c)
                cr.rectangle(x, 0, x2 - x + 1, H)
                cr.fill()
            x = x2 + 1
        return False


def framed(widget):
    fr = Gtk.Frame()
    fr.set_shadow_type(Gtk.ShadowType.IN)
    fr.add(widget)
    return fr


class DefragPanel(Gtk.Box):
    """The Disk Defragmenter result pane.  get_parent() -> toplevel for dialogs, set_status(text),
    set_progress(fraction or None).  `list_factory(columns)` makes the volume list (mmc.ListView)."""

    COLUMNS = [('Volume', 116), ('Session Status', 116), ('File System', 88), ('Capacity', 84),
               ('Free Space', 84), ('% Free Space', 90)]

    def __init__(self, list_view, get_parent, set_status=None, set_progress=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.get_parent_win = get_parent
        self.set_status = set_status or (lambda t: None)
        self.set_progress = set_progress or (lambda f: None)
        self.lv = list_view
        self.lv.activate = lambda payload: self.analyze()
        self.lv.selection_changed = self._sel
        self.lv.widget.set_size_request(-1, 150)
        self.pack_start(self.lv.widget, True, True, 0)
        self.state = {}             # letter -> dict(status, analysis, after, report)
        self.job = None
        self.paused = False
        self.busy = None            # (letter, kind)

        low = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        low.set_margin_start(14)
        low.set_margin_end(14)
        low.set_margin_top(9)
        low.set_margin_bottom(8)
        self.bar_a = Bar()
        self.bar_d = Bar()
        for t, bar in (('Analysis display:', self.bar_a), ('Defragmentation display:', self.bar_d)):
            lab = Gtk.Label(label=t, xalign=0)
            lab.set_margin_bottom(5)
            low.pack_start(lab, False, False, 0)
            f = framed(bar)
            f.set_margin_bottom(13)
            low.pack_start(f, False, False, 0)
        row = Gtk.Box(spacing=7)
        self.b_an = st.button('Analyze', self.analyze, 82)
        self.b_df = st.button('Defragment', self.defragment, 82)
        self.b_pa = st.button('Pause', self.pause, 82)
        self.b_st = st.button('Stop', self.stop, 82)
        self.b_vr = st.button('View Report', self.view_report, 82)
        for b in (self.b_an, self.b_df, self.b_pa, self.b_st, self.b_vr):
            row.pack_start(b, False, False, 0)
        row.set_margin_top(0)
        low.pack_start(row, False, False, 0)
        sep = Gtk.Separator()
        sep.set_margin_top(10)
        sep.set_margin_bottom(9)
        low.pack_start(sep, False, False, 0)
        leg = Gtk.Box(spacing=0)
        for col, t in ((RED, 'Fragmented files'), (BLUE, 'Contiguous files'),
                       (GREEN, 'System files'), (WHITE, 'Free space')):
            leg.pack_start(st.swatch(col, 11), False, False, 0)
            lab = Gtk.Label(label=t)
            lab.set_margin_start(5)
            lab.set_margin_end(16)
            leg.pack_start(lab, False, False, 0)
        low.pack_start(leg, False, False, 0)
        self.pack_start(low, False, False, 0)
        self.vols = []
        self.refresh()

    # ---------------------------------------------------------------- data
    def refresh(self):
        self.vols = [v for v in st.volumes() if v.size]
        sel = self.lv.selected()
        rows = []
        for v in self.vols:
            s = self.state.get(v.letter, {})
            pct = round(100.0 * v.free / v.size) if v.size else 0
            rows.append((sticons.surface('dfrg-volume'),
                         [v.name, s.get('status', ''), v.fs_display, st.fmt_mb(v.size),
                          st.fmt_mb(v.free), '%d %%' % pct], v))
        self.lv.set_rows(rows)
        it = self.lv.store.get_iter_first()
        while it is not None:
            p = self.lv.store[it][len(self.lv.columns) + 1]
            if (sel is not None and p.letter == sel.letter) or (sel is None and p.letter == 'C'):
                self.lv.tv.get_selection().select_iter(it)
                break
            it = self.lv.store.iter_next(it)
        self._sel()

    def _set_status_col(self, letter, text):
        self.state.setdefault(letter, {})['status'] = text
        for r in self.lv.store:
            if r[len(self.lv.columns) + 1].letter == letter:
                r[2] = text

    def _sel(self):
        v = self.lv.selected()
        s = self.state.get(v.letter, {}) if v else {}
        self.bar_a.set(s.get('analysis'))
        self.bar_d.set(s.get('after'))
        self._buttons()
        if v is not None and not self.busy:
            self.set_status(('%s %s' % (v.name, s['status'])) if s.get('status') else '')

    def _buttons(self):
        v = self.lv.selected()
        busy = self.busy is not None
        self.b_an.set_sensitive(v is not None and not busy)
        self.b_df.set_sensitive(v is not None and not busy)
        self.b_pa.set_sensitive(busy)
        self.b_st.set_sensitive(busy)
        s = self.state.get(v.letter, {}) if v else {}
        self.b_vr.set_sensitive(not busy and bool(s.get('analysis')))
        self.b_pa.set_label('Resume' if self.paused else 'Pause')

    def parent(self):
        return self.get_parent_win()

    # ---------------------------------------------------------------- analyze
    def analyze(self, then=None):
        v = self.lv.selected()
        if v is None or self.busy:
            return
        if v.fs not in ('ext2', 'ext3', 'ext4') and not st.MOCK:
            st.msgbox(self.parent(), 'Disk Defragmenter cannot analyze %s.\n\nThe %s file system does not tell where its files '
                      'are, so there is nothing to show.' % (v.name, v.fs_display), TITLE, 'info')
            return
        a = Analysis(v)
        self.busy = (v.letter, 'analyze')
        self._set_status_col(v.letter, 'Analyzing...')
        self.set_status('%s Analyzing...' % v.name)
        self.set_progress(0.0)
        self._buttons()
        self._pulse = 0.0

        def tick():
            if self.busy is None or self.busy[1] != 'analyze':
                return False
            if not self.paused:
                self._pulse = min(0.95, self._pulse + 0.02)
                self.set_progress(self._pulse)
            return True
        GLib.timeout_add(120, tick)

        def done(rc, err):
            self.job = None
            self.busy = None
            self.paused = False
            self.set_progress(None)
            if rc == 143 or rc != 0 or not a.groups:     # never a map that was not measured
                self._set_status_col(v.letter, 'Stopped' if rc == 143 else '')
                self._sel()
                if rc not in (126, 127, 143):            # 126, 127: the password box was closed
                    st.msgbox(self.parent(), 'Disk Defragmenter could not analyze %s.\n\n%s'
                              % (v.name, '\n'.join(a.raw[-4:]) or err), TITLE, 'error')
                return
            self._analysis_done(v, a, then)

        self.job = st.HelperJob(['analyze', v.mount], a.parse, done)
        self.job.start()

    def _analysis_done(self, v, a, then):
        s = self.state.setdefault(v.letter, {})
        s['analysis'] = a
        s['report'] = 'analysis'
        self._set_status_col(v.letter, 'Analyzed')
        self._sel()
        if then:
            then()
            return
        if v.ssd:
            verdict = ('This volume is on a solid-state drive. Solid-state drives do not need to be '
                       'defragmented; Defragment will optimize the volume instead.')
        elif v.fs not in ('ext4',):
            verdict = 'You do not need to defragment this volume.'
        else:
            verdict = ('You should defragment this volume.' if a.needs_defrag()
                       else 'You do not need to defragment this volume.')
        r = self._complete_box('Analysis Complete', 'Analysis is complete for: %s' % v.name, verdict,
                               ('View Report', 'Defragment', 'Close'), default=2)
        if r == 0:
            self.view_report()
        elif r == 1:
            self.defragment()

    def _complete_box(self, title, line1, line2, buttons, default=0):
        d = st.dialog(self.parent(), title, 'dfrg')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(12)
        box.set_margin_bottom(10)
        row = Gtk.Box(spacing=14)
        img = st.icon('dfrg', 32)
        img.set_valign(Gtk.Align.START)
        row.pack_start(img, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        col.pack_start(Gtk.Label(label=line1, xalign=0), False, False, 0)
        col.pack_start(st.wrap_label(line2, 48), False, False, 0)
        row.pack_start(col, True, True, 0)
        box.pack_start(row, False, False, 0)
        res = [-1]
        bb = Gtk.Box(spacing=6)
        bb.set_halign(Gtk.Align.END)
        bb.set_margin_top(16)
        loop = GLib.MainLoop()
        for i, t in enumerate(buttons):
            b = st.button(t, width=82)
            b.connect('clicked', lambda _b, i=i: (res.__setitem__(0, i), d.destroy()))
            bb.pack_start(b, False, False, 0)
            if i == default:
                GLib.idle_add(b.grab_focus)
        box.pack_start(bb, False, False, 0)
        d.add(box)
        d.connect('destroy', lambda *_: loop.quit())
        d.show_all()
        loop.run()
        return res[0]

    # ---------------------------------------------------------------- defragment
    def defragment(self):
        v = self.lv.selected()
        if v is None or self.busy:
            return
        if v.ssd:
            r = st.msgbox(self.parent(),
                          '%s is on a solid-state drive (SSD/NVMe).\n\nSolid-state drives have no moving '
                          'parts, so defragmenting them does not make them faster and only wears them '
                          'out. Disk Defragmenter will optimize the volume instead: it tells the drive '
                          'which blocks are free (TRIM). No files are moved.\n\nDo you want to optimize '
                          'this volume now?' % v.name, TITLE, 'info', ('OK', 'Cancel'))
            if r != 0:
                return
            self._run_job(v, 'trim', ['trim', v.mount], 'Optimizing...', 'Optimized')
            return
        if v.fs != 'ext4':
            st.msgbox(self.parent(),
                      'Disk Defragmenter cannot defragment %s.\n\nThe %s file system allocates space so '
                      'that files stay contiguous, and it has no defragmentation interface Disk '
                      'Defragmenter can use. Only ext4 volumes on rotating disks are defragmented.'
                      % (v.name, v.fs_display), TITLE, 'info')
            return
        self._run_job(v, 'defrag', ['defrag', v.mount], 'Defragmenting...', 'Defragmented')

    def _run_job(self, v, kind, args, running, finished):
        s = self.state.setdefault(v.letter, {})
        self.busy = (v.letter, kind)
        self.paused = False
        self._set_status_col(v.letter, running)
        self.set_status('%s %s' % (v.name, running))
        self.set_progress(0.0)
        self._buttons()
        log = []
        self._pulse = 0.0

        def line(t):
            log.append(t)
            m = re.match(r'\[(\d+)/(\d+)\]', t)
            if m:
                self.set_progress(int(m.group(1)) / float(m.group(2)))
            m = re.search(r'\((\d+) bytes\) trimmed', t)
            if m:
                s['trimmed'] = int(m.group(1))

        def tick():
            if self.busy is None or self.busy[1] != kind:
                return False
            if kind == 'trim' and not self.paused:
                self._pulse = min(0.95, self._pulse + 0.03)
                self.set_progress(self._pulse)
            return True
        GLib.timeout_add(150, tick)

        def done(rc, err):
            self.job = None
            self.busy = None
            self.paused = False
            self.set_progress(None)
            s['log'] = log
            s['kind'] = kind
            if rc == 143 or any(t == 'STOPPED' for t in log):
                self._set_status_col(v.letter, 'Stopped')
                self._sel()
                return
            if rc != 0:
                self._set_status_col(v.letter, '')
                self._sel()
                if rc not in (126, 127):
                    st.msgbox(self.parent(), 'Disk Defragmenter could not complete the operation on '
                              '%s.\n\n%s' % (v.name, '\n'.join(log[-4:]) or err), TITLE, 'error')
                return
            ok = sum(1 for t in log if '[ OK ]' in t)
            s['defrag_ok'] = ok
            self._set_status_col(v.letter, finished)
            if kind == 'trim':
                a = s.get('analysis')
                s['after'] = a if a else None
                if a is None:
                    a2 = Analysis(v)
                    s['analysis'] = s['after'] = a2
                s['report'] = 'trim'
                self._finish_box(v, finished)
            else:
                # draw the Defragmentation display from a fresh (real) analysis
                def after():
                    st_ = self.state[v.letter]
                    st_['after'] = st_['analysis']
                    st_['analysis'] = s.get('before') or st_['analysis']
                    st_['report'] = 'defrag'
                    self._set_status_col(v.letter, finished)
                    self._sel()
                    self._finish_box(v, finished)
                s['before'] = s.get('analysis')
                self._sel()
                self.analyze(then=after)
            self._sel()

        self.job = st.HelperJob(args, line, done)
        self.job.start()

    def _finish_box(self, v, finished):
        what = 'Optimization' if finished == 'Optimized' else 'Defragmentation'
        r = self._complete_box('%s Complete' % what, '%s is complete for: %s' % (what, v.name),
                               'No files were moved: the solid-state drive was told which blocks are '
                               'free (TRIM).' if what == 'Optimization' else
                               'The volume has been defragmented.', ('View Report', 'Close'), 1)
        if r == 0:
            self.view_report()

    def pause(self):
        if not self.job:
            return
        self.paused = not self.paused
        self.job.control('pause' if self.paused else 'resume')
        if self.busy:
            v = self.lv.selected()
            self.set_status('%s %s' % (v.name if v else '', 'Paused' if self.paused else
                                       self.state.get(self.busy[0], {}).get('status', '')))
        self._buttons()

    def stop(self):
        if self.job:
            self.job.control('stop')

    # ---------------------------------------------------------------- report
    def report_text(self, v):
        s = self.state.get(v.letter, {})
        a = s.get('analysis')
        kind = s.get('report', 'analysis')
        try:
            stv = os.statvfs(v.mount)
            files = stv.f_files - stv.f_ffree
            cluster = stv.f_frsize
        except OSError:
            files, cluster = 0, 4096
        used = v.size - v.free
        lines = ['Volume %s:' % v.name,
                 '    Volume size                = %s' % st.fmt_mb(v.size),
                 '    Cluster size               = %d KB' % (cluster // 1024),
                 '    Used space                 = %s' % st.fmt_mb(used),
                 '    Free space                 = %s' % st.fmt_mb(v.free),
                 '    Percent free space         = %d %%' % round(100.0 * v.free / v.size if v.size else 0),
                 '    File system                = %s' % v.fs_display,
                 '    Drive type                 = %s' % ('Solid-state (SSD/NVMe)' if v.ssd else 'Rotating disk'),
                 '', 'Volume fragmentation']
        if a is not None and a.score is not None:
            lines += ['    Fragmentation score        = %d  (0-30 no problem, 31-55 a little bit '
                      'fragmented, 56- needs defrag)' % a.score]
        if a is not None and a.extents:
            lines += ['    Total extents              = {:,}'.format(a.extents[0]),
                      '    Best possible extents      = {:,}'.format(a.extents[1]),
                      '    Excess extents             = %d %%' % round(100 * a.frag_ratio)]
        if a is None or (a.score is None and not a.extents):
            lines += ['    Not measured: the %s file system has no fragmentation report.' % v.fs_display]
        lines += ['', 'File fragmentation', '    Total files                = {:,}'.format(files)]
        if a is not None and a.frag_files:
            lines += ['    Most fragmented files      = %d listed below' % len(a.frag_files)]
        if v.ssd:
            lines += ['', 'Solid-state drive',
                      '    Disk Defragmenter never defragments solid-state drives: moving files',
                      '    gains no speed and only adds write wear. Defragment optimizes the',
                      '    volume instead (TRIM), which moves no files.']
            if s.get('trimmed') is not None and kind == 'trim':
                lines += ['    Last optimization          = {:,} bytes reported free to the drive'
                          .format(s['trimmed'])]
        if kind == 'defrag':
            lines += ['', 'Defragmentation', '    Files defragmented         = {:,}'.format(s.get('defrag_ok') or 0)]
        if a is not None and a.approx:
            lines += ['', 'Note: this volume was not analyzed, so the display is empty.']
        elif a is not None and a.frag_ratio:
            lines += ['', 'Note: red shows how much is fragmented, not where on the disk it is.']
        return lines

    def view_report(self):
        v = self.lv.selected()
        if v is None or not self.state.get(v.letter, {}).get('analysis'):
            return
        s = self.state[v.letter]
        a = s['analysis']
        kind = s.get('report', 'analysis')
        title = {'analysis': 'Analysis Report', 'defrag': 'Defragmentation Report',
                 'trim': 'Optimization Report'}[kind]
        d = st.dialog(self.parent(), title, 'dfrg')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_start(10)
        box.set_margin_end(10)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        head = Gtk.Box(spacing=12)
        head.pack_start(st.icon('dfrg', 32), False, False, 0)
        hcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        first = {'analysis': 'Analysis is complete for: %s', 'defrag': 'Defragmentation is complete for: %s',
                 'trim': 'Optimization is complete for: %s'}[kind] % v.name
        hcol.pack_start(Gtk.Label(label=first, xalign=0), False, False, 0)
        verdict = ('This volume is on a solid-state drive: it is optimized, never defragmented.' if v.ssd
                   else 'You should defragment this volume.' if a.needs_defrag()
                   else 'You do not need to defragment this volume.')
        hcol.pack_start(Gtk.Label(label=verdict, xalign=0), False, False, 0)
        head.pack_start(hcol, False, False, 0)
        box.pack_start(head, False, False, 0)
        box.pack_start(Gtk.Label(label='Volume information:', xalign=0), False, False, 4)
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_left_margin(3)
        lines = self.report_text(v)
        tv.get_buffer().set_text('\n'.join(lines))
        sw = w2kui.white_scroller(tv, 470, 150)
        box.pack_start(sw, True, True, 0)
        box.pack_start(Gtk.Label(label='Most fragmented files:', xalign=0), False, False, 4)
        store = Gtk.ListStore(str, str, str)
        for fr, size, name in a.frag_files[:50]:
            store.append([str(fr), st.fmt_kb(size), name])
        ftv = Gtk.TreeView(model=store)
        for i, (t, wdt) in enumerate((('Fragments', 70), ('File Size', 80), ('File Name', 300))):
            c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(wdt)
            c.set_resizable(True)
            ftv.append_column(c)
        box.pack_start(w2kui.white_scroller(ftv, 470, 90), True, True, 0)

        def save_as():
            fc = Gtk.FileChooserDialog(title='Save As', transient_for=d, action=Gtk.FileChooserAction.SAVE)
            fc.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
            fc.set_current_name('%sReport.txt' % ('Analysis' if kind == 'analysis' else 'Defrag'))
            fc.set_do_overwrite_confirmation(True)
            if fc.run() == Gtk.ResponseType.OK:
                try:
                    with open(fc.get_filename(), 'w', encoding='utf-8', newline='\r\n') as f:
                        f.write(first + '\n' + verdict + '\n\n' + '\n'.join(lines) + '\n\nMost fragmented files:\n')
                        for fr, size, name in a.frag_files:
                            f.write('%s\t%s\t%s\n' % (fr, st.fmt_kb(size), name))
                except OSError as e:
                    st.msgbox(d, str(e), title, 'error')
            fc.destroy()

        def print_():
            st.msgbox(d, 'To print this report, save it with Save As and print the file.', title, 'info')

        def defrag_now():
            d.destroy()
            self.defragment()
        bb = st.button_row(st.button('Print...', print_), st.button('Save As...', save_as),
                           st.button('Defragment', defrag_now), st.button('Close', d.destroy))
        box.pack_start(bb, False, False, 4)
        d.add(box)
        d.show_all()


# ---------------------------------------------------------------------- MMC glue
class DefragView(mmc.ResultView):
    """Result view for an MMCWindow (standalone dfrg.msc and Computer Management)."""

    def __init__(self, win, node):
        super().__init__(win, node)
        lv = mmc.ListView(win, node, DefragPanel.COLUMNS)
        for i in range(3, 6):                       # numbers right-aligned, as in Win2K
            col = lv.tv.get_column(i)
            for r in col.get_cells():
                if isinstance(r, Gtk.CellRendererText):
                    r.set_property('xalign', 1.0)
            col.set_alignment(1.0)
        self._pbar = None
        self.panel = DefragPanel(lv, lambda: win, self._status, self._progress)
        self.widget = self.panel
        self._text = ''

    def _status(self, text):
        self._text = text
        self.win.statusbar.set(0, text)

    def _progress(self, frac):
        frames = self.win.statusbar.get_children()
        if len(frames) < 2:
            return
        fr = frames[1]
        if frac is None:
            if self._pbar is not None:
                fr.remove(self._pbar)
                fr.add(self.win.statusbar.labels[1])
                self._pbar = None
            return
        if self._pbar is None:
            self._pbar = st.W2KProgress(13)
            child = fr.get_child()
            if child is not None:
                fr.remove(child)
            fr.add(self._pbar)
            self._pbar.show()
        self._pbar.set_fraction(frac)

    def status(self):
        return self._text

    can_refresh = False      # Win2K dfrg.msc has no Refresh verb

    def refresh(self):
        if not self.panel.busy:
            self.panel.refresh()

    def actions(self):
        p = self.panel
        v = p.lv.selected()
        busy = p.busy is not None
        return [('_Analyze', p.analyze, v is not None and not busy),
                ('_Defragment', p.defragment, v is not None and not busy),
                ('_Pause', p.pause, busy), ('_Stop', p.stop, busy),
                ('View _Report', p.view_report, p.b_vr.get_sensitive()), mmc.SEP]

    def destroy(self):
        if self.panel.job:
            self.panel.job.control('stop')
        super().destroy()


def make_node():
    return mmc.Node(TITLE, 'defrag', children=[], view=DefragView, help_text=HELP)


def main(*args):
    st.init_app('paneless-dfrg', TITLE)
    node = mmc.Node(TITLE, 'dfrg', children=[], view=DefragView, help_text=HELP)
    win = mmc.MMCWindow(TITLE, 'dfrg', [node], show_tree=False, size=(632, 480), help_text=HELP)
    win.statusbar.set(1, "")
    st.APP = win
    st.autotest_hook()
    mmc.run_console(win)
