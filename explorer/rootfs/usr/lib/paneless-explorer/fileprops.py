# PANELESS Explorer - Properties of files and folders on their original pages (shell32.dll): 1041 a file, 1044 a folder, 1042 several
# items, 1047 an item in the Recycle Bin, 1040 the Shortcut tab, 1056 the question about subfolders. Loaded with the first Properties
# window (props.PropertiesDialog); the pages Sharing and Security come from pages.py.
import os
import stat
import threading
from gi.repository import Gtk, Gio, GLib
from cplbase import cpl
import w2kdlg
from w2kdlg import DlgPage, S, add_page, fit_sheet
import launching
import pages
import props
import shellns as ns
import summarypage

ICON, NAME, NAME2, COUNT = 13057, 13156, 102, 14113                       # control numbers of the pages
TYPE, PLACE, SIZE, DISK = 13059, 13065, 13064, 13106
APP_ICON, APP_KEY, APP, CHANGE = 13108, 13152, 13153, 13155
CREATED, MODIFIED, ACCESSED, DELETED = 13072, 13073, 13074, 13079
READONLY, HIDDEN, ARCHIVE, ADVANCED = 13075, 13076, 13077, 13154


def picture(img, gicon, size=32):
    img.set_from_gicon(gicon, Gtk.IconSize.DND if size > 16 else Gtk.IconSize.MENU)
    img.set_pixel_size(size)
    img.set_halign(Gtk.Align.START)
    img.set_valign(Gtk.Align.START)


def value(n):
    return '%s (%s)' % (ns.fmt_bytes(n), ns.fmt_bytes_exact(n))


def enter_is_ok(page):
    for w in page.w.values():
        if isinstance(w, Gtk.Entry):
            w.set_activates_default(True)


class ShortcutPage(DlgPage):
    """The Shortcut tab of a program shortcut (.desktop) or of a link to a file or folder"""

    def __init__(self, sheet, it):
        self.path, self.kf = it.path, None
        if it.kind == 'launcher':
            self.kf = GLib.KeyFile()
            try:
                self.kf.load_from_file(self.path, GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)
            except GLib.Error:
                self.kf = None
        super().__init__('shell32', '1040', custom={
            13316: lambda _c: launching.KeyBox(self.stored(launching.KEY) if self.kf is not None else '', self.path)})
        self.sheet, self.name = sheet, it.name
        self.run0, self.as0, self.new_icon = 'normal', False, None
        self.codes, self.real, self.head, self.place = '', [], '', None
        target, start, comment, self.file = '', '', '', None
        if it.kind == 'launcher':
            link = it.extra.get('type') == 'Link'
            kind = 'Internet Shortcut' if link else 'Application'
            start, comment = self.stored('Path'), self.stored('Comment')
            if link:
                target = it.extra.get('url') or ''
            else:
                self.run0, cmd = launching.split_run(self.stored('Exec') or it.extra.get('exec', ''))
                self.as0, cmd = launching.split_as(cmd)
                target = self.windows_command(cmd)
        else:
            self.file = os.path.realpath(self.path)
            kind = 'File Folder' if os.path.isdir(self.file) else ns.type_name(
                Gio.content_type_guess(self.file, None)[0], os.path.basename(self.file), False)
            target = ns.fs_location(Gio.File.new_for_path(self.file).get_uri()).rstrip('\\') + '\\' + os.path.basename(self.file)
        edit = self.kf is not None and os.access(self.path, os.W_OK)
        prog = edit and it.extra.get('type') != 'Link'
        place = self.place if self.place is not None else os.path.basename(os.path.dirname(self.file or ''))
        fixed = props.OURS in target.lower()               # a command of ours that has no Windows name
        if fixed:
            target = it.name + '.exe'
        if fixed or props.OURS in place.lower():
            place = 'system32'
        picture(self.w[ICON], it.gicon or Gio.ThemedIcon.new('text-x-generic'))
        for n, text in ((NAME2, it.name), (TYPE, kind), (PLACE, place), (13058, target), (12290, start), (13313, comment)):
            self.text(n, text)
        self.combo(13320, ('Normal window', 'Minimized', 'Maximized'))
        self.w[13320].set_active(launching.RUN.index(self.run0))
        self.check(13321, self.as0)                        # the box above it is for 16-bit programs only: greyed in the template
        for n, on in ((13058, edit and not fixed), (12290, prog), (13316, edit), (13320, prog), (13313, edit), (13321, prog)):
            self.sensitive(n, on)
        self.click(13318, lambda: Gio.Subprocess.new(['paneless-explorer', '--select', self.file], 0))
        self.sensitive(13318, self.can_find())
        self.click(13319, self.change_icon)
        self.sensitive(13319, edit)
        enter_is_ok(self)
        self.orig = self.values()
        self.watch(sheet.changed, (13058, 12290, 13316, 13320, 13313, 13321))

    def stored(self, key):
        try:
            return self.kf.get_locale_string('Desktop Entry', key, None) or ''
        except (GLib.Error, AttributeError):
            return ''

    def change_icon(self):
        new = launching.ChangeIcon(self.sheet, self.new_icon or self.stored('Icon')).pick()
        if new:
            self.new_icon = new
            picture(self.w[ICON], Gio.FileIcon.new(Gio.File.new_for_path(new)) if new.startswith('/') else Gio.ThemedIcon.new(new))
            self.sheet.changed()

    def windows_command(self, text):
        """an Exec= line as Windows shows it: our programs by their Windows name, field codes left out"""
        try:
            argv = props.shlex.split(text)
        except ValueError:
            argv = text.split()
        self.codes = ' '.join(w for w in argv if len(w) == 2 and w[0] == '%' and w[1] != '%')
        argv = [w for w in argv if not (len(w) == 2 and w[0] == '%' and w[1] != '%')]
        if not argv:
            return ''
        if len(argv) > 2 and os.path.basename(argv[0]) == 'paneless-wine' and argv[1] == 'open':      # a Windows program: itself, as Windows names it
            import compat
            path = compat.unix(argv[2])
            path = compat.lnk_target(path) if path and path.lower().endswith('.lnk') else path
            if path and os.path.isfile(path):
                self.file, self.real = os.path.realpath(path), argv[:3]
                self.head = '"%s\\%s"' % (ns.fs_location(Gio.File.new_for_path(self.file).get_uri()).rstrip('\\'), os.path.basename(self.file))
                if ' ' not in self.head:
                    self.head = self.head[1:-1]
                return ' '.join([self.head] + ['"%s"' % w if ' ' in w or not w else w for w in argv[3:]])
        self.file = argv[0] if argv[0].startswith('/') else GLib.find_program_in_path(argv[0])
        found = props._windows_name(argv)
        n = found[1] if found else 1
        self.real = argv[:n]
        if found:
            self.head = props._windows_path(found[0])
            folder = props._words(self.head)[0].rsplit('\\', 2)[-2]
            self.place = 'WINNT' if folder == '%SystemRoot%' else folder
        else:
            self.head = '"%s"' % argv[0] if ' ' in argv[0] else argv[0]
        return ' '.join([self.head] + ['"%s"' % w if ' ' in w or not w else w for w in argv[n:]])

    def real_command(self, text):
        """the other way round: the words to run, or None when there is no such program"""
        words, head = props._words(text), props._words(self.head)
        if [w.lower() for w in words[:len(head)]] == [w.lower() for w in head]:
            return self.real + words[len(head):]
        return props.real_command(words)

    def can_find(self):
        """Find Target shows the folder of the program; not one where our programs lie under their file names"""
        if self.place is not None or not self.file or not os.path.exists(self.file) or props.OURS in self.file:
            return False
        try:
            return not any(props.OURS in n for n in os.listdir(os.path.dirname(self.file)))
        except OSError:
            return False

    def values(self):
        return (self.text(13058).strip(), self.text(12290).strip(), self.text(13313), self.w[13316].accel,
                launching.RUN[self.w[13320].get_active()], self.new_icon, self.check(13321))

    def apply(self):
        """True when there is nothing (more) to save"""
        new = self.values()
        if self.kf is None or new == self.orig:
            return True
        if new[0] != self.orig[0]:                           # an unchanged Target leaves the command alone
            link = self.kf.get_string('Desktop Entry', 'Type') == 'Link'
            real = [new[0]] if link and new[0] else None if link else self.real_command(new[0])
            if not real:
                from fileops import msgbox
                msgbox(self.sheet, self.name, "The name '%s' specified in the Target box is not valid. Make sure the path "
                       "and filename are correct." % (new[0] if link else (props._words(new[0]) or [''])[0]), 'dialog-error')
                self.sheet.notebook.set_current_page(self.sheet.notebook.page_num(self))
                self.w[13058].grab_focus()
                return False
            self.kf.set_string('Desktop Entry', 'URL' if link else 'Exec', new[0] if link else
                               ' '.join([props._exec_word(w) for w in real] + ([self.codes] if self.codes else [])))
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
        trusted = props._trusted(self.path)
        try:
            self.kf.save_to_file(self.path)
        except GLib.Error as e:
            from fileops import msgbox
            msgbox(self.sheet, 'Shortcut', 'Unable to save changes to this shortcut.\n\n%s' % e.message, 'dialog-error')
            return False
        if trusted:
            props._trusted(self.path, True)
        if new[3] != self.orig[3]:
            launching.set_key(self.path, self.orig[3], new[3])
        self.new_icon = None
        self.orig = new[:5] + (None, new[6])
        return True


class FileProperties(cpl.Sheet):
    def __init__(self, parent, items, folder_uri=None, tab=None):
        self.items, self.win, self.closed = items, parent, False
        it = items[0]
        super().__init__('%s Properties' % (it.name if len(items) == 1 else S('shell32', 8713, '%s, ...') % it.name), None,
                         apply_cb=self.save, main=False)
        if parent is not None:
            self.set_transient_for(parent)
        self.connect('destroy', lambda *_: setattr(self, 'closed', True))
        in_bin = it.kind == 'trashitem' and len(items) == 1
        self.shortcut = self.ctype = None
        n = '1042' if len(items) > 1 else '1047' if in_bin else '1044' if it.is_dir and not it.link else '1041'
        self.gen = p = DlgPage('shell32', n)
        {'1042': self.several, '1047': self.deleted, '1044': self.folder, '1041': self.file}[n](p, it)
        self.attributes(p, in_bin)
        enter_is_ok(p)
        add_page(self, p)
        if n == '1041' and it.path and (it.kind == 'launcher' or it.link):
            self.shortcut = add_page(self, ShortcutPage(self, it))
        self.extra = pages.pages(it, self.changed) if len(items) == 1 else []
        first, last = summarypage.pages(items, self.changed)                   # Version, Summary
        self.extra = first + self.extra + last
        for x in self.extra:
            add_page(self, x)
        fit_sheet(self, p.get_size_request()[0])
        self.show_all()
        for x in self.extra:
            if hasattr(x, 'show_share'):
                x.show_share()
        if self.shortcut is not None:                      # Windows 2000 opens a shortcut's Properties on this tab
            self.notebook.set_current_page(1)
        for x in self.extra:
            if x.title.strip() == tab:
                self.notebook.set_current_page(self.notebook.page_num(x))

    # ---- the General pages
    def named(self, p, it):
        picture(p.w[ICON], it.gicon or Gio.ThemedIcon.new('text-x-generic'))
        p.text(NAME, it.name)
        p.sensitive(NAME, it.kind in ('file', 'launcher'))
        p.w[NAME].connect('changed', self.changed)

    def several(self, p, it):
        p.icon(ICON, 'shell32-133-32')
        types = {i.tname for i in self.items}
        p.text(TYPE, S('shell32', 8707, 'All of type ') + types.pop() if len(types) == 1 else S('shell32', 8705, 'Multiple Types'))
        homes = {i.gfile.get_parent().get_uri() for i in self.items if i.gfile is not None and i.gfile.get_parent()}
        p.text(PLACE, S('shell32', 8706, 'All in ') + ns.win_path(homes.pop(), full=True) if len(homes) == 1 else
               S('shell32', 8709, 'Various Folders'))
        self.count([i.path for i in self.items if i.path], p, SIZE, DISK, COUNT)

    def deleted(self, p, it):
        picture(p.w[ICON], it.gicon or Gio.ThemedIcon.new('text-x-generic'))
        p.text(NAME2, it.name)
        p.text(TYPE, it.tname)
        p.text(PLACE, ns.win_path(Gio.File.new_for_path(os.path.dirname(it.extra.get('orig') or '/')).get_uri(), full=True))
        if it.is_dir:
            self.count([self.in_trash(it)], p, SIZE)
        else:
            p.text(SIZE, value(max(0, it.size)))
        try:
            gone = GLib.DateTime.new_from_iso8601(it.extra.get('deleted', ''), GLib.TimeZone.new_local()).to_unix()
        except (GLib.Error, AttributeError, TypeError):
            gone = 0
        p.text(DELETED, ns.fmt_date_long(gone))
        p.text(CREATED, ns.fmt_date_long(self.created(it)))

    @staticmethod
    def in_trash(it):
        return os.path.join(GLib.get_user_data_dir(), 'Trash', 'files', it.gfile.get_basename())

    def folder(self, p, it):
        self.named(p, it)
        p.text(TYPE, 'File Folder')
        p.text(PLACE, ns.fs_location(it.uri) if it.path else '')
        self.count([it.path], p, SIZE, DISK, COUNT)
        p.text(CREATED, ns.fmt_date_long(self.created(it)))

    def file(self, p, it):
        self.named(p, it)
        try:
            st = os.lstat(it.path) if it.path else None
        except OSError:
            st = None
        p.text(TYPE, it.tname)
        if it.path and (it.kind == 'launcher' or it.link):  # nothing opens a shortcut: Windows 2000 says here what it is
            p.text(APP_KEY, S('shell32', 28957, 'Description:'))
            p.text(APP, it.name)
            x, _y, w, _h = p.outer[PLACE]._w2k_rect
            p.move_ctrl(APP, x=x, w=w)
            p.hide(CHANGE)
            p.hide(APP_ICON)
        else:
            self.ctype = it.info.get_content_type() if it.info else None
            self.opens_with()
            p.click(CHANGE, self.change_app)
        size = st.st_size if st else max(0, it.size)
        p.text(PLACE, ns.fs_location(it.uri))
        p.text(SIZE, value(size))
        p.text(DISK, value(st.st_blocks * 512 if st else size))
        p.text(CREATED, ns.fmt_date_long(self.created(it)))
        p.text(MODIFIED, ns.fmt_date_long(st.st_mtime if st else it.mtime))
        p.text(ACCESSED, ns.fmt_date_long(st.st_atime if st else 0))

    def opens_with(self):
        app = Gio.AppInfo.get_default_for_type(self.ctype, False) if self.ctype else None
        self.gen.text(APP, app.get_display_name() if app else S('shell32', 28956, 'Unknown application'))
        if app is not None:
            picture(self.gen.w[APP_ICON], app.get_icon() or Gio.ThemedIcon.new('application-x-executable'), 16)

    def change_app(self):
        if not self.ctype:
            return

        # shell2/: the Win2K Open With box; --type makes the choice the default for this kind of file
        def done(proc, res):
            proc.wait_finish(res)
            if not self.closed:
                try:                                       # a type nobody knew may have got a name of its own
                    self.ctype = self.items[0].gfile.query_info('standard::content-type', 0, None).get_content_type()
                except GLib.Error:
                    pass
                self.opens_with()
        Gio.Subprocess.new(['paneless-openwith', '--type', self.ctype, '--name', self.items[0].gfile.get_basename()], Gio.SubprocessFlags.STDOUT_SILENCE).wait_async(None, done)

    @staticmethod
    def created(it):
        try:
            info = it.gfile.query_info('time::created,time::changed', 0, None)
            return info.get_attribute_uint64('time::created' if info.has_attribute('time::created') else 'time::changed')
        except (GLib.Error, AttributeError):
            return 0

    def count(self, paths, p, size, disk=None, contains=None):
        """adds up what lies inside, in the background; the numbers grow while it counts, as in Windows"""
        tot = {'size': 0, 'disk': 0, 'files': 0, 'dirs': 0, 'done': False}

        def work():
            stack, first = list(paths), True
            while stack and not self.closed:
                f = stack.pop()
                try:
                    st = os.lstat(f)
                except OSError:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if not first or len(paths) > 1:
                        tot['dirs'] += 1
                    try:
                        with os.scandir(f) as inside:
                            stack.extend(e.path for e in inside)
                    except OSError:
                        pass
                else:
                    tot['files'] += 1
                    tot['size'] += st.st_size
                    tot['disk'] += st.st_blocks * 512
                first = False
            tot['done'] = True

        def shown():
            if self.closed:
                return False
            done = tot['done']
            p.text(size, value(tot['size']))
            if disk:
                p.text(disk, value(tot['disk']))
            if contains:
                p.text(contains, '{:,} Files, {:,} Folders'.format(tot['files'], tot['dirs']))
            return not done
        threading.Thread(target=work, daemon=True).start()
        GLib.timeout_add(60, lambda: shown() and GLib.timeout_add(400, shown) and False)

    # ---- attributes
    def attributes(self, p, in_bin):
        it = self.items[0]
        self.ro, self.hid = p.w[READONLY], p.w[HIDDEN]
        self.more = None
        self.more_new = {}
        if in_bin:                                         # greyed in the template: they only tell
            f = self.in_trash(it)
            have = props.attributes(f)
            for c, on in zip((self.ro, self.hid), have or (False, False)):
                c.set_active(on)
            p.check(ARCHIVE, bool(pages.dos(f) & pages.ARCHIVE))
            self.orig = self.ticks()
            return
        p.hide(ARCHIVE)                                    # on NTFS it is behind Advanced
        have = [props.attributes(i.path) for i in self.items if i.path and i.kind != 'trashitem']
        have = [h for h in have if h is not None]
        for n, c in enumerate((self.ro, self.hid)):
            vals = {h[n] for h in have}
            c.set_active(True in vals)
            c.set_inconsistent(len(vals) > 1)              # some have it, some have not: the grey tick; left alone unless clicked
            c.set_sensitive(len(have) == len(self.items) and
                            not (n == 1 and any(os.path.basename(i.path).startswith('.') for i in self.items)))
            c.three = len(vals) > 1
            c.connect('toggled', self.toggled)
        self.orig = self.ticks()
        if len(self.items) == 1 and it.path and it.kind != 'trashitem' and not it.link and have:
            self.more = pages.state(it.path)
        self.more_new = dict(self.more or {})
        p.click(ADVANCED, self.advanced)
        p.sensitive(ADVANCED, self.more is not None and os.access(it.path, os.W_OK))

    def toggled(self, c):
        """three states where the files differ: on, grey (as it was), off"""
        if getattr(c, 'busy', False):
            return
        if c.three:
            c.busy = True
            if c.get_inconsistent():                       # grey -> on or off
                c.set_inconsistent(False)
                c.set_active(True)
            elif c.get_active():                           # off -> grey
                c.set_inconsistent(True)
            c.busy = False
        self.changed()

    def ticks(self):
        return tuple(None if c.get_inconsistent() else c.get_active() for c in (self.ro, self.hid))

    def advanced(self):
        new = pages.advanced(self, self.items[0], self.more_new)
        if new is not None and new != self.more_new:
            self.more_new = new
            self.changed()

    def ask_deep(self, change, one, encrypt=None):
        """True: with everything inside; None: Cancel.  encrypt: True, False or None = no change of it"""
        what = S('shell32', 28961, 'this folder') if one else S('shell32', 28962, 'the selected items')
        words = [S('shell32', a if v else b, d).strip().rstrip(',') for v, a, b, d in
                 zip(list(change) + [encrypt], (28944, 28946, 28954), (28945, 28947, 28955), ('read-only', 'hide', 'encrypt')) if v is not None]
        d = w2kdlg.dialog(self, 'shell32', '1056')
        p = d.page
        p.w[13162].get_buffer().set_text(', '.join(words))
        for n in (13164, 13163, 13165):
            c = p.ctrl[n]
            text = c.text.replace('%s', what)
            p.text(n, text) if n == 13164 else p.w[n].get_child().set_text(text)
        p.check(13163, True)
        if encrypt:                                        # what is in an encrypted folder is encrypted here, always
            p.check(13165, True)
            p.sensitive(13163, False)
            p.w[13163].set_tooltip_text('An encrypted folder can only contain encrypted files on this disk.')
        d.show_all()
        ok, deep = d.run() == Gtk.ResponseType.OK, p.check(13165)
        d.destroy()
        return deep if ok else None

    # ---- OK / Apply
    def on_apply(self):
        if self.save() is False:                           # the window stays open, as in Windows 2000
            return False
        self.apply.set_sensitive(False)
        return True

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()

    def look_again(self):
        if hasattr(self.win, 'refresh'):
            self.win.refresh(keep=True)

    def failed(self, path, why):
        from fileops import msgbox, OK
        msgbox(self, 'Error Applying Attributes', 'An error occurred applying attributes to the file:\n\n%s\n\n%s' % (
            ns.win_path(Gio.File.new_for_path(path).get_uri(), full=True), why), 'dialog-error', (OK,))

    def save(self):
        it = self.items[0]
        path = it.path
        if self.shortcut is not None and not self.shortcut.apply():
            return False
        before = ns.shared_folders()
        for p in self.extra:                               # Sharing and Security: a page that could not do it keeps the window open
            if p.apply() is False:
                return False
        if ns.shared_folders() != before:
            self.look_again()                              # the hand under the folder
        encrypt = None
        if self.more is not None and self.more_new != self.more:
            other = {k: v for k, v in self.more_new.items() if v != self.more[k]}
            encrypt = other.pop('encrypt', None)
            try:
                if other:
                    pages.store(path, other)
                    self.more.update(other)
            except OSError as e:
                self.failed(path, e.strerror or e)
                return False
        now = self.ticks()
        change = [n if n is not None and n != o else None for n, o in zip(now, self.orig)]
        paths = [path]
        if encrypt is not None:
            import efsui
            if encrypt:
                paths = [path] if it.is_dir else efsui.which(self, path)
                if not paths:                              # Cancel in the warning
                    return False
        if change != [None, None] or encrypt is not None:
            deep = False
            if any(i.is_dir and not i.link and i.path for i in self.items) and (change != [None, None] or efsui.filled(path)):
                deep = self.ask_deep(change, len(self.items) == 1, encrypt)
                if deep is None:
                    return False
            if encrypt and not efsui.ready(self):          # Cancel in the certificate's wizard or in the password question
                return False
            if encrypt is not None:
                if change[0] is False:                     # a file that loses "Read-only" and gets encrypted: in this order
                    props._set_attributes([path], [False, None], deep)
                if not efsui.apply(self, paths, encrypt, deep or len(paths) == 1 and paths[0] != path):
                    self.look_again()
                    return False
                self.more['encrypt'] = encrypt
            bad = props._set_attributes([i.path for i in self.items if i.path], change, deep)
            if bad:
                self.failed(bad, 'Access is denied.')
            self.orig = now
            self.look_again()
        if path and len(self.items) == 1 and NAME in self.gen.w and self.gen.w[NAME].get_sensitive():
            new = self.gen.text(NAME)
            if new and new != it.name:
                return self.rename(it, new)

    def rename(self, it, new):
        """False: it kept its name, and the user has seen why"""
        ops = getattr(self.win, 'ops', None) or getattr(Gio.Application.get_default(), 'ops', None)
        if ops is None:
            import fileops
            ops = fileops.Ops()
        ext = it.extra.get('ext')                          # an extension that Folder Options hides stays
        nf = ops.rename(self, it, new + ext if ext and new.strip(' .') else new)
        if not nf:
            return False
        if isinstance(nf, Gio.File):                       # everything after Apply goes to the file under its new name
            from model import ATTRS, item_from_info
            try:
                it = item_from_info(nf.get_parent(), nf.query_info(ATTRS, 0, None))
            except GLib.Error:
                return None
            for p in self.extra + [self.shortcut] * (self.shortcut is not None):
                p.path = it.path
            self.items = [it]
        else:
            it.name = new                                  # a program shortcut: only its Name= has changed
        self.set_title('%s Properties' % it.name)
        self.look_again()
