"""Printers folder (Add Printer + CUPS queues; Properties: printerprops.py) and Scanners and
Cameras (sticpl.cpl Devices tab; Add... runs the Win2K Scanner and Camera Installation Wizard frame
and hands off to simple-scan)."""
import fcntl
import glob
import os
import re
import shutil
import struct
import threading

import hwinfo
from cplbase import (Gtk, Gdk, GLib, GdkPixbuf, Pango, Sheet, read, run, message, dry_spawn, pixbuf, image, log, pick_tab)
import w2kdlg
from cupsinfo import cups_printers, default_printer, cmd_add, cmd_jobs, cmd_properties
from w2kdlg import DlgPage, add_page, fit_sheet, S


class FolderWindow(Gtk.Window):
    """Minimal Win2K shell folder: menu bar, white large-icon view, status bar."""

    def __init__(self, title, icon_name, menus):
        super().__init__(title=title)
        pb = pixbuf(icon_name, 'ico')
        if pb:
            self.set_icon(pb)
        self.set_default_size(520, 360)
        self.connect('destroy', Gtk.main_quit)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        mb = Gtk.MenuBar()
        for name, items in menus:
            mi = Gtk.MenuItem.new_with_mnemonic(name)
            sub = Gtk.Menu()
            for it in items:
                if it is None:
                    sub.append(Gtk.SeparatorMenuItem()); continue
                label, cb = it
                m = Gtk.MenuItem.new_with_mnemonic(label)
                if cb:
                    m.connect('activate', lambda w, cb=cb: cb())
                else:
                    m.set_sensitive(False)
                sub.append(m)
            mi.set_submenu(sub); mb.append(mi)
        v.pack_start(mb, False, False, 0)
        self.store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, object)
        iv = self.iv = Gtk.IconView(model=self.store)
        try:                                   # hidpi2: 32 px icons pixel-doubled at 2x
            import paneless_crisp
            pr = Gtk.CellRendererPixbuf()
            iv.pack_start(pr, False)
            paneless_crisp.pixbuf_cells(iv, pr, 0)
        except ImportError:
            iv.set_pixbuf_column(0)
        iv.set_text_column(1)
        iv.set_item_width(75); iv.set_spacing(2); iv.set_row_spacing(8); iv.set_column_spacing(8); iv.set_margin(8)
        iv.get_style_context().add_class('paneless-white')
        iv.connect('item-activated', lambda w, path: self.activate(self.store[path][2]))
        iv.connect('selection-changed', lambda *_: self.on_select())
        iv.connect('button-press-event', self.on_button)
        sw = Gtk.ScrolledWindow(); sw.add(iv)
        sw.get_style_context().add_class('paneless-sunken')
        v.pack_start(sw, True, True, 0)
        self.status = Gtk.Label(xalign=0); self.status.set_margin_start(4); self.status.set_margin_top(2); self.status.set_margin_bottom(2)
        v.pack_start(self.status, False, False, 0)

    def add_item(self, icon, text, data):
        self.store.append([pixbuf(icon, 'ico'), text, data])

    def selected(self):
        sel = self.iv.get_selected_items()
        return self.store[sel[0]][2] if sel else None

    def on_select(self):
        self.status.set_text('%d object(s)' % len(self.store) if not self.iv.get_selected_items() else '1 object(s) selected')

    def on_button(self, w, ev):
        if ev.button == 3:
            path = self.iv.get_path_at_pos(int(ev.x), int(ev.y))
            if path:
                self.iv.unselect_all(); self.iv.select_path(path)
                m = self.context_menu(self.store[path][2])
                if m:
                    m.show_all(); m.popup_at_pointer(ev)
                return True
        return False

    def context_menu(self, data):
        return None

    def activate(self, data):
        pass


# ----------------------------------------------------------------------------- Printers
# The Printers folder is an Explorer folder now (shellfolders/); this window is its fallback.
class PrintersFolder(FolderWindow):
    def __init__(self, *_):
        super().__init__('Printers', 'printui-420-32', [
            ('_File', [('_Open', lambda: self.activate(self.selected())), ('Set as De_fault Printer', self.set_default),
                       ('P_roperties', lambda: self.properties(self.selected())), None, ('_Close', self.destroy)]),
            ('_Edit', [('Select _All', lambda: self.iv.select_all())]),
            ('_View', [('_Refresh', self.reload)]),
            ('_Help', [('_About Windows', lambda: dry_spawn(['winver']))]),
        ])
        self.reload()
        self.show_all()

    def reload(self):
        self.store.clear()
        self.add_item('printui-425-32', 'Add Printer', '@add')
        dflt = default_printer()
        for p in cups_printers():
            self.add_item('printui-420-32', p.replace('_', ' '), p)
        self.status.set_text('%d object(s)' % len(self.store))
        self.dflt = dflt

    def activate(self, data):
        if data == '@add':
            dry_spawn(cmd_add())
        elif data:
            dry_spawn(cmd_jobs(data))

    def properties(self, data):
        if data and data != '@add':
            dry_spawn(cmd_properties(data))

    def set_default(self):
        p = self.selected()
        if p and p != '@add':
            from cplbase import act
            act(['lpoptions', '-d', p])
            self.reload()

    def context_menu(self, data):
        m = Gtk.Menu()
        if data == '@add':
            items = [('_Open', lambda: self.activate(data))]
        else:
            items = [('_Open', lambda: self.activate(data)), ('Set as De_fault Printer', self.set_default), None,
                     ('P_roperties', lambda: self.properties(data))]
        for it in items:
            if it is None:
                m.append(Gtk.SeparatorMenuItem()); continue
            mi = Gtk.MenuItem.new_with_mnemonic(it[0]); mi.connect('activate', lambda w, cb=it[1]: cb()); m.append(mi)
        return m


# ----------------------------------------------------------------------------- Scanners and Cameras
def sane_devices():
    mock = os.environ.get('PANELESS_SCANNERS_MOCK')
    if mock is not None:
        return [('', d) for d in mock.split(',') if d]
    if not shutil.which('scanimage'):
        return []
    out = run(['scanimage', '-L'], 15)
    return [(m.group(1), m.group(2).strip()) for m in re.finditer(r"device `([^']+)' is a (.+)", out)]


def cameras():
    """[(/dev/videoN, name)] of the cameras of this computer. Looking does not turn a camera on"""
    out = []
    for p in sorted(glob.glob('/dev/video*'), key=lambda p: (len(p), p)):
        try:
            fd = os.open(p, os.O_RDWR | os.O_NONBLOCK)
        except OSError:
            continue
        try:
            raw = bytearray(104)
            fcntl.ioctl(fd, 0x80685600, raw)            # VIDIOC_QUERYCAP
            caps, dev = struct.unpack_from('<II', raw, 84)
            if (dev if caps & 0x80000000 else caps) & 1:    # it takes pictures; the second device of a USB camera does not
                name = raw[16:48].split(b'\0')[0].decode('utf-8', 'replace')
                a = name.split(': ')                    # "Integrated Camera: Integrated C"
                out.append((p, a[0] if len(a) > 1 and a[1].startswith(a[0][:8]) else name))
        except OSError:
            pass
        finally:
            os.close(fd)
    return out


def scanner_device(sane):
    """the USB device behind a scanner's name like genesys:libusb:001:004, as Device Manager lists it; None for one in the network"""
    at = re.search(r'libusb:0*(\d+):0*(\d+)$', sane)
    for d in hwinfo.scan() if at else ():
        path = d.syspath or ''
        while path.startswith('/sys/devices/') and not os.path.exists(path + '/busnum'):
            path = os.path.dirname(path)
        if (read(path + '/busnum').strip(), read(path + '/devnum').strip()) == at.groups():
            return d
    return None


class ScannersAndCameras(Sheet):
    def __init__(self, tab=None):
        super().__init__('Scanners and Cameras Properties', 'scanner')
        p = self.p = DlgPage('sticpl', '107')
        add_page(self, p)
        tv = p.w[1000]
        store = tv.get_model()
        p.click(1001, self.wizard)
        p.click(1002, self.properties)
        p.sensitive(1003, False); p.sensitive(1015, False); p.hide(1042)
        p.sensitive(1002, False)

        # `scanimage -L` probes every SANE backend (8-15 s): show the sheet at once, like sticpl.cpl,
        # and fill the list when the probe returns.
        def fill(devs):
            m, it = tv.get_selection().get_selected()
            was = m[it][2] if it else None
            store.clear()
            for dev, name in cameras():
                store.append(['paneless-nm-camera', name, dev])
            for sane, name in devs:
                if not sane.startswith('v4l:'):         # SANE's name for the same cameras
                    store.append(['scanner', name, sane])
            p.sensitive(1002, False)                    # until one is selected
            if len(store):
                tv.get_selection().select_path(next((n for n, r in enumerate(store) if r[2] == was), 0))
            return False
        self.look = lambda: threading.Thread(target=lambda: GLib.idle_add(fill, sane_devices()), daemon=True).start()
        self.look()
        tv.get_selection().connect('changed', lambda s: p.sensitive(1002, s.get_selected()[1] is not None))
        fill([])                                        # the cameras are known at once
        tv.connect('row-activated', lambda t, path, _c: self.use(t.get_model()[path][2]))
        fit_sheet(self)
        self.show_all()
        p.hide(1042)
        if hasattr(self, 'apply'):
            self.apply.set_sensitive(False)

    def use(self, dev):
        """double-click: a camera's window with its picture, or the scanning program"""
        dry_spawn(['paneless-camera', dev] if dev.startswith('/dev/video') else ['simple-scan', dev] if dev else ['simple-scan'])

    def properties(self):
        """a camera's own Properties; Device Manager's Properties of the scanner; one in the network is no device of this computer: the scanning program"""
        m, it = self.p.w[1000].get_selection().get_selected()
        if it and m[it][2].startswith('/dev/video'):
            return dry_spawn(['paneless-camera', '--properties', m[it][2]])
        d = scanner_device(m[it][2]) if it else None
        if d is not None:
            hwinfo.properties(d)
        elif it:
            self.use(m[it][2])

    def wizard(self):
        """Scanner and Camera Installation Wizard (sti_ci): welcome page, then hand-off to simple-scan
        (SANE detects USB/network devices itself; no driver install step exists on Linux)."""
        d = Gtk.Dialog(title=S('sti_ci', 1, 'Scanner and Camera Installation Wizard'), transient_for=self, modal=True)
        d.set_resizable(False)
        area = d.get_content_area(); area.set_border_width(0)
        page = DlgPage('sti_ci', '10000', custom={1001: lambda c: image('wizard-sti')})
        title = Gtk.Label(xalign=0, yalign=0)
        title.set_markup('<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288">Welcome to the Scanner and\nCamera Installation Wizard</span>')
        page.put(title, w2kdlg.mx(115), w2kdlg.my(8))
        st = Gtk.Stack(); st.add_named(page, 'welcome')
        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        p2.set_margin_start(20); p2.set_margin_end(20); p2.set_margin_top(16)
        h = Gtk.Label(xalign=0); h.set_markup('<b>Scanner and Camera Models</b>')
        t = Gtk.Label(xalign=0, label='Windows detects connected USB and network scanners and cameras automatically.\n\n'
                                      'Click Finish to open the scanning program, where you can choose your device and scan.')
        t.set_line_wrap(True); t.set_max_width_chars(1)
        p2.pack_start(h, False, False, 0); p2.pack_start(t, False, False, 0)
        st.add_named(p2, 'finish')
        area.pack_start(st, False, False, 0)
        sep = w2kdlg.Etched('horz'); sep.set_size_request(-1, 2); area.pack_start(sep, False, False, 0)
        bb = Gtk.Box(); bb.set_border_width(11)
        back = Gtk.Button.new_with_mnemonic('< _Back'); nxt = Gtk.Button.new_with_mnemonic('_Next >'); cancel = Gtk.Button(label='Cancel')
        for b in (back, nxt, cancel):
            b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-cpl2-sized'); b.set_size_request(75, 23)
        bb.pack_end(cancel, False, False, 0); bb.pack_end(Gtk.Box(), False, False, 4)
        bb.pack_end(nxt, False, False, 0); bb.pack_end(back, False, False, 0)
        area.pack_start(bb, False, False, 0)
        back.set_sensitive(False)

        def go(*_):
            if st.get_visible_child_name() == 'welcome':
                st.set_visible_child_name('finish'); back.set_sensitive(True); nxt.set_label('Finish')
            else:
                d.response(Gtk.ResponseType.OK)
                dry_spawn(['simple-scan'])
        nxt.connect('clicked', go)
        back.connect('clicked', lambda *_: (st.set_visible_child_name('welcome'), back.set_sensitive(False), nxt.set_label('_Next >')))
        cancel.connect('clicked', lambda *_: d.response(Gtk.ResponseType.CANCEL))
        d.show_all()
        d.run(); d.destroy()
        self.look()                                     # what is connected by now
