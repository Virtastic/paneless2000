#!/usr/bin/python3
"""sigverif: File Signature Verification (sigverif.exe, dialogs 101, 104, 105, 107).

A system file counts as signed when its contents are those of the package it was installed from: every package brings a list of
checksums that came signed from the publisher.  Changed files, and files no package knows, are the ones it lists.  Nothing is changed.
"""
import fnmatch
import glob
import hashlib
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GdkPixbuf, GdkX11, Gio, GLib, Gtk  # noqa: E402

import paneless_release  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2klist  # noqa: E402
import w2kui  # noqa: E402

INFO = '/var/lib/dpkg/info/'
SYSTEM = ('usr/bin/', 'usr/sbin/', 'usr/lib/', 'usr/libexec/', 'boot/', 'bin/', 'sbin/', 'lib/')
MOVED = ('bin/', 'sbin/', 'lib/', 'lib64/')          # these are links into usr/ now
LOG = os.path.join(GLib.get_user_data_dir(), 'paneless', 'SIGVERIF.TXT')
CAPTION = 'File Signature Verification'


def win(path):
    return 'C:' + path.replace('/', '\\')


def diverted():
    """Files a package has put in another's place: the original lies under the other name"""
    out = {}
    try:
        with open('/var/lib/dpkg/diversions', encoding='utf-8') as f:
            lines = f.read().split('\n')
        for a, b, by in zip(lines[::3], lines[1::3], lines[2::3]):
            out[a] = (b, by)
    except OSError:
        pass
    return out


def known(stop):
    """{path: (checksum, package)} of every file of every package"""
    out, div = {}, diverted()
    for lst in glob.glob(INFO + '*.md5sums'):
        if stop.is_set():
            break
        pkg = os.path.basename(lst)[:-8].split(':')[0]
        try:
            with open(lst, encoding='utf-8', errors='replace') as f:
                for line in f:
                    md5, _, rel = line.rstrip('\n').partition('  ')
                    if rel.startswith(MOVED):
                        rel = 'usr/' + rel
                    path = '/' + rel
                    to = div.get(path)
                    if to and to[1] != pkg:
                        path = to[0]
                    out[path] = (md5, pkg)
        except OSError:
            pass
    return out


def same(path, md5):
    h = hashlib.md5(usedforsecurity=False)
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest() == md5


def count(n, bad, skipped):
    return 'Files found: %d.  Signed files: %d.  Unsigned files: %d.  Files not scanned: %d.' % (n, n - len(bad) - len(skipped), len(bad), len(skipped))


class Settings(w2kui.PropertySheet):
    """Search and Logging: OK takes the settings over, or says what is wrong and stays"""
    def _ok(self):
        if self.take():
            self.destroy()


class ResultsPage(tpl.DlgPage):
    """Dialog 104. The template has the text and the button only: the list and the status bar are made by the program, and their
    places in a window of any size are the ones sigverif.exe works out (4 px frame, 19 px title)."""
    BAR = 20

    def __init__(self, tv, text):
        super().__init__('sigverif', 104)
        self.list, self.bar = w2kui.white_scroller(tv), w2kui.StatusBar((0,), grip=True)
        w2klist.full_height(self.list)
        self.bar.set(0, text)
        self.put(self.list, 0, 0)
        self.put(self.bar, 0, 0)

    def do_size_allocate(self, a):
        x, y, w, h = self.outer[1017]._w2k_rect
        bw, bh = self.outer[2]._w2k_rect[2:]
        edge = x + 4                                    # from the frame's outside to the text
        self.outer[2]._w2k_rect = (a.width + 8 - edge - bw - 2 * edge // 3, a.height + 27 - 7 * bh // 2, bw, bh)
        self.list._w2k_rect = (2 * edge // 3, 2 * h, max(1, a.width + 8 - 2 * edge), max(1, a.height + 4 - y - h - 3 * self.BAR - bh))
        self.bar._w2k_rect = (0, a.height - self.BAR, a.width, self.BAR)
        tpl.DlgPage.do_size_allocate(self, a)


class Main:
    def __init__(self):
        self.conf = {'other': False, 'pattern': '*.*', 'folder': '/usr/bin', 'sub': False, 'log': True, 'append': False, 'name': 'SIGVERIF.TXT'}
        self.stop = threading.Event()
        self.running = False
        d = self.d = tpl.dlg(None, 'sigverif', 101, custom={1008: lambda _c: Gtk.ProgressBar(), 1024: lambda _c: Gtk.Label(xalign=0, yalign=0, ellipsize=3)})
        d.set_icon_list(w2kicons.window_icons('sigverif'))
        d.set_position(Gtk.WindowPosition.CENTER)
        self.g = g = d.page
        self.side(g)
        g.w[1006].set_sensitive(True)
        g.w[1006].connect('clicked', self.start)
        g.click(1011, self.advanced)
        d.show_all()
        g.w[1008].hide()

    @staticmethod
    def side(g):
        p = os.path.join(os.path.dirname(w2kicons.__file__), 'icons')
        for base in ('/usr/local/share/paneless/admintools/icons', p):
            f = os.path.join(base, 'sigverif-side.png')
            if os.path.exists(f):
                x, y, w, h = g.outer[1000]._w2k_rect
                g.w[1000].set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(f, w, h, False))
                return

    def run(self):
        while self.d.run() == tpl.OK:
            pass
        self.stop.set()
        self.d.destroy()

    # ---- Advanced ------------------------------------------------------------------------------
    def advanced(self, *_):
        c = self.conf
        d = Settings(self.d, 'Advanced File Signature Verification Settings', width=-1, apply_button=False)
        d.set_modal(True)
        s, l = tpl.page(d, 'sigverif', 107, 'Search'), tpl.page(d, 'sigverif', 105, 'Logging')
        for p in (s, l):                                # a page with a margin of 4 px, like every property sheet
            p.set_margin_start(3)
            p.set_margin_end(1)
            p.set_margin_top(1)
            p.set_margin_bottom(3)
        d.nb.set_size_request(tpl.mx(216) + 8, tpl.my(130) + 26)
        s.combo(1013, [(p, p) for p in ('*.*', '*.exe', '*.sys', '*.ocx', '*.dll', '*.drv')], c['pattern'])
        s.text(1001, win(c['folder']))
        s.check(1003 if c['other'] else 1002, True)
        s.check(1004, c['sub'])
        l.check(1021, c['log'])
        l.check(1020 if c['append'] else 1019, True)
        l.text(1018, c['name'])
        l.sensitive(1018, False)

        def state(*_a):
            for cid in (1013, 1001, 1004, 1007):
                s.sensitive(cid, s.check(1003))
            for cid in (1020, 1019):
                l.sensitive(cid, l.check(1021))
            l.sensitive(1022, os.path.exists(LOG))

        def browse(*_a):
            f = Gtk.FileChooserDialog(title='Browse for Folder', transient_for=d, action=Gtk.FileChooserAction.SELECT_FOLDER)
            f.add_buttons('Cancel', tpl.CANCEL, 'OK', tpl.OK)
            f.set_current_folder(c['folder'])
            if f.run() == tpl.OK and f.get_filename():
                s.text(1001, win(f.get_filename()))
            f.destroy()
        s.click(1007, browse)
        l.click(1022, self.view_log)
        s.w[1003].connect('toggled', state)
        l.w[1021].connect('toggled', state)

        def take():
            folder = s.text(1001).strip()
            folder = folder[2:].replace('\\', '/') if folder[:2].upper() == 'C:' else folder
            if s.check(1003) and not os.path.isdir(folder or '-'):
                w2kui.msgbox(d, 'The selected directory is invalid.' if folder else 'Please select a directory.', 'SigVerif Error', 'error')
                return False
            c.update(other=s.check(1003), pattern=(s.w[1013].get_child().get_text().strip() or '*.*').lower(), folder=folder or '/', sub=s.check(1004),
                     log=l.check(1021), append=l.check(1020))
            return True
        d.take = take
        d.show_all()
        state()
        s.w[1003 if c['other'] else 1002].grab_focus()

    def view_log(self, *_):
        import subprocess
        subprocess.Popen(['paneless-notepad', LOG], start_new_session=True)

    # ---- the check -------------------------------------------------------------------------------
    def start(self, *_):
        if self.running:
            self.stop.set()
            return
        self.running = True
        self.stop.clear()
        self.g.w[1006].set_label('_Stop')
        self.g.sensitive(1011, False)
        self.g.text(1024, 'Building file list...')
        self.g.w[1008].set_fraction(0)
        self.g.w[1008].show()
        threading.Thread(target=self.work, args=(dict(self.conf),), daemon=True).start()

    def work(self, c):
        try:
            res = self.check(c)
        except Exception as e:                      # the window must not wait for ever
            res = e
        GLib.idle_add(self.done, c, res)

    def check(self, c):
        index = known(self.stop)
        if c['other']:
            todo = []
            for folder, dirs, names in os.walk(c['folder']):
                todo += [os.path.join(folder, n) for n in names if c['pattern'] == '*.*' or fnmatch.fnmatch(n.lower(), c['pattern'])]
                if not c['sub'] or self.stop.is_set():
                    break
        else:
            todo = [p for p in index if p[1:].startswith(SYSTEM)]
        todo.sort()
        bad, skipped, last, n = [], [], 0, 0
        for n, path in enumerate(todo, 1):
            if self.stop.is_set():
                n -= 1
                break
            now = time.monotonic()
            if now - last > .1:
                last = now
                GLib.idle_add(self.progress, n / len(todo))
            real = os.path.realpath(path) if c['other'] else path
            entry = index.get(real)
            try:
                if not os.path.isfile(real):
                    skipped.append(path)
                elif entry is None or not same(real, entry[0]):
                    st = os.stat(real)
                    bad.append((path, st.st_size, st.st_mtime))
            except OSError:
                skipped.append(path)
        return n, bad, skipped

    def progress(self, f):
        if self.running:
            self.g.w[1008].set_fraction(f)
            self.g.text(1024, 'Scanning files...')
        return False

    def done(self, c, res):
        stopped, self.running = self.stop.is_set(), False
        if not self.d.get_visible():
            return False
        self.g.w[1006].set_label('_Start')
        self.g.sensitive(1011, True)
        self.g.w[1008].hide()
        if isinstance(res, Exception):
            self.g.text(1024, '')
            w2kui.msgbox(self.d, str(res), 'SigVerif Error', 'error')
            return False
        n, bad, skipped = res
        self.g.text(1024, count(n, bad, skipped))
        self.g.w[1024].set_tooltip_text(self.g.w[1024].get_text())
        if c['log']:
            self.write_log(c, n, bad, skipped)
        if stopped:
            w2kui.msgbox(self.d, 'The file scan was terminated.', 'SigVerif', 'info')
        elif not n:
            w2kui.msgbox(self.d, 'No files were found.  Try changing your search pattern.' if c['other'] else 'No system files were found.', 'SigVerif', 'info')
        elif not bad:
            w2kui.msgbox(self.d, 'Your files have been scanned and verified as digitally signed.' if c['other'] else
                         'Your system files have been scanned and no problems were encountered.', 'SigVerif', 'info')
        if bad:
            self.results(n, bad, skipped)
        return False

    def write_log(self, c, n, bad, skipped):
        try:
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            now = time.localtime()
            with open(LOG, 'a' if c['append'] else 'w', newline='\r\n', encoding='utf-8') as f:
                f.write('********************************\n\nMicrosoft Signature Verification\n\nLog file generated on %s at %s\n' % (w2kui.win_date(now), w2kui.win_time(now)))
                f.write('OS Platform:  Windows 2000, Version:  5.0, Build: 2195, CSDVersion:  %s\n' % paneless_release.service_pack())
                if c['other']:
                    f.write('User-specified search path:  %s\nUser-specified search pattern:  %s\n\n' % (win(c['folder']), c['pattern']))
                f.write('Scan Results:  Total Files: %d, Signed: %d, Unsigned: %d, Not Scanned: %d\n\n' % (n, n - len(bad) - len(skipped), len(bad), len(skipped)))
                f.write('File                      Modified       Status\n------------------      ------------   ------------\n')
                folder = None
                for path, _size, when in bad:
                    if os.path.dirname(path) != folder:
                        folder = os.path.dirname(path)
                        f.write('[%s]\n' % win(folder).lower())
                    f.write('%-25.60s %-14s Not Signed\n' % (os.path.basename(path), w2kui.win_date(time.localtime(when))))
                if skipped:
                    f.write('\nUnscanned Files:\n------------------\n' + '\n'.join(win(p) for p in skipped) + '\n')
        except OSError:
            w2kui.msgbox(self.d, 'Unable to open log file.', 'SigVerif Error', 'error')

    @staticmethod
    def picture(name, seen={}):
        """The small icon of a file of this name"""
        kind = Gio.content_type_guess(name, None)[0]
        if kind not in seen:
            sc = w2kicons._scale()
            i = Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(Gio.content_type_get_icon(kind), 16, sc, Gtk.IconLookupFlags.FORCE_SIZE)
            try:
                seen[kind] = i.load_surface(None) if i else None
            except GLib.Error:
                seen[kind] = None
        return seen[kind]

    def results(self, n, bad, skipped):
        d = Gtk.Dialog(title='Signature Verification Results', modal=True)
        d.set_icon_list(w2kicons.window_icons('sigverif'))
        # The window manager gives a window that belongs to another one no Maximize button, or puts it below that one. So this one
        # stands alone with a group of its own, and comes to the front again when the main window is clicked
        d.set_type_hint(Gdk.WindowTypeHint.NORMAL)
        d.set_skip_taskbar_hint(True)
        d.connect('realize', lambda w: w.get_window().set_group(w.get_window()))
        front = self.d.connect('focus-in-event', lambda *_: d.present_with_time(GdkX11.x11_get_server_time(d.get_window())))
        d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.RESIZE | Gdk.WMFunction.MAXIMIZE | Gdk.WMFunction.CLOSE))
        m = Gtk.ListStore(object, str, str, str, str, str, float)
        tv = Gtk.TreeView(model=m, enable_search=False)
        for i, (t, w) in enumerate((('Name', 92), ('In Folder', 115), ('Modified', 76), ('File Type', 76), ('Version', 97), ('', 1))):
            col = Gtk.TreeViewColumn(t)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(w)
            if t:
                r = w2klist.Cell(first=i == 0, centre=i > 1)
                col.pack_start(r, True)
                if i:
                    col.add_attribute(r, 'text', i + 1)
                else:
                    col.set_cell_data_func(r, lambda _c, cell, model, it, _d: (setattr(cell, 'picture', model[it][0]), cell.set_property('text', model[it][1])))
                col.set_alignment(.5 if i > 1 else 0)
                col.set_resizable(True)
                col.set_sort_column_id(6 if i == 2 else i + 1)
            tv.append_column(col)
        w2klist.dress(tv, full=False)
        for path, _size, when in bad:
            ext = os.path.splitext(path)[1][1:].upper()
            m.append([self.picture(os.path.basename(path)), os.path.basename(path), win(os.path.dirname(path)), w2kui.win_date(time.localtime(when)),
                      '%s File' % ext if ext and not ext.isdigit() else 'File', 'None', when])
        g = ResultsPage(tv, count(n, bad, skipped))
        g.click(2, lambda: d.response(tpl.CANCEL))
        g.w[2].grab_default()
        area = d.get_content_area()
        area.set_border_width(0)
        area.pack_start(g, True, True, 0)
        d.get_action_area().set_no_show_all(True)
        d.get_action_area().hide()
        d.show_all()
        (x, y), (w, h), (dw, dh) = self.d.get_position(), self.d.get_size(), d.get_size()
        d.move(max(0, x + (w - dw) // 2), max(0, y + (h - dh) // 2))
        g.w[2].grab_focus()
        d.present()
        d.run()
        self.d.disconnect(front)
        d.destroy()


def main():
    w2kui.init_css()
    Main().run()
