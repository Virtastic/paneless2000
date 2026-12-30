"""Format (shell32.dll, dialog 28672): the box behind Format... in a drive's menu. The work and every safety check are Disk Management's
(admintools/diskops.py): never the disk Windows runs from, never a device that changed meanwhile, UDisks asks for the password."""
import os
import subprocess
import sys
import threading
from types import SimpleNamespace

from cplbase import Gtk, GLib, message
import w2kdlg
from w2kdlg import S

sys.path.append('/usr/local/lib/paneless/admintools')

E, W, I = Gtk.MessageType.ERROR, Gtk.MessageType.WARNING, Gtk.MessageType.INFO


def capacity(n):
    for unit, name in ((1 << 40, 'TB'), (1 << 30, 'GB'), (1 << 20, 'MB')):
        if n >= unit:
            v = '%.3g' % (n / unit) if n / unit < 1000 else '%d' % (n // unit)
            return '%s %s' % (v, name)
    return '%d KB' % (n // 1024)


class Format:
    def __init__(self, letter='', device='', *_):
        import diskops
        self.ops = diskops
        if not device:                                             # C:
            device = subprocess.run(['findmnt', '-no', 'SOURCE', '/'], capture_output=True, text=True).stdout.strip()
        self.root = letter[:1].upper() + ':\\'
        self.busy = False
        self.d = d = w2kdlg.dialog(None, 'shell32', '28672', title=S('shell32', 28742, 'Format ').rstrip() + ' ' + self.root)
        p = self.p = d.page
        try:
            size = diskops.size_of(device)
        except OSError:
            size = 0
        self.v = SimpleNamespace(path=device, size=size, rom=os.path.basename(device).startswith('sr'), fs='')
        shown = size
        if not size and self.root == 'C:\\':
            st = os.statvfs('/')
            shown = st.f_blocks * st.f_frsize
        p.combo(28673, [capacity(shown) if shown else 'Unknown capacity'])
        p.w[28673].set_active(0)
        p.combo(28677, [t for t, _k in diskops.FORMATS])
        p.w[28677].set_active(1)
        p.combo(28680, ['Default allocation size'])
        p.w[28680].set_active(0)
        p.sensitive(28675, False)                                  # no compressed volumes here
        p.w[28677].connect('changed', self.fs)
        self.fs()
        try:
            now = subprocess.run(['lsblk', '-dno', 'LABEL', device], capture_output=True, text=True).stdout.strip()
        except OSError:
            now = ''
        p.text(28679, now)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.get_style_context().add_class('paneless-no-letter-keys')
        d.show_all()
        while True:
            r = d.run()
            if self.busy:
                continue
            if r != Gtk.ResponseType.OK:
                break
            self.start()
        d.destroy()
        GLib.idle_add(Gtk.main_quit)

    def fs(self, *_):
        self.p.w[28679].set_max_length(self.ops.LABEL_MAX[self.kind()])

    def kind(self):
        return dict(self.ops.FORMATS)[self.p.text(28677)]

    def start(self):
        if not self.v.size or not self.ops.allowed(self.v):
            message(self.d, S('shell32', 28685) if self.v.rom else S('shell32', 28686), E, self.d.get_title())
            return
        label = self.p.text(28679).strip()
        if self.kind() == 'vfat':
            label = label.upper()
            if any(c in '*?/\\|.,;:+=[]<>"' for c in label):
                message(self.d, S('shell32', 28689), E, self.d.get_title())
                return
        q = Gtk.MessageDialog(transient_for=self.d, modal=True, message_type=W, buttons=Gtk.ButtonsType.OK_CANCEL,
                              text=S('shell32', 28694, 'WARNING: Formatting will erase ALL data on this disk.\n'
                                     'To format the disk, click OK. To quit, click CANCEL.'))
        q.set_title(self.d.get_title())
        q.set_default_response(Gtk.ResponseType.CANCEL)
        r = q.run()
        q.destroy()
        if r != Gtk.ResponseType.OK:
            return
        self.set_busy(True)
        res = {}

        def work():
            try:
                self.ops.do_format(self.v, self.kind_now, label, self.quick_now)
            except Exception as e:
                res['e'] = e
            GLib.idle_add(self.done, res)
        self.kind_now, self.quick_now = self.kind(), self.p.check(28674)
        self.timer = GLib.timeout_add(500, self.progress)
        threading.Thread(target=work, daemon=True).start()

    def set_busy(self, on):
        self.busy = on
        self.d.set_title((S('shell32', 28741, 'Formatting ') if on else S('shell32', 28742, 'Format ')).rstrip() + ' ' + self.root)
        for i in (1, 2, 28673, 28677, 28680, 28679, 28674):
            self.p.sensitive(i, not on)

    def progress(self):
        """UDisks' own figure for the running job (only a full format has one)"""
        if not self.busy:
            return False
        try:
            r = self.ops.call.__globals__['Gio'].bus_get_sync(1, None).call_sync(
                self.ops.UD, self.ops.P, 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects', None, None, 0, 2000, None).unpack()[0]
            for path, ifaces in r.items():
                j = ifaces.get(self.ops.UD + '.Job')
                if j and j.get('ProgressValid') and str(j.get('Operation', '')).startswith('format'):
                    self.p.w[28678].set_fraction(j['Progress'])
        except GLib.Error:
            pass
        return True

    def done(self, res):
        self.set_busy(False)
        bar = self.p.w[28678]
        if 'e' in res:
            t = self.ops.error(res['e'])
            if t:
                message(self.d, S('shell32', 28682, 'Windows was unable to complete the format.') + '\n\n' + t, E, self.d.get_title())
        else:
            bar.set_fraction(1.0)
            message(self.d, S('shell32', 28691, 'Format Complete.'), I, self.d.get_title())
        bar.set_fraction(0)
        return False
