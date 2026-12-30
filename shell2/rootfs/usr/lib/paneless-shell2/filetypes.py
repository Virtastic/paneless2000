# PANELESS shell2 - Folder Options > File Types: Create New Extension, Edit File Type, New Action (shell32 dialogs 1111, 1100, 1101).
# An action is a hidden .desktop entry of the user; Explorer and the desktop show it in the menu of such files (openlist.py).
import os
import re
import shlex
import subprocess
import sys

from w2kui import Gtk, Gdk, GLib, Gio, Pango, message
import openwith

sys.path.append('/usr/lib/paneless/cpl2')
sys.path.append('/usr/lib/paneless-explorer')
import w2kdlg  # noqa: E402
import openlist  # noqa: E402

APPS = os.path.join(GLib.get_user_data_dir(), 'applications')


class Box(Gtk.Dialog):
    """one of the CD's dialogs"""

    def __init__(self, parent, did, title=None, **kw):
        super().__init__(title=title or '', transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_skip_taskbar_hint(True)
        self.pg = w2kdlg.DlgPage('shell32', str(did), **kw)
        self.set_title(title or self.pg.title)
        area = self.get_content_area()
        area.set_border_width(0)
        area.add(self.pg)
        area.set_spacing(0)
        self.get_action_area().set_no_show_all(True)
        self.get_action_area().hide()
        self.pg.click(1, lambda: self.response(Gtk.ResponseType.OK))
        self.pg.click(2, lambda: self.response(Gtk.ResponseType.CANCEL))
        self.pg.w[1].set_can_default(True)
        for w in self.pg.w.values():
            if isinstance(w, Gtk.Entry):
                w.set_activates_default(True)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))

    def ask(self):
        self.show()
        self.pg.show_all()
        self.pg.w[1].grab_default()
        return self.run() == Gtk.ResponseType.OK


def new_extension(parent, types, known):
    """types: [(content type, name)], known: {EXTENSION: name of its type}.  -> (extension, content type or None for a new one) or None"""
    d = Box(parent, 1111, custom={})
    pg = d.pg
    # the second row is there from the start of the template, hidden; "Advanced >>" shows it
    lab = Gtk.Label(label='_Associated File Type:', use_underline=True, xalign=0, yalign=0)
    cb = Gtk.ComboBoxText()
    cb.append('', '<New>')
    for mime, name in types:
        cb.append(mime, name)
    cb.set_active(0)
    lab.set_mnemonic_widget(cb)
    row = 21                                       # dialog units the buttons move down
    x, y, w, h = w2kdlg.rect(91, 28, 142, 13)
    cb.set_size_request(w, 21)

    def advanced():
        on = lab.get_parent() is None
        if on:
            pg.put(lab, *w2kdlg.rect(7, 31, 80, 8)[:2])
            pg.put(cb, x, y)
            lab.show()
            cb.show_all()
        else:
            pg.remove(lab)
            pg.remove(cb)
            cb.set_active(0)
        dy = w2kdlg.my(row) if on else -w2kdlg.my(row)
        for cid in (1, 2):
            pg.move_ctrl(cid, y=pg.outer[cid]._w2k_rect[1] + dy)
        pg.dh += row if on else -row
        pg.set_size_request(w2kdlg.mx(pg.dw), w2kdlg.my(pg.dh))
        pg.queue_resize()
        pg.w[1024].set_label('<< Ad_vanced' if on else 'Ad_vanced >>')
    pg.click(1024, advanced)
    pg.w[1023].grab_focus()
    out = None
    while d.ask():
        ext = pg.w[1023].get_text().strip().lstrip('.')
        new = cb.get_active_text() if lab.get_parent() is not None and cb.get_active_id() else '%s File' % ext.upper()
        if not ext or re.search(r'\s', ext):
            message(d, 'Extensions are not allowed to contain spaces.' if ext else 'You must specify an extension.', Gtk.MessageType.WARNING)
            continue
        if ext.upper() in known:
            q = Gtk.MessageDialog(transient_for=d, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                                  title='Extension is in use', text="The extension '%s' is already associated with file type '%s'.\nDo you want to associate it "
                                  "with file type '%s' instead?" % (ext.upper(), known[ext.upper()], new))
            yes = q.run() == Gtk.ResponseType.YES
            q.destroy()
            if not yes:
                continue
        if re.fullmatch(r'[A-Za-z0-9_+~-]{1,16}', ext):
            out = ext, (cb.get_active_id() or None) if lab.get_parent() is not None else None
            break
        pg.w[1023].grab_focus()
    d.destroy()
    return out


def command_line(text):
    """what somebody types as the program -> an Exec= line, or None when there is no such program"""
    from props import real_command, _exec_word, _words
    codes = [w for w in _words(text) if re.fullmatch(r'"?%[1lL]"?|%[fFuU]', w)]
    words = [w for w in _words(text) if w not in codes]
    real = real_command(words)
    if not real:
        return None
    return ' '.join([_exec_word(w) for w in real] + ['%f'])


MARK = 'paneless-win-'               # entries wine-types.py keeps for the types of Windows programs
REPLACED = 'Replaced'              # group of openwith.list: such actions the user changed or removed; they do not come back


def shown_command(app):
    try:
        win = app.get_string('X-PANELESS-WinCommand')
    except AttributeError:
        win = None
    if win:
        return win
    from props import _windows_name, _windows_path
    try:
        argv = [w for w in shlex.split(app.get_commandline() or '') if not re.fullmatch(r'%[a-zA-Z]', w)]
    except ValueError:
        return app.get_commandline() or ''
    found = _windows_name(argv) if argv else None
    head = _windows_path(found[0]) if found else argv[0] if argv else ''
    return ' '.join([head] + ['"%s"' % w if ' ' in w else w for w in argv[found[1] if found else 1:]] + ['"%1"'])


class Action(Box):
    def __init__(self, parent, title=None, name='', app=None, taken=()):
        self.taken = [t.lower() for t in taken]
        # DDE is a way Windows programs talk to each other: its fields stay grey
        super().__init__(parent, 1101, title)
        pg = self.pg
        for cid in range(1204, 1210):
            pg.sensitive(cid, False)
        pg.w[1200].set_text(name)
        pg.w[1202].set_text(shown_command(app) if app else '')
        self.old = pg.w[1202].get_text()
        pg.click(1203, self.browse)
        pg.w[1200].grab_focus()

    def browse(self):
        fc = Gtk.FileChooserNative.new('Open With', self, Gtk.FileChooserAction.OPEN, None, None)
        fc.set_current_folder('/usr/bin')
        if fc.run() == Gtk.ResponseType.ACCEPT:
            p = fc.get_filename()
            self.pg.w[1202].set_text('"%s" "%%1"' % p if ' ' in p else p + ' "%1"')

    def get(self):
        """(name, Exec= line; None: unchanged) or None"""
        while self.ask():
            name, text = self.pg.w[1200].get_text().strip().replace('\n', ' '), self.pg.w[1202].get_text().strip()
            if not name:
                message(self, 'You must specify an action.', Gtk.MessageType.WARNING)
                self.pg.w[1200].grab_focus()
                continue
            if name.lower() in self.taken:
                message(self, "The action '%s' is already registered for this file type.  Please enter a different name and try again." % name,
                        Gtk.MessageType.WARNING)
                self.pg.w[1200].grab_focus()
                continue
            if text == self.old and text:
                return name, None
            line = command_line(text) if text else None
            if line:
                return name, line
            message(self, 'The specified program could not be found. Make sure the filename and path are correct.',
                    Gtk.MessageType.WARNING)
            self.pg.w[1202].grab_focus()
        return None


def write_app(name, line, did=None):
    os.makedirs(APPS, exist_ok=True)
    if not did:
        n = 1
        while os.path.exists(os.path.join(APPS, 'paneless-action-%d.desktop' % n)):
            n += 1
        did = 'paneless-action-%d.desktop' % n
    kf = GLib.KeyFile()
    for k, v in (('Type', 'Application'), ('Name', name), ('Exec', line), ('Icon', 'application-x-executable')):
        kf.set_string('Desktop Entry', k, v)
    kf.set_boolean('Desktop Entry', 'NoDisplay', True)
    kf.save_to_file(os.path.join(APPS, did))
    return did


class EditFileType(Box):
    def __init__(self, parent, ext, tname, mime, save_mime):
        super().__init__(parent, 1100)
        self.ext, self.mime, self.tname, self.save_mime = ext, mime, tname, save_mime
        self.new_icon = None
        pg = self.pg
        pg.w[1100].set_from_gicon(Gio.content_type_get_icon(mime), Gtk.IconSize.DIALOG)
        pg.w[1100].set_pixel_size(32)
        pg.w[1103].set_text(tname)
        tv = self.tv = pg.w[1107]
        for c in tv.get_columns():
            tv.remove_column(c)
        self.store = Gtk.ListStore(str, int, str, object)        # name, weight, kind, app
        tv.set_model(self.store)
        tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0, weight=1))
        tv.set_headers_visible(False)
        tv.get_selection().connect('changed', lambda *_: self.sel())
        tv.connect('row-activated', lambda *_: self.edit())
        tv.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (self.activate_default() or True))   # Enter is OK
        self.verbs = [[n, a.get_id(), None] for n, a in openlist.actions(mime)]        # name, id, new command
        self.dflt, self.open = openlist.usual(mime)
        self.gone, self.open_line = [], None
        for cid, fn in ((1101, self.icon), (1108, self.new), (1109, self.edit), (1110, self.remove), (1111, self.default)):
            pg.click(cid, fn)
        pg.sensitive(1119, False)                                # both are the browser's: it always asks first
        pg.check(1119, True)
        pg.check(1113, openlist.always_ext(mime))
        self.fill()
        tv.grab_focus()

    def rows(self):
        out = [('open', 'open', self.open)]
        if self.mime.startswith(('text/', 'image/')):
            out.append(('print', 'print', None))
        return out + [(v[0], 'own', v) for v in self.verbs]

    def fill(self, at=0):
        self.store.clear()
        own = [v for v in self.verbs if v[1] and v[1] == self.dflt]
        for name, kind, x in self.rows():
            bold = x in own if kind == 'own' else kind == 'open' and not own
            self.store.append([name, Pango.Weight.BOLD if bold else Pango.Weight.NORMAL, kind, x])
        self.tv.get_selection().select_path(at)

    def current(self):
        m, it = self.tv.get_selection().get_selected()
        return (m.get_path(it)[0], m[it]) if it else (0, None)

    def sel(self):
        _i, r = self.current()
        kind = r[2] if r else ''
        import folderoptions
        self.pg.sensitive(1108, self.ext.upper() not in folderoptions.KEPT)
        self.pg.sensitive(1109, kind in ('open', 'own'))
        self.pg.sensitive(1110, kind == 'own')
        self.pg.sensitive(1111, kind in ('open', 'own') and self.ext.upper() not in folderoptions.NO_DEFAULT)

    def new(self):
        d = Action(self, taken=[r[0] for r in self.rows()])
        got = d.get()
        d.destroy()
        if got:
            self.verbs.append([got[0], write_app(got[0], got[1]), got[1]])
            self.fresh = getattr(self, 'fresh', []) + [self.verbs[-1][1]]
            self.fill(len(self.rows()) - 1)

    def edit(self):
        i, r = self.current()
        if r is None or r[2] == 'print':
            return
        kind, x = r[2], r[3]
        app = x if kind == 'open' else openlist._app(x[1])
        d = Action(self, 'Editing action for type: %s' % self.tname, r[0], app, [x[0] for x in self.rows() if x[0] != r[0]])
        if kind == 'open':
            d.pg.w[1200].set_sensitive(False)
        got = d.get()
        d.destroy()
        if not got:
            return
        if kind == 'open':
            if got[1]:
                self.open_line = got[1]
        else:
            x[0], x[2] = got[0], got[1] or x[2] or (app.get_commandline() if app else '')
        self.fill(i)

    def remove(self):
        i, r = self.current()
        if r is None or r[2] != 'own':
            return
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              title='File Types', text='Are you sure you would like to remove this action?')
        yes = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if yes:
            self.verbs.remove(r[3])
            self.gone.append(r[3][1])
            if self.dflt == r[3][1]:
                self.dflt = ''
            self.fill(max(0, i - 1))

    def default(self):
        i, r = self.current()
        if r is not None:
            self.dflt = r[3][1] if r[2] == 'own' else ''
            self.fill(i)

    def icon(self):
        import launching
        n = launching.ChangeIcon(self, '').pick()
        if n:
            self.new_icon = n
            self.pg.w[1100].set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(n)) if n.startswith('/') else Gio.ThemedIcon.new(n), Gtk.IconSize.DIALOG)
            self.pg.w[1100].set_pixel_size(32)

    def run_and_destroy(self):
        """True when something was saved"""
        ok = self.ask()
        if ok:
            self.save()
        else:
            for did in getattr(self, 'fresh', []):
                self.unlink(did)
        self.destroy()
        return ok

    @staticmethod
    def unlink(did):
        try:
            os.unlink(os.path.join(APPS, did))
        except OSError:
            pass

    def save(self):
        mime = self.mime
        kf = openlist._load()
        gone = kf.get_string_list(REPLACED, mime) if kf.has_group(REPLACED) and kf.has_key(REPLACED, mime) else []
        gone += [did for did in self.gone if did.startswith(MARK)]
        for v in self.verbs:
            if v[1].startswith(MARK) and v[2]:           # the program's own entry stays as it is, the user gets one of his own
                gone.append(v[1])
                new = write_app(v[0], v[2])
                if self.dflt == v[1]:
                    self.dflt = new
                v[1] = new
        if gone:
            openlist.put(REPLACED, mime, sorted(set(gone)))
        for v in self.verbs:
            if v[2]:
                write_app(v[0], v[2], v[1])
        openlist.put(openlist.VERBS, mime, [v[1] for v in self.verbs])
        app = self.open
        if self.open_line:
            words = shlex.split(self.open_line)
            app = openlist._app(write_app(openwith.win_name(app) if app and shlex.split(app.get_commandline() or ' ')[:1] == words[:1]
                                          else os.path.basename(words[0]), self.open_line, 'paneless-open-%s.desktop' % re.sub(r'\W', '-', mime)))
        try:
            if any(v[1] == self.dflt for v in self.verbs):
                if app:
                    openlist.put(openlist.OPEN, mime, app.get_id())
                openlist._app(self.dflt).set_as_default_for_type(mime)
            else:
                openlist.put(openlist.OPEN, mime, None)
                if app:
                    app.set_as_default_for_type(mime)
        except GLib.Error as e:
            message(self, e.message, Gtk.MessageType.ERROR)
        for did in self.gone:
            if not did.startswith(MARK):
                self.unlink(did)
        name = self.pg.w[1103].get_text().strip()
        if name and name != self.tname:
            openlist.put(openlist.NAMES, mime, name)
        openlist.put(openlist.SHOWN, mime, 'true' if self.pg.check(1113) else None)
        if self.new_icon:
            self.save_mime(mime, self.own_icon(self.new_icon))
        subprocess.run(['update-desktop-database', '-q', APPS], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def own_icon(self, n):
        """a type's picture goes by name: a picture file is copied to the user's icons"""
        if not n.startswith('/'):
            return n
        from gi.repository import GdkPixbuf
        name = 'paneless-type-%s' % re.sub(r'\W', '-', self.mime)
        for px in (16, 32, 48):
            d = os.path.join(GLib.get_user_data_dir(), 'icons', 'hicolor', '%dx%d' % (px, px), 'mimetypes')
            os.makedirs(d, exist_ok=True)
            GdkPixbuf.Pixbuf.new_from_file_at_size(n, px, px).savev(os.path.join(d, name + '.png'), 'png', [], [])
        return name
