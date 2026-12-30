"""Display Properties > Settings > Advanced > Troubleshooting (deskperf.dll): how much work the graphics card does. Six steps as in the
original. The X server reads the setting when it starts (/etc/X11/xorg.conf.d/30-paneless-accel.conf), programs that draw in 3-D at logon
(/etc/X11/Xsession.d/42paneless-accel). It counts for the whole computer: paneless-accel-helper writes it after the password."""
from cplbase import Gtk, act, message, read, run, spawn
from w2kdlg import DlgPage, S

FILE = '/etc/paneless/acceleration'
HELPER = '/usr/local/libexec/paneless-accel-helper'


def level():
    t = read(FILE).strip()
    return int(t) if t in ('0', '1', '2', '3', '4', '5') else 5


class Page:
    def __init__(self, sheet):
        self.sheet = sheet
        p = self.page = DlgPage('deskperf', '200')
        self.old = level()
        t = self.bar = p.w[201]
        t.set_range(0, 5)
        t.set_increments(1, 1)
        t.set_value(self.old)
        self.say()
        if 'name:modesetting' not in run(['xrandr', '--listproviders'], 5):      # another driver has other options: leave it alone
            p.sensitive(201, False)
        t.connect('value-changed', lambda *_: (self.say(), sheet.changed()))

    def value(self):
        return int(round(self.bar.get_value()))

    def say(self):
        self.page.text(202, S('deskperf', 305 - self.value()))

    def save(self):
        if self.value() == self.old:
            return
        rc, out = act([HELPER, str(self.value())], root=True)
        if rc:
            self.bar.set_value(self.old)
            if rc not in (126, 127):                         # 126, 127: the password question was closed or refused, which has told so itself
                message(self.sheet, out, Gtk.MessageType.ERROR)
            return
        self.old = self.value()
        d = Gtk.MessageDialog(transient_for=self.sheet, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              text=S('fontext', 524).strip())
        d.set_title('System Settings Change')
        yes = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if yes:
            spawn(['paneless-shutdown', '--reboot'])
