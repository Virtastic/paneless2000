# MENT2K Explorer - Windows 2000 file/folder Properties dialog (General tab, a shortcut's Shortcut tab)
import os, re, shlex, stat, threading
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Gio, GLib
try:
    import ment2k_helpbtn   # Win2K "?" caption button + What's This? (helpbtn/)
except ImportError:
    ment2k_helpbtn = None
import w2kdraw as D
import shellns as ns
import launching
import pages


def _sep():
    s = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
    s.set_margin_top(6)
    s.set_margin_bottom(6)
    return s


def _hidden_list(dirpath):
    try:
        with open(os.path.join(dirpath, '.hidden')) as f:
            return [l.rstrip('\n') for l in f if l.strip()]
    except OSError:
        return []


def _set_hidden(path, hidden):
    d, name = os.path.split(path)
    lst = _hidden_list(d)
    if hidden and name not in lst:
        lst.append(name)
    elif not hidden and name in lst:
        lst.remove(name)
    else:
        return
    with open(os.path.join(d, '.hidden'), 'w') as f:
        f.write('\n'.join(lst) + ('\n' if lst else ''))


PROGRAMS = '/usr/share/ment2k/startmenu/programs.txt'      # shell3/: Windows name -> program, shared with Start > Run and cmd
SYSTEM32 = '%SystemRoot%\\system32'
# where Windows 2000 keeps the ones that are not in system32
FOLDERS = {'explorer': '%SystemRoot%', 'regedit': '%SystemRoot%', 'hh': '%SystemRoot%',
           'iexplore': 'C:\\Program Files\\Internet Explorer', 'msimn': 'C:\\Program Files\\Outlook Express',
           'wordpad': 'C:\\Program Files\\Windows NT\\Accessories', 'hypertrm': 'C:\\Program Files\\Windows NT',
           'mplayer2': 'C:\\Program Files\\Windows Media Player', 'excel': 'C:\\Program Files\\Microsoft Office\\Office',
           'winword': 'C:\\Program Files\\Microsoft Office\\Office', 'powerpnt': 'C:\\Program Files\\Microsoft Office\\Office',
           'discord': 'C:\\Program Files\\Discord'}
OURS = 'ment2k'                                            # the project's old name: never on the screen


def _programs():
    rows = []
    try:
        with open(PROGRAMS, encoding='utf-8') as f:
            for line in f:
                col = line.rstrip('\n').split('\t')
                if len(col) > 1 and not line.startswith('#'):
                    rows.append((col[0], shlex.split(col[1]), col[2] if len(col) > 2 else None))
    except (OSError, ValueError):
        pass
    return rows + [('iexplore', ['exo-open', '--launch', 'WebBrowser'], None),
                   ('msimn', ['exo-open', '--launch', 'MailReader'], None), ('cmd', ['ment2k-cmd'], None),
                   ('compmgmt.msc', ['ment2k-cpl', 'compmgmt'], None), ('eventvwr.msc', ['ment2k-cpl', 'eventvwr'], None),
                   ('services.msc', ['ment2k-cpl', 'services'], None)]


def _plain(word):
    """/usr/local/bin/x and x are the same program"""
    return os.path.basename(word) if os.path.dirname(word) in ('/bin', '/usr/bin', '/usr/local/bin') else word


def _windows_name(argv):
    """(name in the table, number of words it stands for) of a command, or None"""
    best = None
    for i, (name, words, need) in enumerate(_programs()):
        n = len(words)
        if argv[:1] and [_plain(argv[0])] + argv[1:n] == [_plain(words[0])] + words[1:]:
            rank = (-n, name in ('fonts', 'printers', 'hdwwiz'), not ' '.join(words).endswith(name), i)     # those three are no .exe files
            if best is None or rank < best[0]:
                best = (rank, name, n)
    return best[1:] if best else None


def _windows_path(name):
    """the file as Win2K's own shortcuts write it, in quotation marks when there is a space in the path"""
    name, _, arg = name.partition(' ')
    p = '%s\\%s' % (FOLDERS.get(name, SYSTEM32), name if '.' in name else name + '.exe')
    return ('"%s"' % p if ' ' in p else p) + (' ' + arg if arg else '')


def _words(text):
    """Windows command line: only the quotation mark is special, a backslash is not"""
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in re.finditer(r'"([^"]*)"|(\S+)', text)]


def real_command(words):
    """a Windows command line -> the words to run, or None when there is no such program"""
    name = re.sub(r'\.exe$', '', re.split(r'[\\/]', words[0])[-1].lower()) if words else ''
    for full, n in ((name + ' ' + words[1].lower(), 2) if len(words) > 1 else ('', 1), (name, 1)):
        for row, real, need in _programs():
            if full and row == full and (need is None or os.path.exists(need)) and GLib.find_program_in_path(real[0]):
                return real + words[n:]
    if words and GLib.find_program_in_path(words[0]):
        return words
    p = ns.path_of(ns.parse_address(words[0]) or ns.MYCOMPUTER) if words and re.match(r'(?i)[a-z]:\\', words[0]) else None
    if p and os.path.exists(p):
        return ([p] if os.path.isfile(p) and os.access(p, os.X_OK) else ['exo-open', p]) + words[1:]
    return None


def _exec_word(w):
    w = w.replace('%%', '%').replace('%', '%%')
    return w if re.fullmatch(r'[\w@%+=:,./~-]+', w) else '"' + re.sub(r'(["`$\\])', r'\\\1', w) + '"'


class Shortcut(Gtk.Box):
    """Properties > Shortcut (shell32 dialog 1040) of a program shortcut (.desktop) or of a link to a file or folder"""

    def __init__(self, dlg, it):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_margin_start(12); self.set_margin_end(12); self.set_margin_top(12); self.set_margin_bottom(12)
        self.path = it.path
        self.kf = None
        self.run0, self.as0, self.icon = 'normal', False, None
        self.codes, self.real, self.head, self.place, self.name = '', [], '', None, it.name
        top = Gtk.Box(spacing=0)
        img = Gtk.Image.new_from_gicon(it.gicon or Gio.ThemedIcon.new('text-x-generic'), Gtk.IconSize.DIALOG)
        img.set_pixel_size(32)
        img.set_size_request(75, -1)
        img.set_halign(Gtk.Align.START)
        top.pack_start(img, False, False, 0)
        top.pack_start(Gtk.Label(label=it.name, xalign=0), True, True, 0)
        self.pack_start(top, False, False, 0)
        self.pack_start(_sep(), False, False, 0)
        kind, target, start, comment, self.file = '', '', '', '', None
        if it.kind == 'launcher':
            self.kf = GLib.KeyFile()
            try:
                self.kf.load_from_file(self.path, GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)
            except GLib.Error:
                self.kf = None
            link = it.extra.get('type') == 'Link'
            kind = 'Internet Shortcut' if link else 'Application'
            start, comment = self._get('Path'), self._get('Comment')
            if link:
                target = it.extra.get('url') or ''
            else:
                self.run0, cmd = launching.split_run(self._get('Exec') or it.extra.get('exec', ''))
                self.as0, cmd = launching.split_as(cmd)
                target = self._command(cmd)
        else:
            self.file = os.path.realpath(self.path)
            kind = 'File Folder' if os.path.isdir(self.file) else ns.type_name(
                Gio.content_type_guess(self.file, None)[0], os.path.basename(self.file), False)
            target = ns.fs_location(Gio.File.new_for_path(self.file).get_uri()).rstrip('\\') + '\\' + os.path.basename(self.file)
        edit = self.kf is not None and os.access(self.path, os.W_OK)
        place = self.place if self.place is not None else os.path.basename(os.path.dirname(self.file or ''))
        fixed = OURS in target.lower()               # a command of ours that has no Windows name
        if fixed:
            target = it.name + '.exe'
        if fixed or OURS in place.lower():
            place = 'system32'
        self._row('Target type:', Gtk.Label(label=kind, xalign=0))
        self._row('Target location:', Gtk.Label(label=place, xalign=0))
        self.target = self._entry(dlg, '_Target:', target, edit and not fixed)
        self.pack_start(_sep(), False, False, 0)
        opts = Gtk.Box(spacing=12)
        prog = edit and it.extra.get('type') != 'Link'
        for text in ('Run in separate _memory space', 'Run as different _user'):        # the first is for 16-bit programs only
            c = Gtk.CheckButton.new_with_mnemonic(text)
            c.set_sensitive(prog and text.endswith('user'))
            opts.pack_start(c, True, True, 0)
        self.other = c
        c.set_active(self.as0)
        c.connect('toggled', lambda *a: dlg.set_response_sensitive(Gtk.ResponseType.APPLY, True))
        self.pack_start(opts, False, False, 0)
        self.pack_start(_sep(), False, False, 0)
        self.start = self._entry(dlg, '_Start in:', start, edit and it.extra.get('type') != 'Link')
        self.key = launching.KeyBox(self._get(launching.KEY) if self.kf is not None else '', self.path)
        self.key.set_sensitive(edit)
        self.key.connect('changed', lambda *a: dlg.set_response_sensitive(Gtk.ResponseType.APPLY, True))
        self._row('Shortcut _key:', self.key)
        self.run = Gtk.ComboBoxText()
        for text in ('Normal window', 'Minimized', 'Maximized'):
            self.run.append_text(text)
        self.run.set_active(launching.RUN.index(self.run0))
        self.run.set_sensitive(prog)
        self.run.connect('changed', lambda *a: dlg.set_response_sensitive(Gtk.ResponseType.APPLY, True))
        self._row('_Run:', self.run)
        self.comment = self._entry(dlg, 'C_omment:', comment, edit)
        bb = Gtk.Box(spacing=6)
        find = Gtk.Button(label='_Find Target...', use_underline=True)
        find.set_sensitive(self._can_find())
        find.connect('clicked', lambda *a: Gio.Subprocess.new(['ment2k-explorer', '--select', self.file], 0))
        icon = Gtk.Button(label='_Change Icon...', use_underline=True)
        icon.set_sensitive(edit)
        icon.connect('clicked', lambda *a: self._change_icon(dlg, img))
        for b in (icon, find):
            b.set_size_request(90, 23)
            bb.pack_end(b, False, False, 0)
        self.pack_start(bb, False, False, 0)
        self.orig = self._values()

    def _change_icon(self, dlg, img):
        new = launching.ChangeIcon(dlg, self.icon or self._get('Icon')).pick()
        if new:
            self.icon = new
            img.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(new)) if new.startswith('/') else Gio.ThemedIcon.new(new),
                               Gtk.IconSize.DIALOG)
            dlg.set_response_sensitive(Gtk.ResponseType.APPLY, True)

    def _command(self, text):
        """an Exec= line as Windows shows it: our programs by their Windows name, field codes left out"""
        try:
            argv = shlex.split(text)
        except ValueError:
            argv = text.split()
        self.codes = ' '.join(w for w in argv if len(w) == 2 and w[0] == '%' and w[1] != '%')
        argv = [w for w in argv if not (len(w) == 2 and w[0] == '%' and w[1] != '%')]
        if not argv:
            return ''
        self.file = argv[0] if argv[0].startswith('/') else GLib.find_program_in_path(argv[0])
        found = _windows_name(argv)
        n = found[1] if found else 1
        self.real = argv[:n]
        if found:
            self.head = _windows_path(found[0])
            folder = _words(self.head)[0].rsplit('\\', 2)[-2]
            self.place = 'WINNT' if folder == '%SystemRoot%' else folder
        else:
            self.head = '"%s"' % argv[0] if ' ' in argv[0] else argv[0]
        return ' '.join([self.head] + ['"%s"' % w if ' ' in w or not w else w for w in argv[n:]])

    def _real_command(self, text):
        """the other way round: the words to run, or None when there is no such program"""
        words, head = _words(text), _words(self.head)
        if [w.lower() for w in words[:len(head)]] == [w.lower() for w in head]:
            return self.real + words[len(head):]
        return real_command(words)

    def _can_find(self):
        """Find Target shows the folder of the program; not one where our programs lie under their file names"""
        if self.place is not None or not self.file or not os.path.exists(self.file) or OURS in self.file:
            return False
        try:
            return not any(OURS in n for n in os.listdir(os.path.dirname(self.file)))
        except OSError:
            return False

    def _get(self, key):
        try:
            return self.kf.get_locale_string('Desktop Entry', key, None) or ''
        except (GLib.Error, AttributeError):
            return ''

    def _row(self, key, widget):
        b = Gtk.Box(spacing=0)
        l = Gtk.Label(label=key, xalign=0, use_underline=True)
        l.set_size_request(88, -1)
        l.set_mnemonic_widget(widget if not isinstance(widget, Gtk.Label) else None)
        if isinstance(widget, Gtk.Label):
            widget.set_ellipsize(3)
        b.pack_start(l, False, False, 0)
        b.pack_start(widget, True, True, 0)
        b.set_margin_bottom(7)
        self.pack_start(b, False, False, 0)
        return widget

    def _entry(self, dlg, key, text, edit):
        e = Gtk.Entry()
        e.set_text(text)
        e.set_width_chars(20)
        e.set_activates_default(True)
        e.set_sensitive(edit)
        e.connect('changed', lambda *a: dlg.set_response_sensitive(Gtk.ResponseType.APPLY, True))
        return self._row(key, e)

    def _values(self):
        return (self.target.get_text().strip(), self.start.get_text().strip(), self.comment.get_text(), self.key.accel,
                launching.RUN[self.run.get_active()], self.icon, self.other.get_active())

    def apply(self):
        """True when there is nothing (more) to save"""
        new = self._values()
        if self.kf is None or new == self.orig:
            return True
        if new[0] != self.orig[0]:                           # an unchanged Target leaves the command alone
            link = self.kf.get_string('Desktop Entry', 'Type') == 'Link'
            real = [new[0]] if link and new[0] else None if link else self._real_command(new[0])
            if not real:
                from fileops import msgbox
                msgbox(self.get_toplevel(), self.name, "The name '%s' specified in the Target box is not valid. Make sure the path "
                       "and filename are correct." % (new[0] if link else (_words(new[0]) or [''])[0]), 'dialog-error')
                self.target.grab_focus()
                return False
            self.kf.set_string('Desktop Entry', 'URL' if link else 'Exec',
                               new[0] if link else ' '.join([_exec_word(w) for w in real] + ([self.codes] if self.codes else [])))
        if new[4] != self.orig[4] or new[6] != self.orig[6] or new[0] != self.orig[0] and (new[4] != 'normal' or new[6]):
            cmd = launching.split_as(launching.split_run(self.kf.get_string('Desktop Entry', 'Exec'))[1])[1]
            self.kf.set_string('Desktop Entry', 'Exec', launching.join_run(new[4], (launching.AS if new[6] else '') + cmd))
        for key, a, b in (('Path', new[1], self.orig[1]), ('Comment', new[2], self.orig[2]), (launching.KEY, new[3], self.orig[3]),
                          ('Icon', new[5], None)):
            if key == 'Icon' and not a:
                continue
            if a != b:
                for k in list(self.kf.get_keys('Desktop Entry')[0]):       # its translations would still show the old text
                    if k == key or k.startswith(key + '['):
                        self.kf.remove_key('Desktop Entry', k)
                if a:
                    self.kf.set_string('Desktop Entry', key, a)
        trusted = _trusted(self.path)
        try:
            self.kf.save_to_file(self.path)
        except GLib.Error as e:
            from fileops import msgbox
            msgbox(self.get_toplevel(), 'Shortcut', 'Unable to save changes to this shortcut.\n\n%s' % e.message, 'dialog-error')
            return False
        if trusted:
            _trusted(self.path, True)
        if new[3] != self.orig[3]:
            launching.set_key(self.path, self.orig[3], new[3])
        self.icon = None
        self.orig = new[:5] + (None, new[6])
        return True


def _trusted(path, mark=False):
    """the desktop starts a shortcut without asking when this checksum is right (see ment2k-trust-launchers)"""
    import hashlib
    f = Gio.File.new_for_path(path)
    try:
        with open(path, 'rb') as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        if mark:
            f.set_attribute_string('metadata::xfce-exe-checksum', h, 0, None)
            return True
        return f.query_info('metadata::xfce-exe-checksum', 0, None).get_attribute_string('metadata::xfce-exe-checksum') == h
    except (OSError, GLib.Error):
        return False


def _set_attributes(paths, change, deep):
    """change = [read-only, hidden], None leaves it alone.  The first file that refused, or None.  Links inside are not followed."""
    bad = []

    def one(p, link_ok):
        try:
            if change[0] is not None and (link_ok or not os.path.islink(p)):
                ns.set_read_only(p, change[0])
            if change[1] is not None and not os.path.basename(p).startswith('.'):
                _set_hidden(p, change[1])
        except OSError:
            bad.append(p)
    for p in paths:
        if deep and os.path.isdir(p) and not os.path.islink(p):
            for d, dirs, files in os.walk(p, topdown=False):
                for n in files + dirs:
                    if n != '.hidden':
                        one(os.path.join(d, n), False)
        one(p, True)
    return bad[0] if bad else None


class PropertiesDialog(Gtk.Dialog):
    def __init__(self, parent, items, folder_uri=None, tab=None):
        self.items = items
        self.shortcut = None
        it = items[0]
        title = ('%s Properties' % it.name) if len(items) == 1 else '%s, ... Properties' % it.name
        in_bin = it.kind == 'trashitem' and len(items) == 1
        super().__init__(title=title, transient_for=parent)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        # Win2K: dialog caption has only Close (MWM functions; marco then drops _ and [])
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        if ment2k_helpbtn:
            ment2k_helpbtn.enable(self)   # Win2K: "? X"
        self.set_default_size(363, -1)
        nb = Gtk.Notebook()
        nb.set_margin_start(6); nb.set_margin_end(6); nb.set_margin_top(6)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        page.set_margin_start(12); page.set_margin_end(12); page.set_margin_top(12); page.set_margin_bottom(12)
        nb.append_page(page, Gtk.Label(label='General'))
        self.get_content_area().pack_start(nb, True, True, 0)
        for lbl, r in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL), ('_Apply', Gtk.ResponseType.APPLY)):
            b = self.add_button(lbl, r)
            b.set_size_request(75, 23)
        aa = self.get_action_area()
        aa.set_layout(Gtk.ButtonBoxStyle.END)
        aa.set_spacing(6)
        aa.set_margin_end(6); aa.set_margin_bottom(6); aa.set_margin_top(6)
        self.set_response_sensitive(Gtk.ResponseType.APPLY, False)
        self.set_default_response(Gtk.ResponseType.OK)
        self.connect('response', self._response)

        # icon + name
        top = Gtk.Box(spacing=0)
        img = Gtk.Image.new_from_gicon(Gio.ThemedIcon.new('edit-copy') if len(items) > 1 else
                                       it.gicon or Gio.ThemedIcon.new('text-x-generic'), Gtk.IconSize.DIALOG)
        img.set_pixel_size(32)
        img.set_size_request(75 if len(items) == 1 else 75, -1)
        img.set_halign(Gtk.Align.START)
        top.pack_start(img, False, False, 0)
        self.name_e = Gtk.Entry()
        self.name_e.set_text(it.name if len(items) == 1 else '')
        self.name_e.set_activates_default(True)          # Enter is OK
        self.name_e.set_sensitive(len(items) == 1 and it.kind in ('file', 'launcher'))
        self.name_e.connect('changed', lambda *a: self.set_response_sensitive(Gtk.ResponseType.APPLY, True))
        self.counts = Gtk.Label(xalign=0)
        top.pack_start(self.name_e if len(items) == 1 else self.counts, True, True, 0)
        page.pack_start(top, False, False, 0)
        page.pack_start(_sep(), False, False, 0)

        self.grid = None
        rows = []
        path = it.path
        st = None
        try:
            st = os.lstat(path) if path else None
        except OSError:
            st = None
        if len(items) > 1:
            types = {i.tname for i in items}                              # shell32 dialog 1042, 8705-8711
            rows.append(('Type:', 'All of type ' + types.pop() if len(types) == 1 else 'Multiple Types'))
            homes = {i.gfile.get_parent().get_uri() for i in items if i.gfile is not None and i.gfile.get_parent()}
            rows.append(('Location:', 'All in ' + ns.win_path(homes.pop(), full=True) if len(homes) == 1 else 'Various Folders'))
            self.size_l = self._row_list(page, rows)
            sz = self._row_list(page, [('Size:', 'Calculating...'), ('Size on disk:', '')])
            self._count_async([i.path for i in items if i.path], sz + [self.counts])
            page.pack_start(_sep(), False, False, 0)
        elif in_bin:                                                      # shell32 dialog 1047
            self._row_list(page, [('Type:', it.tname), ('Origin:', ns.win_path(Gio.File.new_for_path(os.path.dirname(
                it.extra.get('orig') or '/')).get_uri(), full=True))])
            sz = self._row_list(page, [('Size:', 'Calculating...' if it.is_dir else '%s (%s)' % (
                ns.fmt_bytes(max(0, it.size)), ns.fmt_bytes_exact(max(0, it.size))))])
            files = os.path.join(GLib.get_user_data_dir(), 'Trash', 'files', it.gfile.get_basename())
            if it.is_dir:
                self._count_async([files], sz)
            page.pack_start(_sep(), False, False, 0)
            try:
                gone = GLib.DateTime.new_from_iso8601(it.extra.get('deleted', ''), GLib.TimeZone.new_local()).to_unix()
            except (GLib.Error, AttributeError, TypeError):
                gone = 0
            self._row_list(page, [('Deleted:', ns.fmt_date_long(gone)), ('Created:', ns.fmt_date_long(self._ctime(it)))])
            page.pack_start(_sep(), False, False, 0)
        elif it.is_dir and not it.link:
            rows = [('Type:', 'File Folder'),
                    ('Location:', ns.fs_location(it.uri) if path else ''),
                    ]
            self._row_list(page, rows)
            sz = self._row_list(page, [('Size:', 'Calculating...'), ('Size on disk:', ''), ('Contains:', '')])
            page.pack_start(_sep(), False, False, 0)
            self._count_async([path], sz)
            self._row_list(page, [('Created:', ns.fmt_date_long(self._ctime(it)))])
            page.pack_start(_sep(), False, False, 0)
        else:
            ct = it.info.get_content_type() if it.info else None
            rows = [('Type of file:', it.tname)]
            self._row_list(page, rows)
            self.shortcut = Shortcut(self, it) if len(items) == 1 and (it.kind == 'launcher' or it.link) and path else None
            app = Gio.AppInfo.get_default_for_type(ct, False) if ct else None
            ow = Gtk.Box(spacing=6)
            self.opens_i = None
            if app is not None:
                self.opens_i = ai = Gtk.Image.new_from_gicon(app.get_icon() or Gio.ThemedIcon.new('application-x-executable'),
                                              Gtk.IconSize.MENU)
                ai.set_pixel_size(16)
                ow.pack_start(ai, False, False, 0)
            self.opens_l = Gtk.Label(label=app.get_display_name() if app else 'Unknown application', xalign=0)
            ow.pack_start(self.opens_l, True, True, 0)
            chg = Gtk.Button(label='_Change...', use_underline=True)
            chg.set_size_request(75, 23)
            chg.connect('clicked', lambda *a: self._change_app(ct))
            ow.pack_start(chg, False, False, 0)
            if self.shortcut is None:
                self._row_widget(page, 'Opens with:', ow)
            page.pack_start(_sep(), False, False, 0)
            size = st.st_size if st else max(0, it.size)
            disk = st.st_blocks * 512 if st else size
            self._row_list(page, [
                ('Location:', ns.fs_location(it.uri)),
                ('Size:', '%s (%s)' % (ns.fmt_bytes(size), ns.fmt_bytes_exact(size))),
                ('Size on disk:', '%s (%s)' % (ns.fmt_bytes(disk), ns.fmt_bytes_exact(disk))),
            ])
            page.pack_start(_sep(), False, False, 0)
            self._row_list(page, [
                ('Created:', ns.fmt_date_long(self._ctime(it))),
                ('Modified:', ns.fmt_date_long(st.st_mtime if st else it.mtime)),
                ('Accessed:', ns.fmt_date_long(st.st_atime if st else 0)),
            ])
            page.pack_start(_sep(), False, False, 0)
        # attributes
        ab = Gtk.Box(spacing=12)
        self.ro = Gtk.CheckButton.new_with_mnemonic('_Read-only')
        self.hid = Gtk.CheckButton.new_with_mnemonic('_Hidden')
        have = [self._attributes(i.path) for i in items if i.path and i.kind != 'trashitem']
        have = [h for h in have if h is not None]
        for n, c in enumerate((self.ro, self.hid)):
            vals = {h[n] for h in have}
            c.set_active(True in vals)
            c.set_inconsistent(len(vals) > 1)            # some have it, some have not: the grey tick; left alone unless clicked
            c.set_sensitive(len(have) == len(items) and not (n == 1 and any(os.path.basename(i.path).startswith('.') for i in items)))
            c.three = len(vals) > 1
            c.connect('toggled', self._attr_toggled)
            ab.pack_start(c, False, False, 0)
        self._orig = self._ticks()
        adv = Gtk.Button(label='A_dvanced...', use_underline=True)
        adv.set_size_request(75, 23)
        self.more = pages.state(path) if len(items) == 1 and path and it.kind != 'trashitem' and not it.link and have else None
        self.more_new = dict(self.more or {})
        adv.set_sensitive(self.more is not None and os.access(path, os.W_OK))
        adv.connect('clicked', self._advanced)
        ab.pack_end(adv, False, False, 0)
        self._row_widget(page, 'Attributes:', ab)
        if self.shortcut is not None:            # Win2K opens a shortcut's Properties on this tab
            nb.append_page(self.shortcut, Gtk.Label(label='Shortcut'))
        self.pages = pages.pages(it, lambda *_: self.set_response_sensitive(Gtk.ResponseType.APPLY, True)) if len(items) == 1 else []
        for p in self.pages:
            nb.append_page(p, Gtk.Label(label=p.title.strip()))
        self.show_all()
        for p in self.pages:
            if hasattr(p, 'show_share'):
                p.show_share()
        if self.shortcut is not None:
            nb.set_current_page(1)
            self.shortcut.target.grab_focus()
        for p in self.pages:
            if p.title.strip() == tab:
                nb.set_current_page(nb.page_num(p))

    def _advanced(self, *_):
        new = pages.advanced(self, self.items[0], self.more_new)
        if new is not None and new != self.more_new:
            self.more_new = new
            self.set_response_sensitive(Gtk.ResponseType.APPLY, True)

    @staticmethod
    def _attributes(path):
        """(read-only, hidden) of a file"""
        try:
            ro = ns.read_only(path)
        except OSError:
            return None
        name = os.path.basename(path)
        return ro, name.startswith('.') or name in _hidden_list(os.path.dirname(path))

    def _attr_toggled(self, c):
        """three states where the files differ: on, grey (as it was), off"""
        if getattr(c, 'busy', False):
            return
        if c.three:
            c.busy = True
            if c.get_inconsistent():                     # grey -> on or off
                c.set_inconsistent(False)
                c.set_active(True)
            elif not c.get_active():
                pass
            else:                                        # off -> grey
                c.set_inconsistent(True)
            c.busy = False
        self.set_response_sensitive(Gtk.ResponseType.APPLY, True)

    def _ticks(self):
        return tuple(None if c.get_inconsistent() else c.get_active() for c in (self.ro, self.hid))

    def _ctime(self, it):
        try:
            info = it.gfile.query_info('time::created,time::changed', 0, None)
            if info.has_attribute('time::created'):
                return info.get_attribute_uint64('time::created')
            return info.get_attribute_uint64('time::changed')
        except Exception:
            return 0

    def _row_list(self, page, rows):
        out = []
        for k, v in rows:
            out.append(self._row_widget(page, k, Gtk.Label(label=v, xalign=0, selectable=False)))
        return out

    def _row_widget(self, page, key, widget):
        b = Gtk.Box(spacing=0)
        l = Gtk.Label(label=key, xalign=0)
        l.set_size_request(75, -1)
        l.set_valign(Gtk.Align.START)
        b.pack_start(l, False, False, 0)
        if isinstance(widget, Gtk.Label):
            widget.set_line_wrap(True)
            widget.set_max_width_chars(36)
            widget.set_ellipsize(0)
        b.pack_start(widget, True, True, 0)
        b.set_margin_bottom(7)
        page.pack_start(b, False, False, 0)
        return widget

    def _count_async(self, paths, labels):
        def work():
            tot = disk = nf = nd = 0
            stack = list(paths)
            first = True
            while stack:
                p = stack.pop()
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if not first or len(paths) > 1:
                        nd += 1
                    try:
                        for e in os.scandir(p):
                            stack.append(e.path)
                    except OSError:
                        pass
                else:
                    nf += 1
                    tot += st.st_size
                    disk += st.st_blocks * 512
                first = False
            def ui():
                labels[0].set_text('%s (%s)' % (ns.fmt_bytes(tot), ns.fmt_bytes_exact(tot)))
                if len(labels) > 1:
                    labels[1].set_text('%s (%s)' % (ns.fmt_bytes(disk), ns.fmt_bytes_exact(disk)))
                if len(labels) > 2:
                    labels[2].set_text('%d Files, %d Folders' % (nf, nd))
                return False
            GLib.idle_add(ui)
        threading.Thread(target=work, daemon=True).start()

    def _change_app(self, ct):
        if not ct:
            return
        # shell2/: the Win2K Open With box; --type makes the choice the default for this kind of file
        def done(p, res):
            p.wait_finish(res)
            app = Gio.AppInfo.get_default_for_type(ct, False)
            if app is not None and self.get_realized():
                self.opens_l.set_text(app.get_display_name())
                if self.opens_i is not None:
                    self.opens_i.set_from_gicon(app.get_icon() or Gio.ThemedIcon.new('application-x-executable'),
                                                Gtk.IconSize.MENU)
        Gio.Subprocess.new(['ment2k-openwith', '--type', ct], Gio.SubprocessFlags.STDOUT_SILENCE).wait_async(None, done)

    def _apply(self):
        it = self.items[0]
        path = it.path
        if self.shortcut is not None and not self.shortcut.apply():
            return False
        before = ns.shared_folders()
        for p in self.pages:                     # Sharing and Security: a page that could not do it keeps the window open
            if p.apply() is False:
                return False
        if ns.shared_folders() != before and hasattr(self.get_transient_for(), 'refresh'):
            self.get_transient_for().refresh(keep=True)          # the hand under the folder
        if self.more is not None and self.more_new != self.more:
            try:
                pages.store(path, {k: v for k, v in self.more_new.items() if v != self.more[k]})
                self.more = dict(self.more_new)
            except OSError as e:
                from fileops import msgbox, OK
                msgbox(self, 'Error Applying Attributes', 'An error occurred applying attributes to the file:\n\n%s\n\n%s' % (
                       ns.win_path(Gio.File.new_for_path(path).get_uri(), full=True), e.strerror or e), 'dialog-error', (OK,))
                return False
        now = self._ticks()
        change = [n if n is not None and n != o else None for n, o in zip(now, self._orig)]
        if change != [None, None]:
            paths = [i.path for i in self.items if i.path]
            dirs = [i for i in self.items if i.is_dir and not i.link and i.path]
            deep = self._ask_deep(change, len(self.items) == 1) if dirs else False
            if deep is None:
                return False
            bad = _set_attributes(paths, change, deep)
            if bad:
                from fileops import msgbox, OK
                msgbox(self, 'Error Applying Attributes', 'An error occurred applying attributes to the file:\n\n%s\n\nAccess is denied.' %
                       ns.win_path(Gio.File.new_for_path(bad).get_uri(), full=True), 'dialog-error', (OK,))
            self._orig = now
            win = self.get_transient_for()
            if hasattr(win, 'refresh'):
                win.refresh(keep=True)
        if path and len(self.items) == 1:
            new = self.name_e.get_text()
            if new and new != it.name and self.name_e.get_sensitive():
                win = self.get_transient_for()
                if hasattr(win, 'ops'):
                    win.ops.rename(self, it, new)
        self.set_response_sensitive(Gtk.ResponseType.APPLY, False)

    def _ask_deep(self, change, one):
        """shell32 dialog 1056.  True: with everything inside; None: Cancel"""
        what = 'this folder' if one else 'the selected items'
        words = [w for v, on, off in zip(change, ('set read-only', 'hide'), ('unset read-only', 'unhide')) if v is not None for w in (on if v else off,)]
        d = Gtk.Dialog(title='Confirm Attribute Changes', transient_for=self, modal=True)
        d.set_resizable(False)
        d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=11, spacing=0)
        put = lambda w, left=0, top=0: (w.set_margin_start(left), w.set_margin_top(top), box.pack_start(w, False, False, 0))
        put(Gtk.Label(label='You have chosen to make the following attribute change(s):', xalign=0))
        put(Gtk.Label(label=', '.join(words), xalign=0), 42, 9)
        put(Gtk.Label(label='Do you want to apply this change to %s only, or do you want to apply it to all subfolders and files as well?' % what,
                      xalign=0, wrap=True, max_width_chars=58), 0, 12)
        a = Gtk.RadioButton.new_with_label(None, 'Apply changes to %s only' % what)
        b = Gtk.RadioButton.new_with_label_from_widget(a, 'Apply changes to %s, subfolders and files' % what)
        put(a, 42, 9)
        put(b, 42, 6)
        d.get_content_area().add(box)
        for text, r in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL)):
            d.add_button(text, r).set_size_request(75, 23)
        aa = d.get_action_area()
        aa.set_layout(Gtk.ButtonBoxStyle.END)
        aa.set_spacing(6)
        aa.set_margin_end(11); aa.set_margin_bottom(11)
        d.set_default_response(Gtk.ResponseType.OK)
        d.show_all()
        r, deep = d.run(), b.get_active()
        d.destroy()
        return deep if r == Gtk.ResponseType.OK else None

    def _response(self, d, r):
        if r in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
            if self._apply() is False:          # the box stays open, as in Win2K
                self.stop_emission_by_name('response')
                return
        if r != Gtk.ResponseType.APPLY:
            self.destroy()
