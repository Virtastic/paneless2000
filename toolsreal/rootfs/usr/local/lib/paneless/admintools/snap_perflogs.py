"""Performance Logs and Alerts (smlogcfg.dll): counter logs and alerts that really record and watch (perflogd.py)."""
import os

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

import mmc  # noqa: E402
import perflogd  # noqa: E402
import w2kui  # noqa: E402

HELP = ('Performance Logs and Alerts\n\nCounter logs write the values of performance counters to a text file at fixed intervals, also '
        'while this window is closed, until you log off. System Monitor can show the file. Alerts watch a counter and act when it goes '
        'over or under a limit. Trace logs are not available on this computer.')


def _shellns():
    import sys
    if '/usr/lib/paneless-explorer' not in sys.path and os.path.isfile('/usr/lib/paneless-explorer/shellns.py'):
        sys.path.append('/usr/lib/paneless-explorer')
    import shellns
    return shellns


def shown(path):
    """The path as Explorer shows it (C:\\home\\...)."""
    try:
        return _shellns().to_win(path)
    except Exception:
        return path


def real(text):
    text = text.strip()
    if text.startswith(('/', '~')):
        return os.path.expanduser(text)
    try:
        return _shellns().from_win(text) or ''
    except Exception:
        return ''


class NewDialog(Gtk.Dialog):
    def __init__(self, win, title):
        super().__init__(title=title, transient_for=win, modal=True)
        self.set_resizable(False)
        b = self.get_content_area()
        b.set_spacing(3)
        for m in ('start', 'end', 'top', 'bottom'):
            getattr(b, 'set_margin_' + m)(10)
        lab = Gtk.Label.new_with_mnemonic('_Name:')
        lab.set_xalign(0)
        self.e = Gtk.Entry(activates_default=True)
        self.e.set_size_request(270, -1)
        lab.set_mnemonic_widget(self.e)
        row = Gtk.Box(spacing=6, halign=Gtk.Align.END, margin_top=10)
        ok = w2kui.button('OK', lambda: self.response(Gtk.ResponseType.OK))
        row.pack_start(ok, False, False, 0)
        row.pack_start(w2kui.button('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL)), False, False, 0)
        for w in (lab, self.e, row):
            b.pack_start(w, False, False, 0)
        self.get_action_area().set_no_show_all(True)
        self.get_action_area().hide()
        ok.set_can_default(True)
        self.set_default(ok)
        self.show_all()

    def ask(self):
        r = self.run()
        n = self.e.get_text().strip()
        self.destroy()
        return n if r == Gtk.ResponseType.OK else ''


class LogsView(mmc.ListView):
    """Counter Logs or Alerts."""
    can_refresh = True

    def __init__(self, win, node, kind):
        self.kind = kind
        cols = [('Name', 130), ('Comment', 200)]
        if kind == 'counter':
            cols += [('Log File Type', 90), ('Log File Name', 220)]
        super().__init__(win, node, cols)
        self.on = set()
        self.refresh()
        self.timer = GLib.timeout_add_seconds(3, self._tick)

    def destroy(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        super().destroy()

    def _tick(self):
        w2kui.bg(perflogd.running, lambda on: self.timer and not isinstance(on, Exception) and on != self.on and self.refresh(),
                 [d for d in perflogd.load_all() if d['kind'] == self.kind])
        return True

    def refresh(self, select=None):
        cur = select or (self.selected() or {}).get('name')
        logs = [d for d in perflogd.load_all() if d['kind'] == self.kind]
        self.on = perflogd.running(logs)
        icon = 'log' if self.kind == 'counter' else 'alert'
        self.set_rows([('%s-%s' % (icon, 'on' if d['name'] in self.on else 'off'), [d['name'], d['comment']] + (
            ['Text File - %s' % d['type'].upper(), shown(perflogd.logfile(d))] if self.kind == 'counter' else []), d) for d in logs])
        for row in self.store:
            if row[len(self.columns) + 1]['name'] == cur:
                self.tv.get_selection().select_iter(row.iter)
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()

    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None

    def properties(self):
        d = self.selected()
        if d:
            (LogProperties if self.kind == 'counter' else AlertProperties)(self.win, self, d)

    def new(self):
        name = NewDialog(self.win, 'New Log Settings' if self.kind == 'counter' else 'New Alert Settings').ask()
        if not name:
            return
        if perflogd.load(name):
            w2kui.msgbox(self.win, 'A log or alert with the name %s already exists. Choose another name.' % name, self.node.title, 'warning')
            return
        d = perflogd.clean({'kind': self.kind, 'name': name[:80], 'file': perflogd.slug(name), 'interval': 15 if self.kind == 'counter' else 5})
        (LogProperties if self.kind == 'counter' else AlertProperties)(self.win, self, d, new=True)

    def start(self, d=None):
        d = d or self.selected()
        err = perflogd.start(d)
        if err:
            w2kui.msgbox(self.win, err, self.node.title, 'error')
        GLib.timeout_add(500, lambda: (self.timer and self.refresh(), False)[1])

    def stop(self):
        err = perflogd.stop(self.selected())
        if err:
            w2kui.msgbox(self.win, err, self.node.title, 'error')
        self.refresh()

    def delete(self):
        d = self.selected()
        if d['name'] in self.on:
            if w2kui.msgbox(self.win, 'Log or alert is running. Do you want to delete it?', self.node.title, 'warning', ('_Yes', '_No'), 1) != 0:
                return
            perflogd.stop(d)
        elif w2kui.msgbox(self.win, 'Are you sure you want to delete %s?' % d['name'], 'Confirm Delete', 'warning', ('_Yes', '_No'), 1) != 0:
            return
        try:
            perflogd.delete(d)
        except OSError as e:
            w2kui.msgbox(self.win, e.strerror, self.node.title, 'error')
        self.refresh()

    def actions(self):
        d = self.selected()
        on = bool(d) and d['name'] in self.on
        what = '_New Log Settings...' if self.kind == 'counter' else '_New Alert Settings...'
        return [(what, self.new, True), mmc.SEP, ('_Start', self.start, bool(d) and not on), ('St_op', self.stop, on), mmc.SEP,
                ('_Delete', self.delete, bool(d) and not d['sample'])]

    def toolbar(self):
        def on():
            return bool(self.selected()) and self.selected()['name'] in self.on
        return [('sm-new', 'New log settings' if self.kind == 'counter' else 'New alert settings', self.new, True),
                ('tb-start', 'Start the selected ' + ('log' if self.kind == 'counter' else 'alert'), self.start,
                 lambda: self.selected() is not None and not on()),
                ('tb-stop', 'Stop the selected ' + ('log' if self.kind == 'counter' else 'alert'), self.stop, on)]


class _Sheet(w2kui.PropertySheet):
    def __init__(self, win, view, d, new):
        super().__init__(win, d['name'], width=408, height=430)
        self.win, self.view, self.d, self.new = win, view, dict(d), new
        self.on_apply = self._commit
        self.build()
        self.show_all()
        self.apply.set_sensitive(new)

    def mnemonic(self, text, w):
        lab = Gtk.Label.new_with_mnemonic(text)
        lab.set_xalign(0)
        lab.set_mnemonic_widget(w)
        return lab

    def entry(self, text, width=-1):
        e = Gtk.Entry()
        e.set_text(str(text))
        e.set_width_chars(4)
        e.set_size_request(width, 21)
        e.connect('changed', self.changed)
        return e

    def combo(self, items, cur, width=110):
        c = w2kui.combo()
        for i in items:
            c.append_text(i)
        c.set_active(items.index(cur) if cur in items else 0)
        c.get_child().set_width_chars(2)
        c.set_size_request(width, 21)
        c.connect('changed', self.changed)
        return c

    def check(self, text, on):
        c = Gtk.CheckButton.new_with_mnemonic(text)
        c.set_active(bool(on))
        c.connect('toggled', self.changed)
        return c

    def counters(self, p, height):
        """The counter list with Add and Remove; self.rows holds [path or {path, over, limit}]."""
        self.rows = [dict(c) if isinstance(c, dict) else c for c in self.d['counters']]
        self.ls = Gtk.ListStore(str)
        self.tv = Gtk.TreeView(model=self.ls, headers_visible=False)
        self.tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        p.pack_start(self.mnemonic('_Counters:', self.tv), False, False, 0)
        p.pack_start(w2kui.white_scroller(self.tv, -1, height), True, True, 0)
        row = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        self.b_rem = w2kui.button('_Remove', self.remove)
        row.pack_start(w2kui.button('A_dd...', self.add), False, False, 0)
        row.pack_start(self.b_rem, False, False, 0)
        self.fill()
        return row

    def fill(self, select=0):
        self.ls.clear()
        for c in self.rows:
            self.ls.append([c['path'] if isinstance(c, dict) else c])
        self.b_rem.set_sensitive(bool(self.rows))
        if self.rows:
            self.tv.get_selection().select_path(min(select, len(self.rows) - 1))

    def current(self):
        m, it = self.tv.get_selection().get_selected()
        return m.get_path(it).get_indices()[0] if it is not None else None

    def add(self):
        import snap_perf
        snap_perf.AddCounters(self, self.added, title='Select Counters')

    def added(self, c):
        p = c.path(False)
        if any((x['path'] if isinstance(x, dict) else x) == p for x in self.rows):
            return False
        self.rows.append({'path': p, 'over': True, 'limit': 0.0, 'new': True} if self.d['kind'] == 'alert' else p)
        self.fill(len(self.rows) - 1)
        self.changed()

    def remove(self):
        i = self.current()
        if i is not None:
            self.rows.pop(i)
            self.fill(i)
            self.changed()

    def interval(self, p):
        p.pack_start(w2kui.hsep(), False, False, 0)
        p.pack_start(w2kui.label('Sample data every:'), False, False, 0)
        row = Gtk.Box(spacing=8, margin_start=11)
        self.e_int = self.entry(self.d['interval'], 90)
        self.c_unit = self.combo(list(perflogd.UNITS), self.d['unit'])
        for w in (self.mnemonic('_Interval:', self.e_int), self.e_int, self.mnemonic('    _Units:', self.c_unit), self.c_unit):
            row.pack_start(w, False, False, 0)
        p.pack_start(row, False, False, 0)

    def fail(self, text, page=0, w=None):
        self.nb.set_current_page(page)
        w2kui.msgbox(self, text, self.d['name'], 'warning')
        if w:
            w.grab_focus()
        return False

    def common(self):
        t = self.e_int.get_text().strip()
        if not t.isdigit() or not 1 <= int(t) <= 100000:
            return self.fail('Please enter an integer between 1 and 100000.', 0, self.e_int)
        if int(t) * perflogd.UNITS[self.c_unit.get_active_text()] > 3888000:
            return self.fail('The data sample interval must be less than or equal to 45 days.', 0, self.e_int)
        if not self.rows:
            return self.fail('Add at least one counter to be logged.' if self.d['kind'] == 'counter' else
                             'You must add at least one counter to monitor.')
        self.d.update(interval=int(t), unit=self.c_unit.get_active_text(), counters=self.rows)
        return True

    def store(self):
        on = self.d['name'] in self.view.on
        try:
            perflogd.save(self.d)
        except OSError as e:
            return self.fail('Some changes might not have been applied to %s. System error: %s' % (self.d['name'], e.strerror))
        if on:                               # as in Windows: a running log takes the new settings at once
            perflogd.stop(self.d)
            err = perflogd.start(self.d)
            if err:
                self.fail(err)
        self.new = False
        self.view.refresh(self.d['name'])
        return True


class LogProperties(_Sheet):
    def build(self):
        d, p = self.d, self.page('General')
        p.pack_start(w2kui.label('Current log file name:'), False, False, 0)
        self.e_cur = w2kui.ro_entry(shown(perflogd.logfile(d)))
        p.pack_start(self.e_cur, False, False, 0)
        p.pack_start(w2kui.label('This log begins when it is started manually.'), False, False, 2)
        row = self.counters(p, 110)
        p.pack_start(row, False, False, 0)
        self.interval(p)
        # Log Files
        p = self.page('Log Files')
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.e_dir, self.e_file = self.entry(shown(os.path.expanduser(d['folder'])), 190), self.entry(d['file'] or perflogd.slug(d['name']))
        r = Gtk.Box(spacing=6)
        r.pack_start(self.e_dir, True, True, 0)
        r.pack_start(w2kui.button('_Browse...', self.browse), False, False, 0)
        b.pack_start(w2kui.grid_rows([('L_ocation:', r), ('File _name:', self.e_file)], col0=60), False, False, 0)
        r = Gtk.Box(spacing=6)
        self.c_end = self.check('_End file names with:', bool(d['suffix']))
        self.c_suf = self.combo(list(perflogd.SUFFIXES), d['suffix'] or 'nnnnnn', 130)
        r.pack_start(self.c_end, False, False, 0)
        r.pack_start(self.c_suf, False, False, 0)
        b.pack_start(r, False, False, 0)
        r = Gtk.Box(spacing=6, margin_start=18)
        self.e_ser = self.entry(d['serial'], 70)
        r.pack_start(self.mnemonic('_Start numbering at:', self.e_ser), False, False, 0)
        r.pack_start(self.e_ser, False, False, 0)
        b.pack_start(r, False, False, 0)
        b.pack_start(w2kui.label('Example:'), False, False, 0)
        self.e_ex = w2kui.ro_entry('')
        b.pack_start(self.e_ex, False, False, 0)
        p.pack_start(w2kui.groupbox('Log file name', b), False, False, 0)
        self.c_type = self.combo(['Text File - CSV', 'Text File - TSV'], 'Text File - ' + d['type'].upper(), 135)
        self.e_com = self.entry(d['comment'])
        p.pack_start(w2kui.grid_rows([('Log _file type:', self.c_type), ('_Comment:', self.e_com)], col0=75), False, False, 0)
        self.c_type.set_halign(Gtk.Align.START)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.r_max = Gtk.RadioButton.new_with_mnemonic(None, '_Maximum limit')
        self.r_lim = Gtk.RadioButton.new_with_mnemonic_from_widget(self.r_max, '_Limit of:')
        self.r_lim.set_active(bool(d['limit_kb']))
        self.r_lim.connect('toggled', self.changed)
        self.e_lim = self.entry(d['limit_kb'] or 1000, 90)
        r = Gtk.Box(spacing=6)
        for w in (self.r_lim, self.e_lim, Gtk.Label(label='KB')):
            r.pack_start(w, False, False, 0)
        b.pack_start(self.r_max, False, False, 0)
        b.pack_start(r, False, False, 0)
        p.pack_start(w2kui.groupbox('Log file size', b), False, False, 0)
        for w in (self.e_dir, self.e_file, self.c_suf, self.e_ser, self.c_type):
            w.connect('changed', self.example)
        for w in (self.c_end, self.r_lim):
            w.connect('toggled', self.example)
        # Schedule
        p = self.page('Schedule')
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        r1 = Gtk.RadioButton.new_with_mnemonic(None, '_Manually (using the shortcut menu)')
        r2 = Gtk.RadioButton.new_with_mnemonic_from_widget(r1, 'A_t:')
        r2.set_sensitive(False)
        b.pack_start(r1, False, False, 0)
        b.pack_start(r2, False, False, 0)
        p.pack_start(w2kui.groupbox('Start log', b), False, False, 0)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.r_man = Gtk.RadioButton.new_with_mnemonic(None, 'Ma_nually (using the shortcut menu)')
        self.r_aft = Gtk.RadioButton.new_with_mnemonic_from_widget(self.r_man, 'Aft_er:')
        self.r_aft.set_active(bool(d['stop_after']))
        self.r_aft.connect('toggled', self.changed)
        self.e_aft, self.c_aft = self.entry(d['stop_after'] or 1, 60), self.combo(list(perflogd.UNITS), d['stop_unit'])
        r = Gtk.Box(spacing=8)
        for w in (self.r_aft, self.e_aft, self.mnemonic('_Units:', self.c_aft), self.c_aft):
            r.pack_start(w, False, False, 0)
        b.pack_start(self.r_man, False, False, 0)
        b.pack_start(r, False, False, 0)
        b.pack_start(w2kui.label('The log also stops when the log file is full, if the Log Files tab sets a limit. It goes on when you log off and when the computer starts again.',
                                 wrap=True), False, False, 4)
        p.pack_start(w2kui.groupbox('Stop log', b), False, False, 0)
        self.example()

    def browse(self):
        c = Gtk.FileChooserDialog(title='Browse For Folder', transient_for=self, action=Gtk.FileChooserAction.SELECT_FOLDER)
        c.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.OK)
        if c.run() == Gtk.ResponseType.OK:
            self.e_dir.set_text(shown(c.get_filename()))
        c.destroy()

    def draft(self):
        ser = self.e_ser.get_text().strip()
        lim = self.e_lim.get_text().strip()
        return dict(self.d, folder=real(self.e_dir.get_text()), file=self.e_file.get_text().strip(),
                    suffix=self.c_suf.get_active_text() if self.c_end.get_active() else '', serial=int(ser) if ser.isdigit() else 1,
                    type=self.c_type.get_active_text()[-3:].lower(), comment=self.e_com.get_text(),
                    limit_kb=(int(lim) if lim.isdigit() else -1) if self.r_lim.get_active() else 0)

    def example(self, *_):
        for w, on in ((self.c_suf, self.c_end.get_active()), (self.e_ser, self.c_end.get_active() and self.c_suf.get_active_text() == 'nnnnnn'),
                      (self.e_lim, self.r_lim.get_active())):
            w.set_sensitive(on)
        t = shown(perflogd.logfile(self.draft()))
        self.e_ex.set_text(t)
        self.e_cur.set_text(t)

    def _commit(self):
        n = self.draft()
        if not n['folder']:
            return self.fail('You must enter a folder path for log files.', 1, self.e_dir)
        if not n['file'] or '/' in n['file'] or '\\' in n['file']:
            return self.fail('You must enter a log file name.', 1, self.e_file)
        if n['limit_kb'] < 0 or (self.r_lim.get_active() and not 1 <= n['limit_kb'] <= 2097151):
            return self.fail('Please enter an integer between 1 and 2097151.', 1, self.e_lim)
        t = self.e_aft.get_text().strip()
        if self.r_aft.get_active() and (not t.isdigit() or not 1 <= int(t) <= 100000):
            return self.fail('Please enter an integer between 1 and 100000.', 2, self.e_aft)
        if not self.common():
            return False
        if not os.path.isdir(n['folder']):
            if n['folder'] != perflogd.FOLDER and w2kui.msgbox(
                    self, "Folder '%s', specified for the log folder, was not found or cannot be accessed.\nWould you like to create it now?"
                    % self.e_dir.get_text(), self.d['name'], 'warning', ('_Yes', '_No')) != 0:
                return False
            try:
                os.makedirs(n['folder'], exist_ok=True)
            except OSError:
                return self.fail("Folder '%s' cannot be created. Select or create another log file folder." % self.e_dir.get_text(), 1, self.e_dir)
        if not os.access(n['folder'], os.W_OK):
            return self.fail("Folder '%s' cannot be written. Select or create another log file folder." % self.e_dir.get_text(), 1, self.e_dir)
        for k in ('folder', 'file', 'suffix', 'serial', 'type', 'comment', 'limit_kb'):
            self.d[k] = n[k]
        self.d['stop_after'] = int(t) if self.r_aft.get_active() else 0
        self.d['stop_unit'] = self.c_aft.get_active_text()
        return self.store()


class AlertProperties(_Sheet):
    def build(self):
        d, p = self.d, self.page('General')
        p.pack_start(w2kui.label('This alert scan begins when it is started manually.'), False, False, 0)
        self.e_com = self.entry(d['comment'])
        p.pack_start(self.mnemonic('Co_mment:', self.e_com), False, False, 0)
        p.pack_start(self.e_com, False, False, 0)
        self.c_over = self.combo(['Over', 'Under'], 'Over', 100)
        self.e_lim = self.entry('', 75)
        self.loading = True
        row = self.counters(p, 80)
        r = Gtk.Box(spacing=8)
        for w in (self.mnemonic('Alert _when the value is:', self.c_over), self.c_over, self.mnemonic('  _Limit:', self.e_lim), self.e_lim):
            r.pack_start(w, False, False, 0)
        p.pack_start(r, False, False, 0)
        p.pack_start(row, False, False, 0)
        self.interval(p)
        self.tv.get_selection().connect('changed', self.show_limit)
        self.c_over.connect('changed', self.keep_limit)
        self.e_lim.connect('changed', self.keep_limit)
        self.show_limit()
        # Action
        p = self.page('Action')
        p.pack_start(w2kui.label('When an alert is triggered:'), False, False, 0)
        self.a_log = self.check('_Log an entry in the application event log', d['log_event'])
        self.a_msg = self.check('Se_nd a network message to:', d['message'])
        self.e_msg = self.entry(d['message_to'] or perflogd.perfdata.computer_name(), 230)
        self.a_start = self.check('_Start performance data log:', bool(d['start_log']))
        logs = [x['name'] for x in perflogd.load_all() if x['kind'] == 'counter']
        self.c_start = self.combo(logs, d['start_log'], 230)
        self.a_run = self.check('_Run this program:', bool(d['run']))
        self.e_run = self.entry(d['run'], 270)
        b = Gtk.Box(spacing=6)
        b.pack_start(self.e_run, True, True, 0)
        b.pack_start(w2kui.button('_Browse...', self.browse), False, False, 0)
        self.a_args = self.check('_Pass the alert name, counter and measured value to the program', d['run_args'])
        for c, w in ((self.a_log, None), (self.a_msg, self.e_msg), (self.a_start, self.c_start), (self.a_run, b), (None, self.a_args)):
            if c:
                p.pack_start(c, False, False, 0)
            if w:
                w.set_margin_start(18)
                if w is not b:
                    w.set_halign(Gtk.Align.START)
                p.pack_start(w, False, False, 0)
                c = c or self.a_run
                c.connect('toggled', lambda c, w=w: w.set_sensitive(c.get_active()))
                w.set_sensitive(c.get_active())

    def browse(self):
        c = Gtk.FileChooserDialog(title='Select File To Run', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        c.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        if c.run() == Gtk.ResponseType.OK:
            self.e_run.set_text(GLib.shell_quote(c.get_filename()))
        c.destroy()

    def show_limit(self, *_):
        i = self.current()
        self.loading = True
        for w in (self.c_over, self.e_lim):
            w.set_sensitive(i is not None)
        if i is not None:
            self.c_over.set_active(0 if self.rows[i].get('over', True) else 1)
            self.e_lim.set_text('' if self.rows[i].get('new') else '%g' % self.rows[i].get('limit', 0))
        else:
            self.e_lim.set_text('')
        self.loading = False

    def keep_limit(self, *_):
        i = self.current()
        if i is None or self.loading:
            return
        r = self.rows[i]
        r['over'] = self.c_over.get_active() == 0
        try:
            r['limit'] = float(self.e_lim.get_text().replace(',', '.'))
            r.pop('new', None)
        except ValueError:
            r['new'] = True

    def _commit(self):
        for i, r in enumerate(self.rows):
            if r.get('new') or not r['limit'] >= 0:
                self.tv.get_selection().select_path(i)
                return self.fail('You must set or review the alarm limit for each alarm entry added.\nEnter a limit value greater than or '
                                 'equal to zero.', 0, self.e_lim)
        if not self.common():
            return False
        if not any(c.get_active() for c in (self.a_log, self.a_msg, self.a_start, self.a_run)):
            return self.fail('You must select some action to be taken.', 1)
        to = self.e_msg.get_text().strip().lstrip('\\').upper()
        if self.a_msg.get_active() and not to:
            return self.fail('You must enter the network name to notify.', 1, self.e_msg)
        if self.a_msg.get_active() and to not in (perflogd.perfdata.computer_name(), 'LOCALHOST', GLib.get_user_name().upper()):
            return self.fail('Messages can only be sent to this computer (%s).' % perflogd.perfdata.computer_name(), 1, self.e_msg)
        if self.a_start.get_active() and not self.c_start.get_active_text():
            return self.fail('You must select a performance log to start.', 1, self.c_start)
        if self.a_run.get_active():
            try:
                ok = GLib.find_program_in_path(GLib.shell_parse_argv(self.e_run.get_text())[1][0])
            except GLib.Error:
                ok = None
            if not ok:
                return self.fail('You must enter the name of an executable or command file.', 1, self.e_run)
        self.d.update(comment=self.e_com.get_text(), log_event=self.a_log.get_active(), message=self.a_msg.get_active(),
                      message_to=to if self.a_msg.get_active() else '', start_log=self.c_start.get_active_text() if self.a_start.get_active() else '',
                      run=self.e_run.get_text() if self.a_run.get_active() else '', run_args=self.a_args.get_active())
        return self.store()


def make_node():
    return mmc.Node('Performance Logs and Alerts', 'perflogs', help_text=HELP, children=[
        mmc.Node('Counter Logs', 'folder', children=[], view=lambda w, n: LogsView(w, n, 'counter'), help_text=HELP),
        mmc.Node('Trace Logs', 'folder', children=[], help_text=HELP, view=lambda w, n: mmc.MessageView(
            w, n, 'Trace logs record events of the Windows kernel. This computer has no such event providers, so there is '
                  'nothing to record. Counter logs and alerts work.')),
        mmc.Node('Alerts', 'folder', children=[], view=lambda w, n: LogsView(w, n, 'alert'), help_text=HELP)])
