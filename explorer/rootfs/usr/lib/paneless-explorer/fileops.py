# PANELESS Explorer - file operations with the Windows 2000 dialogs:
# Confirm File/Folder/Multiple File Delete, Confirm File Replace, the "Copying..." progress dialog with
# the flying-paper animation, error boxes, Recycle Bin restore/empty, Undo.
import errno, json, os, re, sys, threading, time, stat, traceback
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Gio, GLib, GObject, Pango
import w2kdraw as D
import shellns as ns
sys.path.append('/usr/lib/paneless')
import efs
import w2kclip                              # the real clips of shell32.dll

YES, NO, YESALL, CANCEL, OK = 1, 2, 3, 4, 5
BTN_LABEL = {YES: '_Yes', NO: '_No', YESALL: 'Yes to _All', CANCEL: 'Cancel', OK: 'OK'}


def msgbox(parent, title, text, icon='dialog-warning', buttons=(OK,), default=None, asks=False):
    """A Win2K MessageBox; the layout is libpaneless-msgbox.so's, measured on real ones."""
    from paneless_words import plain
    dlg = Gtk.MessageDialog(transient_for=parent, modal=True, text=plain(text, asks=asks), message_type={
        'dialog-error': Gtk.MessageType.ERROR, 'dialog-warning': Gtk.MessageType.WARNING, 'dialog-question': Gtk.MessageType.QUESTION,
        'dialog-information': Gtk.MessageType.INFO}.get(icon, Gtk.MessageType.OTHER))
    dlg.set_title(title)
    dlg.set_skip_taskbar_hint(True)
    for b in reversed(buttons):                                  # GTK's order: the module turns it round
        dlg.add_button(BTN_LABEL[b], b)
    dlg.set_default_response(default or buttons[0])
    dlg.show_all()
    dlg.get_widget_for_response(default or buttons[0]).grab_focus()
    r = dlg.run()
    dlg.destroy()
    return r if r in BTN_LABEL else (NO if NO in buttons and CANCEL not in buttons else CANCEL)     # Esc, Close button


BUTTON = {YES: 6, YESALL: 12807, NO: 7, CANCEL: 2}                             # their numbers in shell32's boxes


OVER = 0                  # X id of another program's window that the next questions belong to


def confirm(parent, number, text, values=(), buttons=(YES, NO), icon=None, more=None):
    """One of shell32's questions (dialogs 1011-1026).  text: the control that has the sentence, values: what stands for %1, %2, %3.
    icon: another picture than the template's; more(page) fills in the rest."""
    import pages
    pages.load()
    import w2kdlg
    d = w2kdlg.dialog(None if OVER else parent, 'shell32', str(number))
    if OVER:
        from gi.repository import GdkX11
        d.realize()
        w = GdkX11.X11Window.foreign_new_for_display(d.get_display(), OVER)
        if w is not None:                                                  # still there: the window manager puts the box over it
            d.get_window().set_transient_for(w)
    p = d.page
    d.set_skip_taskbar_hint(True)
    for n in [c.id for c in p.ctrls if 12291 <= c.id <= 12296 and c.id != text]:
        p.hide(n)
    lab, say = p.w[text], p.ctrl[text].text
    for i, v in enumerate(values, 1):
        say = say.replace('%%%d' % i, str(v))
    lab.set_text(say)
    lab.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)                       # a long name without spaces
    if icon:
        img = p.w[12304]
        img.set_from_icon_name(icon, Gtk.IconSize.DND)
        img.set_pixel_size(32)
        img.set_halign(Gtk.Align.START); img.set_valign(Gtk.Align.START)
    if len(buttons) == 2 and 12807 in p.w:                                 # Yes and No move to the places of No and Cancel
        for b, at in ((YES, 7), (NO, 2)):
            p.move_ctrl(BUTTON[b], x=p.ctrl[at].px()[0])
        for b in (YESALL, CANCEL):
            p.hide(BUTTON[b])
    if number in (1011, 1012, 1026):                                       # measured: the box is as high as its sentence needs
        x, y, w, h = p.outer[text]._w2k_rect
        now = p.ctrl[7].px()[1]
        less = max(0, now - max(74, y + lab.get_preferred_height_for_width(w)[1] + 23))
        for n in BUTTON.values():
            p.move_ctrl(n, y=now - less)
        p.make_lower(less)
    for b, n in BUTTON.items():
        if n in p.w:
            p.click(n, lambda b=b: d.response(b))
    if more:
        more(p)
    p.w[6].set_can_default(True)
    p.w[6].grab_default()
    p.w[6].grab_focus()
    d.show_all()
    r = d.run()
    d.destroy()
    return r if r in buttons else NO if CANCEL not in buttons else CANCEL       # Esc, Close button


def file_details(page, picture, line, gfile):
    """the picture of a file, its size and date in Confirm File Replace"""
    try:
        info = gfile.query_info('standard::icon,standard::size,time::modified', 0, None)
    except GLib.Error:
        return
    img = page.w[picture]
    img.set_from_gicon(info.get_icon(), Gtk.IconSize.DND)
    img.set_pixel_size(32)
    img.set_halign(Gtk.Align.START); img.set_valign(Gtk.Align.START)
    page.text(line, '%s\nmodified: %s' % (ns.fmt_bytes(info.get_size()),                 # shell32 64
                                          ns.fmt_date_long(info.get_attribute_uint64('time::modified'))))


# shell32 65-68: how a question ends
DELETE, ALL = 'Are you sure you want to delete it?', 'all its contents?'
TO_BIN, ALL_TO_BIN = 'Are you sure you want to move it to the Recycle Bin?', 'move all its contents to the Recycle Bin?'
BIN = 'user-trash-full'


def _quote(name):
    return "'%s'" % name


# ------------------------------------------------------------------------------------------------
class ChunkBar(Gtk.DrawingArea):
    """Win2K comctl32 progress bar (no PBS_SMOOTH): 1px sunken border, highlight-blue blocks."""
    def __init__(self):
        super().__init__()
        self.f = 0.0
        self.set_size_request(-1, 16)
        self.connect('draw', self._draw)

    def set_fraction(self, f):
        self.f = max(0.0, min(1.0, f))
        self.queue_draw()

    def _draw(self, w, cr):
        a = w.get_allocation()
        W, H = a.width, a.height
        D.fill(cr, 0, 0, W, H, D.FACE)
        D.fill(cr, 0, 0, W, 1, D.SHADOW)
        D.fill(cr, 0, 0, 1, H, D.SHADOW)
        D.fill(cr, 0, H - 1, W, 1, D.HILIGHT)
        D.fill(cr, W - 1, 0, 1, H, D.HILIGHT)
        iw, ih = W - 4, H - 4
        cw = max(2, (ih * 2) // 3)          # block width = 2/3 of the client height
        fillw = int(iw * self.f)
        x = 0
        while x < fillw:
            D.fill(cr, 2 + x, 2, min(cw, iw - x), ih, D.SEL)
            x += cw + 2
        return True


def insert_disk(parent, letter, icon, drive):
    """Win2K's "Insert disk" box (shell32 dialog 1024): closes by itself when a disk arrives. True = there is one"""
    dlg = Gtk.Dialog(title='Insert disk', transient_for=parent, modal=True)
    dlg.set_resizable(False)
    dlg.set_skip_taskbar_hint(True)
    dlg.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    f = Gtk.Fixed()
    f.set_size_request(341, 112)
    img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG)
    img.set_pixel_size(32)
    f.put(img, 11, 11)
    f.put(Gtk.Label(label='Please insert a disk into drive %s:.' % letter, xalign=0), 105, 11)
    b = Gtk.Button(label='Cancel')
    b.set_size_request(75, 23)
    b.connect('clicked', lambda *_: dlg.response(CANCEL))
    f.put(b, 254, 76)
    dlg.get_content_area().add(f)
    ids = [drive.connect('changed', lambda d: d.has_volumes() and dlg.response(OK))]
    dlg.show_all()
    r = dlg.run()
    for i in ids:
        drive.disconnect(i)
    dlg.destroy()
    return r == OK


def at_drive(win, uri, then):
    """then(address of its top folder) for 'drive:G', which may have to be made ready first"""
    for letter, name, root, icon, _kind, obj in ns.DRIVES.list():
        if 'drive:' + letter == uri:
            if root is not None:
                then(root.get_uri())
            else:
                ready_drive(win, uri, name, icon, obj, then)


def ready_drive(win, uri, name, icon, obj, then):
    """a drive that is not in use yet: asks for a disc or a password if need be"""
    if isinstance(obj, Gio.Drive):              # empty: a disc, card or disk can still come
        letter = uri[-1]
        if obj.has_media() and not obj.has_volumes():
            dev = ns._dev(obj)
            if ns.unformatted(dev):                       # shell32 4097, 4114; Format asks again before it erases anything
                if msgbox(win, 'Disk is not formatted', 'The disk in drive %s is not formatted.\n\nDo you want to format it now?'
                          % letter, 'dialog-warning', (YES, NO), NO) == YES:
                    try:
                        GLib.spawn_async(['paneless-cpl2', 'format', letter, '/dev/' + dev], flags=GLib.SpawnFlags.SEARCH_PATH)
                    except GLib.Error:
                        pass
                return
            msgbox(win, letter + ':\\', letter + ':\\ is not accessible.\n\nThe volume does not contain a recognized file '
                   'system. Please make sure that all required file system drivers are loaded and that the volume is '
                   'not corrupted.', 'dialog-error')
            return
        if not insert_disk(win, letter, icon, obj):
            return
        obj = next(iter(obj.get_volumes()), None)
        m = obj.get_mount() if obj else None
        if m:
            then(m.get_root().get_uri())
            return
    if isinstance(obj, Gio.Volume):
        op = Gtk.MountOperation.new(win)

        def done(v, res):
            try:
                v.mount_finish(res)
                m = v.get_mount()
                if m:
                    then(m.get_root().get_uri())
            except GLib.Error as e:
                if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.FAILED_HANDLED):
                    root = '%s:\\' % uri[-1] if uri.startswith('drive:') else name
                    msgbox(win, root, '%s is not accessible.\n\n%s' % (root, 'The password is incorrect or the device is not ready.'
                                                                       if asked else 'The device is not ready.'), 'dialog-error')
        asked = []                                    # a protected disk: the user typed a password
        op.connect('ask-password', lambda *_a: asked.append(1))
        obj.mount(Gio.MountMountFlags.NONE, op, None, done)


def bin_setting(key, default):
    """Recycle Bin Properties (cpl2's recycle.py writes them): 'nuke' = do not move files to the bin, 'confirm' = ask before"""
    try:
        with open(os.path.join(GLib.get_user_config_dir(), 'paneless', 'recyclebin.json'), encoding='utf-8') as f:
            return bool(json.load(f).get(key, default))
    except (OSError, ValueError, AttributeError):
        return default


def no_bin(files):
    """these files are removed at once: set for all drives, or for the drive they are on; a server has no Recycle Bin"""
    if any(f is not None and f.get_uri_scheme() in ns.SERVERS for f in files):
        return True
    try:
        with open(os.path.join(GLib.get_user_config_dir(), 'paneless', 'recyclebin.json'), encoding='utf-8') as f:
            d = json.load(f)
        if d.get('global', True):
            return bool(d.get('nuke', False))
        p = next((f.get_path() for f in files if f is not None and f.get_path()), None)
        return bool(p and (d.get('drives') or {}).get(ns.DRIVES.for_path(p)[0], False))
    except (OSError, ValueError, AttributeError):
        return False


class ProgressDialog(Gtk.Window):
    """'Copying...' / 'Moving...' / 'Deleting...' with Windows 2000's flying papers. kind: copy, move, recycle (into the
    Recycle Bin), delete (gone at once), empty (the Recycle Bin)"""
    asking = 0                      # a question or an error of a running job is on the screen: it must not be covered
    shown = set()

    def __init__(self, parent, title, kind='copy'):
        super().__init__(title=title)
        if parent:
            self.set_transient_for(parent)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.kind = kind
        self.cancel = Gio.Cancellable()
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        v.set_margin_start(11); v.set_margin_end(11); v.set_margin_top(6); v.set_margin_bottom(11)
        self.anim = w2kclip.Clip(kind)
        self.anim.set_halign(Gtk.Align.START)
        v.pack_start(self.anim, False, False, 0)
        self.l1 = Gtk.Label(label=' ', xalign=0)
        self.l1.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.l2 = Gtk.Label(label=' ', xalign=0)
        self.l2.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.l1.set_width_chars(52); self.l2.set_width_chars(52)
        self.l1.set_max_width_chars(52); self.l2.set_max_width_chars(52)
        v.pack_start(self.l1, False, False, 2)
        v.pack_start(self.l2, False, False, 2)
        row = Gtk.Box(spacing=11)
        self.bar = ChunkBar()
        self.bar.set_valign(Gtk.Align.CENTER)
        row.pack_start(self.bar, True, True, 0)
        b = Gtk.Button(label='Cancel')
        b.set_size_request(75, 23)
        b.connect('clicked', lambda *a: self.cancel.cancel())
        row.pack_start(b, False, False, 0)
        v.pack_start(row, False, False, 6)
        self.l3 = Gtk.Label(label=' ', xalign=0)
        v.pack_start(self.l3, False, False, 0)
        self.add(v)
        self.connect('delete-event', lambda *a: (self.cancel.cancel(), True)[1])
        self.connect('key-press-event', lambda w, ev: ev.keyval == Gdk.KEY_Escape and (self.cancel.cancel(), True)[1])
        self.start = time.time()

    def show_all(self):
        if ProgressDialog.asking:
            GLib.timeout_add(300, self._later)
            return
        ProgressDialog.shown.add(self)
        super().show_all()

    def _later(self):
        if not getattr(self, '_done', False):
            self.show_all()
        return False

    def finish(self):
        self._done = True
        ProgressDialog.shown.discard(self)
        self.destroy()

    def update(self, name, frm, to, done, total):
        self.l1.set_text(name)
        if self.kind in ('delete', 'recycle', 'empty'):
            self.l2.set_text('From %s' % _quote(frm))
        else:
            self.l2.set_text('From %s to %s' % (_quote(frm), _quote(to)))
        if total > 0:
            f = min(1.0, done / float(total))
            self.bar.set_fraction(f)
            el = time.time() - self.start
            if f > 0.02 and el > 1.5:
                rem = el * (1 - f) / f
                if rem >= 60:
                    m = int(rem // 60 + 1)
                    self.l3.set_text('%d Minute%s Remaining' % (m, '' if m == 1 else 's'))
                else:
                    s = max(1, int(rem + 0.5))
                    self.l3.set_text('%d Second%s Remaining' % (s, '' if s == 1 else 's'))
        return False


# ------------------------------------------------------------------------------------------------
def _copy_large(s, target, existed, cancel, prog, step=8 << 20):
    """Copy one large file on this computer piece by piece. GIO hands the whole file to the kernel in a single call: the bar
    stays empty and Cancel waits until the last byte. False = nothing was done, let GIO copy it."""
    src, dst = s.get_path(), target.get_path()
    if not src or not dst or not hasattr(os, 'copy_file_range'):
        return False
    try:
        st = os.lstat(src)
        if not stat.S_ISREG(st.st_mode) or st.st_size < 4 * step:
            return False
        fin = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        return False
    # as GIO does: a file that is replaced keeps its old contents until the new ones are complete
    out = os.path.join(os.path.dirname(dst), '.copy-%s' % GLib.uuid_string_random()) if existed else dst
    made = ok = False
    try:
        try:
            fout = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        except OSError:
            return False
        made = True
        done = 0
        try:
            while True:
                cancel.set_error_if_cancelled()
                try:
                    n = os.copy_file_range(fin, fout, step)
                except OSError as e:
                    if done == 0:                   # not possible between these two disks
                        return False
                    raise GLib.Error.new_literal(Gio.io_error_quark(), os.strerror(e.errno), Gio.io_error_from_errno(e.errno))
                if n == 0:
                    break
                done += n
                prog(done, st.st_size)
        finally:
            os.close(fout)
        if done < st.st_size:
            return False
        try:
            s.copy_attributes(Gio.File.new_for_path(out), Gio.FileCopyFlags.ALL_METADATA | Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None)
        except GLib.Error:
            pass
        if existed:
            try:
                os.rename(out, dst)
            except OSError as e:
                raise GLib.Error.new_literal(Gio.io_error_quark(), os.strerror(e.errno), Gio.io_error_from_errno(e.errno))
        ok = True
        return True
    finally:
        os.close(fin)
        if made and not ok:
            try:
                os.unlink(out)
            except OSError:
                pass


def _copy_encrypted(s, target, existed, cancel, prog):
    """the copy of an encrypted file is encrypted, too, wherever on this disk it goes"""
    src, dst = s.get_path(), target.get_path()
    out = os.path.join(os.path.dirname(dst), '.copy-%s' % GLib.uuid_string_random()) if existed else dst
    done, size = [0], os.path.getsize(src)

    def tick(n):
        done[0] += n
        prog(done[0], size)
    try:
        efs.put(src, out, cancel.is_cancelled, tick)
        if existed:
            os.rename(out, dst)
    except efs.Cancelled:
        cancel.set_error_if_cancelled()
    except efs.EfsError as e:
        raise GLib.Error.new_literal(Gio.io_error_quark(), e.strerror, Gio.IOErrorEnum.NO_SPACE if e.code == 112 else Gio.IOErrorEnum.FAILED) from None
    except OSError as e:
        raise GLib.Error.new_literal(Gio.io_error_quark(), os.strerror(e.errno), Gio.io_error_from_errno(e.errno)) from None


# ------------------------------------------------------------------------------------------------
class Ops(GObject.Object):
    """Runs file jobs in a worker thread (GIO sync calls + Cancellable); UI stays responsive."""
    __gsignals__ = {
        'undo-changed': (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self):
        super().__init__()
        self.undo = None      # (label, callable): the newest entry, what Edit > Undo shows
        self._undo_stack = []  # Win2K Explorer keeps the last 10 file operations
        self.jobs = 0          # running: an Open window waits for them before it leaves

    # ---- helpers that ask the user from the worker thread
    def _ask(self, fn, *args):
        ev = threading.Event()
        box = {}

        def run():
            up = list(ProgressDialog.shown)
            ProgressDialog.asking += 1
            for d in up:
                d.hide()
            if args and args[0] is None and hasattr(Gio.Application.get_default(), '_focus_new_windows'):
                Gio.Application.get_default()._focus_new_windows()       # a job of the desktop: the question must not hide behind a window
            try:
                box['r'] = fn(*args)
            except Exception as e:                  # the job must not wait for ever for an answer nobody can give
                box['e'] = e
            finally:
                ProgressDialog.asking -= 1
                ev.set()
            for d in up:
                if d in ProgressDialog.shown:
                    d.show()
            return False
        GLib.idle_add(run)
        ev.wait()
        if 'e' in box:
            raise box['e']
        return box['r']

    def _job(self, action, first, fn, parent, dlg, *args):
        """fn(parent, dlg, ...) in a thread.  However it ends, its window goes, and an error nobody expected is told, not swallowed"""
        self.jobs += 1

        def end():
            self.jobs -= 1
            dlg.finish()
            ns.touched()
            return False

        def run():
            wrong = None
            try:
                fn(parent, dlg, *args)
            except Exception as e:
                traceback.print_exc()
                wrong = e if isinstance(e, (GLib.Error, OSError)) else 'The operation could not be completed.'
            finally:
                dlg._done = True
                GLib.idle_add(end)
            if wrong is not None:
                try:
                    self._error_t(parent, action, first, wrong)
                except Exception:
                    traceback.print_exc()
        threading.Thread(target=run, daemon=True).start()

    def _set_undo(self, label, fn, what=''):
        """what: the status bar's words for it, 'Rename of 'a' to 'b'' (shell32 4192-4195).
        Push an undoable operation (Win2K: up to 10; each Undo steps one further back, there is no Redo).
        fn None forgets the history (permanent delete)."""
        if fn:
            self._undo_stack.append((label, fn, "Undo %s" % what if what else 'Undoes the previous file operation.'))
            del self._undo_stack[:-10]
        else:
            del self._undo_stack[:]
        self.undo = self._undo_stack[-1] if self._undo_stack else None
        GLib.idle_add(lambda: self.emit('undo-changed') or False)

    def do_undo(self, parent):
        if not self._undo_stack:
            return
        label, fn = self._undo_stack.pop()[:2]
        self.undo = self._undo_stack[-1] if self._undo_stack else None
        self.emit('undo-changed')
        threading.Thread(target=fn, daemon=True).start()

    # ---- copy / move / link
    @staticmethod
    def _same(a, b):
        """Both names lead to one file or folder, e.g. through a shortcut (a symbolic link here)."""
        pa, pb = (a.get_path(), b.get_path()) if a and b else (None, None)
        try:
            return bool(pa and pb) and os.path.samefile(pa, pb)
        except OSError:
            return False

    def _clash(self, s, target):
        """Copying s over target would replace a file by itself (two links to one file are fine)."""
        return self._same(s, target) and not (os.path.islink(s.get_path()) and os.path.islink(target.get_path()))

    def _error_same(self, parent, verb, s):
        self._ask(msgbox, parent, 'Error %s File or Folder' % ('Moving' if verb == 'move' else 'Copying'),
                  'Cannot %s %s: The source and destination file names are the same.' % (verb, s.get_basename()),
                  'dialog-error', (OK,))
        return None

    @staticmethod
    def _inside(dest, s):
        """dest is s itself or a folder below it, also when it was opened through a shortcut."""
        if s.equal(dest) or dest.has_prefix(s):
            return True
        ps, pd = s.get_path(), dest.get_path()
        if not ps or not pd or os.path.islink(ps):
            return False
        rs, rd = os.path.realpath(ps), os.path.realpath(pd)
        return rd == rs or rd.startswith(rs.rstrip('/') + '/')

    def transfer(self, parent, uris, dest_uri, action, undoable=True, paste=False):
        """action: 'copy' | 'move' | 'link'.  undoable=False for the jobs Undo itself starts."""
        dest = ns.gfile_for(dest_uri) if not dest_uri.startswith('file:') else Gio.File.new_for_uri(dest_uri)
        if dest_uri.startswith('trash:'):
            return self.trash(parent, [Gio.File.new_for_uri(u) for u in uris], undoable)
        if action != 'link' and dest.get_path():       # into a Briefcase: sync copies, the originals stay
            import briefcase
            if briefcase.home_of(dest.get_path()):
                import briefui
                if briefui.add(parent, uris, dest.get_path()):
                    return
        srcs = [Gio.File.new_for_uri(u) for u in uris]
        if action == 'move' and any(ns.fixed_place(s) for s in srcs):          # a share, a disk: its files stay where they are
            return self._refuse(parent, 'move', next(s for s in srcs if ns.fixed_place(s)))
        into = [s for s in srcs if self._inside(dest, s)] if action != 'link' else []      # a shortcut to C: may lie on C:
        srcs = [s for s in srcs if s not in into]
        if not paste:                          # a folder dropped on itself: the mouse only slipped
            into = [s for s in into if not self._same(s, dest)]
        if into:          # shell32 6017, 6018, 6262, 6269
            msgbox(parent, 'Error %s File or Folder' % ('Moving' if action == 'move' else 'Copying'), 'Cannot %s %s: %s' % (
                action, into[0].get_basename(), 'The destination folder is the same as the source folder.' if self._same(into[0], dest)
                else 'The destination folder is a subfolder of the source folder.'), 'dialog-error', (OK,))
        if not srcs:
            return
        if action == 'link':
            import shortcuts
            made = []
            for u in uris:
                try:
                    made.append(shortcuts.make(dest.get_path(), u))
                except (GLib.Error, OSError, TypeError) as e:
                    self._error(parent, 'Shortcut', 'Unable to create the file \'%s\'\n\n%s' % (          # shell32 8728
                        ns.display_name(u) if ns.path_of(u) or '://' not in u else u, _win_reason(e)))
                    break
            return made
        title = 'Copying...' if action == 'copy' else 'Moving...'
        dlg = ProgressDialog(parent, title, action)
        dlg_shown = [False]

        def show_later():
            if not dlg_shown[0] and dlg.get_realized() is False and not getattr(dlg, '_done', False):
                dlg.show_all()
                dlg_shown[0] = True
            return False
        GLib.timeout_add(400, show_later)     # Win2K shows the dialog only for operations that take a while
        self._job(action, srcs[0], self._transfer_worker, parent, dlg, srcs, dest, action, undoable)

    def _walk(self, f, cancel):
        """total bytes, count of a file tree"""
        try:
            info = f.query_info('standard::type,standard::size', Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, cancel)
        except GLib.Error:
            return 0, 0
        if info.get_file_type() == Gio.FileType.DIRECTORY:
            tot, cnt = 0, 1
            try:
                for ci in f.enumerate_children('standard::name', Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, cancel):
                    t, c = self._walk(f.get_child(ci.get_name()), cancel)
                    tot += t; cnt += c
            except GLib.Error:
                pass
            return tot, cnt
        return info.get_size(), 1

    def _transfer_worker(self, parent, dlg, srcs, dest, action, undoable=True):
        cancel = dlg.cancel
        state = {'done': 0, 'total': 0, 'yesall': False, 'single': len(srcs) == 1}
        moved = []
        created = []
        # fast path for moves on the same filesystem: rename, no byte counting
        for s in srcs:
            t, c = (0, 1) if action == 'move' else self._walk(s, cancel)
            state['total'] += t
        dest_disp = ns.display_name(dest.get_uri())
        for s in srcs:
            if cancel.is_cancelled():
                break
            target = dest.get_child(_old_name(s))
            if target.equal(s) or self._same(s.get_parent(), dest):
                # copy onto itself: Win2K makes "Copy of X"
                if action == 'copy':
                    target = self._copy_of(dest, s.get_basename())
                else:
                    continue
            if action == 'move' and undoable and not state.get('roall') and _read_only(s):          # shell32 1016, 1017
                kind = 'folder' if os.path.isdir(s.get_path()) else 'file'
                r = self._ask(confirm, parent, 1017 if kind == 'folder' else 1016, 12292, ('', s.get_basename()),
                              (YES, YESALL, NO, CANCEL) if len(srcs) > 1 else (YES, NO))
                if r == YESALL:
                    state['roall'] = True
                elif r == NO:
                    continue
                elif r != YES:
                    break
            existed = target.query_exists(None)
            merged = existed and target.query_file_type(0, None) == Gio.FileType.DIRECTORY
            r = self._one(parent, dlg, s, target, action, state, dest_disp)
            if r == CANCEL:
                break
            # no Undo for what went into something that was already there: it would take that along
            if r and not (merged if action == 'move' else existed):
                (moved if action == 'move' else created).append((s, target))
            if r and action == 'move':
                import briefcase
                briefcase.follow(s.get_path(), target.get_path())
        if not undoable:
            pass
        elif action == 'move' and moved:
            self._set_undo('Undo Move', lambda: GLib.idle_add(self._undo_move, moved), _undo_words('Move', [s for s, t in moved]))
        elif action == 'copy' and created:
            # to the Recycle Bin: the copies may have been changed since
            self._set_undo('Undo Copy', lambda: GLib.idle_add(self.trash, None, [t for s, t in created], False),
                           _undo_words('Copy', [s for s, t in created]))

    def _undo_move(self, moved):
        back = {}
        for s, t in moved:
            back.setdefault(s.get_parent().get_uri(), []).append(t.get_uri())
        for uri, uris in back.items():
            self.transfer(None, uris, uri, 'move', False)
        return False

    def _copy_of(self, dest, base):
        t = dest.get_child('Copy of %s' % base)
        n = 2
        while t.query_exists(None):
            t = dest.get_child('Copy (%d) of %s' % (n, base))
            n += 1
        return t

    def _one(self, parent, dlg, s, target, action, state, dest_disp):
        cancel = dlg.cancel
        try:
            info = s.query_info('standard::type,standard::size,standard::display-name',
                                Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, cancel)
        except GLib.Error as e:
            return self._error_t(parent, action, s, e)
        isdir = info.get_file_type() == Gio.FileType.DIRECTORY
        src_disp = _from(s)
        GLib.idle_add(dlg.update, info.get_display_name(), src_disp, dest_disp, state['done'], state['total'])
        if target.query_exists(cancel):
            if not state['yesall']:
                if isdir:
                    r = self._ask(confirm, parent, 1015, 12291, ('', target.get_basename()), (YES, YESALL, NO, CANCEL))
                else:
                    r = self._ask(self._replace_box, parent, target, s, state['single'])
                if r == CANCEL:
                    cancel.cancel()
                    return CANCEL
                if r == NO:
                    return None
                if r == YESALL:
                    state['yesall'] = True
        if self._clash(s, target):
            return self._error_same(parent, action, s)
        if action == 'move':
            try:
                s.move(target, Gio.FileCopyFlags.OVERWRITE | Gio.FileCopyFlags.NOFOLLOW_SYMLINKS |
                       Gio.FileCopyFlags.ALL_METADATA | Gio.FileCopyFlags.NO_FALLBACK_FOR_MOVE, cancel, None, None)
                return True
            except GLib.Error as e:
                if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_SUPPORTED) and \
                        not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.WOULD_RECURSE) and \
                        not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.WOULD_MERGE) and \
                        e.code != Gio.IOErrorEnum.EXISTS:
                    return self._error_t(parent, action, s, e)
            if s.has_uri_scheme('trash'):       # only whole items can be deleted from the Recycle Bin
                r = self._copy_tree(parent, dlg, s, target, state, dest_disp, isdir)
                if r is True:
                    bad = self._rm_tree(s)          # not cancelled half way: the whole copy is there
                    if bad:
                        return self._error_t(parent, 'delete', *bad)
                return r
            # cross-device or merge: copy, deleting each source file once its copy is complete
            return self._copy_tree(parent, dlg, s, target, state, dest_disp, isdir, True)
        return self._copy_tree(parent, dlg, s, target, state, dest_disp, isdir)

    def _replace_box(self, parent, target, src, single=False):
        def more(p):
            file_details(p, 12300, 12302, target)
            file_details(p, 12301, 12303, src)
        return confirm(parent, 1014, 12292 if _read_only(target) else 12291, ('', target.get_basename()),
                       (YES, NO) if single else (YES, YESALL, NO, CANCEL), more=more)

    def _copy_tree(self, parent, dlg, s, target, state, dest_disp, isdir, moving=False):
        """True: all of s was copied (moving: and removed from its old place). None: something was skipped
        or failed; that part stays in the source."""
        cancel = dlg.cancel
        verb = 'move' if moving else 'copy'
        if self._clash(s, target):
            return self._error_same(parent, verb, s)
        if isdir:
            made = True
            try:
                target.make_directory(cancel)
            except GLib.Error as e:
                if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.EXISTS) or \
                        target.query_file_type(0, None) != Gio.FileType.DIRECTORY:
                    return self._error_t(parent, verb, s, e)
                made = False
            try:
                kids = list(s.enumerate_children('standard::name,standard::type,standard::size,standard::display-name',
                                                 Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, cancel))
            except GLib.Error as e:
                return self._error_t(parent, verb, s, e)
            complete = True
            for ci in kids:
                if cancel.is_cancelled():
                    return CANCEL
                c = s.get_child(ci.get_name())
                t = target.get_child(ci.get_name())
                GLib.idle_add(dlg.update, ci.get_display_name(), ns.display_name(s.get_uri()), dest_disp,
                              state['done'], state['total'])
                cdir = ci.get_file_type() == Gio.FileType.DIRECTORY
                if t.query_exists(cancel) and not cdir and not state['yesall']:
                    r = self._ask(self._replace_box, parent, t, c)
                    if r == CANCEL:
                        cancel.cancel()
                        return CANCEL
                    if r == NO:
                        complete = None
                        continue
                    if r == YESALL:
                        state['yesall'] = True
                r = self._copy_tree(parent, dlg, c, t, state, dest_disp, cdir, moving)
                if r == CANCEL:
                    return CANCEL
                if r is not True:
                    complete = None
            if made:
                try:        # permissions and dates of the folder itself (a private folder stays private)
                    s.copy_attributes(target, Gio.FileCopyFlags.ALL_METADATA, None)
                except GLib.Error:
                    pass
            if moving and complete:
                try:
                    s.delete(None)      # fails, harmlessly, if something new appeared in it
                except GLib.Error as e:
                    return self._error_t(parent, 'delete', s, e)
            return complete
        base = state['done']
        existed = target.query_exists(None)

        def prog(cur, tot, *a):
            state['done'] = base + cur
            if int(time.time() * 10) % 2 == 0:
                GLib.idle_add(dlg.update, s.get_basename(), _from(s),
                              dest_disp, state['done'], state['total'])
        try:
            if s.get_path() and target.get_path() and not os.path.islink(s.get_path()) and efs.keeps(s.get_path(), os.path.dirname(target.get_path())):
                _copy_encrypted(s, target, existed, cancel, prog)
            elif not _copy_large(s, target, existed, cancel, prog):
                s.copy(target, Gio.FileCopyFlags.OVERWRITE | Gio.FileCopyFlags.NOFOLLOW_SYMLINKS |
                       Gio.FileCopyFlags.ALL_METADATA, cancel, prog, None)
        except GLib.Error as e:
            if not existed:             # remove the partial copy, never a file that was there before
                try:
                    target.delete(None)
                except GLib.Error:
                    pass
            if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED):
                return CANCEL
            return self._error_t(parent, verb, s, e)
        if moving:
            try:
                s.delete(None)
            except GLib.Error as e:
                return self._error_t(parent, 'delete', s, e)
        return True

    def _rm_tree(self, f, cancel=None):
        """None, or (file, error): as in Windows it ends at the first one that cannot be deleted; Cancel ends it before the next file"""
        try:
            info = f.query_info('standard::type', Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, cancel)
            if info.get_file_type() == Gio.FileType.DIRECTORY:
                if ns.fixed_place(f):               # a disk mounted inside a folder keeps its files
                    return f, GLib.Error.new_literal(Gio.io_error_quark(), 'busy', Gio.IOErrorEnum.BUSY)
                for ci in list(f.enumerate_children('standard::name', Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, cancel)):
                    bad = self._rm_tree(f.get_child(ci.get_name()), cancel)
                    if bad:
                        return bad
            f.delete(cancel)
        except GLib.Error as e:
            return f, e
        return None

    def _refuse(self, parent, action, f):
        self._error(parent, ERROR_TITLE[action], 'Cannot %s %s: Access is denied.' % (action, _shown_name(f)))

    def _error_t(self, parent, action, s, e):
        if _cancelled(e):                           # what the user wanted is no error
            return CANCEL
        self._ask(msgbox, parent, ERROR_TITLE.get(action, 'Error'), 'Cannot %s %s: %s' % (action, _shown_name(s), _win_reason(e)),
                  'dialog-error', (OK,))
        return None

    def _error(self, parent, title, text):
        msgbox(parent, title, text, 'dialog-error', (OK,))

    # ---- delete
    def confirm_delete(self, parent, items, permanent):
        """the items to delete; [] when the user said No. Read-only files and programs are asked about one by one."""
        def ask(it, buttons):                                        # shell32 dialog 1011
            return confirm(parent, 1011, 12292 if why[it] == 'ro' else 12294, (it.name, '', DELETE if permanent else TO_BIN), buttons,
                           None if permanent else BIN)

        quiet = not bin_setting('confirm', True)

        def special(it):
            p = it.gfile.get_path() if it.gfile is not None and not it.is_dir and it.kind != 'trashitem' else None
            if not p or os.path.islink(p) or not os.path.exists(p):
                return None
            return 'ro' if not os.access(p, os.W_OK) else 'exe' if (permanent or quiet is False) and p.lower().endswith(('.exe', '.com', '.bat', '.cmd', '.pif')) else None
        why = {it: special(it) for it in items}
        ro = [it for it in items if why[it]]
        if len(items) == 1 and items[0].kind == 'launcher' and (permanent or not quiet) and _program_of(items[0].path):
            return list(items) if self._confirm_shortcut(parent, items[0], permanent) else []
        if len(items) == 1 and ro:
            return list(items) if ask(items[0], (YES, NO)) == YES else []
        if not self._confirm_delete(parent, items, permanent):
            return []
        skip = []
        for it in ro:
            r = ask(it, (YES, YESALL, NO, CANCEL))
            if r == YESALL:
                break
            if r == NO:
                skip.append(it)
            elif r != YES:                  # Cancel, Esc or the Close button
                return []
        return [it for it in items if it not in skip]

    def _confirm_shortcut(self, parent, it, permanent):
        """shell32 dialog 1025"""
        def more(p):
            x, y, w, h = p.outer[12325]._w2k_rect
            ex = Gtk.Label(xalign=0, yalign=0, wrap=True, max_width_chars=1)
            ex.set_markup('To uninstall %s, use <a href="appwiz">Add/Remove Programs</a> in Control Panel.' % GLib.markup_escape_text(it.name))
            ex.connect('activate-link', go)
            p.hide(12325)
            ex.set_size_request(w, h)
            ex._w2k_rect = (x, y, w, h)
            p.put(ex, x, y)
            p.icon(12326, 'appwiz-1500-32')

        def go(ex, *a):
            if parent is not None and hasattr(parent, 'app'):
                parent.app.launch_cpl('appwiz')
            ex.get_toplevel().response(Gtk.ResponseType.DELETE_EVENT)
            return True
        return confirm(parent, 1025, 12296, (it.name,), icon=None if permanent else BIN, more=more) == YES

    def _confirm_delete(self, parent, items, permanent):
        n = len(items)
        if n == 0:
            return False
        if not permanent and not bin_setting('confirm', True):
            return True
        icon = None if permanent else BIN
        it = items[0]
        if n > 1:
            return confirm(parent, 1013, 12295 if permanent else 12291, (n,), icon=icon) == YES
        if it.is_dir and not it.link:
            return confirm(parent, 1012, 12291, (it.name, '', ALL if permanent else ALL_TO_BIN), icon=icon) == YES
        return confirm(parent, 1011, 12295 if permanent else 12291, (it.name,), icon=icon) == YES

    def trash(self, parent, files, undoable=True):
        if any(ns.fixed_place(f) for f in files):
            return self._refuse(parent, 'delete', next(f for f in files if ns.fixed_place(f)))
        dlg = ProgressDialog(parent, 'Deleting...', 'recycle')
        GLib.timeout_add(500, lambda: (not getattr(dlg, '_done', False)) and dlg.show_all() and False)
        self._job('delete', files[0] if files else None, self._trash_worker, parent, dlg, files, undoable)

    def _trash_worker(self, parent, dlg, files, undoable=True):
        done = []
        for i, f in enumerate(files):
            if dlg.cancel.is_cancelled():
                break
            GLib.idle_add(dlg.update, f.get_basename(), _from(f), '', i, len(files))
            try:
                f.trash(dlg.cancel)
                done.append(f.get_path())
            except GLib.Error as e:
                if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_SUPPORTED):
                    r = self._ask(msgbox, parent, 'Confirm File Delete',
                                  'The file %s cannot be moved to the Recycle Bin.\n\nDo you want to delete it '
                                  'instead?' % _quote(f.get_basename()), 'edit-delete', (YES, NO))
                    if r == YES:
                        bad = self._rm_tree(f, dlg.cancel)
                        if bad:
                            self._error_t(parent, 'delete', *bad)
                else:
                    self._error_t(parent, 'delete', f, e)
        if done and undoable:
            self._set_undo('Undo Delete', lambda: self._restore_paths(done),
                           _undo_words('Delete', [Gio.File.new_for_path(p) for p in done if p]))

    def delete(self, parent, files, kind='delete'):
        if any(ns.fixed_place(f) for f in files):
            return self._refuse(parent, 'delete', next(f for f in files if ns.fixed_place(f)))
        dlg = ProgressDialog(parent, 'Deleting...', kind)
        GLib.timeout_add(500, lambda: (not getattr(dlg, '_done', False)) and dlg.show_all() and False)

        def work(parent, dlg):
            for i, f in enumerate(files):
                if dlg.cancel.is_cancelled():
                    break
                GLib.idle_add(dlg.update, f.get_basename(), _from(f), '', i, len(files))
                bad = self._rm_tree(f, dlg.cancel)
                if bad:
                    self._error_t(parent, 'delete', *bad)
                    break
            self._set_undo(None, None)
        self._job('delete', files[0] if files else None, work, parent, dlg)

    # ---- recycle bin
    def _trash_items(self):
        out = []
        t = Gio.File.new_for_uri(ns.TRASH)
        try:
            for info in t.enumerate_children('standard::name,trash::orig-path,trash::deletion-date', 0, None):
                out.append((t.get_child(info.get_name()), info.get_attribute_byte_string('trash::orig-path'),
                            info.get_attribute_as_string('trash::deletion-date') or ''))
        except GLib.Error:
            pass
        return out

    def _restore_paths(self, paths):
        want = set(paths)
        items = sorted(self._trash_items(), key=lambda x: x[2], reverse=True)
        for f, orig, dd in items:
            if orig in want:
                want.discard(orig)
                self._restore_one(f, orig)

    def _restore_one(self, f, orig):
        if not orig:
            return
        dst = Gio.File.new_for_path(orig)
        par = dst.get_parent()
        try:
            if par and not par.query_exists(None):
                par.make_directory_with_parents(None)
            f.move(dst, Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None)
        except GLib.Error as e:
            GLib.idle_add(lambda: msgbox(None, 'Error Restoring File', 'Cannot restore %s: %s' %
                                         (os.path.basename(orig), _win_reason(e)), 'dialog-error') and False)

    def restore(self, items):
        def work():
            for it in items:
                self._restore_one(it.gfile, it.extra.get('orig'))
        threading.Thread(target=work, daemon=True).start()

    def empty_trash(self, parent):
        n = ns.trash_count()
        if n == 0:
            return
        if n == 1:
            items = self._trash_items()
            nm = os.path.basename(items[0][1]) if items and items[0][1] else 'this item'
            ok = confirm(parent, 1011, 12295, (nm,)) == YES
        else:
            ok = confirm(parent, 1013, 12294) == YES
        if not ok:
            return
        files = [f for f, o, d in self._trash_items()]
        self.delete(parent, files, 'empty')

    # ---- rename / new
    def rename(self, parent, item, new):
        """the new file; True: a shortcut got its name; False: not renamed, and the user has seen why"""
        if not new.strip(' .'):
            msgbox(parent, 'Rename', 'You must type a filename.', 'dialog-error', (OK,))          # shell32 4123
            return False
        bad = set('\\/:*?"<>|')
        if any(c in bad for c in new):
            msgbox(parent, 'Rename', 'A filename cannot contain any of the following characters:\n'
                   '        \\ / : * ? " < > |', 'dialog-error', (OK,))
            return False
        if item.kind == 'drive':
            return False
        old = item.gfile.get_basename()
        if item.kind == 'launcher':
            # renaming a launcher changes its Name=, like a Win2K shortcut
            try:
                kf = GLib.KeyFile()
                kf.load_from_file(item.path, GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)
                for k in kf.get_keys('Desktop Entry')[0]:          # a translated name would still show the old one
                    if k.startswith('Name['):
                        kf.remove_key('Desktop Entry', k)
                kf.set_string('Desktop Entry', 'Name', new)
                from props import _trusted
                known = _trusted(item.path)
                kf.save_to_file(item.path)
                if known:
                    _trusted(item.path, True)
                return True
            except GLib.Error as e:
                msgbox(parent, 'Error Renaming File or Folder', 'Cannot rename %s: %s' % (item.name, _win_reason(e)),
                       'dialog-error')
                return False
        oe = os.path.splitext(old)[1].lower()
        ne = os.path.splitext(new)[1].lower()
        if not item.is_dir and oe != ne and oe:
            if msgbox(parent, 'Rename', 'If you change a filename extension, the file may become unusable.\n\n'
                      'Are you sure you want to change it?', 'dialog-warning', (YES, NO)) != YES:
                return False
        p = item.path
        if p and not os.path.islink(p) and not item.is_dir and not os.access(p, os.W_OK) and os.access(os.path.dirname(p), os.W_OK) and \
                confirm(parent, 1018, 12292, (old, new)) != YES:
            return False
        try:
            nf = item.gfile.set_display_name(new, None)
        except GLib.Error as e:
            if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.EXISTS):
                isdir = os.path.isdir(os.path.join(os.path.dirname(p or ''), new))
                msgbox(parent, 'Error Renaming File or Folder', 'Cannot rename %s: %s' % (item.name, (        # shell32 6270, 6272
                       'There is already a file with the same name as the folder name you specified. Specify a different name.'
                       if item.is_dir and not isdir else
                       'There is already a folder with the same name as the file name you specified. Specify a different name.'
                       if isdir and not item.is_dir else
                       'A file with the name you specified already exists. Specify a different filename.')), 'dialog-error')
            else:
                msgbox(parent, 'Error Renaming File or Folder', 'Cannot rename %s: %s' % (item.name, _win_reason(e)),
                       'dialog-error')
            return False
        import briefcase
        briefcase.follow(p, nf.get_path())
        ns.touched()
        self._set_undo('Undo Rename', lambda: nf.set_display_name(old, None), "Rename of '%s' to '%s'" % (old, nf.get_basename()))
        return nf

    def new_folder(self, dest):
        d = Gio.File.new_for_uri(dest) if '://' in dest else ns.gfile_for(dest)
        t = d.get_child('New Folder')
        n = 2
        while t.query_exists(None):
            t = d.get_child('New Folder (%d)' % n)
            n += 1
        try:
            t.make_directory(None)
        except GLib.Error as e:
            msgbox(None, 'Error Creating Folder', 'Unable to create the folder \'New Folder\': %s' % _win_reason(e),
                   'dialog-error')
            return None
        return t

    def new_file(self, dest, base, ext, content=b''):
        d = Gio.File.new_for_uri(dest) if '://' in dest else ns.gfile_for(dest)
        t = d.get_child(base + ext)
        n = 2
        while t.query_exists(None):
            t = d.get_child('%s (%d)%s' % (base, n, ext))
            n += 1
        try:
            s = t.create(Gio.FileCreateFlags.NONE, None)
            if content:
                s.write_all(content, None)
            s.close(None)
        except GLib.Error as e:
            msgbox(None, 'Error Creating File', 'Unable to create the file: %s' % _win_reason(e), 'dialog-error')
            return None
        return t


def _program_of(p):
    """the launcher p starts a program (not a place or a web page)"""
    try:
        kf = GLib.KeyFile()
        kf.load_from_file(p, GLib.KeyFileFlags.NONE)
        return kf.get_string('Desktop Entry', 'Type') == 'Application'
    except (GLib.Error, TypeError):
        return False


def _read_only(f):
    p = f.get_path()
    return bool(p) and not f.has_uri_scheme('trash') and not os.path.islink(p) and os.path.exists(p) and \
        (ns.read_only(p) or not os.access(p, os.W_OK))


ERROR_TITLE = {'copy': 'Error Copying File or Folder', 'move': 'Error Moving File or Folder', 'delete': 'Error Deleting File or Folder'}


def _cancelled(e):
    return isinstance(e, GLib.Error) and e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED)


def _from(f):
    """the folder it lies in, as the progress box shows it; a share or a disk lies in none"""
    par = f.get_parent()
    return ns.display_name(par.get_uri()) if par else ''


def _shown_name(f):
    if f is None:
        return 'file'
    return ns.display_name(f.get_uri()) if ns.fixed_place(f) else _old_name(f)


def _old_name(f):
    """the name a file gets when it is put somewhere: one from the Recycle Bin has a made-up name there"""
    if f.has_uri_scheme('trash'):
        try:
            o = f.query_info('trash::orig-path', 0, None).get_attribute_byte_string('trash::orig-path')
            if o:
                return os.path.basename(o)
        except GLib.Error:
            pass
    elif f.get_basename() in (None, '', '/'):                              # a whole share or disk is copied into a folder of its name
        x = ns.netpath.split(ns.netpath.back(f.get_uri()))
        return x[1] or x[0] if x else re.sub(r'[\\/:*?"<>|]', '', ns.display_name(f.get_uri())).strip() or 'Disk'
    return f.get_basename()


def _undo_words(verb, files):
    return '%s of %s' % (verb, ', '.join("'%s'" % ns.shortcut_name(f) for f in files[:8]) + (', ...' if len(files) > 8 else ''))


def _win_reason(e):
    if isinstance(e, OSError):
        e = GLib.Error.new_literal(Gio.io_error_quark(), os.strerror(e.errno or 5), Gio.io_error_from_errno(e.errno or 5))
    q = Gio.io_error_quark()
    if not isinstance(e, GLib.Error):
        return str(e)
    if e.message.endswith(os.strerror(errno.ENOKEY)):                      # GIO has no number of its own for a file whose key is closed
        return 'Access is denied.\n\nMake sure the disk is not full or write-protected and that the file is not currently in use.'
    if e.matches(q, Gio.IOErrorEnum.PERMISSION_DENIED):
        return 'Access is denied.\n\nMake sure the disk is not full or write-protected and that the file is not currently in use.'
    if e.matches(q, Gio.IOErrorEnum.NO_SPACE) or e.message.endswith(os.strerror(errno.EDQUOT)):       # the user's quota: the same words
        return 'There is not enough free disk space.\n\nDelete one or more files to free disk space, and then try again.'
    if e.matches(q, Gio.IOErrorEnum.NOT_FOUND):
        return 'The system cannot find the file specified.'
    if e.matches(q, Gio.IOErrorEnum.BUSY):
        return 'It is being used by another person or program.\n\nClose any programs that might be using the file and try again.'
    if e.matches(q, Gio.IOErrorEnum.READ_ONLY):
        return 'The disk is write-protected.'
    if e.matches(q, Gio.IOErrorEnum.FILENAME_TOO_LONG):
        return 'The filename or extension is too long.'
    return e.message


# ------------------------------------------------------------------------------------------------
# Clipboard, interoperable with Thunar/Nautilus (x-special/gnome-copied-files)

GNOME_TARGET = 'x-special/gnome-copied-files'


class Clip:
    """Copied/cut files on the CLIPBOARD selection. PyGObject has no gtk_clipboard_set_with_data(), so an invisible
    widget owns the selection itself: the desktop (xfdesktop), other file managers and text boxes can paste too."""
    def __init__(self):
        self.cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.cut_uris = set()
        self.changed = lambda: None        # called when it takes something or loses it: the windows show what is cut
        self._uris, self._cut = [], False
        self._w = Gtk.Invisible()
        self._w.realize()
        for i, t in enumerate((GNOME_TARGET, 'text/uri-list', 'UTF8_STRING', 'text/plain;charset=utf-8', 'STRING')):
            Gtk.selection_add_target(self._w, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(t, False), min(i, 2))
        self._w.connect('selection-get', self._get)
        self._w.connect('selection-clear-event', self._lost)

    def _get(self, w, sel, info, time):
        if info == 0:
            sel.set(Gdk.Atom.intern(GNOME_TARGET, False), 8,
                    (('cut' if self._cut else 'copy') + '\n' + '\n'.join(self._uris)).encode())
        elif info == 1:
            sel.set_uris(self._uris)
        else:
            sel.set_text('\n'.join(Gio.File.new_for_uri(u).get_path() or u for u in self._uris), -1)

    def _lost(self, w, ev):
        self._uris, self._cut, self.cut_uris = [], False, set()
        self.changed()
        return False

    def set(self, uris, cut):
        self._uris, self._cut = list(uris), bool(cut)
        self.cut_uris = set(uris) if cut else set()
        # an empty list (after a Cut has been pasted) gives the clipboard up
        Gtk.selection_owner_set(self._w if uris else None, Gdk.SELECTION_CLIPBOARD, Gtk.get_current_event_time())
        self.changed()

    def get(self):
        """-> (uris, cut) or ([], False)"""
        if self._uris:
            return list(self._uris), self._cut
        sd = self.cb.wait_for_contents(Gdk.Atom.intern(GNOME_TARGET, False))
        if sd is not None and sd.get_length() > 0:
            lines = sd.get_data().decode('utf-8', 'replace').strip().split('\n')
            return [l for l in lines[1:] if l], lines[0] == 'cut'
        sd = self.cb.wait_for_contents(Gdk.Atom.intern('text/uri-list', False))
        if sd is not None:
            u = sd.get_uris()
            if u:
                return u, False
        return [], False

    def has(self, files=False):
        """something to paste: files, or text for a scrap (not for a shortcut)"""
        import scraps
        return self._has_files() or not files and scraps.available(self.cb)

    def _has_files(self):
        if self._uris:
            return True
        try:
            return self.cb.wait_is_target_available(Gdk.Atom.intern(GNOME_TARGET, False)) or \
                self.cb.wait_is_uris_available()
        except Exception:
            return False
