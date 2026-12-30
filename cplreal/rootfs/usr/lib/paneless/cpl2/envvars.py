"""System Properties > Advanced > Environment Variables (sysdm.cpl 105 and 42). User variables are stored in
~/.config/environment.d/50-paneless-user.conf (read by systemd's user services and, through Xsession.d/41paneless-userenv,
by the desktop); system variables are /etc/environment, changed by paneless-env-helper after the password prompt."""
import json
import os
import pwd
import re

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import Gdk, GdkX11, Pango  # noqa: E402

from cplbase import Gtk, act, message, read, DRY, log  # noqa: E402
import w2kdlg  # noqa: E402
from w2kdlg import S  # noqa: E402
from envrules import problem, protected  # noqa: E402

USER_FILE = os.path.expanduser('~/.config/environment.d/50-paneless-user.conf')
HELPER = '/usr/local/libexec/paneless-env-helper'
OWN_PATH = '${PATH}:'               # the user's PATH is added to the system's


def load(path):
    out = {}
    for line in read(path).splitlines():
        m = re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)', line)
        if m:
            v = m.group(2).strip()
            v = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in '"\'' else v
            out[m.group(1)] = v[len(OWN_PATH):] if m.group(1) == 'PATH' and v.startswith(OWN_PATH) else v
    return out


def save_user(values):
    body = '# Written by System Properties > Environment Variables\n' + ''.join(
        '%s=%s\n' % (k, (OWN_PATH if k == 'PATH' else '') + v) for k, v in sorted(values.items()))
    if DRY:
        log('would write', USER_FILE, body)
        return
    os.makedirs(os.path.dirname(USER_FILE), exist_ok=True)
    with open(USER_FILE + '.new', 'w', encoding='utf-8') as f:
        f.write(body)
    os.replace(USER_FILE + '.new', USER_FILE)


def _css():
    """Lines of 14 px (measured on Microsoft's picture), and a grey bar in the list that has not the keyboard (LVS_SHOWSELALWAYS)"""
    c = Gtk.CssProvider()
    c.load_from_data(b'''treeview.w2k-envlist { -GtkTreeView-vertical-separator: 0; -GtkTreeView-expander-size: 8; }
treeview.w2k-envlist.view:selected:not(:focus) { background-color: #d4d0c8; color: #000000; }''')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), c, Gtk.STYLE_PROVIDER_PRIORITY_USER + 5)


class NoCell(Gtk.CellRenderer):
    """what lies beyond the last column of a list: white, also in the selected line"""
    def do_get_size(self, _w, _area):
        return 0, 0, 0, 0

    def do_render(self, cr, _w, background, _cell, _flags):
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(background.x, background.y, background.width, background.height)
        cr.fill()


class EnvironmentVariables:
    def __init__(self, parent_xid=None):
        d = self.d = w2kdlg.dialog(None, 'sysdm', '105')
        p = self.p = d.page
        p.text(411, S('sysdm', 8, '&User variables for %s').replace('&', '') % pwd.getpwuid(os.getuid()).pw_name.rpartition('\\')[2])
        self.sides = {}
        _css()
        for system, view, new, edit, delete in ((False, 402, 412, 413, 414), (True, 400, 407, 408, 409)):
            tv = p.w[view]
            for c in tv.get_columns():
                tv.remove_column(c)
            store = Gtk.ListStore(str, str)
            tv.set_model(store)
            tv.set_headers_visible(True)
            tv.get_style_context().add_class('w2k-flathead')                # LVS_NOSORTHEADER
            tv.get_style_context().add_class('w2k-envlist')
            # sysdm.cpl: 0.3 of the inside of the list, and the rest without a scroll bar's width, which stays free also when there is none
            inside = p.outer[view]._w2k_rect[2] - 4
            first = int(inside * 0.3)
            for i, (title, w) in enumerate(((S('sysdm', 160, 'Variable'), first), (S('sysdm', 161, 'Value'), inside - first - 16))):
                words = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=0)
                words.set_fixed_size(-1, 14)
                c = Gtk.TreeViewColumn(title, words, text=i)
                c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w); c.set_resizable(True)
                tv.append_column(c)
            rest = Gtk.TreeViewColumn('', NoCell())
            rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED); rest.set_fixed_width(0)
            tv.append_column(rest)
            values = load('/etc/environment' if system else USER_FILE)
            self.sides[system] = {'view': tv, 'values': values, 'old': dict(values), 'edit': edit, 'delete': delete}
            p.click(new, lambda s=system: self.edit(s, None))
            p.click(edit, lambda s=system: self.edit(s, self.selected(s)))
            p.click(delete, lambda s=system: self.delete(s))
            tv.connect('row-activated', lambda *_a, s=system: self.p.outer[self.sides[s]['edit']].get_sensitive() and self.edit(s, self.selected(s)))
            tv.get_selection().connect('changed', lambda *_a, s=system: self.buttons(s))
            self.fill(system)
        d.connect('realize', lambda w: self.over(parent_xid))
        d.show_all()
        while d.run() == Gtk.ResponseType.OK and not self.save():
            pass
        d.destroy()

    def over(self, xid):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(xid, 0)) if xid else None
        if top is not None:
            self.d.get_window().set_transient_for(top)

    def fill(self, system, select=None):
        side = self.sides[system]
        st = side['view'].get_model()
        st.clear()
        for k, v in sorted(side['values'].items(), key=lambda kv: kv[0].lower()):
            it = st.append([k, v])
            if k == select or (select is None and st.get_path(it).get_indices()[0] == 0):
                side['view'].get_selection().select_iter(it)
        self.buttons(system)

    def selected(self, system):
        m, it = self.sides[system]['view'].get_selection().get_selected()
        return m[it][0] if it else None

    def buttons(self, system):
        side, k = self.sides[system], self.selected(system)
        self.p.sensitive(side['edit'], bool(k) and not protected(k))
        self.p.sensitive(side['delete'], bool(k) and not protected(k) and not (system and k == 'PATH'))

    def edit(self, system, name):
        side = self.sides[system]
        d = w2kdlg.dialog(self.d, 'sysdm', '42', title=S('sysdm', (201 if system else 203) if name else (200 if system else 202)))
        p = d.page
        p.text(101, name or ''); p.text(103, side['values'].get(name, ''))
        for cid in (101, 103):
            p.w[cid].set_activates_default(True)
        p.w[1].set_can_default(True)
        d.set_default(p.w[1])

        def ready(*_):
            p.sensitive(1, bool(p.text(101).strip()))
        p.w[101].connect('changed', ready); ready()
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            k, v = p.text(101).strip(), p.text(103).strip()
            why = problem(k, v, system)
            if why is None:
                if name and name != k and not (system and name == 'PATH'):
                    side['values'].pop(name, None)
                side['values'][k] = v
                self.fill(system, k)
                break
            message(d, why, Gtk.MessageType.ERROR, 'Environment Variables')
        d.destroy()

    def delete(self, system):
        self.sides[system]['values'].pop(self.selected(system), None)
        self.fill(system)

    def save(self):
        user, sysv = self.sides[False], self.sides[True]
        changes = [['set', k, v] for k, v in sysv['values'].items() if sysv['old'].get(k) != v] + \
                  [['unset', k] for k in sysv['old'] if k not in sysv['values']]
        if changes:
            rc, out = act([HELPER], root=True, input=json.dumps(changes))
            if rc:                                      # 126, 127: the password question was cancelled or refused
                why = 'Access is denied.' if rc in (126, 127) else out.strip()[-300:]
                message(self.d, 'The system variables were not changed.\n\n' + why, Gtk.MessageType.ERROR)
                return False
            sysv['old'] = dict(sysv['values'])
        if user['values'] != user['old']:
            try:
                save_user(user['values'])
            except OSError as e:
                message(self.d, 'The user variables were not changed.\n\n%s' % e.strerror, Gtk.MessageType.ERROR)
                return False
            changes = True
        if changes:
            message(self.d, 'The new environment variables take effect the next time you log on.', title='Environment Variables')
        return True


def show(xid=None):
    EnvironmentVariables(xid)
