"""Disk Cleanup (cleanmgr.exe) for PANELESS.

usage: paneless-cleanmgr [/d C:] [--drive C]

Win2K flow: (Select Drive) -> "Disk Cleanup" calculating dialog -> "Disk Cleanup for (C:)" with the
Disk Cleanup / More Options tabs -> "Are you sure you want to delete files ?" -> cleaning dialog.
Every window is laid out by cleanmgr.exe's own templates (116, 102, 101, 110, 106) and says what its string and message tables say.

Handlers and the ONLY locations they touch:
  Downloaded Program Files   /var/cache/apt/archives/*.deb   -> pkexec helper `apt-get clean`
  Temporary Internet Files   Firefox cache2 folders in ~/.cache/mozilla and ~/snap/firefox/common/.cache
  Recycle Bin                ~/.local/share/Trash/{files,info,expunged}, <volume>/.Trash-<uid>
  Temporary files            files owned by you, not modified for 7 days, in ~/.cache (minus the two
                             caches above), /tmp and /var/tmp
  Catalog files for the Content Indexer   ~/.cache/thumbnails
  Compress old files         shown greyed (no transparent compression on ext4)
Every path is re-checked before deletion (inside its handler's roots, not a symlink target outside,
owned by the user, never a mount point).  PANELESS_SYSTOOLS_MOCK=1 deletes nothing.
"""
import glob
import os
import re
import stat
import sys
import threading
import time

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import GLib, Gtk, Gdk, PangoCairo  # noqa: E402

import st_common as st  # noqa: E402
import w2kui  # noqa: E402

sys.path.append('/usr/lib/paneless/cpl2')      # last: that folder has generic names
import cplbase  # noqa: E402
import w2kdlg  # noqa: E402
import w2ktree  # noqa: E402

CSS = b"""
treeview.view.cm-list { -GtkTreeView-vertical-separator: 0; -GtkTreeView-horizontal-separator: 0; -GtkTreeView-expander-size: 4; outline-width: 0; }
treeview.view.cm-list:selected:selected, treeview.view.cm-list:selected:selected:focus, treeview.view.cm-list:selected:selected:backdrop {
  background-color: transparent; background-image: none; outline-width: 0; }
.paneless-dlgpage combobox entry.combo.cm-drives { padding-left: 24px; }
"""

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
def drive(vol):
    """"%1 (%2:)" with the volume's name; without one the blank stays, as in Windows"""
    return say(106, vol.label or '', vol.letter)


def say(number, *words):
    """a sentence of cleanmgr.exe's message table"""
    text = w2kdlg.S('cleanmgr', number)
    for i, w in enumerate(words):
        text = text.replace('%%%d' % (i + 1), w)
    return text


def drive_icon(vol):
    """the drive's own picture"""
    if vol.fs in ('iso9660', 'udf'):
        return 'drive-cd'
    return 'drive-hd' if vol.mount == '/' or not re.match(r'/(media|run/media)/', vol.mount) else 'drive-removable'


def picture(name, size=32):
    img = st.icon(name, size)
    img._fixed_w = img._fixed_h = size
    return img


def letter_for(page, text, widget):
    page.w[text].set_mnemonic_widget(widget)


def select_drive(vols):
    """dialog 116; the drives have their pictures (an owner-drawn list)"""
    d = w2kdlg.dialog(None, 'cleanmgr', '116')
    d.set_icon_list(st.window_icons('cleanmgr'))
    d.set_position(Gtk.WindowPosition.CENTER)
    p = d.page
    cb = p.w[999]
    p.combo(999, [(v.letter, drive(v)) for v in vols])
    pr = Gtk.CellRendererPixbuf(xpad=0, ypad=0)
    pr.set_alignment(0, 0.5)
    pr.set_fixed_size(19, 16)                                       # the name begins 5 px after the picture
    cb.pack_start(pr, False)
    cb.reorder(pr, 0)
    cb.set_cell_data_func(pr, lambda _c, cell, m, it, *_d: cell.set_property('surface', st.sticons.surface(drive_icon(vols[m.get_path(it)[0]]))))
    ent = cb.get_child()
    ent.get_style_context().add_class('cm-drives')

    def paint(w, cr):
        cr.set_source_surface(st.sticons.surface(drive_icon(vols[max(0, cb.get_active())])), 3, 3)
        cr.paint()
        return False
    ent.connect_after('draw', paint)
    cb.set_active(0)
    d.show_all()
    ent.grab_focus()
    vol = vols[cb.get_active()] if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return vol


class Blocks(Gtk.DrawingArea):
    """msctls_progress32: a thin sunken edge and whole blocks, two thirds as wide as high, 2 px apart"""

    def __init__(self):
        super().__init__()
        self.frac = 0.0
        self.connect('draw', self._paint)

    def set_fraction(self, f):
        self.frac = max(0.0, min(1.0, f))
        self.queue_draw()

    def _paint(self, w, cr):
        width, height = w.get_allocated_width(), w.get_allocated_height()
        cplbase.fill(cr, 0, 0, width, height, cplbase.FACE)
        cplbase.edge(cr, 0, 0, width, height, 'thin')
        bh = height - 4
        bw = bh * 2 // 3
        count = (width - 4 + 2 + bw + 1) // (bw + 2)
        for i in range(int(count * self.frac + 0.5)):
            x = 2 + i * (bw + 2)
            cplbase.fill(cr, x, 2, min(bw, width - 2 - x), bh, cplbase.SELBG)
        return True


class WorkDialog:
    """'Disk Cleanup' calculating (dialog 102) / cleaning (dialog 106) progress dialog."""

    def __init__(self, vol, cleaning):
        self.cancel = threading.Event()
        self.bar = Blocks()
        bar, self.item_id = (1009, 1011) if cleaning else (1006, 1012)
        p = self.page = w2kdlg.DlgPage('cleanmgr', '106' if cleaning else '102', custom={bar: lambda c: self.bar})
        if cleaning:
            p.text(1008, say(109, vol.label or '', vol.letter))
        else:
            p.text(1005, say(108, vol.label or '', vol.letter))
        self.d = st.dialog(None, w2kdlg.S('cleanmgr', 22), 'cleanmgr', modal=False)
        self.d.set_skip_taskbar_hint(False)
        self.d.set_deletable(True)
        self.d.connect('delete-event', lambda *_: (self.cancel.set(), True)[1])
        self.d.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.cancel.set(), True)[1])
        p.click(2, self.cancel.set)
        self.d.add(p)
        self.d.show_all()
        p.w[2].grab_focus()
        p.w[2].grab_default()

    def set(self, frac, item):
        self.bar.set_fraction(frac)
        self.page.text(self.item_id, item)

    def close(self):
        self.d.destroy()


# ------------------------------------------------------------------------------ main window
ROW = 17


class CheckCell(Gtk.CellRendererToggle):
    """the flat check box of a list view: 13 x 13, a black frame of 2 px"""
    __gtype_name__ = 'CleanupCheck'

    def do_render(self, cr, _w, bg, _cell, _flags):
        x, y, on = bg.x + 4, bg.y + 2, self.get_property('sensitive')
        ink = cplbase.WINTEXT if on else cplbase.GRAY
        cplbase.fill(cr, x, y, 13, 13, ink)
        cplbase.fill(cr, x + 2, y + 2, 9, 9, cplbase.WINDOW)
        if self.get_active():
            for i, top in enumerate((5, 6, 7, 6, 5, 4, 3)):
                cplbase.fill(cr, x + 3 + i, y + top, 1, 3, ink)


class TextCell(Gtk.CellRendererText):
    """a text whose selection begins at the name, not under the picture"""
    __gtype_name__ = 'CleanupText'
    right = False

    def do_render(self, cr, tv, bg, _cell, flags):
        sel, focus, ink = flags & Gtk.CellRendererState.SELECTED, tv.has_focus(), cplbase.WINTEXT
        if sel:
            cplbase.fill(cr, bg.x, bg.y, bg.width, ROW, cplbase.SELBG if focus else cplbase.FACE)
            ink = cplbase.SELTEXT if focus else cplbase.TEXT
        if not self.get_property('sensitive'):
            ink = cplbase.GRAY
        lay = tv.create_pango_layout(self.get_property('text') or '')
        w = lay.get_pixel_size()[0]
        cr.save()
        cr.rectangle(bg.x, bg.y, bg.width, ROW)
        cr.clip()
        cplbase.rgb(cr, ink)
        cr.move_to(bg.x + (bg.width - 6 - w if self.right else 2), bg.y + 2)
        PangoCairo.show_layout(cr, lay)
        cr.restore()


class CleanupWindow(cplbase.Sheet):
    def __init__(self, vol, hs):
        super().__init__(say(100, vol.label or '', vol.letter), None, 300, None, None, False)
        self.vol, self.hs = vol, hs
        self.set_type_hint(Gdk.WindowTypeHint.NORMAL)               # the real window has its picture in the title bar
        self.set_icon_list(st.window_icons('cleanmgr'))
        p = self.main_page = w2kdlg.DlgPage('cleanmgr', '101', custom={1000: self._list, 1007: lambda c: picture(drive_icon(vol))})
        p.text(1001, say(107, drive(vol), st.fmt_kb(sum(h.size for h in hs if not h.disabled))))
        letter_for(p, 1032, self.tv)
        self.total, self.desc, self.b_view = p.w[1026], p.w[1003], p.w[1002]
        self.total.set_xalign(1)
        p.click(1002, self.view_files)
        self.b_view.set_no_show_all(True)
        q = w2kdlg.DlgPage('cleanmgr', '110')
        q.click(1019, self.components)
        q.click(1025, self.programs)
        w2kdlg.add_page(self, p, w2kdlg.S('cleanmgr', 22))
        w2kdlg.add_page(self, q, w2kdlg.S('cleanmgr', 23))
        w2kdlg.fit_sheet(self)
        self.apply.set_no_show_all(True)                            # PSH_NOAPPLYNOW
        self.apply.hide()
        self._select(0)
        self.update_total()

    def _list(self, _ctrl):
        """the list view 1000: 80 and 20 per cent of its width without the scroll bar"""
        self.store = Gtk.ListStore(bool, object, str, str, object, bool)
        for h in self.hs:
            self.store.append([h.checked, st.sticons.surface(h.icon), h.name,
                               st.fmt_kb(h.size), h, not h.disabled])
        tv = self.tv = Gtk.TreeView(model=self.store, headers_visible=False, search_column=2)
        tv.get_style_context().add_class('cm-list')
        width = w2kdlg.mx(221) - 4 - 16
        c = Gtk.TreeViewColumn()
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(width * 80 // 100)
        tg = CheckCell()
        tg.set_fixed_size(18, ROW)
        tg.connect('toggled', self._toggled)
        c.pack_start(tg, False)
        c.add_attribute(tg, 'active', 0)
        c.add_attribute(tg, 'activatable', 5)
        c.add_attribute(tg, 'sensitive', 5)
        pr = Gtk.CellRendererPixbuf(xpad=0, ypad=0)
        pr.set_fixed_size(16, ROW)
        c.pack_start(pr, False)
        w2kui.surface_attr(c, pr, 1)
        tr = TextCell()
        tr.set_fixed_size(40, ROW)
        c.pack_start(tr, True)
        c.add_attribute(tr, 'text', 2)
        c.add_attribute(tr, 'sensitive', 5)
        tv.append_column(c)
        sr = TextCell()
        sr.right = True
        sr.set_fixed_size(40, ROW)
        c2 = Gtk.TreeViewColumn('', sr, text=3, sensitive=5)
        c2.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c2.set_fixed_width(width * 20 // 100)
        tv.append_column(c2)
        tv.append_column(Gtk.TreeViewColumn(''))                    # what is left of the width stays white
        tv.get_selection().connect('changed', self._sel_changed)
        tv.connect('key-press-event', self._tv_key)
        for s in ('focus-in-event', 'focus-out-event'):
            tv.connect(s, lambda *_: tv.queue_draw())
        tv.set_margin_top(2)                                        # the first row of a list view without headings begins 2 px lower
        sw = cplbase.sunken(tv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        return sw

    # ---- events
    def _tv_key(self, tv, ev):
        if ev.keyval == Gdk.KEY_space:
            m, it = tv.get_selection().get_selected()
            if it is not None:
                self._toggled(None, m.get_path(it).to_string())
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            return self.activate_default() or True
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

    def add_remove(self, pane):
        """Add/Remove Programs of the Control Panel, on that page"""
        if st.have('paneless-cpl2'):
            st.launch(['paneless-cpl2', 'appwiz', pane])
        else:
            st.msgbox(self, 'Add/Remove Programs is not installed.', self.get_title(), 'info')

    def components(self):
        self.add_remove('components')

    def programs(self):
        self.add_remove('change')

    def on_ok(self):
        sel = [h for h in self.hs if h.checked and not h.disabled]
        if not sel:
            self.destroy()
            return
        if not self.sure():
            return
        self.hide()
        run_clean(self.vol, sel, lambda: self.destroy())

    def sure(self):
        """cleanmgr.exe's own question; plain letters never answer it (the keys module knows "Are you sure")"""
        from paneless_words import plain
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              text=plain(w2kdlg.S('cleanmgr', 21), asks=True))
        d.set_title(self.get_title())
        d.get_style_context().add_class('paneless-no-letter-keys')
        d.add_button('_No', Gtk.ResponseType.NO)
        d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.YES


def run_clean(vol, sel, done):
    wd = WorkDialog(vol, True)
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
    wd = WorkDialog(vol, False)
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
            if os.environ.get('PANELESS_SYSTOOLS_HOLD_CALC'):     # screenshot hook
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
    st.init_app('paneless-cleanmgr', 'Disk Cleanup')
    w2ktree.styles()
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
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
