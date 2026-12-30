"""Display Properties > Settings > Advanced > Color Management (icmui.dll, page 111): the colour profiles of a monitor, kept by the
colour service (colord). The profile that is the default is loaded into the graphics card and offered to programs by xiccd, at once
and at every logon; each user has his own list."""
import hashlib
import os
import shutil
import sys

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib, Gtk

from cplbase import message
from w2kdlg import DlgPage, S

BUS, ROOT, DEV, PROF = ('org.freedesktop.ColorManager', '/org/freedesktop/ColorManager', 'org.freedesktop.ColorManager.Device',
                        'org.freedesktop.ColorManager.Profile')
SYSTEM = '/usr/share/color/icc'
KINDS = {'display-device': 17, 'output-device': 18, 'input-device': 19, 'device-link': 20, 'abstract': 21, 'colorspace-conversion': 22,
         'named-color': 23}


def call(path, iface, method, args=None):
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    return bus.call_sync(BUS, path, iface, method, args, None, Gio.DBusCallFlags.NONE, 8000, None).unpack()


def props(path, iface):
    return call(path, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (iface,)))[0]


class Profile:
    def __init__(self, path):
        p = props(path, PROF)
        self.path, self.file, self.kind = path, p.get('Filename', ''), p.get('Kind', '')
        name = os.path.basename(self.file)
        self.name = p.get('Title') or name if name.startswith('edid-') or not name else os.path.splitext(name)[0]


def device(output):
    """The colour service's object of a monitor and its profiles, the default one first."""
    try:
        for d in call(ROOT, BUS, 'GetDevicesByKind', GLib.Variant('(s)', ('display',)))[0]:
            p = props(d, DEV)
            if p['Metadata'].get('XRANDR_name') == output and p['Owner'] in (0, os.getuid()):
                return d, [Profile(x) for x in p['Profiles']]
    except (GLib.Error, KeyError) as e:
        print(e, file=sys.stderr)
    return None, []


def find(path):
    """The profile of a file; one from elsewhere is first copied to the user's own profiles, where the service sees it."""
    try:
        return Profile(call(ROOT, BUS, 'FindProfileByFilename', GLib.Variant('(s)', (path,)))[0])
    except GLib.Error:
        pass
    try:                                                     # the service knows a profile once, by its contents
        with open(path, 'rb') as f:
            data = f.read()
        mark = data[84:100].hex() if any(data[84:100]) else hashlib.md5(data).hexdigest()         # the profile's own mark, if it has one
        return Profile(call(ROOT, BUS, 'FindProfileById', GLib.Variant('(s)', ('icc-' + mark,)))[0])
    except GLib.Error:
        pass
    own = os.path.join(GLib.get_user_data_dir(), 'icc')
    new = os.path.join(own, os.path.basename(path))
    if path != new:
        os.makedirs(own, exist_ok=True)
        n, (stem, ext) = 1, os.path.splitext(new)
        while os.path.exists(new) and open(new, 'rb').read() != open(path, 'rb').read():
            n += 1
            new = '%s (%d)%s' % (stem, n, ext)
        shutil.copyfile(path, new)
    loop, end = GLib.MainContext.default(), GLib.get_monotonic_time() + 5000000
    while GLib.get_monotonic_time() < end:
        try:
            return Profile(call(ROOT, BUS, 'FindProfileByFilename', GLib.Variant('(s)', (new,)))[0])
        except GLib.Error:
            for _ in range(20):
                loop.iteration(False)
                GLib.usleep(10000)
    if path != new:
        os.unlink(new)
    raise ValueError(path)


def is_profile(path):
    """The mark every ICC file carries at byte 36."""
    try:
        with open(path, 'rb') as f:
            return f.read(40)[36:40] == b'acsp'
    except OSError:
        return False


def ask(parent, text):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
    d.set_title(S('icmui', 0) or 'Color Management')
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


class Page:
    """Nothing changes before OK or Apply, as in the original."""

    def __init__(self, sheet, output, monitor):
        self.sheet = sheet
        self.device, self.old = device(output)
        self.list, self.default = list(self.old), self.old[0] if self.old else None
        p = self.page = DlgPage('icmui', '111')
        p.text(150, monitor)
        self.tv = p.w[142]
        for cid, cb in ((132, self.add), (133, self.remove), (134, self.set_default)):
            p.click(cid, cb)
        self.tv.get_selection().connect('changed', self.enable)
        self.fill()

    def fill(self, sel=None):
        st = self.tv.get_model()
        st.clear()
        for x in sorted(self.list, key=lambda x: x.name.lower()):
            it = st.append(['', x.name, x])
            if x is sel:
                self.tv.get_selection().select_iter(it)
        self.page.text(152, self.default.name if self.default else S('icmui', 25, '<None>'))
        self.enable()

    def selected(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it][2] if it else None

    def enable(self, *_):
        x = self.selected()
        self.page.sensitive(142, self.device is not None)
        self.page.sensitive(132, self.device is not None)
        self.page.sensitive(133, x is not None)
        self.page.sensitive(134, x is not None and x is not self.default)

    def add(self):
        d = Gtk.FileChooserDialog(title=S('icmui', 10, 'Add Profile Association'), transient_for=self.sheet, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, S('icmui', 11, 'A&dd').replace('&', '_'), Gtk.ResponseType.ACCEPT)
        for sid, pats in ((35, ('*.icm', '*.icc', '*.ICM', '*.ICC')), (36, ('*',))):
            f = Gtk.FileFilter()
            f.set_name(S('icmui', sid))
            for x in pats:
                f.add_pattern(x)
            d.add_filter(f)
        d.set_current_folder(SYSTEM + '/colord' if os.path.isdir(SYSTEM + '/colord') else SYSTEM)
        path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if not path:
            return
        name = os.path.basename(path)
        try:
            if not is_profile(path):
                raise ValueError(path)
            x = find(path)
        except (OSError, ValueError, GLib.Error):
            return message(self.sheet, S('icmui', 33, '%1').replace('%1', name), Gtk.MessageType.ERROR)
        if x.kind != 'display-device':
            return message(self.sheet, S('icmui', 30, '%1').replace('%1', name).replace('%2', S('icmui', KINDS.get(x.kind, 21))).replace(
                '%3', S('icmui', 17)), Gtk.MessageType.ERROR)
        have = next((y for y in self.list if y.path == x.path), None)
        if have is None:
            self.list.append(x)
            self.sheet.changed()
        self.fill(have or x)

    def remove(self):
        x = self.selected()
        if x is self.default and not ask(self.sheet, S('icmui', 44)):
            return
        self.list.remove(x)
        if x is self.default:
            self.default = None
        self.fill()
        self.sheet.changed()

    def set_default(self):
        self.default = self.selected()
        self.fill(self.default)
        self.sheet.changed()

    def save(self):
        """False: a default has to be chosen first."""
        if self.device is None or (self.list == self.old and self.default is (self.old[0] if self.old else None)):
            return True
        if self.list and self.default is None:
            message(self.sheet, S('icmui', 24), Gtk.MessageType.WARNING)
            return False
        try:
            for x in self.old:
                if x not in self.list:
                    call(self.device, DEV, 'RemoveProfile', GLib.Variant('(o)', (x.path,)))
            for x in self.list:
                if x not in self.old:
                    call(self.device, DEV, 'AddProfile', GLib.Variant('(so)', ('hard', x.path)))
            if self.default is not None:
                call(self.device, DEV, 'MakeProfileDefault', GLib.Variant('(o)', (self.default.path,)))
        except GLib.Error as e:
            message(self.sheet, S('icmui', 33, '%1').replace('%1', self.default.name if self.default else ''), Gtk.MessageType.ERROR)
            print(e.message, file=sys.stderr)
        sel, out = self.selected(), props(self.device, DEV)['Metadata'].get('XRANDR_name')
        self.device, self.old = device(out)
        self.list, self.default = list(self.old), self.old[0] if self.old else None
        self.fill(next((x for x in self.old if sel and x.path == sel.path), None))
        return True
