"""Folder Options > Offline Files: cscui.dll's own page (dialog 1315), Advanced Settings (1323), Add and Edit Custom Action (1324, 1325).
The settings belong to usr/lib/paneless/offline (store.py); they are read from its file and written by its program (org.paneless.OfflineFiles)."""
import importlib.util
import json
import os
import re
import sys
if '/usr/lib/paneless/cpl2' not in sys.path:
    sys.path.append('/usr/lib/paneless/cpl2')
from gi.repository import Gio, GLib, Gtk
import cplbase
import paneless_policy
import w2kdlg
from cplbase import message
from checklist import Words, plain_list
from w2kdlg import S

NAME, PATH = 'org.paneless.OfflineFiles', '/org/paneless/OfflineFiles'
_spec = importlib.util.spec_from_file_location('paneless_offline_store', '/usr/lib/paneless/offline/store.py')
store = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(store)


def call(method, args=None, wait=False):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    if wait:
        return bus.call_sync(NAME, PATH, NAME, method, args, None, 0, 15000, None).unpack()
    bus.call(NAME, PATH, NAME, method, args, None, 0, 15000, None, None)


def settings():
    d = json.loads(json.dumps(store.DEFAULT))
    try:
        with open(os.path.join(store.HOME, 'settings.json'), encoding='utf-8') as f:
            d.update({k: v for k, v in json.load(f).items() if k in d and isinstance(v, type(d[k]))})
    except (OSError, ValueError, AttributeError):
        pass
    for key, name in Page.POLICY:                                   # Group Policy goes before the user's own choice, as in store.py
        v = paneless_policy.value(name)
        if v is not None:
            d[key] = bool(v) == (name != 'NoReminders')
    return d


def disk():
    """size of the disk the copies are on"""
    p = store.HOME
    while not os.path.isdir(p):
        p = os.path.dirname(p)
    v = os.statvfs(p)
    return v.f_blocks * v.f_frsize


def size(n):
    """1.86 GB, 953 MB: three digits, as the shell writes sizes"""
    for unit in ('bytes', 'KB', 'MB', 'GB', 'TB'):
        if n < 1000 or unit == 'TB':
            break
        n /= 1024
    return '%d %s' % (n, unit) if unit == 'bytes' or n >= 100 else ('%.1f %s' if n >= 10 else '%.2f %s') % (n, unit)


class Page:
    REST = (2153, 2155, 2160, 2157, 2159, 2161, 2188, 2098, 2096, 2097, 2101, 2102, 2121)

    POLICY = (('at_logoff', 'SyncAtLogoff'), ('reminders', 'NoReminders'), ('never_offline', 'GoOfflineAction'))

    def __init__(self, sheet):
        self.sheet, self.was, self.fixed = sheet, settings(), set()
        self.more = {k: self.was[k] for k in ('never_offline', 'computers')}
        p = self.page = w2kdlg.DlgPage('cscui', '1315')
        p.get_style_context().remove_class('w2k-tahoma')           # the whole sheet is in MS Sans Serif (folderoptions.py)
        p.get_style_context().add_class('w2k-mssans')
        p.font_class = 'w2k-mssans'
        p.icon(2141, 'cscui-1200-32')
        c = self.was
        p.check(2033, c['enabled']); p.check(2153, c['at_logoff']); p.check(2155, c['reminders']); p.check(2188, c['shortcut'])
        p.text(2157, str(c['minutes']))
        p.w[2157].set_max_length(4)
        p.w[2157].connect('insert-text', lambda w, t, n, _p: None if t.isdigit() else w.stop_emission_by_name('insert-text'))
        p.updown(2159, 2157, 1, 9999)
        tb, self.total = p.w[2096], disk()
        tb.set_range(0, 100); tb.set_increments(1, 10); tb.set_value(c['percent'])
        tb.connect('value-changed', self.amount)
        self.amount()
        p.w[2033].connect('toggled', self.look)
        p.w[2155].connect('toggled', self.look)
        p.click(2101, self.delete)
        p.click(2102, lambda: call('Show', GLib.Variant('(s)', ('files',))))
        p.click(2121, self.advanced)
        self.look()
        locked = paneless_policy.on('NoConfigCache')                  # gpedit.msc, Offline Files
        for i, name in [(i, 'NoConfigCache') for i in (2033, *self.REST)] + [(2153, 'SyncAtLogoff')] + [(i, 'NoReminders') for i in (2155, 2160, 2157, 2159, 2161)]:
            if locked or name != 'NoConfigCache' and paneless_policy.set_(name):
                self.fixed.add(i)
        if paneless_policy.on('NoCacheViewer'):
            self.fixed.add(2102)
        self.look()
        p.watch(sheet.changed)
        tb.connect('value-changed', lambda *_: sheet.changed())

    def amount(self, *_):
        v = int(self.page.w[2096].get_value())
        self.page.text(2097, S('cscui', 167, '%1 (%2%% of drive)').replace('%1', size(self.total * v // 100)).replace('%2', str(v)).replace('%%', '%'))

    def look(self, *_):
        p = self.page
        on = p.check(2033)
        p.sensitive(2033, 2033 not in self.fixed)
        for i in self.REST:
            p.sensitive(i, on and i not in self.fixed)
        for i in (2160, 2157, 2159, 2161):
            p.sensitive(i, on and p.check(2155) and i not in self.fixed)

    def values(self):
        p = self.page
        new = dict(self.more, enabled=p.check(2033), at_logoff=p.check(2153), reminders=p.check(2155), shortcut=p.check(2188),
                   minutes=min(9999, max(1, int(p.text(2157) or 0))), percent=int(p.w[2096].get_value()))
        return {k: v for k, v in new.items() if k not in {n for n, name in self.POLICY if paneless_policy.set_(name)}}

    def save(self):
        new = self.values()
        if all(self.was[k] == v for k, v in new.items()):
            return
        try:
            call('Settings', GLib.Variant('(s)', (json.dumps(new),)), True)
            self.was = settings()
        except GLib.Error as e:
            message(self.sheet, S('cscui', 4183 if new['enabled'] else 4182, 'Offline Files cannot be changed.') + '\n\n' + Gio.dbus_error_get_remote_error(e).rsplit('.', 1)[-1],
                    Gtk.MessageType.ERROR, S('cscui', 45, 'Offline Files'))

    def delete(self):
        w, xid = self.sheet.get_window(), 0
        try:
            xid = w.get_xid()
        except AttributeError:
            pass
        call('Show', GLib.Variant('(s)', ('delete:%d' % xid,)))

    # ------------------------------------------------------------ Advanced
    def advanced(self):
        d = w2kdlg.dialog(self.sheet, 'cscui', '1323')
        p = d.page
        p.icon(2141, 'cscui-1200-32')
        never, computers = self.more['never_offline'], dict(self.more['computers'])
        p.check(2109 if never else 2108, True)
        tv = p.w[2110]
        for c in tv.get_columns():
            tv.remove_column(c)
        model = Gtk.ListStore(str, str)
        tv.set_model(model)
        tv.set_headers_visible(True)
        for i, t, w in ((0, S('cscui', 54, 'Computer'), 140), (1, S('cscui', 203, 'Behavior'), 140)):
            col = Gtk.TreeViewColumn(t, Words(True, False, row=14, bar=i == 0), text=i)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(w)
            col.set_resizable(True)
            tv.append_column(col)
        plain_list(tv)

        def fill(pick=None):
            model.clear()
            for k in sorted(computers):
                it = model.append([k, S('cscui', 205 if computers[k] else 204)])
                if k == pick:
                    tv.get_selection().select_iter(it)
            look()

        def look(*_):
            m, it = tv.get_selection().get_selected()
            p.sensitive(2103, it is not None)
            p.sensitive(2105, it is not None)

        def edit(*_):
            m, it = tv.get_selection().get_selected()
            if it is not None and self.action(d, computers, m[it][0]):
                fill(m[it][0])

        def add():
            k = self.action(d, computers)
            if k:
                fill(k)

        def remove():
            m, it = tv.get_selection().get_selected()
            computers.pop(m[it][0], None)
            fill()
        tv.get_selection().connect('changed', look)
        tv.connect('row-activated', edit)
        tv.connect('key-press-event', lambda _w, ev: ev.keyval == 0xffff and tv.get_selection().get_selected()[1] is not None and (remove() or True))
        p.click(2104, add)
        p.click(2103, edit)
        p.click(2105, remove)
        fill()
        d.show_all()
        for i in (2108, 2109):
            p.sensitive(i, not paneless_policy.set_('GoOfflineAction'))
        p.w[2109 if never else 2108].grab_focus()
        if d.run() == Gtk.ResponseType.OK:
            more = {'never_offline': p.check(2109), 'computers': computers}
            if more != self.more:
                self.more = more
                self.sheet.changed()
        d.destroy()

    def action(self, parent, computers, name=None):
        """Add, or Edit when a name is given; the name, or None"""
        d = w2kdlg.dialog(parent, 'cscui', '1325' if name else '1324')
        p = d.page
        p.icon(2141, 'cscui-1200-32')
        p.check(2109 if computers.get(name) else 2108, True)
        if name:
            p.text(2112, name)
        else:
            p.click(2132, lambda: self.browse(d, p.w[2111]))
            p.w[2111].set_activates_default(True)
            p.w[2111].connect('changed', lambda w: p.sensitive(1, bool(w.get_text().strip())))
            p.sensitive(1, False)
        d.show_all()
        p.w[(2109 if p.check(2109) else 2108) if name else 2111].grab_focus()
        out = None
        while d.run() == Gtk.ResponseType.OK:
            t = name or p.text(2111).strip()
            k = t.strip('\\').lower()
            if not re.fullmatch(r'[^\s\\/:*?"<>|]{1,255}', k):
                message(d, S('cscui', 189).replace('%1', t).replace('\\\\\\\\', '\\\\'), Gtk.MessageType.WARNING, S('cscui', 45, 'Offline Files'))
                continue
            if not name and k in computers and not self.sheet.yesno(S('cscui', 45, 'Offline Files'), S('cscui', 209).replace('%1', k)):
                continue
            computers[k] = p.check(2109)
            out = k
            break
        d.destroy()
        return out

    def browse(self, d, entry):
        import netdrive
        u = netdrive.browse(d, S('cscui', 188, 'Select a computer'))
        m = re.match(r'^smb://(?:[^/@]*@)?([^/:]+)', u or '')
        if m:
            entry.set_text(re.sub(r'(?i)\.local$', '', m[1]))
