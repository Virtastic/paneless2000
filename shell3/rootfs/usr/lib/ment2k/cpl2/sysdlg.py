"""System Properties' dialogs on their original templates: Performance Options, Startup and Recovery
(sysdm.cpl) and Driver Signing Options (sigtab.dll).

They show this computer's real settings. As for a Windows 2000 user who is not an administrator, the
settings themselves are greyed: Linux keeps them in system files that these dialogs do not write."""
import glob
import re

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11, Gdk, Gtk  # noqa: E402

from cplbase import read, spawn  # noqa: E402,F401
from w2kdlg import S, dialog  # noqa: E402


def performance(d):
    p = d.page
    apps = read('/proc/sys/kernel/sched_autogroup_enabled').strip() != '0'      # the desktop's programs first
    p.check(204, apps)
    p.check(205, not apps)
    m = re.search(r'SwapTotal:\s*(\d+)', read('/proc/meminfo'))
    p.text(202, '%d MB' % (int(m.group(1)) // 1024 if m else 0))
    return 204, 205, 201


def startup(d):
    p = d.page
    grub = {}
    for f in ['/etc/default/grub'] + sorted(glob.glob('/etc/default/grub.d/*.cfg')):
        grub.update(re.findall(r'^\s*(GRUB_TIMEOUT|MENT2K_TITLE)=["\']?([^"\'\n]*)', read(f), re.M))
    title = grub.get('MENT2K_TITLE') or 'Microsoft Windows 2000 Professional'
    p.combo(300, [('0', '"%s"' % title)], '0')
    secs = grub.get('GRUB_TIMEOUT', '0')
    p.check(303, secs != '0')
    p.w[301].set_text(secs if secs.isdigit() else '30')
    p.check(603, True)                                                          # the journal always has it
    p.check(608, read('/proc/sys/kernel/panic').strip() not in ('', '0'))
    p.combo(610, [('0', S('sysdm', 75, '(none)'))], '0')
    p.w[606].set_text('%SystemRoot%\\MEMORY.DMP')
    return 65535, 300, 303, 305, 301, 302, 603, 604, 608, 610, 611, 606, 607


def signing(d):
    p = d.page
    locked = '[none]' not in (read('/sys/kernel/security/lockdown') or '[none]')
    block = locked or read('/sys/module/module/parameters/sig_enforce').strip() == 'Y'
    p.check(1002 if block else 1001, True)       # else the kernel loads an unsigned driver with a warning in its log
    return 1000, 1001, 1002, 1003


DIALOGS = {'performance': ('sysdm', '103', performance), 'startup': ('sysdm', '104', startup),
           'signing': ('sigtab', '102', signing)}


def show(which='performance', parent='0', *_):
    module, dlg, fill = DIALOGS[which]
    d = dialog(None, module, dlg)
    for cid in fill(d):
        d.page.sensitive(cid, False)
    d.show_all()
    if int(parent, 0):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(parent, 0))
        if top is not None:
            d.get_window().set_transient_for(top)
    d.run()
    d.destroy()
