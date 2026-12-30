"""System Monitor (sysmon.ocx) and the Performance console (perfmon.msc).

Chart, histogram and report of the counters in perfdata.py, or of a counter log (CSV/TSV) made by
Performance Logs and Alerts. Layout, texts and defaults follow Windows 2000 SP4; it starts empty, like the original.
"""
import base64
import csv
import html
import io
import json
import os
import re
import subprocess
import sys
import time

import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402
import paneless_a11y as a11y  # noqa: E402

import paneless_release  # noqa: E402
import mmc  # noqa: E402
import perfdata  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

SAMPLES = 100
COLORS = [(255, 0, 0), (0, 128, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255), (128, 0, 0), (192, 192, 192),
          (0, 255, 0), (0, 0, 128), (128, 128, 0), (128, 0, 128), (0, 128, 128), (64, 0, 0), (0, 64, 0), (0, 0, 64)]
SETTINGS = os.path.join(GLib.get_user_config_dir(), 'paneless', 'perfmon.htm')
FACE, GREY, WHITE, BLACK = (212, 208, 200), (128, 128, 128), (255, 255, 255), (0, 0, 0)
HELP = ('System Monitor\n\nShows how busy this computer is: processor, memory, disks, network and single programs. Click '
        'the + button to add counters. The numbers are measured by the system itself, once per interval.')
CSS = b"""
.sm-btn { min-width: 21px; min-height: 20px; padding: 0; margin: 0; }
.sm-legend { padding: 0; }
"""
_css = False


def _init_css():
    global _css
    if not _css:
        p = Gtk.CssProvider()
        p.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        _css = True


def fmt(v):
    if v is None:
        return '---'
    return '%.3f' % v if abs(v) < 1e10 else '%.3e' % v


def fmt_scale(s):
    return '%.3f' % s if s >= .001 else ('%.10f' % s).rstrip('0')


def fmt_duration(s):
    s = int(s)
    d, s = divmod(s, 86400)
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    if d:
        return '%d:%02d:%02d:%02d' % (d, h, m, s)
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)


class Line:
    """One counter in the display."""

    def __init__(self, path, color=0, scale=None, width=1, style=0, live=True):
        self.counter = None
        try:
            self.counter = perfdata.parse(path)
        except ValueError:
            if live:
                raise
        m = re.match(r'^(\\\\[^\\]+)?\\([^\\(]+)(?:\((.*)\))?\\([^\\]+)$', path)
        if not m:
            raise ValueError(path)
        self.machine = m.group(1) or '\\\\' + perfdata.computer_name()
        self.obj, self.instance, self.name = m.group(2), m.group(3) or '', m.group(4)
        self.path = '%s\\%s%s\\%s' % (self.machine, self.obj, '(%s)' % self.instance if self.instance else '', self.name)
        self.color, self.width, self.style = color % 16, width, style
        self.auto_scale = self.counter.scale if self.counter else 1.0
        self.scale = scale or self.auto_scale
        self.data = [None] * SAMPLES
        self.log = None                      # all samples of a log file

    def values(self):
        return [v for v in (self.log if self.log is not None else self.data) if v is not None]


def read_log(path):
    """(times, {counter path: [values]}) of a counter log written as text (CSV or TSV)."""
    with open(path, newline='', encoding='utf-8', errors='replace') as f:
        head = f.readline()
        f.seek(0)
        rows = list(csv.reader(f, delimiter='\t' if '\t' in head else ','))
    if not rows or not rows[0] or not rows[0][0].startswith('(PDH-'):
        raise ValueError('is not a performance log')
    names, times, cols = rows[0][1:], [], [[] for _ in rows[0][1:]]
    for r in rows[1:]:
        try:
            stamp, _, ms = r[0].partition('.')
            times.append(time.mktime(time.strptime(stamp, '%m/%d/%Y %H:%M:%S')) + float('0.' + (ms or '0')))
        except (ValueError, IndexError):
            continue
        for k in range(len(names)):
            try:
                cols[k].append(float(r[k + 1]))
            except (ValueError, IndexError):
                cols[k].append(None)
    if len(times) < 2:
        raise OverflowError('fewer than two samples')
    return times, dict(zip(names, cols))


class SysmonControl(Gtk.Box):
    """The control itself: toolbar, display, value bar, legend."""
    TOOLS = [[('new', 'New Counter Set'), ('clear', 'Clear Display')],
             [('current', 'View Current Activity'), ('log', 'View Log File Data')],
             [('chart', 'View Chart'), ('hist', 'View Histogram'), ('report', 'View Report')],
             [('add', 'Add'), ('delete', 'Delete'), ('highlight', 'Highlight')],
             [('copy', 'Copy Properties'), ('paste', 'Paste Counter List'), ('props', 'Properties')],
             [('freeze', 'Freeze Display'), ('update', 'Update Data'), ('help', 'Help')]]
    TOGGLES = ('current', 'log', 'chart', 'hist', 'report', 'highlight', 'freeze')

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        _init_css()
        self.win = win
        self.lines, self.pos, self.last, self.timer = [], 0, None, None
        self.reset_settings()
        self.busy = False
        # toolbar: rows of raised buttons that wrap by group
        self.tools = Gtk.Layout()
        self.tools.set_size_request(60, 36)
        self.tools.connect('size-allocate', self._wrap_tools)
        self.btn, self.rows = {}, 0
        for group in self.TOOLS:
            for name, tip in group:
                b = (Gtk.ToggleButton if name in self.TOGGLES else Gtk.Button)()
                b.get_style_context().add_class('sm-btn')
                b.set_can_focus(False)
                icon = 'tb-help' if name == 'help' else 'sm-' + name
                b.on, b.off = w2kicons.image(icon), w2kicons.image(icon, disabled=True)
                b.set_image(b.on)
                b.connect('notify::sensitive', lambda b, *_: b.set_image(b.on if b.get_sensitive() else b.off))
                b.set_tooltip_text(tip)
                b.connect('clicked', self._tool, name)
                b.set_size_request(23, 22)
                self.tools.put(b, 0, 0)
                self.btn[name] = b
        self.pack_start(self.tools, False, False, 0)
        self.rule = Gtk.DrawingArea()
        self.rule.set_size_request(-1, 1)
        self.rule.connect('draw', lambda w, cr: (cr.set_source_rgb(0, 0, 0), cr.paint(), False)[-1])
        self.pack_start(self.rule, False, False, 0)
        self.area = Gtk.DrawingArea()
        self.area.set_can_focus(True)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect('draw', self._draw)
        a11y.control(self.area, 'canvas', 'System Monitor')
        self.area.connect('button-press-event', self._press)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.add(self.area)
        self.pack_start(self.scroll, True, True, 0)
        self.store = Gtk.ListStore(object, str, str, str, str, str, str, object)
        self.tv = Gtk.TreeView(model=self.store)
        for i, (t, w) in enumerate((('Color', 44), ('Scale', 48), ('Counter', 92), ('Instance', 58), ('Parent', 48),
                                    ('Object', 60), ('Computer', 62))):
            c = Gtk.TreeViewColumn(t)
            r = Gtk.CellRendererPixbuf() if i == 0 else Gtk.CellRendererText()
            if i:
                r.set_property('ellipsize', Pango.EllipsizeMode.END)
                r.set_padding(2, 0)
                if i == 1:
                    r.set_property('xalign', 1.0)
                    c.set_alignment(1.0)
                c.pack_start(r, True)
                c.add_attribute(r, 'text', i)
                c.set_sort_column_id(i)
            else:
                c.pack_start(r, True)
                w2kui.surface_attr(c, r, 0)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            self.tv.append_column(c)
        self.tv.append_column(Gtk.TreeViewColumn(''))
        self.tv.get_selection().connect('changed', self._selected)
        self.tv.connect('button-press-event', self._legend_press)
        self.tv.connect('row-activated', lambda *_: self.properties(2))
        self.legend = w2kui.white_scroller(self.tv, -1, 78)
        for m, v in (('start', 11), ('end', 8), ('top', 4), ('bottom', 7)):
            getattr(self.legend, 'set_margin_' + m)(v)
        self.pack_start(self.legend, False, False, 0)
        for w in (self.area, self.tv):
            w.connect('key-press-event', self._key)
        self.connect('destroy', lambda *_: self.stop())
        self.show_all()
        self.update_buttons()
        self.start()

    # ---------------------------------------------------------------- settings
    def reset_settings(self):
        self.interval, self.auto, self.frozen = 1.0, True, False
        self.view, self.valuetype, self.highlight = 'chart', 'default', False
        self.show = {'legend': True, 'values': True, 'toolbar': True}
        self.title, self.vlabel, self.vgrid, self.hgrid, self.numbers = '', '', False, False, True
        self.vmax, self.vmin, self.border, self.appearance, self.dups = 100, 0, 'None', '3D', True
        self.colors = {'BackColorCtl': FACE, 'BackColor': FACE, 'ForeColor': BLACK, 'GridColor': GREY, 'TimeBarColor': (255, 0, 0)}
        self.font = 'Tahoma 8'
        self.logfile, self.logdata, self.logrange = '', None, (0.0, 1.0)

    def to_html(self, picture=False):
        """The settings as Windows 2000 stores them (an OBJECT with PARAM lines); readable in any browser too."""
        p = [('UpdateInterval', '%g' % self.interval), ('ManualUpdate', str(int(not self.auto))),
             ('DisplayType', {'chart': '1', 'hist': '2', 'report': '3'}[self.view]), ('ReportValueType', self.valuetype),
             ('ShowLegend', int(self.show['legend'])), ('ShowValueBar', int(self.show['values'])),
             ('ShowToolbar', int(self.show['toolbar'])), ('Highlight', int(self.highlight)), ('GraphTitle', self.title),
             ('YAxisLabel', self.vlabel), ('ShowVerticalGrid', int(self.vgrid)), ('ShowHorizontalGrid', int(self.hgrid)),
             ('ShowScaleLabels', int(self.numbers)), ('MaximumScale', '%g' % self.vmax), ('MinimumScale', '%g' % self.vmin),
             ('BorderStyle', self.border), ('Appearance', self.appearance), ('MonitorDuplicateInstances', int(self.dups)),
             ('Font', self.font), ('LogFileName', self.logfile)]
        p += [(k, '%d' % (v[0] | v[1] << 8 | v[2] << 16)) for k, v in self.colors.items()]
        p.append(('CounterCount', len(self.lines)))
        for i, l in enumerate(self.lines):
            q = 'Counter%05d.' % (i + 1)
            c = COLORS[l.color]
            p += [(q + 'Path', l.path), (q + 'Color', '%d' % (c[0] | c[1] << 8 | c[2] << 16)), (q + 'Width', l.width),
                  (q + 'LineStyle', l.style), (q + 'ScaleFactor', repr(l.scale))]
        s = '<HTML>\r\n<HEAD>\r\n<META NAME="GENERATOR" Content="System Monitor">\r\n<META HTTP-EQUIV="Content-Type" ' \
            'content="text/html; charset=utf-8">\r\n<TITLE>System Monitor</TITLE></HEAD><BODY BGCOLOR="#FFFFFF">\r\n' \
            '<OBJECT ID="DISystemMonitor1" WIDTH="100%" HEIGHT="100%"\r\nCLASSID="CLSID:C4D2D8E0-D1DD-11CE-940F-008029004347">\r\n'
        s += ''.join('\t<PARAM NAME="%s" VALUE="%s">\r\n' % (k, html.escape(str(v))) for k, v in p)
        if picture:
            s += self._html_picture()
        return s + '</OBJECT>\r\n</BODY>\r\n</HTML>\r\n'

    def _html_picture(self):
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, 640, 320)
        self._paint(cairo.Context(surf), 640, 320)
        b = io.BytesIO()
        surf.write_to_png(b)
        rows = ''
        for l in self.lines:
            v = l.values()
            rows += '<TR><TD>%s</TD>%s</TR>\r\n' % (html.escape(l.path), ''.join(
                '<TD ALIGN="right">%s</TD>' % fmt(x) for x in ((v[-1], sum(v) / len(v), min(v), max(v)) if v else [None] * 4)))
        return ('<P><IMG SRC="data:image/png;base64,%s" ALT="Chart"></P>\r\n<TABLE BORDER="1" CELLPADDING="3"><TR><TH>Counter</TH>'
                '<TH>Last</TH><TH>Average</TH><TH>Minimum</TH><TH>Maximum</TH></TR>\r\n%s</TABLE>\r\n'
                % (base64.b64encode(b.getvalue()).decode(), rows))

    def from_html(self, text, counters_only=False):
        p = {k: html.unescape(v) for k, v in re.findall(r'<PARAM\s+NAME="([^"]+)"\s+VALUE="([^"]*)"', text, re.I)}
        paths = [(k[:-5], v) for k, v in sorted(p.items()) if re.fullmatch(r'Counter\d+\.Path', k)]
        if not p or (counters_only and not paths):
            return False
        if not counters_only:
            keep = self.win
            self.reset_settings()
            self.win = keep

            def num(k, d, lo, hi):
                try:
                    return min(hi, max(lo, float(p.get(k, d))))
                except ValueError:
                    return d
            self.interval, self.auto = num('UpdateInterval', 1, 1, 3888000), p.get('ManualUpdate') != '1'
            self.view = {'2': 'hist', '3': 'report'}.get(p.get('DisplayType'), 'chart')
            self.valuetype = p.get('ReportValueType', 'default')
            for k, q in (('legend', 'ShowLegend'), ('values', 'ShowValueBar'), ('toolbar', 'ShowToolbar')):
                self.show[k] = p.get(q) != '0'
            self.highlight, self.vgrid, self.hgrid = (p.get(k) == '1' for k in ('Highlight', 'ShowVerticalGrid', 'ShowHorizontalGrid'))
            self.numbers, self.dups = p.get('ShowScaleLabels') != '0', p.get('MonitorDuplicateInstances') != '0'
            self.title, self.vlabel = p.get('GraphTitle', ''), p.get('YAxisLabel', '')
            self.vmin = num('MinimumScale', 0, 0, 1e9)
            self.vmax = max(self.vmin + 1, num('MaximumScale', 100, 1, 1e9))
            self.border, self.appearance, self.font = p.get('BorderStyle', 'None'), p.get('Appearance', '3D'), p.get('Font', 'Tahoma 8')
            for k in self.colors:
                if p.get(k, '').isdigit():
                    v = int(p[k])
                    self.colors[k] = (v & 255, v >> 8 & 255, v >> 16 & 255)
            self.lines, self.pos, self.last = [], 0, None
        for q, path in paths:
            try:
                c = int(p.get(q + 'Color', '255'))
                rgb = (c & 255, c >> 8 & 255, c >> 16 & 255)
                l = Line(re.sub(r'^\\\\[^\\]+', '', path), COLORS.index(rgb) if rgb in COLORS else len(self.lines),
                         float(p.get(q + 'ScaleFactor', 0)) or None, max(1, min(8, int(float(p.get(q + 'Width', 1))))),
                         max(0, min(4, int(float(p.get(q + 'LineStyle', 0))))))
            except ValueError:
                continue                     # a counter this computer does not have
            if all(l.path != x.path for x in self.lines):
                self.lines.append(l)
        log = p.get('LogFileName')
        if log and not counters_only:
            self.open_log(log, quiet=True)
        self.apply()
        return True

    def apply(self):
        """Show the settings after a change."""
        self.tools.set_visible(self.show['toolbar'])
        self.rule.set_visible(self.show['toolbar'])
        self.legend.set_visible(self.show['legend'] and self.view != 'report')
        self.start()
        self.fill_legend()
        self.update_buttons()
        self.area.queue_draw()

    # ---------------------------------------------------------------- sampling
    def start(self):
        self.stop()
        if self.auto and not self.frozen and self.logdata is None:
            self.timer = GLib.timeout_add(int(self.interval * 1000), self.sample)

    def stop(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def sample(self):
        if not self.lines or self.logdata is not None:
            return True
        now = perfdata.take(perfdata.sources_of([l.counter for l in self.lines]))
        if self.last is not None and all(k in self.last for k in now):
            for l in self.lines:
                l.data[self.pos] = l.counter.value(self.last, now)
            self.pos = (self.pos + 1) % SAMPLES
            self.area.queue_draw()
        self.last = now
        return True

    # ---------------------------------------------------------------- counters
    def add(self, counter):
        """False if the counter is already shown."""
        path = counter.path()
        if any(l.path == path for l in self.lines):
            return False
        used = [l.color for l in self.lines]
        col = next((i for i in range(16) if i not in used), len(self.lines) % 16)
        l = Line(path, col, counter.scale)
        self.lines.append(l)
        self.last = None
        self.fill_legend(l)
        if len(self.lines) == 1:
            self.sample()
        self.update_buttons()
        self.area.queue_draw()
        return True

    def fill_legend(self, select=None):
        cur = select or self.current()
        self.busy = True
        self.store.clear()
        for l in self.lines:
            sc = w2kicons._scale()
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 38 * sc, 12 * sc)
            s.set_device_scale(sc, sc)
            cr = cairo.Context(s)
            self._pen(cr, l)
            cr.move_to(0, 6.5)
            cr.line_to(38, 6.5)
            cr.stroke()
            it = self.store.append([s, fmt_scale(l.scale), l.name, l.instance or '---', '---', l.obj, l.machine, l])
            if l is cur:
                self.tv.get_selection().select_iter(it)
        self.busy = False
        if self.current() is None and len(self.store):
            self.tv.get_selection().select_path(0)
        self.area.queue_draw()

    def current(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it][7] if it is not None else None

    def _selected(self, *_):
        if not self.busy:
            self.update_buttons()
            self.area.queue_draw()

    def delete(self):
        l = self.current()
        if l is None:
            return
        i = self.lines.index(l)
        self.lines.remove(l)
        self.fill_legend(self.lines[min(i, len(self.lines) - 1)] if self.lines else None)
        self.update_buttons()

    def clear(self):
        for l in self.lines:
            l.data = [None] * SAMPLES
        self.pos, self.last = 0, None
        self.area.queue_draw()

    def open_log(self, path, quiet=False):
        try:
            times, data = read_log(path)
            lines = []
            for n in data:
                try:
                    lines.append(Line(n, len(lines), live=False))
                except ValueError:
                    continue
        except OverflowError:
            err = 'Data source %s is invalid.  The log file contains fewer than two data samples.' % path
        except (OSError, ValueError, csv.Error) as e:
            err = ('Data source %s is either invalid or cannot be found.  System message: %s'
                   % (path, getattr(e, 'strerror', None) or e))
        else:
            self.logfile, self.logdata, self.logrange = path, (times, data), (0.0, 1.0)
            old = {l.path: l for l in self.lines}
            self.lines = [old.get(l.path, l) for l in lines]
            self.cut_log()
            self.apply()
            return True
        if not quiet:
            w2kui.msgbox(self.win, err, 'System Monitor', 'error')
        return False

    def cut_log(self):
        times, data = self.logdata
        a, b = (int(round(x * (len(times) - 1))) for x in self.logrange)
        b = max(b, min(a + 1, len(times) - 1))
        for l in self.lines:
            l.log = data.get(l.path, [])[a:b + 1]
        self.logspan = (times[a], times[b])
        self.area.queue_draw()

    def current_activity(self):
        if self.logdata is not None:
            self.logdata = None
            for l in self.lines:
                l.log = None
            self.lines = [l for l in self.lines if l.counter]
            self.clear()
            self.apply()

    # ---------------------------------------------------------------- toolbar
    def _wrap_tools(self, w, a):
        x, y, rows = 18, 7, 1
        moved = False
        for g in self.TOOLS:
            width = 23 * len(g)
            if x + width > a.width and x > 18:
                x, y, rows = 7, y + 31, rows + 1
            for i, (n, _t) in enumerate(g):
                if self.btn[n].pos != (x + 23 * i, y) if hasattr(self.btn[n], 'pos') else True:
                    self.btn[n].pos = (x + 23 * i, y)
                    self.tools.move(self.btn[n], x + 23 * i, y)
                    moved = True
            x += width + 16
        if rows != self.rows:
            self.rows = rows
            GLib.idle_add(lambda: (self.tools.set_size_request(60, 36 + 31 * (rows - 1)), False)[1])
        if moved:                                        # GTK takes no new places while it hands out places
            GLib.idle_add(lambda: (self.tools.queue_resize(), False)[1])

    def update_buttons(self):
        self.busy = True
        live = self.logdata is None
        for n, on in (('current', live), ('log', not live), ('chart', self.view == 'chart'), ('hist', self.view == 'hist'),
                      ('report', self.view == 'report'), ('highlight', self.highlight), ('freeze', self.frozen)):
            self.btn[n].set_active(on)
        some = bool(self.lines)
        for n, on in (('new', some), ('clear', some and live), ('delete', some), ('highlight', some and self.view != 'report'),
                      ('copy', True), ('freeze', some and live and self.auto), ('update', some and live and (self.frozen or not self.auto))):
            self.btn[n].set_sensitive(on)
        self.busy = False

    def _tool(self, b, name):
        if self.busy:
            return
        if name == 'new':
            if any(l.values() for l in self.lines) and w2kui.msgbox(
                    self.win, 'This action will erase the data in the graph.\nDo you want to continue?', 'System Monitor Control',
                    'warning', ('_Yes', '_No')) != 0:
                return
            self.current_activity()
            self.lines = []
            self.clear()
            self.fill_legend()
        elif name == 'clear':
            self.clear()
        elif name == 'current':
            self.current_activity()
        elif name == 'log':
            if self.logdata is None:
                self.pick_log(self.win)
        elif name in ('chart', 'hist', 'report'):
            self.view = name
            self.apply()
        elif name == 'add':
            AddCounters(self.win, self.add, self.logdata[1] if self.logdata else None)
        elif name == 'delete':
            self.delete()
        elif name == 'highlight':
            self.highlight = not self.highlight
            self.area.queue_draw()
        elif name == 'copy':
            __import__('paneless_clip').copy(self.to_html())
        elif name == 'paste':
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).request_text(self._pasted)
        elif name == 'props':
            self.properties()
        elif name == 'freeze':
            self.frozen = not self.frozen
            self.last = None
            self.start()
        elif name == 'update':
            if self.last is None or time.monotonic() - self.last.t > 2 * max(1, self.interval):
                self.last = None
                self.sample()
                GLib.timeout_add(500, lambda: (self.sample(), False)[1])
            else:
                self.sample()
        elif name == 'help':
            w2kui.msgbox(self.win, HELP, 'System Monitor', 'info')
        self.update_buttons()

    def _pasted(self, _clip, text):
        if not text or not self.from_html(text, counters_only=True):
            w2kui.msgbox(self.win, 'The settings do not contain any complete System Monitor HTML objects.',
                         'System Monitor Control', 'warning')

    def pick_log(self, parent):
        d = Gtk.FileChooserDialog(title='Select Log File', transient_for=parent, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name('Log Files (*.csv;*.tsv)')
        f.add_pattern('*.csv')
        f.add_pattern('*.tsv')
        d.add_filter(f)
        folder = os.path.expanduser('~/PerfLogs')
        if os.path.isdir(folder):
            d.set_current_folder(folder)
        fn = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        return self.open_log(fn) if fn else False

    def _key(self, w, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        n = {Gdk.KEY_h: 'highlight', Gdk.KEY_u: 'update'}.get(Gdk.keyval_to_lower(ev.keyval)) if ctrl else None
        if ev.keyval == Gdk.KEY_Delete:
            n = 'delete'
        if n and self.btn[n].get_sensitive():
            self._tool(None, n)
            return True
        return False

    def _press(self, w, ev):
        w.grab_focus()
        if ev.button == 3:
            self._menu(ev)
        elif ev.type == Gdk.EventType._2BUTTON_PRESS:
            l = self._line_at(ev.x, ev.y)
            if l is not None:
                self.fill_legend(l)
        return True

    def _legend_press(self, tv, ev):
        if ev.button == 3:
            self._menu(ev)
            return True
        return False

    def _menu(self, ev):
        m = mmc.build_menu([('A_dd Counters...', lambda: self._tool(None, 'add'), True), ('Save _As...', self.save_as, True), mmc.SEP,
                            ('P_roperties...', self.properties, True)])
        m.attach_to_widget(self, None)
        m.popup_at_pointer(ev)

    def save_as(self):
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self.win, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        filters = []
        for n, e in (('Web Page (*.htm)', '*.htm'), ('Report (*.tsv)', '*.tsv')):
            f = Gtk.FileFilter()
            f.set_name(n)
            f.add_pattern(e)
            d.add_filter(f)
            filters.append(f)
        fn = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        tsv = d.get_filter() is filters[1]
        d.destroy()
        if not fn:
            return
        if not os.path.splitext(fn)[1]:
            fn += '.tsv' if tsv else '.htm'
        try:
            with open(fn, 'w', encoding='utf-8', newline='') as f:
                f.write(self.report_tsv() if fn.lower().endswith('.tsv') else self.to_html(True))
        except OSError as e:
            w2kui.msgbox(self.win, 'Error occurred writing to file %s.  System message: %s' % (fn, e.strerror), 'System Monitor', 'error')

    def report_tsv(self):
        t = time.localtime()
        s = 'Reported on \\\\%s\r\nDate: %s\r\nTime: %s\r\nData: %s\r\n' % (
            perfdata.computer_name(), w2kui.win_date(t), w2kui.win_time(t), self.logfile if self.logdata else 'Current Activity')
        if self.logdata is None:
            s += 'Interval: %5.2f seconds\r\n' % self.interval
        s += '\r\nComputer\tObject\tInstance\tCounter\tLast\tAverage\tMinimum\tMaximum\r\n'
        for l in self.lines:
            v = l.values()
            st = (self.lastvalue(l), sum(v) / len(v), min(v), max(v)) if v else (None,) * 4
            s += '\t'.join([l.machine, l.obj, l.instance, l.name] + [fmt(x) for x in st]) + '\r\n'
        return s

    def properties(self, page=0):
        SysmonProperties(self.win, self, page)

    # ---------------------------------------------------------------- drawing
    def lastvalue(self, l):
        if l.log is not None:
            v = l.values()
            return v[-1] if v else None
        return l.data[(self.pos - 1) % SAMPLES]

    def shown_value(self, l):
        """The one value a histogram or report shows."""
        v, k = l.values(), self.valuetype
        if k == 'default':
            k = 'average' if l.log is not None else 'current'
        if not v:
            return None
        return {'current': self.lastvalue(l), 'average': sum(v) / len(v), 'minimum': min(v), 'maximum': max(v)}.get(k)

    def _rgb(self, cr, c):
        cr.set_source_rgb(c[0] / 255, c[1] / 255, c[2] / 255)

    def _text(self, cr, x, y, text, align=0, bold=False, color=None):
        lay = self.area.create_pango_layout(text)
        fd = Pango.FontDescription(self.font)
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        lay.set_font_description(fd)
        w, h = lay.get_pixel_size()
        self._rgb(cr, color or self.colors['ForeColor'])
        cr.move_to(int(x - w * align), int(y))
        PangoCairo.show_layout(cr, lay)
        return w, h

    def _width(self, text):
        lay = self.area.create_pango_layout(text)
        lay.set_font_description(Pango.FontDescription(self.font))
        return lay.get_pixel_size()

    def _sunken(self, cr, x, y, w, h, flat=False):
        cr.set_line_width(1)
        self._rgb(cr, GREY)
        cr.move_to(x + .5, y + h)
        cr.line_to(x + .5, y + .5)
        cr.line_to(x + w, y + .5)
        cr.stroke()
        self._rgb(cr, GREY if flat else WHITE)
        cr.move_to(x + w - .5, y)
        cr.line_to(x + w - .5, y + h - .5)
        cr.line_to(x, y + h - .5)
        cr.stroke()

    def _pen(self, cr, l, high=False):
        self._rgb(cr, COLORS[l.color])
        cr.set_line_width(l.width)
        cr.set_dash({1: [9, 5], 2: [2, 3], 3: [9, 4, 2, 4], 4: [9, 4, 2, 4, 2, 4]}.get(l.style, []) if l.width == 1 else [])
        if high:
            b = self.colors['BackColor']
            self._rgb(cr, WHITE if sum(b) < 384 else BLACK)
            cr.set_line_width(3)
            cr.set_dash([])

    def _draw(self, w, cr):
        self._paint(cr, w.get_allocated_width(), w.get_allocated_height())
        return False

    def _paint(self, cr, W, H):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        self._rgb(cr, self.colors['BackColorCtl'])
        cr.paint()
        flat = self.appearance == 'Flat'
        if self.border != 'None':
            self._sunken(cr, 0, 0, W, H, flat)
        if self.view == 'report':
            self._report(cr, W)
            return
        self.area.set_size_request(120, 90)
        x1, y = W - 8, 12
        if self.title:
            y += self._text(cr, W / 2, 4, self.title, .5)[1]
        fh = self._width('0')[1]
        x0 = 11
        if self.vlabel:
            cr.save()
            cr.translate(4, H / 2)
            cr.rotate(-1.5707963)
            lw = self._width(self.vlabel)[0]
            cr.move_to(-lw / 2, 0)
            lay = self.area.create_pango_layout(self.vlabel)
            lay.set_font_description(Pango.FontDescription(self.font))
            self._rgb(cr, self.colors['ForeColor'])
            PangoCairo.show_layout(cr, lay)
            cr.restore()
            x0 += fh + 2
        if self.numbers:
            x0 += max(28, self._width('%g' % self.vmax)[0] + 8)
        # value bar, right aligned, in as many rows as it needs
        rows = []
        if self.show['values']:
            l = self.current()
            v = l.values() if l else []
            dur = self.logspan[1] - self.logspan[0] if self.logdata else SAMPLES * self.interval
            st = (self.lastvalue(l) or 0.0, sum(v) / len(v), min(v), max(v)) if v else (0.0,) * 4
            items = [(n, fmt(x)) for n, x in zip(('Last', 'Average', 'Min', 'Max'), st)] + [('Duration', fmt_duration(dur))]
            for n, x in items:
                need = self._width(n)[0] + 5 + 88 + 9
                if not rows or rows[-1][0] + need > x1 - 4:
                    rows.append([0, []])
                rows[-1][0] += need
                rows[-1][1].append((n, x, need))
        bar = 19 * len(rows)
        y1 = H - 6 - bar - (6 if rows else 4)
        if y1 - y < 20:
            y1 = y + 20
        yy = y1 + 9
        for total, its in rows:
            x = x1 - total + 9
            for n, val, need in its:
                lw = need - 5 - 88 - 9
                self._text(cr, x, yy, n)
                self._sunken(cr, x + lw + 5, yy - 1, 88, fh + 3, flat)
                self._text(cr, x + lw + 5 + 85, yy, val, 1)
                x += need
            yy += 19
        # the plot
        pw, ph = x1 - x0, y1 - y
        self._rgb(cr, self.colors['BackColor'])
        cr.rectangle(x0, y, pw, ph)
        cr.fill()
        ticks = 10 if ph > 260 else 5 if ph > 70 else 2
        for i in range(ticks + 1):
            ty = y + int(round((ph - 1) * i / ticks))
            if self.hgrid and 0 < i < ticks:
                self._rgb(cr, self.colors['GridColor'])
                cr.rectangle(x0, ty, pw, 1)
                cr.fill()
            if self.numbers:
                self._text(cr, x0 - 9, ty - fh // 2, '%g' % (self.vmax - (self.vmax - self.vmin) * i / ticks), 1)
        if self.vgrid:
            self._rgb(cr, self.colors['GridColor'])
            for i in range(1, 10):
                cr.rectangle(x0 + int(pw * i / 10), y, 1, ph)
                cr.fill()
        self._sunken(cr, x0, y, pw, ph, flat)
        self.plot = (x0 + 1, y + 1, pw - 2, ph - 2)
        cr.save()
        cr.rectangle(*self.plot)
        cr.clip()
        (self._chart if self.view == 'chart' else self._hist)(cr, *self.plot)
        cr.restore()

    def _y(self, l, v, y, h):
        f = (v * l.scale - self.vmin) / float(self.vmax - self.vmin)
        return y + h - 1 - min(1.0, max(0.0, f)) * (h - 1)

    def _points(self, l, x, y, w, h):
        """Pieces of the line: lists of points."""
        out, cur = [], []
        data = l.log if l.log is not None else l.data
        n = max(2, len(data))
        for i, v in enumerate(data):
            if v is None or (l.log is None and i == self.pos):
                if cur:
                    out.append(cur)
                cur = []
            if v is not None:
                cur.append((x + int(i * (w - 1) / (n - 1)) + .5, int(self._y(l, v, y, h)) + .5))
        return out + ([cur] if cur else [])

    def _chart(self, cr, x, y, w, h):
        sel = self.current()
        for l in sorted(self.lines, key=lambda l: self.highlight and l is sel):
            self._pen(cr, l, self.highlight and l is sel)
            for pts in self._points(l, x, y, w, h):
                cr.move_to(*pts[0])
                for p in pts[1:] or [(pts[0][0] + 1, pts[0][1])]:
                    cr.line_to(*p)
                cr.stroke()
        cr.set_dash([])
        if self.logdata is None:
            self._rgb(cr, self.colors['TimeBarColor'])
            cr.rectangle(x + int(max(0, self.pos - (1 if any(l.values() for l in self.lines) else 0)) * (w - 1) / (SAMPLES - 1)), y, 2, h)
            cr.fill()

    def _line_at(self, px, py):
        if self.view != 'chart' or not getattr(self, 'plot', None):
            return None
        best = (7.0, None)
        for l in self.lines:
            for pts in self._points(l, *self.plot):
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    if ax - 2 <= px <= bx + 2:
                        f = min(1, max(0, (px - ax) / max(1, bx - ax)))
                        best = min(best, (abs(ay + (by - ay) * f - py), l), key=lambda z: z[0])
        return best[1]

    def _hist(self, cr, x, y, w, h):
        n = len(self.lines)
        sel = self.current()
        for i, l in enumerate(self.lines):
            v = self.shown_value(l)
            if v is None:
                continue
            a, b = x + int(w * i / n), x + int(w * (i + 1) / n)
            top = int(self._y(l, v, y, h))
            self._rgb(cr, COLORS[l.color])
            if self.highlight and l is sel:
                self._rgb(cr, WHITE if sum(self.colors['BackColor']) < 384 else BLACK)
            cr.rectangle(a, top, b - a - (1 if i < n - 1 else 0), y + h - top)
            cr.fill()
            if i < n - 1:
                self._rgb(cr, WHITE)
                cr.rectangle(b - 1, top, 1, y + h - top)
                cr.fill()

    def _report(self, cr, W):
        fh = self._width('0')[1] + 2
        y = 9
        if self.title:
            y += self._text(cr, W / 2, 4, self.title, .5)[1]
        groups = {}
        for l in self.lines:
            groups.setdefault(l.machine, {}).setdefault(l.obj, []).append(l)
        for m, objs in groups.items():
            self._text(cr, 17, y, m, bold=True)
            y += fh + 4
            for o in sorted(objs):
                insts, names = [], []
                for l in objs[o]:
                    if l.instance not in insts:
                        insts.append(l.instance)
                    if l.name not in names:
                        names.append(l.name)
                self._text(cr, 27, y, o, bold=True)
                for i, n in enumerate(insts):
                    self._text(cr, 240 + 90 * i, y, n[:14], 1, bold=True)
                y += fh
                for n in names:
                    self._text(cr, 52, y, n, bold=True)
                    for l in objs[o]:
                        if l.name == n:
                            self._text(cr, 253 + 90 * insts.index(l.instance), y, fmt(self.shown_value(l)), 1)
                    y += fh
                y += fh - 4
        self.area.set_size_request(120, int(y))


class AddCounters(Gtk.Window):
    """Add Counters. done(counter) is called for each one; `log` limits the lists to what a log file holds."""

    def __init__(self, parent, done, log=None, title='Add Counters'):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.done, self.table = done, {}
        if log is None:
            for o, (_s, has, cs) in perfdata.OBJECTS.items():
                self.table[o] = (sorted(cs, key=str.lower), perfdata.instances(o) if has else [])
        else:
            for p in log:
                l = Line(p, live=False)
                c, i = self.table.setdefault(l.obj, ([], []))
                if l.name not in c:
                    c.append(l.name)
                if l.instance and l.instance not in i:
                    i.append(l.instance)
        f = Gtk.Fixed()
        f.set_size_request(393, 288)
        self.add(f)
        machine = '\\\\' + perfdata.computer_name()
        r1 = Gtk.RadioButton.new_with_mnemonic(None, 'Use _local computer counters')
        r2 = Gtk.RadioButton.new_with_mnemonic_from_widget(r1, 'Select _counters from computer:')
        r2.set_active(True)
        self.comp = w2kui.combo()
        self.comp.append_text(machine)
        self.comp.set_active(0)
        r1.connect('toggled', lambda b: self.comp.set_sensitive(not b.get_active()))
        self.obj = w2kui.combo()
        self.objs = sorted(self.table, key=str.lower)
        for o in self.objs:
            self.obj.append_text(o)
        self.obj.connect('changed', self._object)
        lab = Gtk.Label.new_with_mnemonic('Performance _object:')
        lab.set_mnemonic_widget(self.obj)
        self.c_all = Gtk.RadioButton.new_with_mnemonic(None, 'All cou_nters')
        self.c_sel = Gtk.RadioButton.new_with_mnemonic_from_widget(self.c_all, 'Select co_unters from list')
        self.i_all = Gtk.RadioButton.new_with_mnemonic(None, 'All _instances')
        self.i_sel = Gtk.RadioButton.new_with_mnemonic_from_widget(self.i_all, '_Select instances from list:')
        self.c_sel.set_active(True)
        self.i_sel.set_active(True)
        self.clist, cw = self._list()
        self.ilist, iw = self._list()
        self.c_all.connect('toggled', lambda b: self.clist.set_sensitive(not b.get_active()))
        self.i_all.connect('toggled', lambda b: self.ilist.set_sensitive(not b.get_active()))
        self.clist.get_selection().connect('changed', lambda *_: self._explain_text())
        self.clist.connect('row-activated', lambda *_: self._add())
        for w, x, y, ww, hh in ((r1, 9, 11, -1, -1), (r2, 9, 32, -1, -1), (self.comp, 9, 51, 178, 21), (lab, 9, 81, -1, -1),
                                (self.obj, 9, 98, 178, 21), (self.c_all, 9, 124, -1, -1), (self.c_sel, 9, 144, -1, -1),
                                (cw, 9, 163, 180, 96), (self.i_all, 203, 124, -1, -1), (self.i_sel, 203, 144, -1, -1),
                                (iw, 203, 163, 180, 96)):
            w.set_size_request(ww, hh)
            f.put(w, x, y)
        self.b_add = w2kui.button('_Add', self._add)
        for b, y in ((self.b_add, 9), (w2kui.button('Clo_se', self.destroy), 37), (w2kui.button('_Explain', self._explain), 65)):
            f.put(b, 308, y)
        self.b_add.set_can_default(True)
        self.set_default(self.b_add)
        self.exp = None
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (self.destroy(), True)[1])
        self.connect('destroy', lambda *_: self.exp and self.exp.destroy())
        self.obj.set_active(self.objs.index('Processor') if 'Processor' in self.objs else 0)
        self.show_all()

    def _list(self):
        tv = Gtk.TreeView(model=Gtk.ListStore(str))
        tv.set_headers_visible(False)
        r = Gtk.CellRendererText()
        r.set_padding(2, 0)
        tv.append_column(Gtk.TreeViewColumn('', r, text=0))
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        return tv, w2kui.white_scroller(tv, 180, 96)

    def _object(self, *_):
        o = self.obj.get_active_text()
        cs, ins = self.table[o]
        for tv, rows, want in ((self.clist, cs, perfdata.DEFAULT_COUNTER.get(o)), (self.ilist, ins, '_Total')):
            m = tv.get_model()
            m.clear()
            for r in rows:
                m.append([r])
            if rows:
                i = rows.index(want) if want in rows else 0
                tv.set_cursor(i)
                GLib.idle_add(lambda tv=tv, i=i: (tv.scroll_to_cell(i, None, True, .4, 0), False)[1] if tv.get_realized() else False)
        for w in (self.i_all, self.i_sel):
            w.set_sensitive(bool(ins))
        self.ilist.set_sensitive(bool(ins) and self.i_sel.get_active())

    def _chosen(self, tv, everything):
        m = tv.get_model()
        return [r[0] for r in m] if everything else [m[p][0] for p in tv.get_selection().get_selected_rows()[1]]

    def _add(self):
        o = self.obj.get_active_text()
        cs = self._chosen(self.clist, self.c_all.get_active())
        ins = self._chosen(self.ilist, self.i_all.get_active()) if self.table[o][1] else ['']
        dup = False
        for c in cs:
            for i in ins:
                try:
                    dup |= self.done(perfdata.Counter(o, c, i)) is False
                except KeyError:
                    continue
        if dup:
            w2kui.msgbox(self, "One or more of the selected counters are already present\nand won't be added again.",
                         'Add Counters', 'warning')

    def _explain_text(self):
        if self.exp:
            cs = self._chosen(self.clist, False)
            e = perfdata.OBJECTS.get(self.obj.get_active_text(), (0, 0, {}))[2].get(cs[-1] if cs else '')
            self.exp.tv.get_buffer().set_text(e[2] if e else '')
            self.exp.set_title('Explain Text - \\\\%s\\%s\\%s' % (perfdata.computer_name(), self.obj.get_active_text(), cs[-1] if cs else ''))

    def _explain(self):
        if not self.exp:
            self.exp = Gtk.Window(transient_for=self, type_hint=Gdk.WindowTypeHint.DIALOG)
            self.exp.set_default_size(393, 96)
            self.exp.tv = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD, left_margin=3)
            self.exp.add(w2kui.white_scroller(self.exp.tv))
            self.exp.connect('destroy', lambda *_: setattr(self, 'exp', None))
            self.exp.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (w.destroy(), True)[1])
            x, y = self.get_position()
            self.exp.move(x, y + self.get_size()[1] + 26)
            self.exp.show_all()
        self._explain_text()


class TimeRange(Gtk.DrawingArea):
    """The bar with two ends on the Source page."""

    def __init__(self, a, b, changed):
        super().__init__()
        self.a, self.b, self.changed, self.drag = a, b, changed, None
        self.set_size_request(363, 34)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._down)
        self.connect('motion-notify-event', self._move)
        self.connect('button-release-event', lambda *_: setattr(self, 'drag', None))

    def _draw(self, w, cr):
        W, H = w.get_allocated_width() - 12, 20
        on = self.get_sensitive()
        for c, x, y, ww, hh in ((GREY, 0, 0, W + 12, H), (WHITE if on else FACE, 1, 1, W + 10, H - 2)):
            cr.set_source_rgb(*[v / 255 for v in c])
            cr.rectangle(x, y, ww, hh)
            cr.fill()
        if on:
            cr.set_source_rgb(0, 0, .5)
            cr.rectangle(6 + self.a * W, 3, (self.b - self.a) * W, H - 6)
            cr.fill()
            for p in (self.a, self.b):
                x = int(6 + p * W)
                cr.set_source_rgb(.83, .82, .78)
                cr.rectangle(x - 4, 1, 8, H - 2)
                cr.fill()
                cr.set_source_rgb(0, 0, 0)
                cr.set_line_width(1)
                cr.rectangle(x - 4 + .5, 1.5, 7, H - 3)
                cr.stroke()
        return False

    def _down(self, w, ev):
        p = (ev.x - 6) / max(1, self.get_allocated_width() - 12)
        self.drag = 'a' if abs(p - self.a) <= abs(p - self.b) else 'b'
        self._move(w, ev)

    def _move(self, w, ev):
        if self.drag:
            p = min(1.0, max(0.0, (ev.x - 6) / max(1, self.get_allocated_width() - 12)))
            if self.drag == 'a':
                self.a = min(p, self.b)
            else:
                self.b = max(p, self.a)
            self.queue_draw()
            self.changed()


class SysmonProperties(w2kui.PropertySheet):
    def __init__(self, win, sm, page=0):
        super().__init__(win, 'System Monitor Properties', width=408, height=420)
        self.sm = sm
        self.edit = {l.path: (l.color, l.scale, l.width, l.style) for l in sm.lines}
        self.paths = [l.path for l in sm.lines]
        self.colors = dict(sm.colors)
        self._general()
        self._source()
        self._data()
        self._graph()
        self._colors()
        self._fonts()
        self.on_apply = self._commit
        self.show_all()
        self.nb.set_current_page(page)
        self.apply.set_sensitive(False)

    def _check(self, text, on):
        c = Gtk.CheckButton.new_with_mnemonic(text)
        c.set_active(bool(on))
        c.connect('toggled', self.changed)
        return c

    def _radios(self, items, cur):
        out, first = {}, None
        for k, t in items:
            b = Gtk.RadioButton.new_with_mnemonic_from_widget(first, t)
            first = first or b
            b.set_active(k == cur)
            b.connect('toggled', self.changed)
            out[k] = b
        return out

    @staticmethod
    def _which(radios):
        return next(k for k, b in radios.items() if b.get_active())

    def _combo(self, items, cur, width=95):
        c = w2kui.combo()
        for i in items:
            c.append_text(i)
        c.set_active(items.index(cur) if cur in items else 0)
        c.get_child().set_width_chars(2)
        c.set_size_request(width, 21)
        c.connect('changed', self.changed)
        return c

    def _entry(self, text, width=80):
        e = Gtk.Entry()
        e.set_text(str(text))
        e.set_width_chars(4)
        e.set_size_request(width, 21)
        e.connect('changed', self.changed)
        return e

    def _general(self):
        sm, p = self.sm, self.page('General')

        def grid(title, widgets, columns=3):
            g = Gtk.Grid(row_spacing=4)
            for i, w in enumerate(widgets):
                w.set_size_request(110, -1)
                g.attach(w, *((i % columns, i // columns) if columns == 3 else (i // 3, i % 3)), 1, 1)
            p.pack_start(w2kui.groupbox(title, g), False, False, 0)
        self.r_view = self._radios((('chart', '_Graph'), ('hist', '_Histogram'), ('report', '_Report')), sm.view)
        grid('View', self.r_view.values())
        self.c_show = {k: self._check(t, sm.show[k]) for k, t in (('legend', '_Legend'), ('values', '_Value bar'), ('toolbar', '_Toolbar'))}
        grid('Display elements', self.c_show.values())
        self.r_val = self._radios((('default', '_Default'), ('current', '_Current'), ('average', 'Av_erage'), ('minimum', '_Minimum'),
                                   ('maximum', 'Ma_ximum')), sm.valuetype)
        grid('Report and histogram data', self.r_val.values(), 2)
        g = Gtk.Grid(column_spacing=17, row_spacing=2)
        self.cb_app = self._combo(['Flat', '3D'], sm.appearance, 120)
        self.cb_bor = self._combo(['None', 'Fixed Single'], sm.border, 120)
        for i, (t, c) in enumerate((('Appeara_nce:', self.cb_app), ('_Border:', self.cb_bor))):
            l = Gtk.Label.new_with_mnemonic(t)
            l.set_xalign(0)
            l.set_mnemonic_widget(c)
            g.attach(l, i, 0, 1, 1)
            g.attach(c, i, 1, 1, 1)
        p.pack_start(g, False, False, 4)
        row = Gtk.Box(spacing=8)
        self.c_auto = self._check('_Update automatically every:', sm.auto)
        self.e_int = self._entry('%g' % sm.interval, 83)
        self.c_auto.connect('toggled', lambda c: self.e_int.set_sensitive(c.get_active()))
        self.e_int.set_sensitive(sm.auto)
        for w in (self.c_auto, self.e_int, Gtk.Label(label='seconds')):
            row.pack_start(w, False, False, 0)
        p.pack_start(row, False, False, 0)
        self.c_dup = self._check('Allo_w duplicate counter instances', sm.dups)
        p.pack_start(self.c_dup, False, False, 0)

    def _source(self):
        sm, p = self.sm, self.page('Source')
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.r_src = self._radios((('live', '_Current activity'), ('log', '_Log file:')), 'log' if sm.logdata else 'live')
        for w in self.r_src.values():
            b.pack_start(w, False, False, 0)
        row = Gtk.Box(spacing=6)
        row.set_margin_start(17)
        self.e_log = self._entry(sm.logfile, 220)
        br = w2kui.button('_Browse...', self._browse)
        row.pack_start(self.e_log, True, True, 0)
        row.pack_start(br, False, False, 0)
        b.pack_start(row, False, False, 0)

        def sens(*_):
            on = self.r_src['log'].get_active()
            self.e_log.set_sensitive(on)
            br.set_sensitive(on)
        self.r_src['log'].connect('toggled', sens)
        sens()
        p.pack_start(w2kui.groupbox('Data source', b), False, False, 0)
        p.pack_start(w2kui.label('Click Time Range to view the total time range of a log file. To select a shorter time range to view '
                                 'within the file, drag the left or right side of the following bar. The view range persists across '
                                 'log files until you reset it.', wrap=True), False, False, 6)
        t = w2kui.button('_Time Range', self._timerange, 90)
        t.set_halign(Gtk.Align.START)
        p.pack_start(t, False, False, 0)
        self.l_total, self.l_view = Gtk.Label(), Gtk.Label()
        self.tr = TimeRange(*sm.logrange, self._ranged)
        for w in (self.l_total, self.tr, self.l_view):
            p.pack_start(w, False, False, 0)
        self._ranged(mark=False)

    def _browse(self):
        d = Gtk.FileChooserDialog(title='Select Log File', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        if os.path.isdir(os.path.expanduser('~/PerfLogs')):
            d.set_current_folder(os.path.expanduser('~/PerfLogs'))
        if d.run() == Gtk.ResponseType.OK:
            self.e_log.set_text(d.get_filename())
        d.destroy()

    def _timerange(self):
        if self.r_src['log'].get_active() and self.e_log.get_text().strip():
            if self.sm.open_log(self.e_log.get_text().strip()):
                self._reload_data()
                self._ranged(mark=False)

    def _ranged(self, mark=True):
        d = self.sm.logdata
        self.tr.set_sensitive(d is not None)
        if d is None:
            self.l_total.set_text('Total range')
            self.l_view.set_text('View range')
        else:
            t = d[0]

            def say(x):
                k = time.localtime(x)
                return '%s %s' % (w2kui.win_date(k), w2kui.win_time(k))
            pick = [t[int(round(x * (len(t) - 1)))] for x in (self.tr.a, self.tr.b)]
            self.l_total.set_text('Total range:  %s  -  %s' % (say(t[0]), say(t[-1])))
            self.l_view.set_text('View range:  %s  -  %s' % (say(pick[0]), say(pick[1])))
        self.tr.queue_draw()
        if mark:
            self.changed()

    def _data(self):
        p = self.page('Data')
        l = Gtk.Label.new_with_mnemonic('Co_unters:')
        l.set_xalign(0)
        p.pack_start(l, False, False, 0)
        self.d_store = Gtk.ListStore(str)
        self.d_tv = Gtk.TreeView(model=self.d_store, headers_visible=False)
        self.d_tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        l.set_mnemonic_widget(self.d_tv)
        p.pack_start(w2kui.white_scroller(self.d_tv, -1, 200), True, True, 0)
        row = Gtk.Box(spacing=6)
        row.pack_start(w2kui.button('A_dd...', lambda: AddCounters(self, self._data_add, self.sm.logdata[1] if self.sm.logdata else None)), False, False, 0)
        self.b_rem = w2kui.button('_Remove', self._data_remove)
        row.pack_start(self.b_rem, False, False, 0)
        p.pack_start(row, False, False, 0)
        g = Gtk.Grid(column_spacing=16, row_spacing=8)
        self.d_color = Gtk.ComboBox(model=Gtk.ListStore(object))
        for c in COLORS:
            sc = w2kicons._scale()
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, 52 * sc, 12 * sc)
            s.set_device_scale(sc, sc)
            cr = cairo.Context(s)
            cr.set_source_rgb(*[v / 255 for v in c])
            cr.paint()
            self.d_color.get_model().append([s])
        r = Gtk.CellRendererPixbuf()
        self.d_color.pack_start(r, False)
        self.d_color.set_cell_data_func(r, lambda c, cell, m, it, *_: cell.set_property('surface', m[it][0]))
        self.d_color.set_size_request(87, 21)
        self.d_scale = self._combo(['Default'] + [('%.10f' % s).rstrip('0').rstrip('.') for s in perfdata.SCALES], 'Default', 87)
        self.d_width = self._combo([str(i) for i in range(1, 9)], '1', 87)
        self.d_style = self._combo(['Solid', 'Dash', 'Dot', 'Dash Dot', 'Dash Dot Dot'], 'Solid', 87)
        for i, (t, w) in enumerate((('_Color:', self.d_color), ('_Width:', self.d_width), ('_Scale:', self.d_scale), ('Styl_e:', self.d_style))):
            lb = Gtk.Label.new_with_mnemonic(t)
            lb.set_xalign(0)
            lb.set_mnemonic_widget(w)
            g.attach(lb, i % 2 * 2, i // 2, 1, 1)
            g.attach(w, i % 2 * 2 + 1, i // 2, 1, 1)
            w.connect('changed', self._data_edit)
        p.pack_start(g, False, False, 6)
        self.d_tv.get_selection().connect('changed', self._data_show)
        self._reload_data()

    def _reload_data(self):
        self.paths = [l.path for l in self.sm.lines]
        self.edit = {l.path: (l.color, l.scale, l.width, l.style) for l in self.sm.lines}
        cur = self.sm.current()
        self._data_fill(cur.path if cur else None)

    def _data_fill(self, select=None):
        self.d_store.clear()
        for x in self.paths:
            it = self.d_store.append([x])
            if x == select:
                self.d_tv.get_selection().select_iter(it)
        if self.paths and self.d_tv.get_selection().get_selected()[1] is None:
            self.d_tv.get_selection().select_path(0)
        self._data_show()

    def _data_cur(self):
        m, it = self.d_tv.get_selection().get_selected()
        return m[it][0] if it is not None else None

    def _data_show(self, *_):
        x = self._data_cur()
        self._loading = True
        for w in (self.d_color, self.d_scale, self.d_width, self.d_style, self.b_rem):
            w.set_sensitive(x is not None)
        if x is not None:
            c, s, w, st = self.edit[x]
            self.d_color.set_active(c)
            self.d_scale.set_active(next((i + 1 for i, v in enumerate(perfdata.SCALES) if abs(v / s - 1) < .01), 0))
            self.d_width.set_active(w - 1)
            self.d_style.set_active(st)
        self._loading = False

    def _data_edit(self, *_):
        x = self._data_cur()
        if x is None or getattr(self, '_loading', True):
            return
        i = self.d_scale.get_active()
        if i > 0:
            s = perfdata.SCALES[i - 1]
        else:
            try:
                s = perfdata.parse(re.sub(r'^\\\\[^\\]+', '', x)).scale
            except ValueError:
                s = 1.0
        self.edit[x] = (max(0, self.d_color.get_active()), s, max(1, self.d_width.get_active() + 1), max(0, self.d_style.get_active()))
        self.changed()

    def _data_add(self, counter):
        x = counter.path()
        if x in self.paths:
            return False
        used = [v[0] for v in self.edit.values()]
        self.paths.append(x)
        self.edit[x] = (next((i for i in range(16) if i not in used), 0), counter.scale, 1, 0)
        self._data_fill(x)
        self.changed()

    def _data_remove(self):
        x = self._data_cur()
        if x is not None:
            self.paths.remove(x)
            self.edit.pop(x)
            self._data_fill()
            self.changed()

    def _graph(self):
        sm, p = self.sm, self.page('Graph')
        self.e_title, self.e_axis = self._entry(sm.title, 250), self._entry(sm.vlabel, 250)
        p.pack_start(w2kui.grid_rows([('_Title:', self.e_title), ('V_ertical axis:', self.e_axis)], col0=75), False, False, 0)
        p.pack_start(w2kui.label('Show:'), False, False, 4)
        self.c_vg, self.c_hg = self._check('_Vertical grid', sm.vgrid), self._check('_Horizontal grid', sm.hgrid)
        self.c_num = self._check('Vertical _scale numbers', sm.numbers)
        for w in (self.c_vg, self.c_hg, self.c_num):
            p.pack_start(w, False, False, 0)
        self.e_max, self.e_min = self._entry('%g' % sm.vmax, 98), self._entry('%g' % sm.vmin, 98)
        for e in (self.e_max, self.e_min):
            e.set_halign(Gtk.Align.START)
        p.pack_start(w2kui.groupbox('Vertical scale', w2kui.grid_rows([('_Maximum:', self.e_max), ('Mi_nimum:', self.e_min)], col0=65)), False, False, 6)

    def _colors(self):
        p = self.page('Colors')
        g = Gtk.Grid(column_spacing=30, row_spacing=4)
        self.k_name = self._combo(list(self.colors), 'BackColorCtl', 150)
        g.attach(w2kui.label('Property Name:'), 0, 0, 1, 1)
        g.attach(self.k_name, 0, 1, 1, 1)
        g.attach(w2kui.label('Color Palette:'), 0, 2, 1, 1)
        pal = Gtk.Grid(row_spacing=4, column_spacing=4)
        self.swatch = []
        grid = [(0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0), (0, 0, 128), (128, 0, 128), (0, 128, 128), (192, 192, 192),
                (128, 128, 128), (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255), FACE]
        for i, c in enumerate(grid):
            a = Gtk.DrawingArea()
            a.set_size_request(30, 22)
            a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            a.color = c
            a.connect('draw', self._swatch)
            a11y.control(a, 'push button', 'Color %d' % (i + 1))
            a.connect('button-press-event', self._pick)
            pal.attach(a, i % 8, i // 8, 1, 1)
            self.swatch.append(a)
        g.attach(pal, 0, 3, 2, 1)
        self.k_name.connect('changed', lambda *_: [a.queue_draw() for a in self.swatch])
        p.pack_start(g, False, False, 0)

    def _swatch(self, a, cr):
        W, H = a.get_allocated_width(), a.get_allocated_height()
        cr.set_source_rgb(0, 0, 0) if self.colors[self.k_name.get_active_text()] == a.color else cr.set_source_rgb(.83, .82, .78)
        cr.paint()
        cr.set_source_rgb(.5, .5, .5)
        cr.rectangle(2, 2, W - 4, H - 4)
        cr.fill()
        cr.set_source_rgb(*[v / 255 for v in a.color])
        cr.rectangle(3, 3, W - 6, H - 6)
        cr.fill()

    def _pick(self, a, ev):
        self.colors[self.k_name.get_active_text()] = a.color
        for s in self.swatch:
            s.queue_draw()
        self.changed()

    def _fonts(self):
        p = self.page('Fonts')
        fd = Pango.FontDescription(self.sm.font)
        fams = sorted({f.get_name() for f in self.get_pango_context().list_families() if not f.get_name().startswith('PANELESS')}, key=str.lower)
        self.f_name = self._combo(fams, fd.get_family(), 180)
        self.f_style = self._combo(['Regular', 'Bold'], 'Bold' if fd.get_weight() >= 700 else 'Regular', 110)
        self.f_size = self._combo([str(i) for i in (6, 7, 8, 9, 10, 11, 12, 14, 16, 18)], str(fd.get_size() // Pango.SCALE), 60)
        g = Gtk.Grid(column_spacing=10, row_spacing=3)
        for i, (t, w) in enumerate((('Font:', self.f_name), ('Font style:', self.f_style), ('Size:', self.f_size))):
            g.attach(w2kui.label(t), i, 0, 1, 1)
            g.attach(w, i, 1, 1, 1)
        p.pack_start(g, False, False, 0)
        lab = Gtk.Label(label='AaBbYyZz')
        lab.set_size_request(-1, 56)

        def show(*_):
            a = Pango.AttrList()
            a.insert(Pango.attr_font_desc_new(Pango.FontDescription(self._font())))
            lab.set_attributes(a)
        for w in (self.f_name, self.f_style, self.f_size):
            w.connect('changed', show)
        show()
        p.pack_start(w2kui.groupbox('Sample', lab), False, False, 8)

    def _font(self):
        return '%s%s %s' % (self.f_name.get_active_text(), ' Bold' if self.f_style.get_active() == 1 else '', self.f_size.get_active_text())

    def _commit(self):
        sm = self.sm

        def bad(text, e, page):
            self.nb.set_current_page(page)
            w2kui.msgbox(self, text, 'System Monitor Control', 'warning')
            e.grab_focus()
            return False
        try:
            iv = float(self.e_int.get_text())
        except ValueError:
            iv = 0
        if self.c_auto.get_active() and not 1 <= iv <= 3888000:
            return bad('The sample interval must be between 1 second and 45 days.', self.e_int, 0)
        if not self.e_max.get_text().isdigit() or int(self.e_max.get_text()) < 1:
            return bad('Scale maximum must be a positive integer value.', self.e_max, 3)
        if not self.e_min.get_text().isdigit():
            return bad('Scale minimum must be a positive integer value.', self.e_min, 3)
        if int(self.e_max.get_text()) <= int(self.e_min.get_text()):
            return bad('Scale maximum must be greater than scale minimum.', self.e_max, 3)
        if self.r_src['log'].get_active():
            f = self.e_log.get_text().strip()
            if not f:
                return bad('No log file name has been specified.', self.e_log, 1)
            if (sm.logdata is None or f != sm.logfile) and not sm.open_log(f):
                return False
            if sm.logdata and (self.tr.a, self.tr.b) != sm.logrange:
                sm.logrange = (self.tr.a, self.tr.b)
                sm.cut_log()
            if set(self.paths) - {l.path for l in sm.lines} and not set(self.paths) & {l.path for l in sm.lines}:
                self._reload_data()
        else:
            sm.current_activity()
        have = {l.path: l for l in sm.lines}
        lines = []
        for x in self.paths:
            l = have.get(x)
            if l is None:
                try:
                    l = Line(x, live=sm.logdata is None)
                except ValueError:
                    continue
                if sm.logdata:
                    l.log = []
            l.color, l.scale, l.width, l.style = self.edit[x]
            lines.append(l)
        if lines or not sm.logdata:
            sm.lines = lines
        if sm.logdata:
            sm.cut_log()
        sm.last = None
        sm.view, sm.valuetype = self._which(self.r_view), self._which(self.r_val)
        sm.show = {k: c.get_active() for k, c in self.c_show.items()}
        sm.appearance, sm.border = self.cb_app.get_active_text(), self.cb_bor.get_active_text()
        sm.auto, sm.interval = self.c_auto.get_active(), iv if self.c_auto.get_active() else sm.interval
        sm.dups, sm.title, sm.vlabel = self.c_dup.get_active(), self.e_title.get_text(), self.e_axis.get_text()
        sm.vgrid, sm.hgrid, sm.numbers = self.c_vg.get_active(), self.c_hg.get_active(), self.c_num.get_active()
        sm.vmax, sm.vmin = int(self.e_max.get_text()), int(self.e_min.get_text())
        sm.colors, sm.font = dict(self.colors), self._font()
        sm.apply()
        return True


class SysmonView(mmc.ResultView):
    def __init__(self, win, node):
        super().__init__(win, node)
        if getattr(node, 'control', None) is None:       # the display goes on while another item is open
            node.control = SysmonControl(win)
            text = None
            try:
                with open(node.settings or SETTINGS, encoding='utf-8') as f:
                    text = f.read()
            except OSError:
                pass
            if text:
                node.control.from_html(text)
        self.widget = Gtk.Box()
        self.widget.pack_start(node.control, True, True, 0)
        c = node.control
        GLib.idle_add(lambda: (c.apply(), False)[1])

    def destroy(self):
        self.widget.remove(self.node.control)
        self.widget.destroy()


class SysmonNode(mmc.Node):
    def __init__(self, settings=None):
        super().__init__('System Monitor', 'sysmon', children=[], view=SysmonView, help_text=HELP)
        self.settings, self.control = settings, None


ABOUT = ('Microsoft Management Console\n\nVersion 1.2 : ' + paneless_release.service_pack() + '\n\nPerformance: System Monitor and Performance Logs and Alerts, '
         'measured by this computer\'s own system.')


class PerfWindow(mmc.MMCWindow):
    """perfmon.msc opens in author mode: a Console / Window / Help band above Action / View."""

    def __init__(self, sysmon, roots):
        self.sysmon = sysmon
        super().__init__('Performance', 'perflogs', roots, show_tree=True, size=(690, 480), select=sysmon, help_text=HELP)
        band = Gtk.Box()
        band.get_style_context().add_class('w2k-rebar')
        band.pack_start(w2kui.Gripper(), False, False, 0)
        ic = w2kicons.image('perflogs')
        ic.set_margin_start(3)
        band.pack_start(ic, False, False, 0)
        mb = Gtk.MenuBar()
        for t, fn in (('_Console', self._console), ('_Window', self._window), ('_Help', self._help)):
            mi = Gtk.MenuItem.new_with_mnemonic(t)
            mi.set_submenu(Gtk.Menu())
            mi.connect('select', lambda m, fn=fn: m.set_submenu(mmc.build_menu(fn())))
            mb.append(mi)
        band.pack_start(mb, False, False, 0)
        tb = Gtk.Toolbar()
        tb.set_style(Gtk.ToolbarStyle.ICONS)
        tb.set_show_arrow(False)
        th = Gtk.IconTheme.get_default()
        for n, tip, cb in (('document-new', 'New', self.con_new), ('document-open', 'Open', self.con_open),
                           ('document-save', 'Save', self.con_save), (None, 'New Window', self.new_window)):
            sc = w2kicons._scale()
            s = th.load_surface(n, 16, sc, None, Gtk.IconLookupFlags.FORCE_SIZE) if n and th.has_icon(n) else w2kicons.surface('tb-showtree')
            b = Gtk.ToolButton(icon_widget=Gtk.Image.new_from_surface(s))
            b.set_tooltip_text(tip)
            b.connect('clicked', lambda _b, cb=cb: cb())
            tb.insert(b, -1)
        band.pack_end(tb, False, False, 4)
        band.pack_end(w2kui.Gripper(), False, False, 0)
        band.pack_end(w2kui.BandSep(), False, False, 0)
        vb = self.get_child()
        vb.pack_start(band, False, False, 0)
        vb.reorder_child(band, 0)
        band.show_all()

    def _console(self):
        return [('_New', self.con_new, True), ('_Open...', self.con_open, True), ('_Save', self.con_save, True),
                ('Save _As...', lambda: self.sysmon.control.save_as(), True), mmc.SEP, ('Add/Re_move Snap-in...', None, False),
                ('O_ptions...', lambda: self.sysmon.control.properties(), True), mmc.SEP, ('E_xit', self.destroy, True)]

    def _window(self):
        return [('_New Window', self.new_window, True), ('_Cascade', None, False), ('_Tile Horizontally', None, False),
                ('_Arrange Icons', None, False), mmc.SEP, ('_1 Console Root\\System Monitor', lambda: self.select_node(self.sysmon), True, 'check-on')]

    def _help(self):
        return [('_Help Topics', self.do_help, True), mmc.SEP,
                ('_About Microsoft Management Console...', lambda: w2kui.msgbox(self, ABOUT, 'About Microsoft Management Console', 'info'), True)]

    def con_new(self):
        c = self.sysmon.control
        c.current_activity()
        c.reset_settings()
        c.lines = []
        c.clear()
        c.apply()

    def con_open(self):
        d = Gtk.FileChooserDialog(title='Open', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name('Web Page (*.htm)')
        f.add_pattern('*.htm')
        d.add_filter(f)
        fn = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if not fn:
            return
        try:
            with open(fn, encoding='utf-8', errors='replace') as fh:
                ok = self.sysmon.control.from_html(fh.read(1 << 24))
        except OSError as e:
            w2kui.msgbox(self, '%s\n%s' % (fn, e.strerror), 'Performance', 'error')
            return
        if not ok:
            w2kui.msgbox(self, 'The settings do not contain any complete System Monitor HTML objects.', 'System Monitor Control', 'warning')

    def con_save(self):
        """What Save does to perfmon.msc: the console opens like this from now on."""
        try:
            os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
            with open(SETTINGS + '.new', 'w', encoding='utf-8', newline='') as f:
                f.write(self.sysmon.control.to_html())
            os.replace(SETTINGS + '.new', SETTINGS)
        except OSError as e:
            w2kui.msgbox(self, '%s\n%s' % (SETTINGS, e.strerror), 'Performance', 'error')

    def new_window(self):
        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main.py'), 'perfmon'],
                         stdin=subprocess.DEVNULL, start_new_session=True)


def main(*args):
    import snap_perflogs
    sm = SysmonNode(args[0] if args and args[0].lower().endswith(('.htm', '.html')) else None)
    root = mmc.Node('Console Root', 'folder', children=[sm, snap_perflogs.make_node()], help_text=HELP)
    mmc.run_console(PerfWindow(sm, [root]))
