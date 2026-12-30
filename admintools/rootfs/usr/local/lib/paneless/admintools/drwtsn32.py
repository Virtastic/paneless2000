"""drwtsn32: Dr. Watson for Windows 2000 (drwtsn32.exe, dialogs 502 and 507).

The desktop writes an entry into its error log whenever a program crashes (popups/crashwatch.py) and shows the "Program Error" box.
Here is that log: how many errors it keeps, whether the box appears, what is in it, and where the memory dump of the last error goes.
Without systemd-coredump and gdb there is no dump, and those options are grey.  The log and the options belong to the user: ~/.local/share/paneless/drwtsn32.log and ~/.config/paneless/drwtsn32.json.
"""
import json
import os
import sys

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

sys.path.append('/usr/local/lib/paneless/popups')
import crashlog  # noqa: E402


FOLDER = 'C:\\home\\%s\\Local Settings\\Application Data' % GLib.get_user_name()


def shown(path):
    if path == crashlog.DUMP:
        return FOLDER + '\\user.dmp'
    sys.path.append('/usr/lib/paneless-explorer')
    try:
        import shellns
        return shellns.to_win(path) or path
    except Exception:
        return path


class Main:
    def __init__(self):
        d = self.d = tpl.dlg(None, 'drwtsn32', 502)
        d.set_icon_list(w2kicons.window_icons('drwatson'))
        d.set_position(Gtk.WindowPosition.CENTER)
        g = self.g = d.page
        c = crashlog.options()
        g.text(102, FOLDER)
        g.w[102].set_editable(False)
        real = crashlog.can_dump()
        self.path = c['path']
        g.text(105, shown(self.path))
        g.text(110, str(c['lines']))
        g.check(113, c['threads'])
        g.check(117, c['dump'])
        g.text(111, str(c['save']))
        g.check(114, c['append'])
        g.check(115, c['visual'])
        for cid in (103, 108, 109, 112, 116, 107) + (() if real else (104, 105, 106, 110, 113, 117)):
            if cid in g.w:
                g.sensitive(cid, False)
        g.w[105].set_editable(False)
        g.click(106, self.browse)
        g.click(118, self.view)
        g.click(119, self.clear)
        g.w[120].connect('row-activated', self.view)
        g.w[120].get_selection().connect('changed', lambda *_: g.sensitive(118, self.picked() is not None))
        self.fill()
        g.w[9].set_sensitive(True)
        g.w[9].connect('clicked', lambda *_: GLib.spawn_async(['paneless-help'], flags=GLib.SpawnFlags.SEARCH_PATH))
        d.show_all()

    def browse(self, *_):
        d = Gtk.FileChooserDialog(title='Crash Dump File Selection', transient_for=self.d, action=Gtk.FileChooserAction.SAVE)
        d.add_button('Cancel', Gtk.ResponseType.CANCEL); d.add_button('_Save', Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        f = Gtk.FileFilter(); f.set_name('Crash Dump Files(*.dmp)'); f.add_pattern('*.dmp'); d.add_filter(f)
        docs = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser('~')
        d.set_current_folder(docs if self.path == crashlog.DUMP else os.path.dirname(self.path))
        d.set_current_name(os.path.basename(self.path))
        if d.run() == Gtk.ResponseType.OK:
            p = d.get_filename()
            self.path = p if p.lower().endswith('.dmp') else p + '.dmp'      # each error replaces this file: never one of another kind
            self.g.text(105, shown(self.path))
        d.destroy()

    def fill(self):
        self.entries = crashlog.entries()
        tpl.listbox(self.g, 120, [e.split('\n', 1)[0] + '  ' + crashlog.when(e) for e in self.entries])
        self.g.sensitive(118, False)
        self.g.sensitive(119, bool(self.entries))

    def picked(self):
        m, it = self.g.w[120].get_selection().get_selected()
        return m.get_path(it)[0] if it is not None else None

    def view(self, *_):
        i = self.picked()
        if i is None:
            return
        v = tpl.dlg(self.d, 'drwtsn32', 507)
        tv = v.page.w[118]
        tv.set_editable(False)
        tv.set_wrap_mode(Gtk.WrapMode.NONE)
        tv.get_buffer().set_text('Application exception occurred:\n        App: ' + self.entries[i])
        v.show_all()
        v.page.w[1].grab_focus()
        v.run()
        v.destroy()

    def clear(self, *_):
        crashlog.clear()
        self.fill()

    def run(self):
        while self.d.run() == tpl.OK:
            n = self.g.text(111).strip()
            if not n.isdigit() or not 1 <= int(n) <= 1000:
                w2kui.msgbox(self.d, 'Type a number from 1 to 1000.', 'Dr. Watson', 'warning')
                self.g.w[111].grab_focus()
                continue
            m = self.g.text(110).strip()
            if not m.isdigit() or int(m) > 500:
                w2kui.msgbox(self.d, 'Type a number from 0 to 500.', 'Dr. Watson', 'warning')
                self.g.w[110].grab_focus()
                continue
            try:
                os.makedirs(os.path.dirname(crashlog.CONF), exist_ok=True)
                with open(crashlog.CONF, 'w', encoding='utf-8') as f:
                    json.dump({'save': int(n), 'append': self.g.check(114), 'visual': self.g.check(115), 'lines': int(m),
                               'threads': self.g.check(113), 'dump': self.g.check(117), 'path': self.path}, f)
            except OSError as e:
                w2kui.msgbox(self.d, e.strerror or str(e), 'Dr. Watson', 'error')
                continue
            break
        self.d.destroy()


def main():
    Main().run()
