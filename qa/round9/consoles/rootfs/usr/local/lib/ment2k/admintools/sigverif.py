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
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

INFO = '/var/lib/dpkg/info/'
SYSTEM = ('usr/bin/', 'usr/sbin/', 'usr/lib/', 'usr/libexec/', 'boot/', 'bin/', 'sbin/', 'lib/')
MOVED = ('bin/', 'sbin/', 'lib/', 'lib64/')          # these are links into usr/ now
LOG = os.path.join(GLib.get_user_data_dir(), 'ment2k', 'SIGVERIF.TXT')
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
        for base in ('/usr/local/share/ment2k/admintools/icons', p):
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
        d = Gtk.Dialog(title='Advanced File Signature Verification Settings', transient_for=self.d, modal=True, resizable=False)
        nb = Gtk.Notebook()
        nb.set_border_width(6)
        s, l = tpl.DlgPage('sigverif', 107), tpl.DlgPage('sigverif', 105)
        nb.append_page(s, Gtk.Label(label='Search'))
        nb.append_page(l, Gtk.Label(label='Logging'))
        d.get_content_area().pack_start(nb, True, True, 0)
        d.add_buttons('OK', tpl.OK, 'Cancel', tpl.CANCEL)
        d.set_default_response(tpl.OK)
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
        d.show_all()
        state()
        while d.run() == tpl.OK:
            folder = s.text(1001).strip()
            folder = folder[2:].replace('\\', '/') if folder[:2].upper() == 'C:' else folder
            if s.check(1003) and not os.path.isdir(folder or '-'):
                w2kui.msgbox(d, 'The selected directory is invalid.' if folder else 'Please select a directory.', 'SigVerif Error', 'error')
                continue
            c.update(other=s.check(1003), pattern=s.text(1013) if isinstance(s.text(1013), str) else s.w[1013].get_child().get_text(), folder=folder or '/', sub=s.check(1004),
                     log=l.check(1021), append=l.check(1020))
            break
        d.destroy()

    def view_log(self, *_):
        import subprocess
        subprocess.Popen(['ment2k-notepad', LOG], start_new_session=True)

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
        self.g.text(1024, 'Files found: %d.  Signed files: %d.  Unsigned files: %d.  Files not scanned: %d.' % (n, n - len(bad) - len(skipped), len(bad), len(skipped)))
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
                f.write('OS Platform:  Windows 2000, Version:  5.0, Build: 2195, CSDVersion:  Service Pack 4\n')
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

    def results(self, n, bad, skipped):
        d = Gtk.Dialog(title='Signature Verification Results', transient_for=self.d, modal=True)
        d.set_default_size(620, 330)
        box = d.get_content_area()
        box.set_border_width(8)
        box.set_spacing(6)
        box.pack_start(Gtk.Label(label='The following files have not been digitally signed:', xalign=0), False, False, 0)
        m = Gtk.ListStore(str, str, str, str, str, float)
        tv = Gtk.TreeView(model=m)
        for i, (t, w) in enumerate((('Name', 170), ('In Folder', 210), ('Modified', 80), ('File Type', 90), ('Version', 60))):
            col = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(w)
            col.set_resizable(True)
            col.set_sort_column_id(5 if i == 2 else i)
            tv.append_column(col)
        for path, _size, when in bad:
            ext = os.path.splitext(path)[1][1:].upper()
            m.append([os.path.basename(path), win(os.path.dirname(path)), w2kui.win_date(time.localtime(when)), '%s File' % ext if ext and not ext.isdigit() else 'File', 'None', when])
        box.pack_start(w2kui.white_scroller(tv), True, True, 0)
        box.pack_start(Gtk.Label(label='Files found: %d.  Signed files: %d.  Unsigned files: %d.  Files not scanned: %d.' % (
            n, n - len(bad) - len(skipped), len(bad), len(skipped)), xalign=0), False, False, 0)
        d.add_button('_Close', tpl.CANCEL)
        d.show_all()
        d.run()
        d.destroy()


def main():
    Main().run()
