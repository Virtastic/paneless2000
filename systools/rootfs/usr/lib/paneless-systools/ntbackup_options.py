"""Backup: Tools > Options, Advanced Backup Options, Add Excluded Files and Backup Reports, by the templates of ntbackup.exe.

Settings are kept in ~/.local/share/paneless/ntbackup/options.json (ntbackup_engine load_options) and drive the engine.
What needs tapes, Removable Storage or Remote Storage is greyed: this computer has none.
"""
import getpass
import os
import sys
import time

sys.path.append('/usr/lib/paneless/cpl2')
sys.path.append('/usr/local/lib/paneless/admintools')

from gi.repository import Gtk  # noqa: E402

import ntbackup_engine as eng  # noqa: E402
import st_common as st  # noqa: E402
import tpl  # noqa: E402
import w2kdlg  # noqa: E402
import w2kui  # noqa: E402

OK = Gtk.ResponseType.OK
TITLE = 'Backup'
TYPES = (('Normal', 'Backs up all selected files, and marks each file as backed up.'),
         ('Copy', 'Backs up all selected files, but does not mark any as backed up.'),
         ('Differential', 'Backs up selected files only if they have not been backed up, or have been changed, but does not mark any as backed up.'),
         ('Incremental', 'Backs up selected files only if they have not been backed up, or have been changed, and marks them as backed up.'),
         ('Daily', 'Backs up only files which have been changed today, but does not mark them as backed up.'))
LOGS = {'detailed': 1223, 'summary': 1224, 'none': 1225}
RESTORE = {'never': 4010, 'older': 4012, 'always': 4014}
NO_ESTIMATE = ('Turning off Selection Information computation will cause time estimates and file counts to not appear and the progress bar '
               'to not function during backup and restore operations.  Are you sure you want to skip Selection Information?')


def summary(o):
    """What the Backup page says under "Backup options:" (the words of ntbackup.exe)"""
    return '%s backup.  %s\n%s' % (o['type'], {'detailed': 'Full log.', 'summary': 'Summary log.', 'none': 'No log.'}.get(o['log'], 'Summary log.'),
                                   'Some file types excluded.')


def type_box(p, combo, text, kind):
    """The list of backup types and its description"""
    p.combo(combo, [t for t, _d in TYPES], kind)

    def show(*_):
        p.text(text, dict(TYPES).get(p.w[combo].get_active_text(), ''))
    p.w[combo].connect('changed', show)
    show()


def _page(sheet, number):
    p = w2kdlg.DlgPage('ntbackup', number)
    p.set_valign(Gtk.Align.START)
    p.set_halign(Gtk.Align.START)
    sheet.nb.append_page(p, Gtk.Label(label=p.title))
    return p


def _columns(tv, titles):
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_model(Gtk.ListStore(*[str] * len(titles), object))
    tv.set_headers_visible(True)
    for i, (t, w) in enumerate(titles):
        c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(w)
        c.set_resizable(True)
        tv.append_column(c)
    return tv.get_model()


def _type_name(mask):
    try:
        import shellns
        return shellns.EXT_NAMES.get(mask.rpartition('.')[2].lower(), '')
    except Exception:
        return ''


sys.path.append('/usr/lib/paneless-explorer')


class Options(w2kui.PropertySheet):
    def __init__(self, parent, done):
        super().__init__(parent, 'Options', width=-1)
        self.set_modal(True)
        self.o, self.done = eng.load_options(), done
        self.rules = [dict(e) for e in self.o['exclude']]
        g = self.g = _page(self, 5111)
        for cid, k in ((1176, 'estimate'), (1305, 'verify'), (1356, 'mounted')):
            g.check(cid, self.o[k])
        g.check(1022, True)
        for cid in (1022, 1306, 1358, 1359, 1360):       # tapes and Removable Storage; a backup file is always read from its own catalog
            g.sensitive(cid, False)
        g.w[1176].connect('toggled', self.no_estimate)
        r = self.r = _page(self, 5005)
        r.check(RESTORE[self.o['restore']] if self.o['restore'] in RESTORE else 4010, True)
        t = self.t = _page(self, 5002)
        type_box(t, 1350, 1349, self.o['type'])
        lg = self.lg = _page(self, 5089)
        lg.check(LOGS.get(self.o['log'], 1224), True)
        x = self.x = _page(self, 5004)
        x.w[1364].set_text_with_mnemonic('Files excluded for _user %s:' % getpass.getuser())
        every = _columns(x.w[4011], (('File Type', 160), ('Path', 160)))
        for e in eng.DEFAULT_EXCLUDES:
            d, n = os.path.split(eng.expand(e))
            every.append([n, st.win(d), None])
        for cid in (4014, 1222, 4016):                   # the same for everybody: nobody's own choice
            x.sensitive(cid, False)
        self.mine = _columns(x.w[4012], (('File Type', 160), ('Path', 160)))
        self.fill()
        x.w[4012].get_selection().connect('changed', self.state)
        x.click(4013, lambda: self.edit(None))
        x.click(1365, lambda: self.edit(self.chosen()))
        x.click(4015, self.drop)
        self.state()
        for p in (g, r, t, lg):
            p.watch(self.changed)
        self.on_apply = self.store
        self.show_all()

    def no_estimate(self, w):
        if not w.get_active() and w2kui.msgbox(self, NO_ESTIMATE, TITLE, 'warning', ('Yes', 'No'), 1) != 0:
            w.set_active(True)

    def fill(self):
        self.mine.clear()
        for e in self.rules:
            n = _type_name(e['mask'])
            path = st.win(e.get('path') or '/')
            self.mine.append(['%s (%s)' % (n, e['mask']) if n else e['mask'], path + ('' if e.get('sub', True) else '  (this folder only)'), e])

    def chosen(self):
        m, it = self.x.w[4012].get_selection().get_selected()
        return m[it][2] if it is not None else None

    def state(self, *_):
        for cid in (1365, 4015):
            self.x.sensitive(cid, self.chosen() is not None)

    def edit(self, rule):
        got = exclude(self, rule)
        if not got:
            return
        if rule is None:
            self.rules += got
        else:
            i = self.rules.index(rule)
            self.rules[i:i + 1] = got
        self.fill()
        self.changed()

    def drop(self):
        rule = self.chosen()
        if rule is not None:
            self.rules.remove(rule)
            self.fill()
            self.changed()

    def store(self):
        o = self.o
        for cid, k in ((1176, 'estimate'), (1305, 'verify'), (1356, 'mounted')):
            o[k] = self.g.check(cid)
        o['restore'] = next((k for k, c in RESTORE.items() if self.r.check(c)), 'never')
        o['log'] = next((k for k, c in LOGS.items() if self.lg.check(c)), 'summary')
        o['type'] = self.t.w[1350].get_active_text() or 'Normal'
        o['exclude'] = self.rules
        try:
            eng.save_options(o)
        except OSError as e:
            w2kui.msgbox(self, 'The options could not be saved.\n\n%s' % e.strerror, TITLE, 'error')
            return False
        self.done()
        return True


def exclude(parent, rule):
    """Add Excluded Files: a list of rules, or None"""
    d = tpl.dlg(parent, 'ntbackup', 5006)
    p = d.page
    m = _columns(p.w[4019], (('Extension', 70), ('File Type', 185)))
    try:
        import shellns
        for e, n in sorted(shellns.EXT_NAMES.items()):
            m.append(['.' + e, n, None])
    except Exception:
        pass
    p.w[4019].get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
    p.w[4019].get_selection().unselect_all()
    p.check(1363, True)
    p.text(1014, st.win(rule['path']) if rule else st.win('/'))
    if rule:
        p.text(4018, rule['mask'])
        p.check(1363, rule.get('sub', True))

    def browse():
        c = Gtk.FileChooserDialog(title='Exclude Path', transient_for=d, action=Gtk.FileChooserAction.SELECT_FOLDER)
        c.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', OK)
        c.set_current_folder(st.unix(p.text(1014)) or st.HOME)
        if c.run() == OK:
            p.text(1014, st.win(c.get_filename()))
        c.destroy()
    p.click(1222, browse)
    d.show_all()
    out = None
    while d.run() == OK:
        model, rows = p.w[4019].get_selection().get_selected_rows()
        masks = ['*' + model[r][0] for r in rows]
        own = p.text(4018).strip()
        if own:
            masks.append('*' + own if own.startswith('.') and '*' not in own else own)
        path = st.unix(p.text(1014).strip())
        if not masks:
            w2kui.msgbox(d, 'You must specify a registered type or filename to exclude.', TITLE, 'warning')
        elif not path.startswith('/'):
            w2kui.msgbox(d, 'The path must include a drive or share name.', TITLE, 'warning')
        else:
            path = '/' if path == '/' else path.rstrip('/')
            out = [{'mask': k, 'path': path, 'sub': p.check(1363)} for k in masks]
            break
    d.destroy()
    return out


def advanced(parent, o):
    """Advanced Backup Options of one job: changes o"""
    d = tpl.dlg(parent, 'ntbackup', 5114)
    p = d.page
    for cid in (1268, 1202, 1383):                       # Remote Storage, tape drives, protected files (they come with the system)
        p.sensitive(cid, False)
    p.check(4001, o['verify'])
    type_box(p, 1284, 1348, o['type'])
    d.show_all()
    if d.run() == OK:
        o['verify'], o['type'] = p.check(4001), p.w[1284].get_active_text() or o['type']
    d.destroy()


def reports(parent):
    """Backup Reports: the last ten logs"""
    d = tpl.dlg(parent, 'ntbackup', 5135)
    p = d.page
    folder = eng.data_dir()
    logs = sorted((os.path.join(folder, f) for f in os.listdir(folder) if f.startswith('backup') and f.endswith('.log')),
                  key=os.path.getmtime, reverse=True)
    tv = p.w[1303]
    m = tv.get_model()
    for f in logs:
        t = time.localtime(os.path.getmtime(f))
        name = 'Interactive'
        try:
            with open(f, encoding='utf-8') as fh:
                for ln in fh:
                    if ln.startswith(('Backup description:', 'Backup Identification Label:')):
                        name = ln.split('"')[1]
                        break
        except (OSError, IndexError):
            pass
        when = '%d/%d/%d %d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12, t.tm_min, 'AM' if t.tm_hour < 12 else 'PM')
        m.append(['', '%s   %s' % (when, name), f])
    for cid in (1302, 3):
        p.sensitive(cid, bool(logs))
    if logs:
        tv.set_cursor(Gtk.TreePath(0))

    def chosen():
        mm, it = tv.get_selection().get_selected()
        return mm[it][2] if it is not None else None

    def view(*_):
        if chosen():
            st.open_text(chosen())

    def out():
        if chosen():
            import mmcprint
            with open(chosen(), encoding='utf-8') as fh:
                text = fh.read()
            mmcprint.print_text(d, os.path.basename(chosen()), lambda: text)
    if logs:
        p.click(1302, view)
        p.click(3, out)
        tv.connect('row-activated', view)
    d.show_all()
    d.run()
    d.destroy()
