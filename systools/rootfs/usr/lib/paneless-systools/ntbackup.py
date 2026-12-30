"""Backup (ntbackup.exe) for PANELESS: "Backup - [Untitled]" with Welcome / Backup / Restore / Schedule Jobs.

usage: paneless-ntbackup [--tab welcome|backup|restore|schedule] [--run-job JOBFILE]
Backend: ntbackup_engine (tar + zstd archives, catalog, logs).  Scheduled jobs are systemd user timers
(~/.config/systemd/user/paneless-backup-<n>.timer) that run `paneless-ntbackup --run-job <json>`.
"""
import calendar
import paneless_scheme
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Gdk, Pango  # noqa: E402

import paneless_a11y as a11y  # noqa: E402
import st_common as st  # noqa: E402
import sticons  # noqa: E402
import bkwizard  # noqa: E402
from bkwizard import w2klist  # noqa: E402
import w2kui  # noqa: E402
import ntbackup_engine as eng  # noqa: E402
import ntbackup_options as opts  # noqa: E402

TITLE = 'Backup'
OURS = ('.bkf', '.tar.zst')            # the files hold a tar archive packed with zstd, whatever they are called
NOTHING = 'You have not selected any files to back up.'
DESKTOP, MYCOMP, NETPL = '::desktop', '::mycomputer', '::network'
STATE_AWAY = ('The System State cannot be restored to its original location while Windows is running.\n\nTo restore it, select Alternate location '
              'or Single folder in Restore files to.')


def named(root):
    return 'System State' if root == eng.STATE else st.win(root)


def documents_dir():
    d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
    return d if d and os.path.isdir(d) else st.HOME


# ------------------------------------------------------------------------------ check-box tree model
class Selection:
    """Explicit marks (path -> bool); a mark applies to the whole subtree unless overridden below."""

    def __init__(self):
        self.marks = {}

    def effective(self, path):
        p = path
        while True:
            if p in self.marks:
                return self.marks[p]
            if p in ('/', '') or not p.startswith('/'):
                return False
            p = os.path.dirname(p)

    def state(self, path, children=None):
        """CHECK_ON / OFF / PARTIAL for a real path or a virtual node (children = real paths)."""
        if children is not None:
            sts = [self.state(c) for c in children]
            if sts and all(s == st.CHECK_ON for s in sts):
                return st.CHECK_ON
            return st.CHECK_OFF if all(s == st.CHECK_OFF for s in sts) else st.CHECK_PARTIAL
        eff = self.effective(path)
        pre = path.rstrip('/') + '/'
        below = [v for k, v in self.marks.items() if k.startswith(pre) and k != path]
        if eff and any(v is False for v in below):
            return st.CHECK_PARTIAL
        if not eff and any(v for v in below):
            return st.CHECK_PARTIAL
        return st.CHECK_ON if eff else st.CHECK_OFF

    def toggle(self, path):
        on = self.state(path) != st.CHECK_ON
        pre = path.rstrip('/') + '/'
        for k in [k for k in self.marks if k.startswith(pre)]:
            del self.marks[k]
        parent_eff = self.effective(os.path.dirname(path)) if path != '/' else False
        if on == parent_eff and path != '/':
            self.marks.pop(path, None)
        else:
            self.marks[path] = on

    def set(self, path, on):
        if (self.state(path) == st.CHECK_ON) != on:
            self.toggle(path)

    def roots_excludes(self):
        ons = sorted(p for p, v in self.marks.items() if v)
        roots = [p for p in ons if not any(p != q and p.startswith(q.rstrip('/') + '/') for q in ons)]
        excl = [p for p, v in self.marks.items() if v is False and any(
            p.startswith(r.rstrip('/') + '/') for r in roots)]
        return roots, excl

    def empty(self):
        return not any(self.marks.values())


class CheckTree:
    """Left tree + right list with Win2K check boxes (ntbackup Backup tab / Items to Back Up)."""

    def __init__(self, sel, on_change=None, collapsed=False):
        self.collapsed = collapsed
        self.sel = sel
        self.on_change = on_change
        # columns: state, surface, name, path, virtual-children(list|None), loaded
        self.store = Gtk.TreeStore(int, object, str, str, object, bool)
        self.tree = Gtk.TreeView(model=self.store)
        self.tree.set_search_column(2)
        self.cell = w2klist.tree(self.tree, 1, 2, state=lambda r: self._box_surface(r[0], r[3]))
        self.tree.connect('test-expand-row', self._expand)
        self.tree.connect('button-press-event', self._click_tree)
        self.tree.get_selection().connect('changed', self._tree_sel)
        # right list
        self.lstore = Gtk.ListStore(int, object, str, str, str, object)
        self.list = Gtk.TreeView(model=self.lstore)
        self.list.set_search_column(2)
        for n, (title, width, text) in enumerate((('Name', 140, 2), ('Comment', 80, 4), ('', 1, None))):
            r = w2klist.Cell(first=n == 0)
            c = Gtk.TreeViewColumn(title, r)
            if text:
                c.add_attribute(r, 'text', text)
            if n == 0:
                c.set_cell_data_func(r, self._list_cell)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(width)
            c.set_resizable(bool(title))
            self.list.append_column(c)
        w2klist.dress(self.list, gap=False, full=False)
        self.list.connect('button-press-event', self._click_list)
        self.list.connect('row-activated', self._list_activate)
        self._boxes = {}
        self._fill_roots()

    def _list_cell(self, col, cell, model, it, data):
        r = model[it]
        cell.picture, cell.state = r[1], self._box_surface(r[0], r[3])
        cell.set_property('text', r[2])

    # ---- the check boxes are the program's own (bitmap 400: empty, ticked, partly, cannot be chosen)
    def _box_surface(self, state, path=''):
        import cairo
        n = 4 if path in (DESKTOP, MYCOMP, NETPL) else {st.CHECK_ON: 2, st.CHECK_PARTIAL: 3}.get(state, 1)
        if n not in self._boxes:
            strip = bkwizard.surface('bkstates')
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32)
            cr = cairo.Context(s)
            cr.scale(2, 2)
            cr.set_source_surface(strip, -16 * n, 0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
            s.set_device_scale(2, 2)
            self._boxes[n] = s
        return self._boxes[n]

    # ---- nodes
    def _node_state(self, path, vchildren):
        return self.sel.state(path, vchildren) if path.startswith('::') else self.sel.state(path)

    def _fill_roots(self):
        vols = st.volumes()
        self.vol_paths = [v.mount for v in vols]
        docs = documents_dir()
        d = self.store.append(None, [0, sticons.surface('desktop'), 'Desktop', DESKTOP,
                                     [MYCOMP, docs, NETPL], True])
        mc = self.store.append(d, [0, sticons.surface('mycomputer'), 'My Computer', MYCOMP,
                                   self.vol_paths + [eng.STATE], True])
        for v in vols:
            it = self.store.append(mc, [0, sticons.surface('drive-removable' if not v.mount == '/'
                                                            and v.mount.startswith('/media') else 'drive-hd'),
                                        '%s: %s' % (v.letter, v.label or ('Local Disk' if v.mount == '/' else
                                                                          os.path.basename(v.mount))),
                                        v.mount, None, False])
            self.store.append(it, [0, None, '', '', None, False])
        self.store.append(mc, [0, sticons.surface('mycomputer'), 'System State', eng.STATE, None, True])
        it = self.store.append(d, [0, sticons.surface('mydocs'), 'My Documents', docs, None, False])
        self.store.append(it, [0, None, '', '', None, False])
        self.store.append(d, [0, sticons.surface('netplaces'), 'My Network Places', NETPL, [], True])
        self.tree.expand_row(self.store.get_path(d), False)
        if not self.collapsed:                          # the wizard opens with My Computer closed
            self.tree.expand_row(self.store.get_path(mc), False)
        self.refresh_states()
        self.tree.get_selection().select_iter(d)

    def _children(self, path):
        try:
            names = sorted(os.listdir(path), key=str.lower)
        except OSError:
            return []
        out = []
        for n in names:
            if n.startswith('.'):
                continue
            p = os.path.join(path, n)
            try:
                isdir = os.path.isdir(p) and not os.path.islink(p)
            except OSError:
                continue
            out.append((n, p, isdir))
        out.sort(key=lambda t: (not t[2], t[0].lower()))
        return out

    def _expand(self, tv, it, path):
        row = self.store[it]
        if row[5] or row[3].startswith('::'):
            return False
        child = self.store.iter_children(it)
        while child is not None:
            self.store.remove(child)
            child = self.store.iter_children(it)
        for n, p, isdir in self._children(row[3]):
            if not isdir:
                continue
            c = self.store.append(it, [self.sel.state(p), sticons.surface('folder'), n, p, None, False])
            try:
                if any(os.path.isdir(os.path.join(p, x)) for x in os.listdir(p)[:200] if not x.startswith('.')):
                    self.store.append(c, [0, None, '', '', None, False])
            except OSError:
                pass
        row[5] = True
        return False

    def _tree_sel(self, sel):
        m, it = sel.get_selected()
        if it is None:
            return
        self.show_list(m[it][3], m[it][4], it)

    def show_list(self, path, vchildren, it=None):
        self.lstore.clear()
        self.cur = (path, vchildren, it)
        if path == eng.STATE:           # its parts cannot be chosen one by one: each box stands for all of it
            for n in ('Boot Files', 'Registry'):
                self.lstore.append([self.sel.state(path), sticons.surface('file'), n, path, '', None])
            return
        if path.startswith('::'):
            child = self.store.iter_children(it) if it is not None else None
            while child is not None:
                r = self.store[child]
                self.lstore.append([self._node_state(r[3], r[4]), r[1], r[2], r[3], '', r[4]])
                child = self.store.iter_next(child)
            return
        for n, p, isdir in self._children(path):
            self.lstore.append([self.sel.state(p), sticons.surface('folder' if isdir else 'file'), n, p, '', None])

    def refresh_states(self):
        def walk(it):
            while it is not None:
                r = self.store[it]
                if r[3]:
                    r[0] = self._node_state(r[3], r[4])
                walk(self.store.iter_children(it))
                it = self.store.iter_next(it)
        walk(self.store.get_iter_first())
        for r in self.lstore:
            r[0] = self._node_state(r[3], r[5])
        if self.on_change:
            self.on_change()

    def toggle(self, path, vchildren):
        if path in (DESKTOP, MYCOMP, NETPL):            # greyed boxes, as in Windows 2000
            return
        self.sel.toggle(path)
        self.refresh_states()

    def _click_tree(self, tv, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        p = w2klist.box_at(tv, ev, self.cell if tv is self.tree else None)
        if p is None:
            return False
        r = self.store[p]
        self.toggle(r[3], r[4])
        return True

    def _click_list(self, tv, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        p = w2klist.box_at(tv, ev, self.cell if tv is self.tree else None)
        if p is None:
            return False
        r = self.lstore[p]
        self.toggle(r[3], r[5])
        return True

    def _list_activate(self, tv, path, col):
        r = self.lstore[path]
        if not os.path.isdir(r[3]) and not r[3].startswith('::'):
            return
        m, it = self.tree.get_selection().get_selected()
        if it is None:
            return
        self.tree.expand_row(self.store.get_path(it), False)
        child = self.store.iter_children(it)
        while child is not None:
            if self.store[child][3] == r[3]:
                self.tree.get_selection().select_iter(child)
                return
            child = self.store.iter_next(child)

    def widget(self, tree_w=230, plain=False):
        pan = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        if plain:
            pan.get_style_context().add_class('w2k-plain-split')
        pan.pack1(w2kui.white_scroller(self.tree, tree_w, -1), False, False)
        right = w2kui.white_scroller(self.list)
        w2klist.full_height(right)
        pan.pack2(right, True, False)
        pan.set_position(tree_w)
        return pan


# ------------------------------------------------------------------------------ progress dialog
class ProgressDialog:
    """Win2K 'Backup Progress' / 'Restore Progress'."""

    def __init__(self, parent, kind, drive, label):
        self.kind = kind
        self.cancel = threading.Event()
        self.d = st.dialog(parent, '%s Progress' % kind, 'ntbackup')
        self.d.connect('delete-event', lambda *_: (self._cancel(), True)[1])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_margin_start(11)
        box.set_margin_end(11)
        box.set_margin_top(11)
        box.set_margin_bottom(11)
        top = Gtk.Box(spacing=10)
        self.msg = Gtk.Label(xalign=0, yalign=0)
        self.msg.set_line_wrap(True)
        self.msg.set_max_width_chars(36)
        self.msg.set_size_request(250, 34)
        top.pack_start(self.msg, True, True, 0)
        btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.b1 = st.button('Cancel', self._cancel)
        self.b2 = st.button('Report...', self.report)
        self.b2.set_no_show_all(True)
        btns.pack_start(self.b1, False, False, 0)
        btns.pack_start(self.b2, False, False, 0)
        top.pack_start(btns, False, False, 0)
        box.pack_start(top, False, False, 0)
        g = Gtk.Grid()
        g.set_column_spacing(10)
        g.set_row_spacing(5)
        g.set_margin_top(8)
        self.v = {}
        rows = [('Drive:', drive), ('Label:', label), ('Status:', '')]
        for i, (k, val) in enumerate(rows):
            g.attach(Gtk.Label(label=k, xalign=0), 0, i, 1, 1)
            lab = Gtk.Label(label=val, xalign=0)
            lab.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            lab.set_max_width_chars(42)
            g.attach(lab, 1, i, 2, 1)
            self.v[k] = lab
        g.attach(Gtk.Label(label='Progress:', xalign=0), 0, 3, 1, 1)
        self.bar = st.W2KProgress(14)
        self.bar.set_size_request(268, 14)
        g.attach(self.bar, 1, 3, 2, 1)
        g.attach(Gtk.Label(label='Elapsed:', xalign=0), 1, 4, 1, 1)
        self.rem_head = Gtk.Label(label='Estimated remaining:', xalign=0)
        g.attach(self.rem_head, 2, 4, 1, 1)
        g.attach(Gtk.Label(label='Time:', xalign=0), 0, 5, 1, 1)
        self.t_el = Gtk.Label(xalign=0)
        self.t_rem = Gtk.Label(xalign=0)
        g.attach(self.t_el, 1, 5, 1, 1)
        g.attach(self.t_rem, 2, 5, 1, 1)
        g.attach(Gtk.Label(label='Processed:', xalign=0), 1, 6, 1, 1)
        g.attach(Gtk.Label(label='Estimated:', xalign=0), 2, 6, 1, 1)
        g.attach(Gtk.Label(label='Files:', xalign=0), 0, 7, 1, 1)
        g.attach(Gtk.Label(label='Bytes:', xalign=0), 0, 8, 1, 1)
        self.f_done, self.f_est, self.b_done, self.b_est = (Gtk.Label(xalign=0) for _ in range(4))
        for w in (self.f_done, self.f_est, self.b_done, self.b_est):
            w.set_width_chars(15)
        g.attach(self.f_done, 1, 7, 1, 1)
        g.attach(self.f_est, 2, 7, 1, 1)
        g.attach(self.b_done, 1, 8, 1, 1)
        g.attach(self.b_est, 2, 8, 1, 1)
        box.pack_start(g, False, False, 0)
        self.d.add(box)
        self.t0 = time.time()
        self.log = None
        self.finished = False
        self.d.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self._cancel(), True)[1])
        self.d.show_all()

    def _cancel(self):
        if self.finished:
            self.d.destroy()
        else:
            self.cancel.set()
            self.v['Status:'].set_text('Cancelling...')

    @staticmethod
    def dur(s):
        s = int(s)
        if s < 60:
            return '%d sec.' % s
        return '%d min., %d sec.' % (s // 60, s % 60)

    def update(self, status, files, nbytes, est_files, est_bytes):
        el = time.time() - self.t0
        self.v['Status:'].set_text(status)
        frac = (nbytes / float(est_bytes)) if est_bytes else (files / float(est_files) if est_files else 0)
        self.bar.set_fraction(frac)
        self.t_el.set_text(self.dur(el))
        self.t_rem.set_text(self.dur(el / frac - el) if frac > 0.02 else '')
        self.f_done.set_text('{:,}'.format(files))
        self.b_done.set_text('{:,}'.format(nbytes))
        self.f_est.set_text('{:,}'.format(est_files) if est_files is not None else '')
        self.b_est.set_text('{:,}'.format(est_bytes) if est_bytes is not None else '')

    def done(self, text, log, status=None):
        self.finished = True
        self.log = log
        self.msg.set_text(text)
        self.b1.set_label('Close')
        self.b2.set_visible(bool(log))
        self.rem_head.set_text('')
        self.t_rem.set_text('')
        self.v['Status:'].set_text(status or 'Completed' if 'is complete' in text else 'Cancelled' if self.cancel.is_set() else 'Failed')

    def report(self):
        if self.log:
            st.open_text(self.log)


# ------------------------------------------------------------------------------ main window
class BackupWindow(Gtk.Window):
    def __init__(self, tab='welcome'):
        super().__init__(title='Backup - [Untitled]')
        self.set_icon_list(st.window_icons('ntbackup'))
        self.set_default_size(633, 450)
        self.set_position(Gtk.WindowPosition.CENTER)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        vb.pack_start(self._menubar(), False, False, 0)
        self.nb = Gtk.Notebook()
        self.nb.set_margin_start(6)
        self.nb.set_margin_end(6)
        self.nb.set_margin_top(6)
        self.nb.set_margin_bottom(6)
        self.sel = Selection()
        self.rsel = {}
        for title, page in (('Welcome', self._welcome()), ('Backup', self._backup_tab()),
                            ('Restore', self._restore_tab()), ('Schedule Jobs', self._schedule_tab())):
            self.nb.append_page(page, Gtk.Label(label=title))
        vb.pack_start(self.nb, True, True, 0)
        self.add(vb)
        self.nb.set_current_page({'welcome': 0, 'backup': 1, 'restore': 2, 'schedule': 3}.get(tab, 0))
        self.nb.connect('switch-page', lambda nb, p, n: n == 2 and self.load_restore())

    # ---- menus
    def _menubar(self):
        mb = Gtk.MenuBar()
        self.keys = Gtk.AccelGroup()
        self.add_accel_group(self.keys)

        def menu(title, items):
            top = Gtk.MenuItem.new_with_mnemonic(title)
            m = Gtk.Menu()
            for it in items:
                if it is None:
                    m.append(Gtk.SeparatorMenuItem())
                    continue
                mi = Gtk.MenuItem.new_with_mnemonic(it[0])
                if it[1]:
                    mi.connect('activate', lambda _m, cb=it[1]: cb())
                else:
                    mi.set_sensitive(False)
                if len(it) > 2:
                    key, mod = (Gdk.KEY_F5, 0) if it[2] == 'F5' else (ord(it[2]), Gdk.ModifierType.CONTROL_MASK)
                    mi.add_accelerator('activate', self.keys, key, mod, Gtk.AccelFlags.VISIBLE)
                m.append(mi)
            top.set_submenu(m)
            mb.append(top)
        # texts and letters of menu 101 of ntbackup.exe
        menu('_Job', [('_New', self.new_sel, 'n'), ('S_tart', self.start_job), None, ('_Load Selections...', self.load_sel),
                      ('_Save Selections', self.save_sel), ('Save Selections _As...', self.save_sel_as), None,
                      ('Recent File', None), None, ('E_xit', self.destroy)])
        menu('_Edit', [('_Select', lambda: self.mark(True)), ('_Deselect', lambda: self.mark(False))])
        menu('_View', [('_Refresh', self.refresh_all, 'F5')])
        menu('_Tools', [('_Backup Wizard', self.backup_wizard), ('_Restore Wizard', self.restore_wizard),
                        ('_Create an Emergency Repair Disk', None), None,
                        ('Ca_talog a backup file...', self.catalog_file), ('R_eport...', self.show_reports),
                        ('_Options...', self.options)])
        menu('_Help', [('_Help Topics', self.help), None, ('_About Backup...', self.about)])
        job = mb.get_children()[0]
        job.connect('select', lambda *_: self.fill_recent(job.get_submenu()))
        return mb

    # ---- Welcome
    def _welcome(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_margin_start(12)
        box.set_margin_top(10)
        t = Gtk.Label(xalign=0)
        t.set_markup('<span size="large">Welcome to the Windows 2000 Backup and Recovery Tools</span>')
        t.get_style_context().add_class('st-big')
        box.pack_start(t, False, False, 0)
        items = [('nb-bwizard', '_Backup Wizard', 'The Backup wizard helps you create a backup of your '
                  'programs and files so you can prevent data loss and damage caused by disk failures, '
                  'power outages, virus infections, and other potentially damaging events.', self.backup_wizard),
                 ('nb-rwizard', '_Restore Wizard', 'The Restore wizard helps you restore your previously '
                  'backed-up data in the event of a hardware failure, accidental erasure, or other data '
                  'loss or damage.', self.restore_wizard),
                 ('nb-erd', 'E_mergency Repair Disk', 'This option helps you create an Emergency Repair Disk '
                  'that you can use to repair and restart Windows if it is damaged.  This option does not '
                  'back up your files or programs, and it is not a replacement for regularly backing up '
                  'your system.', None)]
        for ic, title, text, cb in items:
            row = Gtk.Box(spacing=12)
            row.set_margin_start(30)
            row.set_margin_top(12)
            b = Gtk.Button()
            b.add(st.icon(ic, 32))
            b.set_size_request(54, 54)
            b.set_valign(Gtk.Align.START)
            b.set_sensitive(cb is not None)
            if cb:
                b.connect('clicked', lambda *_x, cb=cb: cb())
            row.pack_start(b, False, False, 0)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            hl = Gtk.Label(xalign=0)
            hl.set_markup_with_mnemonic('<b>%s</b>' % title)
            hl.set_mnemonic_widget(b)
            hl.set_sensitive(cb is not None)
            col.pack_start(hl, False, False, 0)
            tl = st.wrap_label(text, 76)
            tl.set_sensitive(cb is not None)
            col.pack_start(tl, False, False, 0)
            row.pack_start(col, True, True, 0)
            box.pack_start(row, False, False, 0)
        return box

    # ---- Backup tab
    def _backup_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(6)
        box.set_margin_bottom(8)
        hr = Gtk.Box(spacing=8)
        hr.pack_start(st.icon('nb-dest', 32), False, False, 0)
        hr.pack_start(Gtk.Label(label='Click to select the check box for any drive, folder or file that you '
                                'want to back up.', xalign=0), False, False, 0)
        box.pack_start(hr, False, False, 0)
        self.ct = CheckTree(self.sel, self._sel_changed)
        box.pack_start(self.ct.widget(260), True, True, 0)
        bot = Gtk.Grid()
        bot.set_column_spacing(8)
        bot.set_row_spacing(3)
        bot.set_margin_top(4)
        bot.attach(st.icon('nb-file', 32), 0, 0, 1, 3)
        bot.attach(Gtk.Label(label='Backup destination:', xalign=0), 1, 0, 1, 1)
        self.dest_type = Gtk.ComboBoxText()
        self.dest_type.append_text('File')
        self.dest_type.set_active(0)
        self.dest_type.set_size_request(170, -1)
        bot.attach(self.dest_type, 1, 1, 1, 1)
        bot.attach(Gtk.Label(label='Backup media or file name:', xalign=0), 1, 2, 1, 1)
        self.dest = Gtk.Entry()
        self.dest.set_text(st.win(os.path.join(st.HOME, 'Backup.bkf')))
        self.dest.set_width_chars(28)
        bot.attach(self.dest, 1, 3, 1, 1)
        bot.attach(st.button('Br_owse...', self.browse_dest), 2, 3, 1, 1)
        sp = Gtk.Box()
        sp.set_hexpand(True)
        bot.attach(sp, 3, 0, 1, 4)
        bot.attach(Gtk.Label(label='Backup options:', xalign=0), 4, 0, 1, 1)
        self.o_text = Gtk.Label(label=opts.summary(eng.load_options()), xalign=0)
        bot.attach(self.o_text, 4, 1, 1, 2)
        self.b_start = st.button('_Start Backup', self.start_backup, 90)
        self.b_start.set_halign(Gtk.Align.END)
        bot.attach(self.b_start, 4, 3, 1, 1)
        box.pack_start(bot, False, False, 0)
        return box

    def _sel_changed(self):
        pass

    def browse_dest(self, entry=None, parent=None):
        entry = entry or self.dest
        d = Gtk.FileChooserDialog(title='Backup File Name', transient_for=parent or self,
                                  action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        cur = st.unix(entry.get_text())
        d.set_current_folder(os.path.dirname(cur) or st.HOME)
        d.set_current_name(os.path.basename(cur) or 'Backup.bkf')
        f = Gtk.FileFilter()
        f.set_name('Backup Files (*.bkf)')
        f.add_pattern('*.bkf')
        f.add_pattern('*.tar.zst')              # what this program wrote before
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            fn = d.get_filename()
            if not fn.lower().endswith(OURS):
                fn += '.bkf'
            entry.set_text(st.win(fn))
        d.destroy()

    def start_job(self):
        n = self.nb.get_current_page()
        if n == 2:
            self.start_restore()
        else:
            self.start_backup()

    def dest_ok(self, dest):
        if dest.startswith('/'):
            return True
        st.msgbox(self, 'The backup file name %s is not valid.\n\nType the full path of a file on this computer, for example %s.'
                  % (dest or '(empty)', st.win(os.path.join(st.HOME, 'Backup.bkf'))), TITLE, 'warning')
        return False

    def start_backup(self, roots=None, excl=None, dest=None):
        if roots is None:
            roots, excl = self.sel.roots_excludes()
        if not roots:
            st.msgbox(self, 'There is nothing selected to back up.\n\nSelect the check box for any drive, '
                      'folder or file that you want to back up.', TITLE, 'warning')
            return
        dest = dest or st.unix(self.dest.get_text())
        if not self.dest_ok(dest):
            return
        label, o = 'Set created %s' % st.now_label(), eng.load_options()
        # Backup Job Information
        d = st.dialog(self, 'Backup Job Information', 'ntbackup')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_start(11)
        box.set_margin_end(11)
        box.set_margin_top(11)
        box.set_margin_bottom(11)
        row = Gtk.Box(spacing=10)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        left.pack_start(Gtk.Label(label='Backup description:', xalign=0), False, False, 0)
        desc = Gtk.Entry()
        desc.set_text(label)
        desc.set_width_chars(38)
        left.pack_start(desc, False, False, 0)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        r_app = Gtk.RadioButton.new_with_mnemonic(None, 'A_ppend this backup to the media.')
        r_rep = Gtk.RadioButton.new_with_mnemonic_from_widget(r_app, 'R_eplace the data on the media with this backup.')
        (r_rep if not os.path.exists(dest) else r_app).set_active(True)
        inner.pack_start(r_app, False, False, 0)
        inner.pack_start(r_rep, False, False, 0)
        left.pack_start(w2kui.groupbox('If the media already contains backups', inner), False, False, 4)
        left.pack_start(Gtk.Label(label='If the media is overwritten, use this label to identify the media:',
                                  xalign=0), False, False, 0)
        ml = Gtk.Entry()
        ml.set_text('Media created %s' % st.now_label())
        left.pack_start(ml, False, False, 0)
        row.pack_start(left, True, True, 0)
        res = [False]
        loop = GLib.MainLoop()

        def go():
            res[:] = [True, desc.get_text(), r_app.get_active()]      # before the window is gone: its fields are empty then
            d.destroy()
        bcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        b_go = st.button('_Start Backup', go, 90)
        bcol.pack_start(b_go, False, False, 0)
        bcol.pack_start(st.button('S_chedule...', lambda: (d.destroy(), self.add_job(roots, excl, dest, o=o))[0], 90),
                        False, False, 0)
        bcol.pack_start(st.button('A_dvanced...', lambda: opts.advanced(d, o), 90), False, False, 0)
        bcol.pack_start(st.button('Cancel', d.destroy, 90), False, False, 0)
        row.pack_start(bcol, False, False, 0)
        box.pack_start(row, False, False, 0)
        d.add(box)
        d.connect('destroy', lambda *_: loop.quit())
        d.show_all()
        GLib.idle_add(b_go.grab_focus)
        loop.run()
        if not res[0]:
            return
        label = res[1]
        if res[2] and os.path.exists(dest):
            # nothing can be added to such a file: the new set goes next to it
            ext = next((e for e in OURS if dest.lower().endswith(e)), '')
            base, n = dest[:len(dest) - len(ext)], 2
            while os.path.exists('%s (%d)%s' % (base, n, ext)):
                n += 1
            dest = '%s (%d)%s' % (base, n, ext)
        self.run_backup(roots, excl, dest, label, o)

    def run_backup(self, roots, excl, dest, label, o=None):
        """The System State has files only an administrator may read: the password first, then the backup"""
        if eng.STATE not in roots or st.MOCK:
            self.write_backup(roots, excl, dest, label, o)
            return
        self.b_start.set_sensitive(False)

        def got(secrets):
            self.b_start.set_sensitive(True)
            if isinstance(secrets, Exception):
                st.msgbox(self, 'The System State could not be read.\n\n%s' % secrets, TITLE, 'error')
                return
            if secrets is None:
                if st.msgbox(self, 'Only an administrator can back up the whole System State.\n\nDo you want to back it up without the passwords of '
                             'the accounts and the other files that only an administrator can read? The report lists them.', TITLE, 'question',
                             ('_Yes', '_No'), 1) != 0:
                    return
            elif not eng.private(os.path.dirname(dest)) and st.msgbox(
                    self, 'This backup will contain the passwords of the accounts and the keys of this computer, and the drive of %s cannot protect a '
                    'file: everybody who has the drive can read them.\n\nDo you want to save the backup there?' % st.win(dest), TITLE, 'warning',
                    ('_Yes', '_No'), 1) != 0:
                return
            self.write_backup(roots, excl, dest, label, o, secrets)
        w2kui.bg(eng.read_secrets, got)

    def write_backup(self, roots, excl, dest, label, o=None, secrets=None):
        o, drive = o or eng.load_options(), named(roots[0])
        pd = ProgressDialog(self, 'Backup', drive, os.path.basename(dest) + ' created ' + st.now_label())
        excludes = eng.DEFAULT_EXCLUDES + list(excl or [])
        s = {'files': 0, 'bytes': 0, 'est': (None, None), 'status': 'Preparing to backup using shadow copy...',
             'rep': None, 'err': None, 'cur': ''}

        def work():
            try:
                if o['estimate']:
                    s['est'] = eng.plan(roots, excludes, pd.cancel, o['type'], o['exclude'], o['mounted'])
                s['status'] = 'Backing up files from your computer...'

                def prog(f, b, p):
                    s['files'], s['bytes'], s['cur'] = f, b, p
                rep = eng.backup(dest, roots, excludes, label, prog, pd.cancel, o['type'], o['exclude'], o['mounted'], o['log'] == 'detailed', secrets)
                if o['verify'] and not rep['cancelled']:
                    s.update(status='Verifying files...', files=0, bytes=0)
                    rep['verify'] = eng.verify(dest, prog, pd.cancel, secrets)
                s['rep'] = rep
            except Exception as e:  # report any I/O error in the dialog
                s['err'] = str(e)

        def poll():
            if s['rep'] is None and s['err'] is None:
                pd.update(s['status'], s['files'], s['bytes'], *s['est'])
                return True
            if s['err']:
                pd.done('The backup did not complete.\n%s' % s['err'], None)
                return False
            rep = s['rep']
            pd.update('Completed', rep['files'], rep['bytes'], rep['files'], rep['bytes'])
            bad, n = rep.get('verify', {}).get('different'), len(rep['skipped'])
            log, why = self.write_log(rep, 'Backup') if o['log'] != 'none' or n else (None, '')       # what is missing is always listed
            see = '\nTo see detailed information, click Report.' if log else why
            pd.done('The operation was cancelled.' if rep['cancelled'] else
                    'The backup is complete, but %d file%s different on the disk now.%s' % (len(bad), ' is' if len(bad) == 1 else 's are', see) if bad else
                    'The backup is complete, but %d file%s skipped.%s' % (n, ' was' if n == 1 else 's were', see) if n else
                    'The backup is complete.' + see, log, 'Completed with Skipped Files' if n and not rep['cancelled'] else None)
            self.load_restore(force=True)
            return False
        threading.Thread(target=work, daemon=True).start()
        GLib.timeout_add(150, poll)

    @staticmethod
    def write_log(rep, kind):
        """(report, '') or (None, why there is none): whatever happens, the window has to come to its end"""
        try:
            return eng.write_log(rep, kind), ''
        except Exception as e:                      # noqa: BLE001
            return None, '\nThe report could not be written: %s' % (getattr(e, 'strerror', None) or e)

    # ---- Restore tab
    def _restore_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(6)
        box.set_margin_bottom(8)
        hr = Gtk.Box(spacing=8)
        hr.pack_start(st.icon('nb-dest', 32), False, False, 0)
        hr.pack_start(Gtk.Label(label='Click to select the check box for any drive, folder or file that you '
                                'want to restore.', xalign=0), False, False, 0)
        box.pack_start(hr, False, False, 0)
        # state, surface, name, key(archive|member path), archive, loaded
        self.rstore = Gtk.TreeStore(int, object, str, str, str, bool)
        self.rtree = Gtk.TreeView(model=self.rstore)
        self.rtree.set_search_column(2)
        self.rtree.set_headers_visible(False)
        self.rtree.set_enable_tree_lines(True)
        c = Gtk.TreeViewColumn()
        cb = Gtk.CellRendererPixbuf()
        c.pack_start(cb, False)
        c.set_cell_data_func(cb, lambda col, cell, m, it, d: cell.set_property(
            'surface', self.ct._box_surface(m[it][0])) if m[it][3] != '::media' else cell.set_property('surface', None))
        pr = Gtk.CellRendererPixbuf()
        pr.set_padding(2, 0)
        c.pack_start(pr, False)
        w2kui.surface_attr(c, pr, 1)
        tr = Gtk.CellRendererText()
        c.pack_start(tr, False)
        c.add_attribute(tr, 'text', 2)
        st.tree_text_highlight(self.rtree, c, tr, 2)
        self.rtree.append_column(c)
        self.rtree.connect('button-press-event', self._rclick)
        self.rtree.get_selection().connect('changed', self._rsel)
        self.rlist = Gtk.ListStore(object, str, str, str, str, str)     # ..., name in the backup, backup file
        rl = Gtk.TreeView(model=self.rlist)
        rl.set_search_column(1)
        self.rfiles = set()                                                 # (backup file, name) of files chosen one by one
        rl.connect('button-press-event', self._rclick_file)
        self.rview = rl
        for i, (t, w) in enumerate((('Name', 180), ('Size', 90), ('Modified', 140))):
            col = Gtk.TreeViewColumn(t)
            if i == 0:
                k = Gtk.CellRendererPixbuf()
                col.pack_start(k, False)
                col.set_cell_data_func(k, lambda _c, cell, m, it, _d: cell.set_property('surface', self.ct._box_surface(self._rfile_state(m[it][5], m[it][4]))))
                p = Gtk.CellRendererPixbuf()
                col.pack_start(p, False)
                w2kui.surface_attr(col, p, 0)
            r = Gtk.CellRendererText(xalign=1.0 if i == 1 else 0.0)
            col.pack_start(r, True)
            col.add_attribute(r, 'text', i + 1)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(w)
            col.set_resizable(True)
            rl.append_column(col)
        pan = Gtk.Paned()
        pan.pack1(w2kui.white_scroller(self.rtree, 260, -1), False, False)
        pan.pack2(w2kui.white_scroller(rl), True, False)
        pan.set_position(260)
        box.pack_start(pan, True, True, 0)
        bot = Gtk.Grid()
        bot.set_column_spacing(8)
        bot.set_row_spacing(3)
        bot.set_margin_top(4)
        bot.attach(st.icon('nb-file', 32), 0, 0, 1, 3)
        bot.attach(Gtk.Label(label='Restore files to:', xalign=0), 1, 0, 1, 1)
        self.r_to = Gtk.ComboBoxText()
        for t in ('Original location', 'Alternate location', 'Single folder'):
            self.r_to.append_text(t)
        self.r_to.set_active(0)
        self.r_to.connect('changed', lambda c: self.r_alt_box.set_sensitive(c.get_active() > 0))
        bot.attach(self.r_to, 1, 1, 1, 1)
        self.r_alt_box = Gtk.Box(spacing=6)
        self.r_alt = Gtk.Entry()
        self.r_alt.set_text(st.win(os.path.join(st.HOME, 'Restored')))
        self.r_alt.set_width_chars(26)
        self.r_alt_box.pack_start(self.r_alt, False, False, 0)
        self.r_alt_box.set_sensitive(False)
        bot.attach(Gtk.Label(label='Alternate location:', xalign=0), 1, 2, 1, 1)
        bot.attach(self.r_alt_box, 1, 3, 1, 1)
        sp = Gtk.Box()
        sp.set_hexpand(True)
        bot.attach(sp, 2, 0, 1, 4)
        bot.attach(Gtk.Label(label='When restoring files that already exist:', xalign=0), 3, 0, 1, 1)
        self.r_how = Gtk.Label(label=self.replacing(), xalign=0)
        bot.attach(self.r_how, 3, 1, 1, 1)
        b = st.button('_Start Restore', self.start_restore, 90)
        b.set_halign(Gtk.Align.END)
        bot.attach(b, 3, 3, 1, 1)
        box.pack_start(bot, False, False, 0)
        self._rloaded = False
        return box

    @staticmethod
    def replacing():
        return {'older': 'Replace with newer.', 'always': 'Always replace.'}.get(eng.load_options()['restore'], 'Do not replace.')

    def load_restore(self, force=False):
        if self._rloaded and not force:
            return
        self._rloaded = True
        self.rstore.clear()
        top = self.rstore.append(None, [0, sticons.surface('nb-file'), 'File', '::media', '', True])
        for c in sorted(eng.load_catalog(), key=lambda c: c['created']):
            t = time.localtime(c['created'])
            name = '%s created %d/%d/%d at %d:%02d %s' % (
                os.path.basename(c['file']), t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12, t.tm_min,
                'AM' if t.tm_hour < 12 else 'PM')
            it = self.rstore.append(top, [0, sticons.surface('nb-media'), name, '', c['file'], False])
            self.rstore.append(it, [0, None, 'Loading...', '', '', False])
        self.rtree.expand_row(self.rstore.get_path(top), False)
        self.rtree.connect('test-expand-row', self._rexpand)

    def _rexpand(self, tv, it, path):
        r = self.rstore[it]
        if r[5] or not r[4] or r[3]:
            return False
        r[5] = True
        arch = r[4]
        ref = Gtk.TreeRowReference.new(self.rstore, path)

        def work():
            try:
                mem = eng.list_members(arch)
            except Exception as e:  # unreadable archive
                mem = e
            GLib.idle_add(fill, mem)

        def fill(mem):
            if not ref.valid():
                return False
            pit = self.rstore.get_iter(ref.get_path())
            child = self.rstore.iter_children(pit)
            if child is not None:
                self.rstore.remove(child)
            if isinstance(mem, Exception):
                self.rstore.append(pit, [0, None, str(mem), '', '', True])
                return False
            self.members = getattr(self, 'members', {})
            self.members[arch] = mem
            nodes = {'': pit}
            for name, size, isdir, mt in mem:
                if not isdir:
                    continue
                parent = os.path.dirname(name)
                if parent not in nodes:
                    # parents are always listed before children in our archives; create if missing
                    acc = ''
                    for part in parent.split('/'):
                        nxt = (acc + '/' + part).lstrip('/')
                        if nxt not in nodes:
                            nodes[nxt] = self.rstore.append(nodes[acc], [0, sticons.surface('folder'), part,
                                                                         nxt, arch, True])
                        acc = nxt
                if name not in nodes:
                    nodes[name] = self.rstore.append(nodes[parent], [0, sticons.surface('folder'),
                                                                     os.path.basename(name) or '/', name, arch, True])
            self.rtree.expand_row(self.rstore.get_path(pit), False)
            return False
        threading.Thread(target=work, daemon=True).start()
        return False

    def _rsel(self, sel):
        m, it = sel.get_selected()
        self.rlist.clear()
        if it is None:
            return
        r = m[it]
        mem = getattr(self, 'members', {}).get(r[4], [])
        pre = r[3]
        for name, size, isdir, mt in mem:
            if isdir or os.path.dirname(name) != pre:
                continue
            t = time.localtime(mt)
            self.rlist.append([sticons.surface('file'), os.path.basename(name), '{:,}'.format(size),
                               '%d/%d/%d %d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12,
                                                        t.tm_min, 'AM' if t.tm_hour < 12 else 'PM'), name, r[4]])

    def _rnode(self, arch, name):
        """The row of a folder in a backup (name '' = the backup itself)"""
        out = []

        def look(m, path, it):
            if m[it][4] == arch and m[it][3] == name:
                out.append(path.copy())
            return bool(out)
        self.rstore.foreach(look)
        return self.rstore.get_iter(out[0]) if out else None

    def _rfile_state(self, arch, name):
        it = self._rnode(arch, os.path.dirname(name))
        return st.CHECK_ON if (arch, name) in self.rfiles or it is not None and self.rstore[it][0] == st.CHECK_ON else st.CHECK_OFF

    def _rfiles_in(self, arch, folder):
        return {(arch, n) for n, _s, isdir, _m in getattr(self, 'members', {}).get(arch, []) if not isdir and os.path.dirname(n) == folder}

    def _rup(self, it, off):
        """The folders above a row that changed. off: a chosen folder that loses a part keeps its other files."""
        up = self.rstore.iter_parent(it)
        while up is not None and self.rstore[up][3] != '::media':
            r = self.rstore[up]
            if off and r[0] == st.CHECK_ON:
                self.rfiles |= self._rfiles_in(r[4], r[3])
            below, k = [], self.rstore.iter_children(up)
            while k is not None:
                below.append(self.rstore[k][0])
                k = self.rstore.iter_next(k)
            if off or r[0] != st.CHECK_ON:
                r[0] = st.CHECK_PARTIAL if any(b != st.CHECK_OFF for b in below) or self._rfiles_in(r[4], r[3]) & self.rfiles else st.CHECK_OFF
            up = self.rstore.iter_parent(up)

    def _rclick_file(self, tv, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if not pi or pi[1] is not tv.get_column(0) or not 0 <= ev.x - tv.get_cell_area(pi[0], pi[1]).x < 15:
            return False
        r = self.rlist[pi[0]]
        arch, name = r[5], r[4]
        it = self._rnode(arch, os.path.dirname(name))
        if it is None:
            return True
        if self._rfile_state(arch, name) == st.CHECK_ON:
            if self.rstore[it][0] == st.CHECK_ON:
                self.rfiles |= self._rfiles_in(arch, os.path.dirname(name))
                self.rfiles.discard((arch, name))
                self.rstore[it][0] = st.CHECK_PARTIAL
                self._rup(it, True)
            self.rfiles.discard((arch, name))
        else:
            self.rfiles.add((arch, name))
        node = self.rstore[it]
        if node[0] != st.CHECK_ON:
            k, any_on = self.rstore.iter_children(it), bool(self._rfiles_in(arch, node[3]) & self.rfiles)
            while k is not None:
                any_on = any_on or self.rstore[k][0] != st.CHECK_OFF
                k = self.rstore.iter_next(k)
            node[0] = st.CHECK_PARTIAL if any_on else st.CHECK_OFF
            self._rup(it, False)
        tv.queue_draw()
        self.rtree.queue_draw()
        return True

    def _rclick(self, tv, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if not pi:
            return False
        area = tv.get_cell_area(pi[0], pi[1])
        if not 0 <= ev.x - area.x < 15:
            return False
        it = self.rstore.get_iter(pi[0])
        r = self.rstore[it]
        if r[3] == '::media' or not r[4]:
            return True
        new = st.CHECK_OFF if r[0] == st.CHECK_ON else st.CHECK_ON

        def setsub(i, v):
            while i is not None:
                self.rstore[i][0] = v
                setsub(self.rstore.iter_children(i), v)
                i = self.rstore.iter_next(i)
        r[0] = new
        setsub(self.rstore.iter_children(it), new)
        self.rfiles = {(a, n) for a, n in self.rfiles if a != r[4] or r[3] and not n.startswith(r[3] + '/')}
        self._rup(it, new == st.CHECK_OFF)
        self.rview.queue_draw()
        return True

    def restore_selection(self):
        """{archive: [member names]} from the check boxes (an archive row = everything)."""
        out = {}

        def walk(it):
            while it is not None:
                r = self.rstore[it]
                if r[4] and r[0] == st.CHECK_ON:
                    out.setdefault(r[4], []).append(r[3])
                else:
                    walk(self.rstore.iter_children(it))
                it = self.rstore.iter_next(it)
        walk(self.rstore.get_iter_first())
        for a, n in sorted(self.rfiles):
            out.setdefault(a, []).append(n)
        return out

    def start_restore(self, selection=None, target=None, flat=False, how=None):
        how = how or eng.load_options()['restore']
        selection = selection or self.restore_selection()
        if not selection:
            st.msgbox(self, 'There is nothing selected to restore.\n\nSelect the check box for any drive, '
                      'folder or file that you want to restore.', TITLE, 'warning')
            return
        if target is None:
            target = '/' if self.r_to.get_active() == 0 else st.unix(self.r_alt.get_text())
            flat = self.r_to.get_active() == 2
        if not target.startswith('/'):
            st.msgbox(self, 'The folder %s was not found. Type the full path of a folder on this computer.' % (target or '(empty)'), TITLE, 'warning')
            return
        inside = [n for names in selection.values() for n in names if n]
        state = [e['file'] for e in eng.load_catalog() if e.get('roots') == [eng.STATE]]
        if target == '/' and (any(('/' + n + '/').startswith(('/etc/', '/boot/', '/var/lib/')) for n in inside) or any(a in state for a in selection)):
            st.msgbox(self, STATE_AWAY, TITLE, 'warning')
            return
        r = st.msgbox(self, 'Restoring to: %s\n\n%s\n\nClick OK to '
                      'start restoring.' % ('the original location' if target == '/' else st.win(target), {
                          'older': 'Files that already exist will be replaced if they are older than the copy in the backup.',
                          'always': 'Files that already exist will be replaced.'}.get(how, 'Files that already exist will not be replaced.')),
                      'Confirm Restore', 'info', ('OK', 'Cancel'))
        if r != 0:
            return
        arch = list(selection)[0]
        pd = ProgressDialog(self, 'Restore', 'Original location' if target == '/' else st.win(target), os.path.basename(arch))
        s = {'files': 0, 'bytes': 0, 'rep': [], 'err': None, 'end': False}

        def work():
            try:
                for a, names in selection.items():
                    names = [n for n in names if n]
                    s['rep'].append(eng.restore(a, names, target,
                                                lambda f, b, p: s.update(files=f, bytes=b), pd.cancel, how, flat))
            except Exception as e:  # report
                s['err'] = str(e)
            s['end'] = True

        def poll():
            if not s['end']:
                pd.update('Restoring files to your computer...', s['files'], s['bytes'], None, None)
                return True
            if s['err']:
                pd.done('The restore did not complete.\n%s' % s['err'], None)
                return False
            rep = s['rep'][-1]
            for r in s['rep'][:-1]:                 # several backups: one report for all
                rep['files'], rep['bytes'] = rep['files'] + r['files'], rep['bytes'] + r['bytes']
                rep['skipped'], rep['existing'] = r['skipped'] + rep['skipped'], r['existing'] + rep['existing']
                rep['started'] = min(rep['started'], r['started'])
            pd.update('Completed', rep['files'], rep['bytes'], rep['files'], rep['bytes'])
            (log, why), n = self.write_log(rep, 'Restore'), len(rep['skipped'])
            see = '\nTo see detailed information, click Report.' if log else why
            pd.done('The operation was cancelled.' if rep['cancelled'] else
                    'The restore is complete, but %d file%s skipped.%s' % (n, ' was' if n == 1 else 's were', see) if n else
                    'The restore is complete.' + see, log, 'Completed with Skipped Files' if n and not rep['cancelled'] else None)
            return False
        threading.Thread(target=work, daemon=True).start()
        GLib.timeout_add(150, poll)

    # ---- Schedule Jobs tab
    def _schedule_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(6)
        box.set_margin_bottom(8)
        self.cal_date = datetime.date.today().replace(day=1)
        top = Gtk.Box(spacing=6)
        top.pack_start(st.button('_Today', self.cal_today), False, False, 0)
        prev = Gtk.Button(label='<')
        prev.connect('clicked', lambda *_: self.cal_move(-1))
        nxt = Gtk.Button(label='>')
        nxt.connect('clicked', lambda *_: self.cal_move(1))
        self.cal_label = Gtk.Label()
        self.cal_label.set_size_request(150, -1)
        frame = Gtk.Frame()
        frame.set_shadow_type(Gtk.ShadowType.IN)
        frame.add(self.cal_label)
        top.pack_start(frame, False, False, 0)
        top.pack_start(prev, False, False, 0)
        top.pack_start(nxt, False, False, 0)
        box.pack_start(top, False, False, 0)
        self.cal = Gtk.DrawingArea()
        self.cal.connect('draw', self._draw_cal)
        a11y.items(self.cal, self._cal_items, None, 'calendar', 'Backup jobs')
        self.cal.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.cal.connect('button-press-event', self._cal_click)
        box.pack_start(self.cal, True, True, 0)
        bot = Gtk.Box(spacing=6)
        bot.pack_start(st.icon('nb-job'), False, False, 0)
        bot.pack_start(Gtk.Label(label='Backup job'), False, False, 0)
        add = st.button('_Add Job', lambda: self.add_job())
        bot.pack_end(add, False, False, 0)
        box.pack_start(bot, False, False, 0)
        self.cal_today()
        return box

    def cal_today(self):
        self.cal_date = datetime.date.today().replace(day=1)
        self._cal_update()

    def cal_move(self, d):
        m = self.cal_date.month - 1 + d
        self.cal_date = self.cal_date.replace(year=self.cal_date.year + m // 12, month=m % 12 + 1)
        self._cal_update()

    def _cal_update(self):
        self.cal_label.set_text(self.cal_date.strftime('%B, %Y'))
        self.cal.queue_draw()

    def jobs(self):
        d = os.path.join(GLib.get_user_config_dir(), 'systemd', 'user')
        out = []
        try:
            names = sorted(os.listdir(d))
        except OSError:
            return out
        for n in names:
            if n.startswith('paneless-backup-') and n.endswith('.timer'):
                cal = ''
                try:
                    with open(os.path.join(d, n)) as f:
                        for ln in f:
                            if ln.startswith('OnCalendar='):
                                cal = ln.split('=', 1)[1].strip()
                except OSError:
                    pass
                out.append((n[:-6], cal))
        return out

    @staticmethod
    def _job_on(cal, day):
        """Does a job with systemd OnCalendar `cal` run on date `day`? (the forms Add Job writes)"""
        if cal.startswith('*-*-* '):
            return True
        if cal[:3] in ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'):
            days = cal.split()[0].split(',')
            return day.strftime('%a') in days
        if cal.startswith('*-*-'):
            try:
                return day.day == int(cal.split()[0].split('-')[2])
            except ValueError:
                return False
        try:
            return day == datetime.date.fromisoformat(cal.split()[0])
        except ValueError:
            return False

    def _cal_items(self):
        """for a screen reader: every day with its jobs"""
        W, H, head, cw, ch = self._cal_geom(self.cal)
        start = self.cal_date - datetime.timedelta(days=(self.cal_date.weekday() + 1) % 7)
        jobs, out = self.jobs(), []
        for i in range(42):
            day = start + datetime.timedelta(days=i)
            n = sum(1 for _n, cal in jobs if self._job_on(cal, day))
            out.append(a11y.item(str(i), 'list item', day.strftime('%A, %B ') + str(day.day) + (', %d backup job%s' % (n, 's' if n > 1 else '') if n else ''),
                                 i % 7 * cw, head + i // 7 * ch, cw, ch))
        return out

    def _cal_geom(self, w):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        head = 18
        return W, H, head, W / 7.0, (H - head) / 6.0

    def _draw_cal(self, w, cr):
        W, H, head, cw, ch = self._cal_geom(w)
        paneless_scheme.paint(cr, "ButtonFace")
        cr.paint()
        cr.set_line_width(1)
        lay = w.create_pango_layout('')
        first = self.cal_date
        start = first - datetime.timedelta(days=(first.weekday() + 1) % 7)
        jobs = self.jobs()
        today = datetime.date.today()
        for i, dn in enumerate(('Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat')):
            lay.set_text(dn, -1)
            tw = lay.get_pixel_size()[0]
            paneless_scheme.paint(cr, "ButtonText")
            cr.move_to(int(i * cw + (cw - tw) / 2), 2)
            from gi.repository import PangoCairo
            PangoCairo.show_layout(cr, lay)
        for r in range(6):
            for c in range(7):
                day = start + datetime.timedelta(days=r * 7 + c)
                x, y = int(c * cw), int(head + r * ch)
                x2, y2 = int((c + 1) * cw), int(head + (r + 1) * ch)
                inmonth = day.month == first.month
                paneless_scheme.paint(cr, 'Window' if inmonth else 'ButtonFace')
                cr.rectangle(x, y, x2 - x, y2 - y)
                cr.fill()
                cr.set_source_rgb(0.5, 0.5, 0.5)
                cr.rectangle(x + 0.5, y + 0.5, x2 - x - 1, y2 - y - 1)
                cr.stroke()
                if day == today:
                    paneless_scheme.paint(cr, "Hilight")
                    cr.rectangle(x + 1, y + 1, x2 - x - 2, 14)
                    cr.fill()
                lay.set_text(str(day.day), -1)
                paneless_scheme.paint(cr, 'HilightText' if day == today else 'WindowText' if inmonth else 'GrayText')
                cr.move_to(x + 3, y + 1)
                PangoCairo.show_layout(cr, lay)
                k = 0
                for name, cal in jobs:
                    if self._job_on(cal, day) and day >= today:
                        surf = sticons.surface('nb-job')
                        cr.set_source_surface(surf, x + 4 + k * 18, y + 17)
                        cr.paint()
                        k += 1
        return False

    def _cal_click(self, w, ev):
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.add_job()
        return False

    def add_job(self, roots=None, excl=None, dest=None, parent=None, chosen=None, o=None):
        """Schedule Job; with chosen(calendar, text) the caller saves the job (the Backup Wizard)"""
        if roots is None and not chosen:
            roots, excl = self.sel.roots_excludes()
        if not roots and not chosen:
            st.msgbox(self, 'Select the items to back up on the Backup tab first.', TITLE, 'info')
            self.nb.set_current_page(1)
            return
        dest = dest or st.unix(self.dest.get_text())
        if not self.dest_ok(dest):
            return
        d = st.dialog(parent or self, 'Schedule Job', 'ntbackup')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_start(11)
        box.set_margin_end(11)
        box.set_margin_top(11)
        box.set_margin_bottom(11)
        nb = Gtk.Notebook()
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.set_margin_start(10)
        page.set_margin_end(10)
        page.set_margin_top(10)
        page.set_margin_bottom(10)
        hdr = Gtk.Box(spacing=10)
        hdr.pack_start(st.icon('nb-job', 32), False, False, 0)
        summary = Gtk.Label(xalign=0)
        hdr.pack_start(summary, False, False, 0)
        page.pack_start(hdr, False, False, 0)
        page.pack_start(Gtk.Separator(), False, False, 0)
        g = Gtk.Grid()
        g.set_column_spacing(12)
        g.set_row_spacing(3)
        g.attach(Gtk.Label(label='Schedule Task:', xalign=0), 0, 0, 1, 1)
        g.attach(Gtk.Label(label='Start time:', xalign=0), 1, 0, 1, 1)
        kind = Gtk.ComboBoxText()
        for t in ('Daily', 'Weekly', 'Monthly', 'Once'):
            kind.append_text(t)
        kind.set_active(1)
        g.attach(kind, 0, 1, 1, 1)
        tm = Gtk.Entry()
        tm.set_text('11:00 PM')
        tm.set_width_chars(9)
        g.attach(tm, 1, 1, 1, 1)
        page.pack_start(g, False, False, 0)
        days = {}
        dbox = Gtk.Grid()
        dbox.set_column_spacing(30)
        dbox.set_row_spacing(2)
        for i, dn in enumerate(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')):
            cbx = Gtk.CheckButton.new_with_label(dn)
            cbx.set_active(dn == datetime.date.today().strftime('%a'))
            days[dn] = cbx
            dbox.attach(cbx, i // 5, i % 5, 1, 1)
        page.pack_start(w2kui.groupbox('Schedule Task Weekly', dbox), False, False, 0)
        nb.append_page(page, Gtk.Label(label='Schedule'))
        box.pack_start(nb, True, True, 0)

        def parse_time():
            m = re.match(r'^(\d{1,2})(?::(\d{2}))?\s*([AP])?\.?M?\.?$', tm.get_text().strip().upper())
            if not m:
                return None
            hh, mm = int(m.group(1)), int(m.group(2) or 0)
            if m.group(3):
                if not 1 <= hh <= 12:
                    return None
                hh = hh % 12 + (12 if m.group(3) == 'P' else 0)
            return (hh, mm) if hh < 24 and mm < 60 else None

        def oncal():
            hh, mm = parse_time()
            k = kind.get_active_text()
            if k == 'Daily':
                return '*-*-* %02d:%02d:00' % (hh, mm)
            if k == 'Weekly':
                return '%s *-*-* %02d:%02d:00' % (','.join(dn for dn, c in days.items() if c.get_active()), hh, mm)
            if k == 'Monthly':                  # the last days of a month are not in every month
                return '*-*-%02d %02d:%02d:00' % (min(28, datetime.date.today().day), hh, mm)
            day, now = datetime.date.today(), datetime.datetime.now()
            if (hh, mm) <= (now.hour, now.minute):          # that time is over for today
                day += datetime.timedelta(days=1)
            return '%s %02d:%02d:00' % (day.isoformat(), hh, mm)

        def upd(*_):
            k = kind.get_active_text()
            dbox.set_sensitive(k == 'Weekly')
            if parse_time() is None:
                summary.set_text('')
                return
            hh, mm = parse_time()
            when = '%d:%02d %s' % (hh % 12 or 12, mm, 'AM' if hh < 12 else 'PM')
            if k == 'Weekly':
                ds = ', '.join(dn for dn, c in days.items() if c.get_active()) or 'Mon'
                summary.set_text('At %s every %s of every week, starting %s' % (when, ds, time.strftime('%-m/%-d/%Y')))
            else:
                summary.set_text('At %s %s, starting %s' % (when, {'Daily': 'every day', 'Monthly': 'every month',
                                                                    'Once': 'once'}[k], time.strftime('%-m/%-d/%Y')))
        kind.connect('changed', upd)
        tm.connect('changed', upd)
        for c in days.values():
            c.connect('toggled', upd)
        upd()

        def ok():
            if parse_time() is None:
                st.msgbox(d, 'The start time is not valid. Type it as in 11:00 PM.', TITLE, 'warning')
                tm.grab_focus()
                return
            if kind.get_active_text() == 'Weekly' and not any(c.get_active() for c in days.values()):
                st.msgbox(d, 'Select at least one day of the week.', TITLE, 'warning')
                return
            if chosen:
                chosen(oncal(), summary.get_text())
            else:
                self.write_job(roots, excl, dest, oncal(), o)
            d.destroy()
            self.cal.queue_draw()
        b_ok = st.button('OK', ok)
        b_ok.set_can_default(True)
        tm.set_activates_default(True)
        box.pack_start(st.button_row(b_ok, st.button('Cancel', d.destroy)), False, False, 0)
        d.add(box)
        d.show_all()
        b_ok.grab_default()
        tm.grab_focus()

    def write_job(self, roots, excl, dest, oncal, o=None, title=''):
        o = o or eng.load_options()
        cfg = os.path.join(GLib.get_user_config_dir(), 'systemd', 'user')
        os.makedirs(cfg, exist_ok=True)
        n = 1
        while os.path.exists(os.path.join(cfg, 'paneless-backup-%d.timer' % n)):
            n += 1
        name = 'paneless-backup-%d' % n
        jobfile = os.path.join(eng.data_dir(), '%s.json' % name)
        title = ' '.join(re.sub(r'[^\w .,()-]', ' ', title).split())[:60]         # it goes into a unit file: letters, digits and . , ( ) - only
        with open(jobfile, 'w') as f:
            json.dump({'name': title, 'roots': roots, 'excludes': excl or [], 'dest': dest, 'options': o}, f, indent=1)
        exe = '/usr/local/bin/paneless-ntbackup'
        with open(os.path.join(cfg, name + '.service'), 'w') as f:
            f.write('[Unit]\nDescription=%s\n\n[Service]\nType=oneshot\n'
                    'Nice=10\nIOSchedulingClass=idle\nExecStart=%s --run-job %s\n' % (title or 'Backup job %d' % n, exe, jobfile))
        with open(os.path.join(cfg, name + '.timer'), 'w') as f:
            f.write('[Unit]\nDescription=Schedule of %s\n\n[Timer]\nOnCalendar=%s\n'
                    'Persistent=true\n\n[Install]\nWantedBy=timers.target\n' % (title or 'backup job %d' % n, oncal))
        if not st.MOCK:
            subprocess.run(['systemctl', '--user', 'daemon-reload'], capture_output=True)
            subprocess.run(['systemctl', '--user', 'enable', '--now', name + '.timer'], capture_output=True)

    # ---- wizards
    def backup_wizard(self):
        wsel = Selection()
        P, radio, check_box = bkwizard.Page, Gtk.RadioButton.new_with_mnemonic_from_widget, Gtk.CheckButton.new_with_mnemonic
        what = P()
        what.text('Select what you want to back up:', 21, 1, 275)
        r_all = what.first = what.at(Gtk.RadioButton.new_with_mnemonic(None, 'Back up _everything on my computer'), 21, 16)       # all this user may read: his own folder
        r_sel = what.at(radio(r_all, 'Back up selected _files, drives, or network data'), 21, 31)
        r_ss = what.at(radio(r_all, 'Only back up the _System State data'), 21, 46)
        r_sel.set_active(True)
        what.first = r_sel
        items = P()
        items.at(bkwizard.picture('bkwiz-check'), 7, 1)
        items.text('Click to select the check box next to any drive, folder, or file that you want to back up.', 34, 1, 276)
        ct = CheckTree(wsel, collapsed=True)
        items.text('_What to back up:', 7, 25, 90, for_=ct.tree)
        items.at(ct.widget(184, True), 7, 35, 304.6, 102.3, dx=-1, dy=-1)
        items.first = ct.tree
        where = P()
        where.text('Choose a media type for your backup, and then enter the name of the media to receive the backup data.', 21, 1, 275)
        mt = Gtk.ComboBoxText()
        mt.append_text('File')
        mt.set_active(0)
        mt.set_sensitive(False)
        where.text('Backup media _type:', 21, 24, 162, for_=mt)
        where.at(mt, 21, 34, 200)
        we = where.first = Gtk.Entry()
        we.set_text(self.dest.get_text())
        we.set_width_chars(1)
        where.text('Backup _media or file name:', 21, 53, 120, for_=we)
        where.at(we, 21, 63, 200, 14)
        where.at(st.button('Bro_wse...', lambda: self.browse_dest(we, d)), 225, 63)
        # Advanced: type, verification, label and time
        o = eng.load_options()
        kind = P()
        kc = kind.first = Gtk.ComboBoxText()
        for t, _d in opts.TYPES:
            kc.append(t, t)
        kind.at(bkwizard.group('Description', 300, 80), 21, 27)
        kd = kind.text('', 28, 38, 186)
        kc.connect('changed', lambda c: (o.update(type=c.get_active_id()), kd.set_text(dict(opts.TYPES)[c.get_active_id()])))
        kc.set_active_id(o['type'])
        kind.text('Select the _type of backup operation to perform:', 21, 1, 179, for_=kc)
        kind.at(kc, 21, 11, 200)
        kind.text('Specify whether to back up contents of files which have migrated to Remote Storage.', 21, 88, 200)
        kind.at(check_box('Backup migrated _Remote Storage data'), 21, 111).set_sensitive(False)
        how = P()
        how.text('Select the checkbox for any option you want to use.', 21, 1, 273)
        hv = how.first = how.at(check_box('_Verify data after backup'), 21, 18)
        hv.set_active(o['verify'])
        hv.connect('toggled', lambda b: o.update(verify=b.get_active()))
        how.text('Verification reads the backed-up data to verify its integrity. This step takes extra time, but verification helps ensure that '
                 'your backup is successful.', 33, 32, 201)
        how.at(check_box('Use _hardware compression, if available'), 21, 68).set_sensitive(False)
        how.text('Hardware compression increases the available storage space on the backup media, which reduces storage costs. However, compressed '
                 'backups can only be restored with drives that support compression.', 33, 81, 201).set_sensitive(False)
        adv = {'on': False, 'cal': None, 'text': ''}
        label = P()
        label.text('Accept the default labels shown, or type a different label.', 21, 1, 275)
        le = label.first = Gtk.Entry()
        le.set_width_chars(1)
        le.set_text('Set created %s' % st.now_label())
        label.text('Backup _label:', 21, 16, 166, for_=le)
        label.at(le, 21, 27, 200, 14)
        when = P()
        when.text('To run the backup immediately, click Now. To schedule the backup for a later time, click Later, and then complete the Schedule '
                  'entry.', 21, 1, 200)
        r_now = when.first = when.at(Gtk.RadioButton.new_with_mnemonic(None, 'No_w'), 21, 34)
        r_later = when.at(radio(r_now, '_Later'), 21, 48)
        when.at(bkwizard.group('Schedule entry', 300, 120), 21, 63)
        plan, job = Gtk.Entry(), Gtk.Entry()
        for e in (plan, job):
            e.set_width_chars(1)
        plan.set_editable(False)
        plan.get_style_context().add_class('w2k-readonly-box')
        entry = [when.text('_Job name:', 28, 80, 35, for_=job), when.at(job, 64, 77, 150, 14), when.text('Start date:', 28, 98, 35),
                 when.at(plan, 64, 95, 150, 14)]

        def chosen(cal, text):
            adv.update(cal=cal, text=text)
            plan.set_text(text)
        entry.append(when.at(st.button('_Set Schedule...', lambda: self.add_job(dest=st.unix(we.get_text()), parent=d, chosen=chosen), 92), 153, 116))

        def later(*_):
            for w in entry:
                w.set_sensitive(r_later.get_active())
        r_later.connect('toggled', later)
        later()

        done = bkwizard.Outside()
        done.text('You have successfully completed the Backup wizard. You specified the following settings:', 115, 40, 189)
        values = {}
        for y, n in ((61, 'Description:'), (74, 'What:'), (87, 'Media type:'), (100, 'Media:'), (113, 'When:'), (126, 'How:')):
            done.text(n, 115, y, 41)
            values[n] = v = done.text('', 158, y, 146)
            if n != 'How:':
                v.set_line_wrap(False)
                v.set_ellipsize(Pango.EllipsizeMode.END)
        plain = done.text('To start the backup, click Finish.', 115, 152, 189)
        extra = done.text('To close this wizard and proceed with the backup, click Finish.', 115, 164, 189)
        more = done.text('To specify additional backup options, click Advanced.', 115, 167, 128)
        b_adv = done.at(st.button('_Advanced...', lambda: (adv.update(on=True), d.wizard_goto(KIND))[0], 81), 250, 172)

        welcome = bkwizard.Outside()
        welcome.text('This wizard helps you create a backup copy of your data. In the event of a hardware failure or accidental erasure, you can use '
                     'the backup copy to restore your data.', 115, 40, 189)
        welcome.text('To continue, click Next.', 115, 80, 189)

        ITEMS, WHERE, KIND, HOW, LABEL, WHEN, LAST = 2, 3, 4, 5, 6, 7, 8

        def chosen_items():
            return ([st.HOME, eng.STATE], []) if r_all.get_active() else ([eng.STATE], []) if r_ss.get_active() else wsel.roots_excludes()

        def check(i):
            if i == ITEMS and not wsel.roots_excludes()[0]:
                st.msgbox(d, NOTHING, TITLE, 'warning')
                return False
            if i == WHERE:
                return self.dest_ok(st.unix(we.get_text()))
            if i == WHEN and r_later.get_active() and not adv['cal']:
                self.add_job(dest=st.unix(we.get_text()), parent=d, chosen=chosen)
                return False
            return True

        def shown(i):
            if i != LAST:
                return
            roots = chosen_items()[0]
            dest = st.unix(we.get_text())
            values['Description:'].set_text(le.get_text())
            values['What:'].set_text('All files in %s' % st.win(st.HOME) if r_all.get_active() else named(roots[0]) if len(roots) == 1 else 'Selected files and folders')
            values['Media type:'].set_text('File')
            values['Media:'].set_text(os.path.basename(dest))
            values['When:'].set_text(adv['text'] if r_later.get_active() else 'Now')
            values['How:'].set_text('%s backup. %s ' % (o['type'], 'Verify on.' if o['verify'] else 'Verify off.') + ('Replace the file.' if os.path.exists(dest) else 'New file.'))
            for w in (plain, more, b_adv):
                w.set_visible(not adv['on'])
            extra.set_visible(adv['on'])

        def finish():
            roots, excl = chosen_items()
            dest = st.unix(we.get_text())
            if r_later.get_active():
                self.write_job(roots, excl, dest, adv['cal'], o, job.get_text())
                self.cal.queue_draw()
                self.nb.set_current_page(3)
            else:
                self.run_backup(roots, excl, dest, le.get_text(), o)
        d = bkwizard.wizard(self, 'Backup Wizard', [
            ('Welcome to the Windows 2000 Backup and Recovery Tools', '', welcome),
            ('What to Back Up', 'You can specify the items you want to back up.', what),
            ('Items to Back Up', 'You can back up any combination of drives, folders, or files.', items),
            ('Where to Store the Backup', 'Your backed-up data is stored on the media in the destination you specify.', where),
            ('Type of Backup', 'You can perform various types of backups, depending on your needs.', kind),
            ('How to Back Up', 'You can specify verification, and compression options.', how),
            ('Backup Label', 'You need a label for the backup and the media you are using.', label),
            ('When to Back Up', 'You can run the backup now or schedule it for later.', when),
            ('Completing the Backup Wizard', '', done)], finish,
            skip=lambda i: i == ITEMS and not r_sel.get_active() or i in (KIND, HOW, LABEL, WHEN) and not adv['on'], check=check, shown=shown)
        return d

    def restore_wizard(self):
        self.load_restore()
        cat = eng.load_catalog()
        P, radio = bkwizard.Page, Gtk.RadioButton.new_with_mnemonic_from_widget
        what = P()
        what.at(bkwizard.picture('bkwiz-check'), 7, 1)
        what.text('Click to select the check box next to any drive, folder, or file that you want to restore.', 33, 1, 218)
        store = Gtk.ListStore(bool, str, str)
        for c in cat:
            store.append([len(cat) == 1, os.path.basename(c['file']) + ' created ' + time.strftime(
                '%-m/%-d/%Y at %-I:%M %p', time.localtime(c['created'])), c['file']])
        tv = what.first = Gtk.TreeView(model=store)
        tv.set_search_column(1)
        cell = w2klist.Cell(first=True)
        boxes = CheckTree(Selection())

        def draw(_c, r, m, it, _d):
            r.state, r.picture = boxes._box_surface(st.CHECK_ON if m[it][0] else st.CHECK_OFF), sticons.surface('file')
            r.set_property('text', m[it][1])
        media = Gtk.TreeViewColumn('Media', cell)
        media.set_cell_data_func(cell, draw)
        media.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        media.set_fixed_width(300)
        media.set_resizable(True)
        tv.append_column(media)
        tv.append_column(Gtk.TreeViewColumn('', w2klist.Cell()))
        w2klist.dress(tv, gap=False, full=False)

        def turn(p):
            store[p][0] = not store[p][0]
            tv.queue_draw()

        def box(_w, ev):
            p = w2klist.box_at(tv, ev) if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS else None
            if p is not None:
                turn(p)
        tv.connect('button-press-event', box)

        def blank(_w, ev):                              # the space bar ticks the line, as everywhere
            p = tv.get_cursor()[0]
            if ev.keyval == Gdk.KEY_space and p is not None:
                turn(p)
                return True
            return False
        tv.connect('key-press-event', blank)
        what.text('_What to restore:', 7, 26, 190, for_=tv)
        what.at(w2kui.white_scroller(tv), 7, 36, 303, 100)
        adv = {'on': False}
        to = P()
        to.text('Select a destination for the restored files and folders.', 21, 1, 275)
        tc = to.first = Gtk.ComboBoxText()
        for t in ('Original location', 'Alternate location', 'Single folder'):
            tc.append_text(t)
        tc.set_active(0)
        to.text('_Restore files to:', 21, 16, 168, for_=tc)
        to.at(tc, 21, 26, 200)
        te = Gtk.Entry()
        te.set_width_chars(1)
        te.set_text(self.r_alt.get_text())
        alt = [to.text('_Alternate location:', 21, 45, 168, for_=te), to.at(te, 21, 55, 200, 14),
               to.at(st.button('Bro_wse...', lambda: self.browse_alt(te, d), 77), 225, 55)]

        def place(*_):
            for w in alt:
                w.set_visible(tc.get_active() > 0)
        tc.connect('changed', place)
        how = P()
        how.text('When restoring files that already exist:', 21, 1, 228)
        old = eng.load_options()['restore']
        r_never = how.first = how.at(Gtk.RadioButton.new_with_mnemonic(None, '_Do not replace the file on my disk (recommended)'), 21, 16)
        r_older = how.at(radio(r_never, '_Replace the file on disk only if it is older than the backup copy'), 21, 31)
        r_always = how.at(radio(r_never, '_Always replace the file on disk'), 21, 46)
        how.first = {'older': r_older, 'always': r_always}.get(old, r_never)
        how.first.set_active(True)

        def policy():
            return 'older' if r_older.get_active() else 'always' if r_always.get_active() else 'never'
        done = bkwizard.Outside()
        done.text('You have successfully completed the Restore wizard. You specified the following settings:', 115, 40, 189)
        values = {}
        for y, n in ((73, 'Restore from:'), (89, 'Media:'), (105, 'Restore to:'), (121, 'Existing files:')):
            done.text(n, 115, y, 47)
            values[n] = v = done.text('', 162, y, 138)
            v.set_line_wrap(False)
            v.set_ellipsize(Pango.EllipsizeMode.END)
        done.text('To close this wizard and start the restore, click Finish.', 115, 150, 185)
        more = done.text('To specify additional options, click Advanced.', 115, 166, 130)
        b_adv = done.at(st.button('_Advanced...', lambda: (adv.update(on=True), d.wizard_goto(TO))[0], 81), 250, 168)
        welcome = bkwizard.Outside()
        welcome.text('This wizard helps you restore data that you previously backed up to tape or disk.', 115, 40, 189)
        welcome.text('To continue, click Next.', 115, 71, 181)
        WHAT, TO, HOW, LAST = 1, 2, 3, 4

        def check(i):
            if i == WHAT and not any(r[0] for r in store):
                st.msgbox(d, 'You have not selected any files to restore.', TITLE, 'warning')
                return False
            if i == TO and tc.get_active() > 0 and not st.unix(te.get_text()).startswith('/'):
                st.msgbox(d, 'The folder %s was not found. Type the full path of a folder on this computer.' % (te.get_text() or '(empty)'), TITLE, 'warning')
                return False
            return True

        def shown(i):
            if i == TO:
                place()
            if i != LAST:
                return
            picked = [r[2] for r in store if r[0]]
            values['Restore from:'].set_text('File')
            values['Media:'].set_text(', '.join(os.path.basename(f) for f in picked))
            values['Restore to:'].set_text('Original locations.' if tc.get_active() == 0 else te.get_text())
            values['Existing files:'].set_text({'older': 'Replace with newer.', 'always': 'Always replace.'}.get(policy(), 'Do not replace.'))
            for w in (more, b_adv):
                w.set_visible(not adv['on'])

        def finish():
            selection = {r[2]: [] for r in store if r[0]}
            if selection:
                self.start_restore(selection, '/' if tc.get_active() == 0 else st.unix(te.get_text()), tc.get_active() == 2, policy())
        d = bkwizard.wizard(self, 'Restore Wizard', [
            ('Welcome to the Restore Wizard', '', welcome),
            ('What to Restore', 'You can restore any combination of drives, folders, or files.', what),
            ('Where to Restore', 'The selected files and folders are restored to the destination you specify.', to),
            ('How to Restore', 'You can choose how you want to restore files that are already on disk.', how),
            ('Completing the Restore Wizard', '', done)], finish,
            skip=lambda i: i in (TO, HOW) and not adv['on'], check=check, shown=shown)
        return d

    def browse_alt(self, entry, parent):
        c = Gtk.FileChooserDialog(title='Restore Path', transient_for=parent, action=Gtk.FileChooserAction.SELECT_FOLDER)
        c.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.OK)
        c.set_current_folder(st.HOME)
        if c.run() == Gtk.ResponseType.OK and c.get_filename():
            entry.set_text(st.win(c.get_filename()))
        c.destroy()

    # ---- misc commands
    def uncheck_all(self):
        self.sel.marks.clear()
        self.ct.refresh_states()

    def refresh_all(self):
        self.load_restore(force=True)

    sel_file = None

    def recent(self, add=None):
        f = os.path.join(eng.data_dir(), 'recent.json')
        try:
            with open(f) as fh:
                old = [x for x in json.load(fh) if isinstance(x, str)]
        except (OSError, ValueError, TypeError):
            old = []
        if add:
            old = ([add] + [x for x in old if x != add])[:4]
            with open(f, 'w') as fh:
                json.dump(old, fh)
        return [x for x in old if os.path.exists(x)]

    def fill_recent(self, menu):
        """Job > Recent File: the selection files used last"""
        kids = menu.get_children()
        for m in kids:
            if getattr(m, 'recent', False):
                m.destroy()
        old = self.recent()
        kids = menu.get_children()
        gray = next(m for m in kids if m.get_label() == 'Recent File')
        gray.set_visible(not old)
        for i, f in enumerate(old):
            mi = Gtk.MenuItem.new_with_mnemonic('_%d %s' % (i + 1, os.path.basename(f).replace('_', '__')))
            mi.recent = True
            mi.connect('activate', lambda _m, f=f: self.open_sel(f))
            mi.show()
            menu.insert(mi, kids.index(gray) + 1 + i)

    def named_file(self, f):
        self.sel_file = f
        self.set_title('Backup - [%s]' % (os.path.basename(f) if f else 'Untitled'))
        if f:
            self.recent(f)

    def new_sel(self):
        self.uncheck_all()
        self.named_file(None)

    def mark(self, on):
        """Edit > Select, Deselect: the box of the highlighted row"""
        m, it = self.ct.list.get_selection().get_selected() if self.ct.list.has_focus() else self.ct.tree.get_selection().get_selected()
        if it is None or self.nb.get_current_page() != 1:
            return
        path, kids = m[it][3], m[it][5 if m is self.ct.lstore else 4]
        if (self.ct._node_state(path, kids) == st.CHECK_ON) != on:
            self.ct.toggle(path, kids)
            if not on and self.ct._node_state(path, kids) == st.CHECK_ON:        # it was half chosen: the first step chose all of it
                self.ct.toggle(path, kids)

    def write_sel(self, f):
        try:
            with open(f, 'w') as fh:
                json.dump({'marks': self.sel.marks}, fh)
        except OSError as e:
            st.msgbox(self, 'Unable to write the selections file %s.\n\n%s' % (st.win(f), e.strerror), TITLE, 'error')
            return
        self.named_file(f)

    def save_sel(self):
        self.write_sel(self.sel_file) if self.sel_file else self.save_sel_as()

    def _bks(self, d):
        f = Gtk.FileFilter()
        f.set_name('Selection Scripts (*.bks)')
        f.add_pattern('*.bks')
        d.add_filter(f)
        d.set_current_folder(os.path.dirname(self.sel_file) if self.sel_file else documents_dir())

    def save_sel_as(self):
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        self._bks(d)
        d.set_current_name(os.path.basename(self.sel_file) if self.sel_file else 'Untitled.bks')
        f = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if f:
            self.write_sel(f if f.lower().endswith('.bks') else f + '.bks')

    def load_sel(self):
        d = Gtk.FileChooserDialog(title='Open', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        self._bks(d)
        f = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if f:
            self.open_sel(f)

    def open_sel(self, f):
        try:
            with open(f) as fh:
                self.sel.marks = {k: bool(v) for k, v in json.load(fh)['marks'].items()}
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            st.msgbox(self, 'Unable to open selections file %s.' % st.win(f), TITLE, 'error')
            return
        self.ct.refresh_states()
        self.nb.set_current_page(1)
        self.named_file(f)

    def catalog_file(self):
        d = Gtk.FileChooserDialog(title='Open Backup File', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name('Backup Files (*.bkf)')
        f.add_pattern('*.bkf')
        f.add_pattern('*.tar.zst')              # what this program wrote before
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            fn = d.get_filename()
            eng.add_catalog({'file': fn, 'label': os.path.basename(fn), 'created': os.path.getmtime(fn),
                             'roots': [], 'files': 0, 'bytes': 0})
            self.load_restore(force=True)
            self.nb.set_current_page(2)
        d.destroy()

    def show_reports(self):
        opts.reports(self)

    def options(self, parent=None):
        def done():
            self.o_text.set_text(opts.summary(eng.load_options()))
            self.r_how.set_text(self.replacing())
        opts.Options(parent or self, done)

    def help(self):
        try:
            subprocess.Popen(['paneless-help', 'backup.htm'], start_new_session=True)
            return
        except OSError:
            pass
        st.msgbox(self, 'Backup\n\nBacks up the files you select to a backup file '
                  'on a hard disk, USB drive or network folder, and restores them from it.',
                  TITLE, 'info')

    def about(self):
        if st.have('winver'):
            st.launch(['winver', '--app', 'Backup', '--icon', 'paneless-ntbackup'])
        else:
            st.msgbox(self, 'Microsoft (R) Windows 2000 Backup', 'About Backup', 'info')


def run_job(path):
    with open(path) as f:
        job = json.load(f)
    o = dict(eng.load_options(), **job.get('options', {'type': 'Normal'}))
    rep = eng.backup(job['dest'], job['roots'], eng.DEFAULT_EXCLUDES + job.get('excludes', []),
                     'Set created %s (scheduled)' % st.now_label(), kind=o['type'], masks=o['exclude'], mounted=o['mounted'], names=o['log'] == 'detailed')
    if o['verify']:
        rep['verify'] = eng.verify(job['dest'])
    if o['log'] != 'none' or rep['skipped']:
        print(eng.write_log(rep, 'Backup'))
    return 0 if not rep['cancelled'] else 1


def main(*args):
    args = list(args)
    if '--run-job' in args:
        sys.exit(run_job(args[args.index('--run-job') + 1]))
    tab = args[args.index('--tab') + 1] if '--tab' in args else 'welcome'
    st.init_app('paneless-ntbackup', TITLE)
    w = BackupWindow(tab)
    st.APP = w
    w.connect('destroy', Gtk.main_quit)
    w.show_all()
    w.nb.set_current_page({'backup': 1, 'restore': 2, 'schedule': 3}.get(tab, 0))      # only a page that is shown can be chosen
    st.autotest_hook()
    Gtk.main()
