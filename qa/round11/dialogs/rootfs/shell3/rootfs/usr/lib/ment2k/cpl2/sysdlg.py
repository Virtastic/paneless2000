"""System Properties' dialogs on their original templates: Performance Options, Startup and Recovery
(sysdm.cpl) and Driver Signing Options (sigtab.dll).

They show this computer's real settings. Startup and Recovery changes how long the list of operating systems is
shown and whether the computer restarts after a system failure (the administrators' helper asks for the password);
what this system does not have, or what is not for these dialogs to write, is greyed."""
import glob
import re
import subprocess

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11, Gdk, GLib, Gtk  # noqa: E402

from cplbase import message, read, spawn  # noqa: E402,F401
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
    on = secs.isdigit() and secs != '0'
    p.updown(302, 301, 0, 500)
    p.w[301].set_text(secs if on else '30')
    p.w[303].connect('toggled', lambda w: [p.sensitive(c, w.get_active()) for c in (301, 302)])
    p.check(303, on)
    for c in (301, 302):
        p.sensitive(c, on)
    p.check(603, True)                                                          # the journal always has it
    p.check(608, read('/proc/sys/kernel/panic').strip() not in ('', '0'))
    p.combo(610, [('0', S('sysdm', 75, '(none)'))], '0')
    p.w[606].set_text('%SystemRoot%\\MEMORY.DMP')
    was = (secs if on else '0', p.check(608))

    def save():
        n = p.w[301].get_text().strip() if p.check(303) else '0'
        if not n.isdigit() or int(n) > 500:
            message(d, 'You must enter a value between 0 and 500 for the number of seconds to wait for a user selection.',
                    Gtk.MessageType.ERROR, title='Startup and Recovery')
            return False
        now = (str(int(n)), p.check(608))
        return now == was or admin(d, 'startup-options', now[0], 'true' if now[1] else 'false')
    d.save = save
    return 65535, 300, 603, 604, 610, 611, 606, 607


def admin(d, *args):
    """the Administrative Tools' helper, with the password question; True when it is done"""
    loop = GLib.MainLoop()
    d.page.set_sensitive(False)
    p = subprocess.Popen(['pkexec', '/usr/local/libexec/ment2k-admintools-helper'] + list(args), stderr=subprocess.PIPE,
                         stdin=subprocess.DEVNULL, text=True)
    GLib.timeout_add(100, lambda: p.poll() is None or bool(loop.quit()))
    loop.run()
    d.page.set_sensitive(True)
    if p.returncode and p.returncode not in (126, 127):      # those two: the question was cancelled
        message(d, p.stderr.read().strip() or 'Access is denied.', Gtk.MessageType.ERROR, title=d.get_title())
    return p.returncode == 0


def signing(d):
    p = d.page
    locked = '[none]' not in (read('/sys/kernel/security/lockdown') or '[none]')
    block = locked or read('/sys/module/module/parameters/sig_enforce').strip() == 'Y'
    p.check(1002 if block else 1001, True)       # else the kernel loads an unsigned driver with a warning in its log
    return 1000, 1001, 1002, 1003


DIALOGS = {'performance': ('sysdm', '103', performance), 'startup': ('sysdm', '104', startup),
           'signing': ('sigtab', '102', signing)}


def show(which='performance', parent='0', *_):
    if which == 'computername':                              # Network Identification > Properties
        import netid
        return netid.show(parent)
    module, dlg, fill = DIALOGS[which]
    d = dialog(None, module, dlg)
    for cid in fill(d):
        d.page.sensitive(cid, False)
    d.show_all()
    if int(parent, 0):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(parent, 0))
        if top is not None:
            d.get_window().set_transient_for(top)
    while d.run() == Gtk.ResponseType.OK and not getattr(d, 'save', lambda: True)():
        pass
    d.destroy()
