"""Disk Cleanup (cleanmgr.exe) for MENT2K.

usage: ment2k-cleanmgr [/d C:] [--drive C]

Win2K flow: (Select Drive) -> "Disk Cleanup" calculating dialog -> "Disk Cleanup for (C:)" with the
Disk Cleanup / More Options tabs -> "Are you sure you want to perform these actions?" -> cleaning dialog.

Handlers and the ONLY locations they touch:
  Downloaded Program Files   /var/cache/apt/archives/*.deb   -> pkexec helper `apt-get clean`
  Temporary Internet Files   Firefox cache2 folders in ~/.cache/mozilla and ~/snap/firefox/common/.cache
  Recycle Bin                ~/.local/share/Trash/{files,info,expunged}, <volume>/.Trash-<uid>
  Temporary files            files owned by you, not modified for 7 days, in ~/.cache (minus the two
                             caches above), /tmp and /var/tmp
  Catalog files for the Content Indexer   ~/.cache/thumbnails
  Compress old files         shown greyed (no transparent compression on ext4)
Every path is re-checked before deletion (inside its handler's roots, not a symlink target outside,
owned by the user, never a mount point).  MENT2K_SYSTOOLS_MOCK=1 deletes nothing.
"""
import glob
import os
import stat
import sys
import threading
import time

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Gdk  # noqa: E402

import st_common as st  # noqa: E402
import w2kui  # noqa: E402

H = st.HOME
WEEK = 7 * 24 * 3600


class Handler:
    def __init__(self, key, name, icon, desc, checked, roots, view=None, root_only=True,
                 privileged=False, disabled=False, file_filter=None):
        self.key, self.name, self.icon, self.desc = key, name, icon, desc
        self.checked = checked
        self.roots = roots            # callable(volume) -> [dirs]
        self.view = view              # callable(volume) -> path for View Files, or None
        self.root_only = root_only
        self.privileged = privileged
        self.disabled = disabled
        self.filter = file_filter     # callable(path, lstat) -> bool
        self.size = 0
        self.files = []

    # ---- scanning: only regular files / symlinks inside the roots, never crossing a mount point
    def scan(self, vol, cancel):
        self.size, self.files = 0, []
        if self.disabled:
            return
        with open('/proc/self/mountinfo') as f:      # not st_dev: on the live CD every file has another one than its folder
            mounted = {line.split()[4] for line in f}
        for root in self.roots(vol):
            if not os.path.isdir(root) or os.path.islink(root):
                continue
            for dp, dns, fns in os.walk(root, followlinks=False):
                if cancel.is_set():
                    return
                dns[:] = [d for d in dns if not os.path.ismount(os.path.join(dp, d))]
                for fn in fns:
                    p = os.path.join(dp, fn)
                    try:
                        ls = os.lstat(p)
                    except OSError:
                        continue
                    if p in mounted or not (stat.S_ISREG(ls.st_mode) or stat.S_ISLNK(ls.st_mode)):
                        continue
                    if not self.privileged and ls.st_uid != st.UID:
                        continue
                    if self.filter and not self.filter(p, ls):
                        continue
                    self.files.append(p)
                    self.size += ls.st_blocks * 512 if stat.S_ISREG(ls.st_mode) else 0

    def safe(self, vol, p):
        """Final check right before unlink."""
        real_parent = os.path.realpath(os.path.dirname(p))
        for r in self.roots(vol):
            r = os.path.realpath(r)
            if real_parent == r or real_parent.startswith(r + os.sep):
                break
        else:
            return False
        try:
            ls = os.lstat(p)
        except OSError:
            return False
        return ls.st_uid == st.UID and not stat.S_ISDIR(ls.st_mode)


def _firefox_caches(vol):
    pats = [H + '/.cache/mozilla/firefox/*/cache2', H + '/snap/firefox/common/.cache/mozilla/firefox/*/cache2',
            H + '/.var/app/org.mozilla.firefox/cache/mozilla/firefox/*/cache2']
    out = []
    for p in pats:
        out += glob.glob(p)
    return out


def _trash(vol):
    if vol.mount == '/':
        base = os.path.join(GLib.get_user_data_dir(), 'Trash')
    else:
        base = os.path.join(vol.mount, '.Trash-%d' % st.UID)
    return [os.path.join(base, d) for d in ('files', 'info', 'expunged')]


def _temp_roots(vol):
    return [os.path.join(H, '.cache'), '/tmp', '/var/tmp']


_EXCL = None


def _temp_filter(p, ls):
    global _EXCL
    if _EXCL is None:
        _EXCL = [os.path.join(H, '.cache', 'mozilla'), os.path.join(H, '.cache', 'thumbnails')]
    if any(p.startswith(e + os.sep) for e in _EXCL):
        return False
    if p.startswith('/tmp/.X') or '/.X11-unix/' in p or p.startswith('/tmp/systemd-'):
        return False
    return time.time() - ls.st_mtime > WEEK


def _dl_size_roots(vol):
    return ['/var/cache/apt/archives']


def handlers():
    return [
        Handler('dlprog', 'Downloaded Program Files', 'cm-dlprog',
                'Downloaded Program Files are the setup packages that were downloaded automatically '
                'when programs were installed or updated. They are kept in the Downloaded Program '
                'Files folder on your hard disk and are downloaded again if they are needed.',
                True, _dl_size_roots, view=lambda v: '/var/cache/apt/archives', privileged=True,
                file_filter=lambda p, ls: p.endswith('.deb')),
        Handler('tif', 'Temporary Internet Files', 'cm-tif',
                'The Temporary Internet Files folder contains Web pages stored on your hard disk for '
                'quick viewing. Your personalized settings for Web pages will be left intact.',
                True, _firefox_caches, view=lambda v: (_firefox_caches(v) or [None])[0]),
        Handler('recycle', 'Recycle Bin', 'recycle-full',
                'The Recycle Bin contains files you have deleted from your computer. These files are '
                'not permanently removed until you empty the Recycle Bin.',
                False, _trash, view=lambda v: 'trash:///', root_only=False),
        Handler('temp', 'Temporary files', 'cm-file',
                'Programs sometimes store temporary information in a TEMP folder. Before a program '
                'closes, it usually deletes this information.\n\nYou can safely delete temporary files '
                'that have not been modified in over a week.',
                False, _temp_roots, file_filter=_temp_filter),
        Handler('catalog', 'Catalog files for the Content Indexer', 'cm-catalog',
                'Windows keeps small pictures (thumbnails) of your pictures and documents so that '
                'folders open faster. These files are rebuilt when they are needed and can be '
                'deleted safely.',
                False, lambda v: [os.path.join(H, '.cache', 'thumbnails')],
                view=lambda v: os.path.join(H, '.cache', 'thumbnails')),
        Handler('compress', 'Compress old files', 'cm-file',
                'Windows can compress files that you haven\'t used in a while. Compressing the files '
                'will save disk space while still enabling you to access them. No files will be '
                'deleted.\n\nThis volume\'s file system does not support compressed files, so this '
                'option is not available.',
                False, lambda v: [], root_only=False, disabled=True),
    ]


# ------------------------------------------------------------------------------ dialogs
def select_drive(vols):
    d = st.dialog(None, 'Select Drive', 'cleanmgr')
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_margin_start(12)
    box.set_margin_end(12)
    box.set_margin_top(12)
    box.set_margin_bottom(10)
    row = Gtk.Box(spacing=12)
    row.pack_start(st.icon('cleanmgr', 32), False, False, 0)
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    col.pack_start(Gtk.Label(label='Select the drive you want to clean up.', xalign=0), False, False, 0)
    combo = Gtk.ComboBoxText()
    for v in vols:
        combo.append_text(v.name)
    combo.set_active(0)
    col.pack_start(combo, False, False, 0)
    row.pack_start(col, True, True, 0)
    box.pack_start(row, False, False, 0)
    res = [None]
    loop = GLib.MainLoop()

    def ok():
        res[0] = vols[combo.get_active()]
        d.destroy()
    box.pack_start(st.button_row(st.button('OK', ok), st.button('Exit', d.destroy)), False, False, 4)
    d.add(box)
    d.connect('destroy', lambda *_: loop.quit())
    d.show_all()
    loop.run()
    return res[0]


class WorkDialog:
    """'Disk Cleanup' calculating / cleaning progress dialog."""

    def __init__(self, text, status_line, scan_label):
        self.cancel = threading.Event()
        self.d = st.dialog(None, 'Disk Cleanup', 'cleanmgr', modal=False)
        self.d.set_skip_taskbar_hint(False)
        self.d.set_deletable(True)
        self.d.connect('delete-event', lambda *_: (self.cancel.set(), True)[1])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_margin_start(11)
        box.set_margin_end(11)
        box.set_margin_top(11)
        box.set_margin_bottom(9)
        row = Gtk.Box(spacing=12)
        img = st.icon('cleanmgr', 32)
        img.set_valign(Gtk.Align.START)
        row.pack_start(img, False, False, 0)
        lab = st.wrap_label(text, 46)
        lab.set_valign(Gtk.Align.START)
        row.pack_start(lab, True, True, 0)
        box.pack_start(row, False, False, 0)
        self.status = Gtk.Label(label=status_line, xalign=0)
        self.status.set_margin_top(10)
        box.pack_start(self.status, False, False, 0)
        prow = Gtk.Box(spacing=14)
        prow.set_margin_top(3)
        self.bar = st.W2KProgress(13)
        self.bar.set_size_request(260, 13)
        self.bar.set_valign(Gtk.Align.CENTER)
        prow.pack_start(self.bar, True, True, 0)
        self.b_cancel = st.button('Cancel', self.cancel.set)
        prow.pack_start(self.b_cancel, False, False, 0)
        box.pack_start(prow, False, False, 0)
        srow = Gtk.Box(spacing=8)
        srow.set_margin_top(4)
        srow.pack_start(Gtk.Label(label=scan_label, xalign=0), False, False, 0)
        self.item = Gtk.Label(xalign=0)
        srow.pack_start(self.item, False, False, 0)
        box.pack_start(srow, False, False, 0)
        self.d.add(box)
        self.d.show_all()

    def set(self, frac, item):
        self.bar.set_fraction(frac)
        self.item.set_text(item)

    def close(self):
        self.d.destroy()


# ------------------------------------------------------------------------------ main window
class CleanupWindow(Gtk.Window):
    def __init__(self, vol, hs):
        super().__init__(title='Disk Cleanup for %s' % vol.name)
        self.vol, self.hs = vol, hs
        self.set_icon_list(st.window_icons('cleanmgr'))
        self.set_resizable(False)
        st.close_only(self)
        self.set_position(Gtk.WindowPosition.CENTER)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        nb = Gtk.Notebook()
        nb.set_margin_start(7)
        nb.set_margin_end(7)
        nb.set_margin_top(7)
        nb.append_page(self._page_cleanup(), Gtk.Label.new_with_mnemonic('Disk Cleanup'))
        nb.append_page(self._page_more(), Gtk.Label.new_with_mnemonic('More Options'))
        outer.pack_start(nb, True, True, 0)
        bb = st.button_row(st.button('OK', self.ok), st.button('Cancel', self.destroy))
        bb.set_margin_top(7)
        bb.set_margin_bottom(7)
        bb.set_margin_end(7)
        outer.pack_start(bb, False, False, 0)
        self.add(outer)
        self.connect('key-press-event', self._key)
        self._select(0)
        self.update_total()

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def _page_cleanup(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_margin_start(10)
        box.set_margin_end(10)
        box.set_margin_top(12)
        box.set_margin_bottom(10)
        head = Gtk.Box(spacing=14)
        img = st.icon('drive-hd', 32)
        img.set_valign(Gtk.Align.START)
        head.pack_start(img, False, False, 0)
        total = sum(h.size for h in self.hs if not h.disabled)
        self.head = st.wrap_label('You can use Disk Cleanup to free up to %s of disk space on %s.'
                                  % (st.fmt_kb(total), self.vol.name), 44)
        head.pack_start(self.head, True, True, 0)
        box.pack_start(head, False, False, 0)
        lab = Gtk.Label.new_with_mnemonic('_Files to delete:')
        lab.set_xalign(0)
        lab.set_margin_top(9)
        lab.set_margin_bottom(3)
        box.pack_start(lab, False, False, 0)
        self.store = Gtk.ListStore(bool, object, str, str, object, bool)
        for h in self.hs:
            self.store.append([h.checked, st.sticons.surface(h.icon), h.name,
                               st.fmt_kb(h.size), h, not h.disabled])
        tv = Gtk.TreeView(model=self.store)
        lab.set_mnemonic_widget(tv)
        tv.set_headers_visible(False)
        tv.get_style_context().add_class('st-checklist')
        c = Gtk.TreeViewColumn()
        tg = Gtk.CellRendererToggle()
        tg.connect('toggled', self._toggled)
        c.pack_start(tg, False)
        c.add_attribute(tg, 'active', 0)
        c.add_attribute(tg, 'activatable', 5)
        c.add_attribute(tg, 'sensitive', 5)
        pr = Gtk.CellRendererPixbuf()
        pr.set_padding(2, 0)
        c.pack_start(pr, False)
        w2kui.surface_attr(c, pr, 1)
        tr = Gtk.CellRendererText()
        c.pack_start(tr, True)
        c.add_attribute(tr, 'text', 2)
        c.add_attribute(tr, 'sensitive', 5)
        c.set_expand(True)
        tv.append_column(c)
        sr = Gtk.CellRendererText(xalign=1.0)
        sr.set_padding(4, 0)
        c2 = Gtk.TreeViewColumn('', sr, text=3, sensitive=5)
        tv.append_column(c2)
        tv.get_selection().connect('changed', self._sel_changed)
        tv.connect('key-press-event', self._tv_key)
        self.tv = tv
        sw = w2kui.white_scroller(tv, -1, 92)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        box.pack_start(sw, False, False, 0)
        trow = Gtk.Box()
        trow.set_margin_top(6)
        trow.pack_start(Gtk.Label(label='Total amount of disk space you gain:', xalign=0), False, False, 0)
        self.total = Gtk.Label(xalign=1)
        self.total.set_margin_end(18)
        trow.pack_end(self.total, False, False, 0)
        box.pack_start(trow, False, False, 0)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.desc = st.wrap_label('', 52)
        self.desc.set_valign(Gtk.Align.START)
        self.desc.set_size_request(-1, 72)
        inner.pack_start(self.desc, True, True, 0)
        self.b_view = st.button('_View Files', self.view_files, 88)
        self.b_view.set_halign(Gtk.Align.END)
        self.b_view.set_no_show_all(True)
        inner.pack_start(self.b_view, False, False, 0)
        g = w2kui.groupbox('Description', inner)
        g.set_margin_top(6)
        box.pack_start(g, True, True, 0)
        return box

    def _page_more(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        box.set_margin_top(12)
        box.set_margin_bottom(10)
        for title, ic, text, cb in (
                ('Windows components', 'cm-components',
                 'You can free more disk space by removing optional Windows components that you do '
                 'not use.', self.components),
                ('Installed programs', 'cm-programs',
                 'You can free more disk space by removing programs that you do not use.', self.programs)):
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            row = Gtk.Box(spacing=12)
            img = st.icon(ic, 32)
            img.set_valign(Gtk.Align.START)
            row.pack_start(img, False, False, 0)
            row.pack_start(st.wrap_label(text, 44), True, True, 0)
            inner.pack_start(row, False, False, 0)
            b = st.button('Clean up...', cb)
            b.set_halign(Gtk.Align.END)
            inner.pack_start(b, False, False, 0)
            box.pack_start(w2kui.groupbox(title, inner), False, False, 0)
        return box

    # ---- events
    def _tv_key(self, tv, ev):
        if ev.keyval == Gdk.KEY_space:
            m, it = tv.get_selection().get_selected()
            if it is not None:
                self._toggled(None, m.get_path(it).to_string())
            return True
        return False

    def _toggled(self, r, path):
        row = self.store[path]
        if not row[5]:
            return
        row[0] = not row[0]
        row[4].checked = row[0]
        self.update_total()

    def _select(self, i):
        self.tv.get_selection().select_path(Gtk.TreePath(i))

    def _sel_changed(self, sel):
        m, it = sel.get_selected()
        if it is None:
            return
        h = m[it][4]
        self.desc.set_text(h.desc)
        path = h.view(self.vol) if h.view else None
        self.b_view.set_visible(bool(path) and not h.disabled)
        self.b_view.set_label('_View Files' if h.key != 'compress' else '_Options...')

    def update_total(self):
        self.total.set_text(st.fmt_kb(sum(h.size for h in self.hs if h.checked and not h.disabled)))

    def view_files(self):
        m, it = self.tv.get_selection().get_selected()
        if it is None:
            return
        h = m[it][4]
        p = h.view(self.vol) if h.view else None
        if p:
            st.open_folder(p)

    def _cpl(self, which):
        cpl = '/usr/local/bin/ment2k-cpl'
        if st.have('ment2k-appwiz'):
            return st.launch(['ment2k-appwiz'] + (['--components'] if which == 'components' else []))
        try:
            with open(cpl, errors='replace') as f:
                has = 'appwiz' in f.read()
        except OSError:
            has = False
        if has:
            return st.launch([cpl, 'appwiz'] + (['--components'] if which == 'components' else []))
        for argv in (['synaptic-pkexec'], ['gnome-software'], ['xdg-open', 'apt:']):
            if st.have(argv[0]):
                return st.launch(argv)
        st.msgbox(self, 'Add/Remove Programs is not installed.', self.get_title(), 'info')

    def components(self):
        self._cpl('components')

    def programs(self):
        self._cpl('programs')

    def ok(self):
        sel = [h for h in self.hs if h.checked and not h.disabled]
        if not sel:
            self.destroy()
            return
        r = st.msgbox(self, 'Are you sure you want to perform these actions?', self.get_title(),
                      'question', ('Yes', 'No'))
        if r != 0:
            return
        self.hide()
        run_clean(self.vol, sel, lambda: self.destroy())


def run_clean(vol, sel, done):
    wd = WorkDialog('The Disk Cleanup utility is cleaning up unnecessary files on your machine.',
                    'Cleaning drive %s.' % vol.name, 'Cleaning:')
    state = {'i': 0, 'name': sel[0].name, 'frac': 0.0, 'end': False, 'errors': []}

    def work():
        total = sum(max(1, len(h.files)) for h in sel)
        n = 0
        for h in sel:
            if wd.cancel.is_set():
                break
            state['name'] = h.name
            if h.privileged:
                rc, outp = st.run_helper_sync(['apt-clean'])
                if rc != 0 and rc not in (126, 127):
                    state['errors'].append('%s: %s' % (h.name, outp.strip()[-200:]))
                n += max(1, len(h.files))
                state['frac'] = n / float(total)
                continue
            if not h.files:
                n += 1
            for p in h.files:
                if wd.cancel.is_set():
                    break
                if st.MOCK:
                    time.sleep(0.002)
                elif h.safe(vol, p):
                    try:
                        os.unlink(p)
                    except OSError:
                        pass
                n += 1
                state['frac'] = n / float(total)
            if not st.MOCK:
                for r in h.roots(vol):                  # remove emptied sub-folders (never the root)
                    if os.path.isdir(r) and not os.path.islink(r) and r not in ('/tmp', '/var/tmp'):
                        for dp, dns, fns in os.walk(r, topdown=False, followlinks=False):
                            if dp != r and not os.listdir(dp):
                                try:
                                    if os.lstat(dp).st_uid == st.UID:
                                        os.rmdir(dp)
                                except OSError:
                                    pass
        if st.MOCK:
            time.sleep(1.2)
        state['end'] = True

    def poll():
        wd.set(state['frac'], state['name'])
        if state['end']:
            wd.close()
            if state['errors']:
                st.msgbox(None, '\n'.join(state['errors']), 'Disk Cleanup', 'error')
            done()
            return False
        return True
    threading.Thread(target=work, daemon=True).start()
    GLib.timeout_add(80, poll)


def calculate(vol, on_done):
    hs = [h for h in handlers() if vol.mount == '/' or not h.root_only]
    wd = WorkDialog('Disk Cleanup is calculating how much space you will be able to free on %s. This '
                    'may take a few minutes to complete.' % vol.name, 'Calculating...', 'Scanning:')
    state = {'name': hs[0].name, 'frac': 0.0, 'end': False}

    def work():
        for i, h in enumerate(hs):
            if wd.cancel.is_set():
                break
            state['name'] = h.name
            h.scan(vol, wd.cancel)
            state['frac'] = (i + 1) / float(len(hs))
            if st.MOCK:
                time.sleep(0.35)
        state['end'] = True

    def poll():
        wd.set(state['frac'], state['name'])
        if state['end']:
            if os.environ.get('MENT2K_SYSTOOLS_HOLD_CALC'):     # screenshot hook
                return True
            wd.close()
            on_done(None if wd.cancel.is_set() else hs)
            return False
        return True
    threading.Thread(target=work, daemon=True).start()
    GLib.timeout_add(80, poll)


def parse_drive(args):
    for i, a in enumerate(args):
        if a.lower() in ('/d', '-d', '--drive') and i + 1 < len(args):
            return args[i + 1].rstrip(':\\').upper()[:1]
        if a.lower().startswith('/d') and len(a) > 2:
            return a[2:].strip().rstrip(':\\').upper()[:1]
    return None


def main(*args):
    st.init_app('ment2k-cleanmgr', 'Disk Cleanup')
    vols = st.volumes()
    letter = parse_drive(list(args))
    vol = None
    if letter:
        vol = next((v for v in vols if v.letter == letter), None)
    if vol is None:
        if len(vols) > 1 and not letter:
            vol = select_drive(vols)
            if vol is None:
                return
        elif vols:
            vol = vols[0]
        else:
            return

    def shown(hs):
        if hs is None:
            Gtk.main_quit()
            return
        w = CleanupWindow(vol, hs)
        st.APP = w
        w.connect('destroy', Gtk.main_quit)
        w.show_all()
    calculate(vol, shown)
    st.autotest_hook()
    Gtk.main()


if __name__ == '__main__':
    main(*sys.argv[1:])
