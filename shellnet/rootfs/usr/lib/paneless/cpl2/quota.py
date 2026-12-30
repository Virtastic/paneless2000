"""Disk quotas (dskquoui.dll): the Quota page of a drive's Properties and the Quota Entries window.

  paneless-cpl2 quotaentries FOLDER                the entries of the drive that is mounted there

Behind it: the Linux kernel's quotas on ext4, kept by the service paneless-quota (/usr/local/libexec/paneless-quota-helper; diskquota.py).  Every change
asks for an administrator's password; reading is for administrators and asks for nothing."""
import csv
import io
import json
import os
import re
import subprocess
import sys
import threading

from cplbase import Gtk, Gdk, GLib, Pango, cpl, dry_spawn, message, sunken, surface
import w2kdlg
from paneless_menu import popup_at
from printqueue import StatusBar
from w2kdlg import DlgPage, S, add_page, fit_sheet

if '/usr/lib/paneless' not in sys.path:
    sys.path.append('/usr/lib/paneless')
import diskquota as Q  # noqa: E402

HELPER = '/usr/local/libexec/paneless-quota-helper'
E, W, I = Gtk.MessageType.ERROR, Gtk.MessageType.WARNING, Gtk.MessageType.INFO
T = lambda n, d='': S('dskquoui', n, d).replace('\\n', '\n')
UNITS = [T(14473 + k, u) for k, u in enumerate(('KB', 'MB', 'GB', 'TB', 'PB', 'EB'))]
NOLIMIT = T(14479, 'No Limit')
MOST = 1 << 60


def installed():
    return os.path.exists('/usr/sbin/quotaon') and os.path.exists(HELPER)


def possible(info):
    """only ext4 keeps quotas here in the way of Windows: for each user, on the whole drive, without a change to the disk's format"""
    return info['fstype'] == 'ext4' and info['device'].startswith('/dev/') and installed()


def text(n):
    """bytes as "999 XB" """
    if n < 1024:
        return '%d bytes' % n if n else '0 bytes'
    k = 0
    n /= 1024
    while n >= 1000 and k < len(UNITS) - 1:
        n, k = n / 1024, k + 1
    return ('%.2f' % n).rstrip('0').rstrip('.') + ' ' + UNITS[k]


class Amount:
    """an edit field and its units"""

    def __init__(self, page, edit, unit, changed):
        self.e, self.u = page.w[edit], page.w[unit]
        self.outer = page.outer[edit], page.outer[unit]
        self.value, self.busy = 0, False
        page.combo(unit, UNITS)
        self.e.set_max_length(9)
        self.changed = changed
        self.e.connect('changed', self.typed)
        self.u.connect('changed', lambda *_: self.busy or changed())

    def typed(self, e):
        if self.busy:
            return
        good = re.sub(r'[^0-9.,]', '', e.get_text())
        if good != e.get_text():                             # only digits and the decimal point
            at = e.get_position()
            self.busy = True
            e.set_text(good)
            self.busy = False
            e.set_position(max(0, at - 1))
            Gdk.beep()
        self.changed()

    def set(self, n):
        """bytes; 0 = no limit"""
        self.busy = True
        for w in self.outer:
            w.set_sensitive(bool(n))
        a, u = (text(n).split() if n else (NOLIMIT, UNITS[0]))
        self.e.set_text(a)
        self.u.set_active(UNITS.index(u) if u in UNITS else 0) if n else self.u.set_active(-1)
        self.busy = False

    def mixed(self):
        self.busy = True
        self.e.set_text('')
        self.u.set_active(-1)
        self.busy = False

    def get(self):
        """bytes, or None when that is no amount"""
        try:
            n = float(self.e.get_text().replace(',', '.'))
        except ValueError:
            return None
        n = int(n * 1024 ** (self.u.get_active() + 1))
        return n if self.u.get_active() >= 0 and 1024 <= n <= MOST else None


class Levels:
    """"Do not limit disk usage" / "Limit disk space to" with the warning level: the same on three windows"""

    def __init__(self, page, none, limit, edit, unit, wedit, wunit, changed):
        self.page, self.none, self.lim = page, page.w[none], page.w[limit]
        self.a, self.b = Amount(page, edit, unit, changed), Amount(page, wedit, wunit, changed)
        self.label = page.outer.get(1017)

        def switched(w):
            if w.get_active() and not self.busy:
                on = w is self.lim
                self.a.set(self.keep[0] or 1024 if on else 0)
                self.b.set(self.keep[1] or 1024 if on else 0)
                changed()
        self.busy, self.keep = False, (0, 0)
        self.none.connect('toggled', switched)
        self.lim.connect('toggled', switched)

    def set(self, limit, warn):
        self.busy = True
        self.keep = (limit, warn)
        (self.lim if limit else self.none).set_active(True)
        self.a.set(limit)
        self.b.set(warn if limit else 0)
        self.busy = False

    def mixed(self):
        """several entries that differ: nothing is chosen, and nothing changes until something is"""
        self.busy = True
        self.a.mixed(); self.b.mixed()
        self.busy = False

    def get(self, win):
        """(limit, warning level), or None when a field is wrong or the user wants to look again"""
        if not self.lim.get_active():
            return 0, 0
        lim, warn = self.a.get(), self.b.get()
        if lim is None or warn is None:
            message(win, 'Type a number from 1 KB to %s.' % text(MOST), W, T(40531, 'Disk Quota'))
            (self.a if lim is None else self.b).e.grab_focus()
            return None
        if warn > lim:
            if ask(win, T(40634).replace('%1', text(warn)).replace('%2', text(lim)).replace('%3', text(lim)), 'YES_NO') != Gtk.ResponseType.YES:
                self.b.e.grab_focus()
                return None
            self.b.set(lim)
            warn = lim
        return lim, warn


def ask(win, words, kind, icon=W):
    from paneless_words import plain
    d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=icon, text=plain(words))
    d.set_title(T(40531, 'Disk Quota'))
    a, b = (('_No', Gtk.ResponseType.NO), ('_Yes', Gtk.ResponseType.YES)) if kind == 'YES_NO' else (('Cancel', Gtk.ResponseType.CANCEL), ('OK', Gtk.ResponseType.OK))
    d.add_button(*a)
    d.add_button(*b)
    d.set_default_response(b[1])
    r = d.run()
    d.destroy()
    return r


def change(win, request):
    """True: done.  A closed password question says nothing"""
    got, loop = [], GLib.MainLoop()

    def work():
        try:
            p = subprocess.run(['pkexec', HELPER], input=json.dumps(request), capture_output=True, text=True)
            got.extend((p.returncode, p.stderr.strip()))
        except OSError as e:
            got.extend((1, e.strerror))
        GLib.idle_add(loop.quit)
    win.set_sensitive(False)
    threading.Thread(target=work, daemon=True).start()
    loop.run()
    win.set_sensitive(True)
    if got[0] in (0, 126, 127):
        return got[0] == 0
    cpl.log('quota: ' + got[1]) if hasattr(cpl, 'log') else None
    message(win, got[1] if got[0] in (3, 5, 6, 7, 8) else T(40570, 'The new settings could not be saved.'), E, T(40531, 'Disk Quota'))
    return False


class QuotaPage(DlgPage):
    """dialog 107"""

    def __init__(self, sheet, info, changed):
        super().__init__('dskquoui', '107', custom={1045: lambda _c: Gtk.Image()})
        self.sheet, self.info, self.mount, self.changed_cb, self.frame = sheet, info, info['mountpoint'], changed, 0
        self.loading, self.was = True, {'on': False}
        self.levels = Levels(self, 1006, 1007, 1008, 1037, 1009, 1038, self.changed)
        for i in (1002, 1005, 1088, 1089):
            self.w[i].connect('toggled', lambda *_: self.changed())
        self.w[1002].connect('toggled', lambda *_: self.grey())
        self.click(1012, lambda: dry_spawn(['paneless-cpl2', 'quotaentries', self.mount]))
        self.levels.set(0, 0)
        self.ok = possible(info)
        self.show_state()
        if self.ok:
            self.timer = GLib.timeout_add(500, self.tick)
            self.connect('destroy', lambda *_: GLib.source_remove(self.timer))
        else:
            why = 'Quotas are available on local disks that this version of Windows 2000 has formatted as EXT4 itself.' if installed() else \
                'The files for disk quotas are missing on this computer.'
            for i in (1002, 1012):
                self.sensitive(i, False)
                self.w[i].set_tooltip_text(why)
        self.loading = False

    def changed(self):
        if not self.loading:
            self.changed_cb()

    def ask_state(self):
        if not os.path.isdir(Q.DIR):
            return {'on': False}
        try:
            return Q.ask('all', mount=self.mount)
        except (OSError, ValueError):
            return {'on': False}

    def show_state(self):
        s = self.was = self.ask_state()
        on = s.get('on', False)
        self.check(1002, on)
        self.check(1005, on and s['deny'])
        self.check(1088, on and s['log_limit'])
        self.check(1089, on and s['log_warn'])
        self.levels.set(s['limit'] if on else 0, s['warn'] if on else 0)
        self.light(s)
        self.grey()

    def light(self, s, busy=False):
        self.frame += 1
        if busy or s.get('rebuilding'):
            n, t = 1 + self.frame % 2, T(40530, 'Rebuilding disk quota information')
        elif s.get('error'):
            n, t = 2, T(40526, 'State of quota system is unknown')
        elif s.get('on') and s.get('active'):
            n, t = 4, T(40528, 'Disk quota system is active')
        elif s.get('on'):
            n, t = 2, T(40526, 'State of quota system is unknown')
        else:
            n, t = 3, T(40527, 'Disk quotas are disabled')
        self.icon(1045, 'dskquoui-light%d-32' % n)
        self.text(1001, t)

    def tick(self):
        if getattr(self, 'working', False):
            self.light(self.was, True)
        return True

    def grey(self):
        on = self.check(1002)
        for i in (1005, 1006, 1007, 1088, 1089, 1090, 1091, 1017):
            self.sensitive(i, on)
        lim = on and self.check(1007)
        for i in (1008, 1037, 1009, 1038):
            self.sensitive(i, lim)
        self.sensitive(1012, self.ok and self.was.get('on', False))

    def apply(self):
        on, s = self.check(1002), self.was
        if not self.ok or not on and not s.get('on'):
            return True
        lv = self.levels.get(self.sheet) if on else (0, 0)
        if lv is None:
            return False
        new = {'on': on, 'deny': self.check(1005), 'limit': lv[0], 'warn': lv[1], 'log_limit': self.check(1088), 'log_warn': self.check(1089)}
        if all(s.get(k) == v for k, v in new.items()):
            return True
        if on != s.get('on', False) and ask(self.sheet, T(40565) if on else T(40564), 'OK_CANCEL') != Gtk.ResponseType.OK:
            return False
        self.working = on and not s.get('on')
        done = change(self.sheet, dict(new, do='settings', mount=self.mount))
        self.working = False
        if done:
            self.loading = True
            self.show_state()
            self.loading = False
        return done


# ------------------------------------------------------------------------------------------ Quota Entries
def who(uid, name):
    """(name, logon name, folder)"""
    import pwd
    pc = os.uname().nodename.split('.')[0].upper()
    if uid == 0:
        return '', 'BUILTIN\\Administrators', ''
    try:
        p = pwd.getpwuid(uid)
        return p.pw_gecos.split(',')[0], '%s\\%s' % (pc, p.pw_name), pc
    except KeyError:
        return T(40561, '[Account Deleted]'), '%s\\%s' % (pc, name) if name else str(uid), ''


class Row:
    def __init__(self, e):
        self.uid, self.used, self.limit, self.warn, self.account = e['uid'], e['used'], e['limit'], e['warn'], e['name']
        self.name, self.logon, self.folder = who(self.uid, self.account)
        self.state = 2 if self.limit and self.used > self.limit * .9999 else 1 if self.warn and self.used > self.warn else 0
        self.percent = self.used * 100 // self.limit if self.limit else None

    def cells(self):
        return [(T(40523, 'OK'), T(40524, 'Warning'), T(40525, 'Above Limit'))[self.state], self.folder, self.name, self.logon, text(self.used),
                text(self.limit) if self.limit else NOLIMIT, text(self.warn) if self.warn else NOLIMIT,
                '%d%%' % self.percent if self.percent is not None else T(40562, 'N/A')]

    def shown(self):
        return '%s (%s)' % (self.name, self.logon) if self.name else self.logon


COLS = ((40534, 'Status', 90, 'state'), (40532, 'In Folder', 90, 'folder'), (40533, 'Name', 110, 'name'), (40630, 'Logon Name', 130, 'logon'),
        (40535, 'Amount Used', 80, 'used'), (40537, 'Quota Limit', 80, 'limit'), (40538, 'Warning Level', 85, 'warn'), (40536, 'Percent Used', 80, 'percent'))


class Entries(Gtk.Window):
    def __init__(self, mount='/', *_):
        super().__init__()
        self.mount, self.undo_list, self.rows, self.on, self.last = os.path.realpath(mount), None, [], True, ''
        import driveprops
        self.info = i = driveprops.drive_info(self.mount)
        self.drive = '%s (%s:)' % (i['name'], i['letter']) if i['letter'] else i['name']
        self.set_title(T(40556, 'Quota Entries for %1').replace('%1', self.drive))
        try:
            from cplbase import pixbuf
            self.set_icon_list([p for p in (pixbuf('dskquoui-117-%d' % n, 'ico', 1) for n in (16, 32)) if p])
        except (TypeError, GLib.Error):
            pass
        self.set_default_size(720, 360)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', self.key)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        self.bar = StatusBar()
        v.pack_start(self.menus(), False, False, 0)
        self.tools = self.toolbar()
        v.pack_start(self.tools, False, False, 0)
        self.store = Gtk.ListStore(object, object, *([str] * len(COLS)))
        tv = self.tv = Gtk.TreeView(model=self.store, enable_search=False, rubber_banding=True)
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        tv.get_selection().connect('changed', lambda *_: self.state())
        self.pics = [surface('dskquoui-132-16', 'ico'), Gtk.IconTheme.get_default().load_surface('dialog-warning', 16, cpl.scale() if hasattr(cpl, 'scale') else
                                                                                                  self.get_scale_factor(), None, 0), surface('dskquoui-134-16', 'ico')]
        for k, (sid, t, width, field) in enumerate(COLS):
            c = Gtk.TreeViewColumn(T(sid, t))
            if k == 0:
                r = Gtk.CellRendererPixbuf(ypad=0)
                c.pack_start(r, False)
                c.set_cell_data_func(r, lambda _c, r, m, it, _d: r.set_property('surface', m[it][1]))
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=1)
            c.pack_start(r, True)
            c.add_attribute(r, 'text', k + 2)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(width)
            c.set_resizable(True)
            c.set_sort_column_id(k + 2)
            self.store.set_sort_func(k + 2, self.compare, field)
            tv.append_column(c)
        self.store.connect('sort-column-changed', lambda *_: [c.set_sort_indicator(False) for c in tv.get_columns()])
        tv.connect('row-activated', lambda *_: self.properties())
        tv.connect('button-press-event', self.button)
        tv.connect('popup-menu', lambda *_: self.popup(None) or True)
        v.pack_start(sunken(tv), True, True, 0)
        v.pack_end(self.bar, False, False, 0)
        tv.get_column(1).set_visible(self.mi_folder.get_active())
        self.show_all()
        tv.grab_focus()
        self.store.set_sort_column_id(5, Gtk.SortType.ASCENDING)
        self.refresh()

    # ---- menus and toolbar
    def item(self, menu, label, cb, sid, key=None, check=None):
        mi = Gtk.MenuItem.new_with_mnemonic(label) if check is None else Gtk.CheckMenuItem.new_with_mnemonic(label)
        if check is not None:
            mi.set_active(check)
        if key:
            mi.get_child().set_accel(ord(key), Gdk.ModifierType.CONTROL_MASK)
        mi.connect('activate', lambda _w: cb())
        mi.connect('select', lambda _w: self.bar.put(help=T(sid)))
        mi.connect('deselect', lambda _w: self.bar.put(help=''))
        menu.append(mi)
        return mi

    def menus(self):
        mb, sep = Gtk.MenuBar(), lambda m: m.append(Gtk.SeparatorMenuItem())
        q, e, w, h, a = (Gtk.Menu() for _ in range(5))
        self.mi_new = self.item(q, '_New Quota Entry...', self.new, 40001)
        sep(q)
        self.mi_import = self.item(q, '_Import...', self.take_in, 40044)
        self.mi_export = self.item(q, '_Export...', self.export, 40045)
        sep(q)
        self.mi_delete = self.item(q, '_Delete Quota Entry...', self.delete, 40026)
        self.mi_prop = self.item(q, 'P_roperties', self.properties, 40016)
        sep(q)
        self.item(q, '_Close', self.destroy, 40017)
        self.mi_undo = self.item(e, '_Undo', self.undo, 40040, 'z')
        sep(e)
        self.mi_copy = self.item(e, '_Copy', self.copy, 40041, 'c')
        sep(e)
        self.item(e, '_Find...', self.find, 40042, 'f')
        sep(e)
        self.item(e, 'Select _All', lambda: self.tv.get_selection().select_all(), 40020, 'a')
        self.item(e, '_Invert Selection', self.invert, 40021)
        self.mi_tools = self.item(w, '_Toolbar', lambda: self.tools.set_visible(self.mi_tools.get_active()), 40003, check=True)
        self.mi_bar = self.item(w, 'Status _Bar', lambda: self.bar.set_visible(self.mi_bar.get_active()), 40004, check=True)
        self.mi_folder = self.item(w, 'Containing _Folder', lambda: self.tv.get_column(1).set_visible(self.mi_folder.get_active()), 40025, check=False)
        sep(w)
        arr = Gtk.MenuItem.new_with_mnemonic('_Arrange Items')
        arr.set_submenu(a)
        w.append(arr)
        for t, col, sid in (('by _Folder', 3, 40035), ('by User _Name', 4, 40010), ('by _Logon Name', 5, 40632), ('by _Status', 2, 40036), ('by _Amount Used', 6, 40011),
                            ('by _Quota Limit', 7, 40012), ('by _Warning Level', 8, 40013), ('by _Percent Used', 9, 40014)):
            self.item(a, t, lambda col=col: self.store.set_sort_column_id(col, Gtk.SortType.ASCENDING), sid)
        sep(w)
        self.item(w, '_Refresh', self.refresh, 40015).get_child().set_accel(Gdk.KEY_F5, 0)
        self.item(h, '_Help Topics', lambda: dry_spawn(['paneless-help']), 40018)
        sep(h)
        self.item(h, '_About Windows', lambda: dry_spawn(['winver']), 40019)
        for t, m in (('_Quota', q), ('_Edit', e), ('_View', w), ('_Help', h)):
            mi = Gtk.MenuItem.new_with_mnemonic(t)
            mi.set_submenu(m)
            m.connect('show', lambda *_: self.state())
            m.connect('hide', lambda *_: self.bar.put(help=''))
            mb.append(mi)
        c = self.context = Gtk.Menu()
        self.item(c, '_Delete', self.delete, 40026)
        self.item(c, '_Export', self.export, 40045)
        sep(c)
        self.item(c, 'P_roperties', self.properties, 40016)
        c.show_all()
        return mb

    def toolbar(self):
        box = Gtk.Box()
        box.set_border_width(2)
        self.tb = {}
        for n, sid, tip, cb in (('new', 40599, 'New quota entry', self.new), ('delete', 40600, 'Delete quota entry', self.delete), ('properties', 40601, 'Properties',
                                 self.properties), ('undo', 40602, 'Undo', self.undo), ('find', 40603, 'Find quota entry', self.find)):
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE, focus_on_click=False, can_focus=False)
            on, off = (Gtk.Image.new_from_surface(surface('std-%s%s-16' % (n, x), 'ico')) for x in ('', '-off'))
            b.set_image(on)
            b.set_always_show_image(True)
            b.set_size_request(23, 22)
            b.get_style_context().add_class('paneless-toolbutton')
            b.set_tooltip_text(T(sid, tip))
            b.connect('clicked', lambda _b, cb=cb: cb())
            b.connect('notify::sensitive', lambda b, _p, on=on, off=off: b.set_image(on if b.get_sensitive() else off))
            box.pack_start(b, False, False, 0)
            self.tb[n] = b
        return box

    def state(self):
        n = self.tv.get_selection().count_selected_rows() if hasattr(self, 'tv') else 0
        for w in (self.mi_export, self.mi_delete, self.mi_prop, self.mi_copy, self.tb['delete'], self.tb['properties']):
            w.set_sensitive(bool(n) and (self.on or w in (self.mi_copy, self.mi_export)))
        for w in (self.mi_new, self.mi_import, self.tb['new']):
            w.set_sensitive(self.on)
        for w in (self.mi_undo, self.tb['undo']):
            w.set_sensitive(bool(self.undo_list) and self.on)
        t = T(40554 if self.on else 40555)
        self.bar.put(t.replace('%1!d!', str(len(self.rows))).replace('%2!d!', str(n)))

    def button(self, tv, ev):
        if ev.button != 3 or ev.type != Gdk.EventType.BUTTON_PRESS or ev.window != tv.get_bin_window():
            return False
        hit, sel = tv.get_path_at_pos(int(ev.x), int(ev.y)), tv.get_selection()
        if hit is None:
            sel.unselect_all()
            return True
        if not sel.path_is_selected(hit[0]):
            sel.unselect_all()
            sel.select_path(hit[0])
        self.popup(ev)
        return True

    def popup(self, ev):
        if self.selected():
            self.context.popup_at_pointer(ev) if ev is not None else popup_at(self.context, self.tv, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def key(self, _w, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        k = Gdk.keyval_to_lower(ev.keyval)
        do = {Gdk.KEY_F5: self.refresh, Gdk.KEY_Delete: self.delete, Gdk.KEY_F1: lambda: dry_spawn(['paneless-help'])}.get(k) if not ctrl else \
            {ord('z'): self.undo, ord('c'): self.copy, ord('f'): self.find, ord('d'): self.find, ord('a'): self.tv.get_selection().select_all}.get(k)
        if do:
            do()
        return bool(do)

    # ---- the list
    def compare(self, m, a, b, field):
        a, b = m[a][0], m[b][0]
        if a is None or b is None:
            return 0
        x, y = getattr(a, field), getattr(b, field)
        if field in ('limit', 'warn'):
            x, y = x or 1 << 62, y or 1 << 62
        elif field == 'percent':
            x, y = -1 if x is None else x, -1 if y is None else y
        elif isinstance(x, str):
            x, y = x.casefold(), y.casefold()
        return (x > y) - (x < y) or (a.uid > b.uid) - (a.uid < b.uid)

    def selected(self):
        m, paths = self.tv.get_selection().get_selected_rows()
        return [m[p][0] for p in paths]

    def refresh(self):
        try:
            s = Q.ask('all', mount=self.mount) if os.path.isdir(Q.DIR) else {'on': False}
        except (OSError, ValueError):
            s = {'on': False}
        if s.get('error'):
            message(self, T(40569), E, T(40531, 'Disk Quota'))
        self.on, mark = bool(s.get('on')), {r.uid for r in self.selected()}
        self.rows = [Row(e) for e in s.get('entries', [])]
        self.store.clear()
        for r in self.rows:
            it = self.store.append([r, self.pics[r.state]] + r.cells())
            if r.uid in mark:
                self.tv.get_selection().select_iter(it)
        self.state()

    def store_entries(self, new, delete=(), undo=True):
        """new: [(uid, limit, warn)]"""
        before = {r.uid: r for r in self.rows}
        if not change(self, {'do': 'entries', 'mount': self.mount, 'set': [{'uid': u, 'limit': a, 'warn': b} for u, a, b in new], 'delete': list(delete)}):
            return False
        self.undo_list = ([(u, before[u].limit, before[u].warn) for u in [n[0] for n in new] + list(delete) if u in before],
                          [u for u, _a, _b in new if u not in before]) if undo else None
        self.refresh()
        return True

    # ---- commands
    def new(self):
        import pwd
        import aclui
        taken = {r.uid for r in self.rows}
        names = aclui.pick(self, 'Select Users', only=lambda w: w.startswith('user:') and 1000 <= uid_of(w) < 60000)
        uids = [uid_of(n) for n in names]
        if not uids:
            return
        if len(uids) == 1 and uids[0] in taken:
            message(self, T(40550), E, T(40531, 'Disk Quota'))
            return
        uids = [u for u in uids if u not in taken]
        d = w2kdlg.dialog(self, 'dskquoui', '154')
        p = d.page
        p.icon(1043, 'dskquoui-13%d-32' % (len(uids) > 1))
        p.text(1020, T(40609, '< Multiple >') if len(uids) > 1 else pwd.getpwuid(uids[0]).pw_name)
        lv = Levels(p, 1029, 1028, 1026, 1040, 1027, 1041, lambda: None)
        s = Q.ask('all', mount=self.mount)
        lv.set(s.get('limit') or 0, s.get('warn') or 0)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            v = lv.get(d)
            if v is not None and self.store_entries([(u, *v) for u in uids]):
                break
        d.destroy()

    def delete(self):
        rows = self.selected()
        if not rows or not self.on:
            return
        if any(r.uid == 0 for r in rows):
            message(self, T(40583).replace('\\\\', '\\'), E, T(40531, 'Disk Quota'))
            return
        if ask(self, T(40577), 'YES_NO') != Gtk.ResponseType.YES:
            return
        used = [r for r in rows if r.used]
        if used:                                             # their files first: deleting, moving or taking them over is Explorer's work
            message(self, T(40571) if len(used) == 1 else T(40572).replace('%1!d!', str(len(used))), E, T(40531, 'Disk Quota'))
            return
        self.store_entries([], [r.uid for r in rows])

    def properties(self):
        rows = self.selected()
        if rows and self.on:
            Properties(self, rows)

    def undo(self):
        if self.undo_list:
            old, added = self.undo_list
            self.store_entries(old, added, undo=False)

    def copy(self):
        rows = self.selected()
        if rows:
            b = io.StringIO()
            w = csv.writer(b, delimiter='\t', lineterminator='\n')
            w.writerow([T(40590).replace('%1', self.drive)])
            w.writerow([T(s, t) for s, t, _w, _f in COLS])
            w.writerows(r.cells() for r in rows)
            __import__('paneless_clip').copy(b.getvalue())

    def invert(self):
        s = self.tv.get_selection()
        for r in self.store:
            (s.unselect_iter if s.iter_is_selected(r.iter) else s.select_iter)(r.iter)

    def find(self):
        d = w2kdlg.dialog(self, 'dskquoui', '146')
        p = d.page
        p.combo(1047, sorted(r.logon for r in self.rows))
        e = p.w[1047].get_child() if isinstance(p.w[1047], Gtk.Bin) and isinstance(p.w[1047].get_child(), Gtk.Entry) else None
        if e:
            e.set_text(self.last)
            e.set_activates_default(True)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            self.last = t = (e.get_text() if e else p.w[1047].get_active_text() or '').strip()
            for r in self.store:
                if t and t.casefold() in (r[0].logon.casefold(), r[0].logon.split('\\')[-1].casefold(), r[0].name.casefold()):
                    s = self.tv.get_selection()
                    s.unselect_all()
                    s.select_iter(r.iter)
                    self.tv.set_cursor(r.path, None, False)
                    d.destroy()
                    return
            message(d, T(40584).replace('%1', t), I, T(40531, 'Disk Quota'))
        d.destroy()

    def choose(self, title, save):
        d = Gtk.FileChooserDialog(title=title, transient_for=self, action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save' if save else '_Open', Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        name = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        return name

    def export(self):
        rows = self.selected()
        name = rows and self.choose(T(40639, 'Export Quota Settings'), True)
        if name:
            try:
                with open(name, 'w', encoding='utf-8') as f:
                    json.dump({'quota settings': 1, 'volume': self.drive, 'entries': [
                        {'name': r.logon.split('\\')[-1], 'limit': r.limit, 'warn': r.warn} for r in rows if r.uid]}, f, indent=1)
            except PermissionError:
                message(self, T(40586), E, T(40531, 'Disk Quota'))
            except OSError:
                message(self, T(40585), E, T(40531, 'Disk Quota'))

    def take_in(self):
        import pwd
        name = self.choose(T(40638, 'Import Quota Settings'), False)
        if not name:
            return
        try:
            with open(name, encoding='utf-8') as f:
                d = json.load(f)
            got = [(str(e['name']), int(e['limit']), int(e['warn'])) for e in d['entries']] if d['quota settings'] == 1 else 0 / 0
        except PermissionError:
            return message(self, T(40593), E, T(40531, 'Disk Quota'))
        except OSError:
            return message(self, T(40592), E, T(40531, 'Disk Quota'))
        except (ValueError, KeyError, TypeError, ArithmeticError):
            return message(self, T(40591), E, T(40531, 'Disk Quota'))
        there, new, all_ = {r.uid: r for r in self.rows}, [], None
        for n, lim, warn in got:
            try:
                uid = pwd.getpwnam(n).pw_uid
            except KeyError:
                continue                                     # nobody of that name on this computer
            r = there.get(uid)
            if uid < 1000 or r and (r.limit, r.warn) == (lim, warn):
                continue
            a = all_
            if r and a is None:
                a, every = self.conflict(r)
                if a == 'cancel':
                    return None
                all_ = a if every else None
            if not r or a == 'yes':
                new.append((uid, lim, warn))
        return self.store_entries(new) if new else None

    def conflict(self, r):
        d = w2kdlg.dialog(self, 'dskquoui', '149', title=T(40531, 'Disk Quota'))
        p = d.page
        p.text(1052, T(40598).replace("%1 (%2)", r.shown()))
        for c in p.ctrls:
            if c.text == '#32514' and isinstance(p.w.get(c.id), Gtk.Image):
                p.w[c.id].set_from_icon_name('dialog-question', Gtk.IconSize.DND)
                p.w[c.id].set_pixel_size(32)
        p.click(6, lambda: d.response(1))
        p.click(7, lambda: d.response(2))
        d.show_all()
        a, every = {1: 'yes', 2: 'no'}.get(d.run(), 'cancel'), p.check(1051)
        d.destroy()
        return a, every


def uid_of(w):
    import pwd
    try:
        return pwd.getpwnam(w.split(':', 1)[-1]).pw_uid
    except KeyError:
        return -1


class Properties(cpl.Sheet):
    """dialog 106: Quota Settings for ..."""

    def __init__(self, win, rows):
        self.rows, one = rows, rows[0]
        many = len(rows) > 1
        super().__init__(T(40605, 'Quota Settings for Selected Entries') if many else T(40548, 'Quota Settings for %1').replace('%1', one.shown()), 'paneless-users',
                         apply_cb=lambda: None, parent=win)
        self.win = win
        p = self.p = DlgPage('dskquoui', '106')
        add_page(self, p, T(40606, 'General'))
        p.icon(1043, 'dskquoui-13%d-32' % many)
        p.text(1020, T(40609, '< Multiple >') if many else one.shown())
        p.w[1020].set_editable(False)
        used, lim = sum(r.used for r in rows), one.limit
        if many:
            p.text(1092, T(40547, 'Number of entries selected: %1!d!').replace('%1!d!', str(len(rows))))
            p.outer[1092].set_size_request(p.outer[1092].get_size_request()[0] * 2, -1)
            for i in (1023, 1093, 1025, 1044):
                p.hide(i)
        else:
            p.text(1023, '%s ( %d%% )' % (text(used), one.percent) if lim else text(used))
            p.text(1025, text(max(0, lim - used)) if lim else NOLIMIT)
            w = p.w[1044]
            w.set_from_surface([win.pics[0], win.pics[1], win.pics[2]][one.state])
        self.lv = Levels(p, 1029, 1028, 1026, 1040, 1027, 1041, lambda: self.apply.set_sensitive(True))
        if all((r.limit, r.warn) == (one.limit, one.warn) for r in rows):
            self.lv.set(one.limit, one.warn)
        else:
            self.lv.set(one.limit, one.warn)
            self.lv.mixed()
        if any(Q.administrator(r.uid) for r in rows):
            for i in (1029, 1028):
                p.sensitive(i, False)
                p.w[i].set_tooltip_text(T(40582))
        fit_sheet(self)
        self.show_all()
        self.apply.set_sensitive(False)

    def on_apply(self):
        v = self.lv.get(self)
        if v is None or not self.win.store_entries([(r.uid, *v) for r in self.rows]):
            return False
        self.apply.set_sensitive(False)
        return True

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()
