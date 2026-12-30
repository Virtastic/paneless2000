"""Automatic Updates (wuaucpl.cpl of Windows 2000 SP3), from the original template.
Backend: Ubuntu's own apt timers and unattended-upgrades, set by /usr/lib/paneless/winupdate/helper set-auto (polkit asks
for the password). Without a choice made here, everything stays exactly as Ubuntu ships it: security updates install
by themselves every morning."""
import os
import re
import subprocess
import sys

import paneless_policy
from cplbase import Gtk, Gdk, GLib, run, read, spawn, log, DRY
from w2kdlg import DlgPage, S
sys.path.append(os.environ.get('PANELESS_WU_LIB', '/usr/lib/paneless/winupdate'))
from dialogs import message        # Win2K message box

HELPER = os.environ.get('PANELESS_WU_HELPER', '/usr/lib/paneless/winupdate/helper')
CONF = os.environ.get('PANELESS_WU_AUTOCONF', '/etc/apt/apt.conf.d/21paneless-automatic-updates')
KEEP, LEARN, NOTIFY, DOWNLOAD, INSTALL, DAY, HOUR, LEARN2, DECLINED = 1008, 203, 102, 103, 104, 1009, 1010, 1002, 1004
MODES = {'notify': NOTIFY, 'download': DOWNLOAD, 'install': INSTALL}
OFF = ('Windows will no longer check for updates, and it will not install security updates by itself.\n\n'
       'Security problems found from now on stay open on this computer until you run Windows Update yourself.\n\n'
       'Do you want to turn off Automatic Updates?')


def current():
    """(mode, day 0-7, hour or -1 = Ubuntu's own times)"""
    m = re.search(r'mode: (\w+) day: (\d) hour: (-?\d+)', read(CONF))
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3))
    v = dict(re.findall(r'APT::Periodic::([\w-]+) "(\w+)"', run(['apt-config', 'dump'], 10)))
    on = lambda k: v.get(k, '0') not in ('0', '')
    return ('install' if on('Unattended-Upgrade') else 'download' if on('Download-Upgradeable-Packages') else
            'notify' if on('Update-Package-Lists') else 'off'), 0, -1


class AutomaticUpdates(Gtk.Window):
    def __init__(self, tab=None):
        super().__init__(title=S('wuaucpl', 100, 'Automatic Updates'))
        self.set_icon_name('paneless-wuaucpl'); self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', lambda w, e: self.destroy() if e.keyval == Gdk.KEY_Escape and not self.busy else None)
        self.connect('delete-event', lambda *_: self.busy)
        self.busy = False
        p = self.p = DlgPage('wuaucpl', '101'); self.add(p)
        p.text(105, S('wuaucpl', 114))
        css = Gtk.CssProvider(); css.load_from_data(b'* { font-feature-settings: "liga=0, clig=0, kern=0"; } checkbutton.wu-top check { margin-bottom: 26px; }')       # BS_TOP: beside the first line
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 700); p.w[KEEP].get_style_context().add_class('wu-top')
        for cid, link, topic in ((LEARN, 207, 'auto'), (LEARN2, 208, 'schedule')):
            t = p.w[cid].get_text(); u = S('wuaucpl', link)
            p.w[cid].set_markup(GLib.markup_escape_text(t).replace(u, '<a href="%s"><span foreground="#0000ff">%s</span></a>' % (topic, u)))
            p.w[cid].set_track_visited_links(False)
            p.w[cid].connect('activate-link', lambda *_: spawn(['paneless-help', 'update']) or True)
        p.combo(DAY, [(i, S('wuaucpl', 102 + i)) for i in range(8)])
        p.combo(HOUR, [(h, '%d:00 %s' % (h % 12 or 12, 'AM' if h < 12 else 'PM')) for h in range(24)])
        self.was = mode, day, hour = current(); log('automatic updates now:', self.was)
        p.check(KEEP, mode != 'off')
        p.check(MODES.get(mode, INSTALL), True)
        p.w[DAY].set_active(day); p.w[HOUR].set_active(hour if hour >= 0 else 6)        # Ubuntu's timer: 6:00 AM
        p.click(1, self.on_ok); p.click(2, self.destroy); p.click(1003, self.save)
        p.sensitive(1003, False)
        p.w[1].set_can_default(True)
        p.watch(self.changed, (KEEP, NOTIFY, DOWNLOAD, INSTALL, DAY, HOUR))
        self.state(); self.show_all(); self.set_default(p.w[1]); p.w[KEEP].grab_focus()

    def state(self):
        if paneless_policy.set_('NoAutoUpdate'):                  # Configure Automatic Updates in Group Policy: only shown here
            for c in (KEEP, 101, NOTIFY, DOWNLOAD, INSTALL, DAY, HOUR):
                self.p.sensitive(c, False)
            return
        on = self.p.check(KEEP)
        for c in (101, NOTIFY, DOWNLOAD, INSTALL, LEARN2):
            self.p.sensitive(c, on)
        for c in (DAY, HOUR):
            self.p.sensitive(c, on and self.p.check(INSTALL))

    def changed(self):
        self.state(); self.p.sensitive(1003, self.wanted() != self.was)

    def wanted(self):
        p = self.p
        if not p.check(KEEP):
            return ('off', 0, -1)
        mode = next(m for m, c in MODES.items() if p.check(c))
        if mode != 'install':
            return (mode, 0, -1)
        day, hour = p.w[DAY].get_active(), p.w[HOUR].get_active()
        return (mode, day, -1 if (day, hour) == (0, 6) else hour)       # every day at 6:00 AM is Ubuntu's own schedule

    def on_ok(self):
        if self.wanted() == self.was:
            self.destroy()
        else:
            self.save(then=self.destroy)

    def save(self, then=None):
        new = self.wanted()
        if new[0] == 'off':
            if message(self, self.get_title(), OFF, 'warning', ('Yes', 'No'), 1) != 'Yes':
                return
        argv = ([] if 'PANELESS_WU_HELPER' in os.environ else ['pkexec']) + [HELPER, 'set-auto', new[0], str(new[1]), str(new[2])]
        if DRY:
            log('would run:', ' '.join(argv)); rc, out = 0, 'OK'; return self.saved(rc, new, then)
        try:
            c = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return self.saved(127, new, then)
        self.busy = True; self.p.set_sensitive(False)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, c.pid, lambda pid, st: self.saved(os.waitstatus_to_exitcode(st), new, then))

    def saved(self, rc, new, then):
        self.busy = False; self.p.set_sensitive(True)
        if rc == 0:
            self.was = new; self.p.sensitive(1003, False)
            if then:
                then()
        elif rc != 126:                 # 126: the password box was cancelled; nothing changed, nothing to say
            message(self, self.get_title(), 'The settings could not be changed. You must be an administrator to change Automatic Updates.', 'error')
