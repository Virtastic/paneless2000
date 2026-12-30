"""System Properties on its original pages: sysdm.cpl 101 (General), 2000 (Hardware), 100 (User Profiles), 115 (Advanced) and
netid.dll 112 (Network Identification). What they show is this computer's; the dialogs behind the buttons are sysdlg.py, netid.py
and envvars.py.

Optional /etc/paneless/system-properties.conf (key=value): system1, system2, system3, registered1, registered2, product_id,
computer1, computer2 override the lines of the General page."""
import json
import os
import pwd
import re
import socket
import subprocess
import sys
import threading
import time

import paneless_release
from cplbase import Gtk, GLib, Pango, cpl, message, read, run, spawn, pick_tab
from mouse import BareCell
from w2kdlg import DlgPage, S, add_page, fit_sheet

sys.path.append('/usr/local/lib/paneless/domain')
import w2kdomain  # noqa: E402

PROFILE_HELPER = '/usr/local/libexec/paneless-lusrmgr-helper'


# ----------------------------------------------------------------------------- what the General page says
def conf():
    c = {}
    for line in read('/etc/paneless/system-properties.conf').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            k, v = line.split('=', 1)
            c[k.strip()] = v.strip()
    return c


def processor():
    """The processor's own name, or its family, model and stepping: what Windows 2000 shows"""
    info = {}
    for line in read('/proc/cpuinfo').split('\n\n')[0].splitlines():
        k, _, v = line.partition(':')
        info.setdefault(k.strip(), v.strip())
    name = re.sub(r'\s+', ' ', info.get('model name', '')).strip()
    return name or ('x86 Family %s Model %s Stepping %s' % (info['cpu family'], info.get('model', '?'), info.get('stepping', '?'))
                    if 'cpu family' in info else os.uname().machine)


def memory():
    m = re.search(r'MemTotal:\s+(\d+)', read('/proc/meminfo'))
    return '{:,}'.format(int(m.group(1)) if m else 0)


def product_id():
    n = str(int((read('/etc/machine-id') or '0' * 32)[:24], 16)).rjust(20, '0')
    return '%s-%s-%s-%s' % (n[0:5], n[5:8], n[8:15], n[15:20])


def full_name():
    try:
        pw = pwd.getpwuid(os.getuid())
        return pw.pw_gecos.split(',')[0] or pw.pw_name
    except KeyError:
        return os.environ.get('USER', '')


def lines_of(widget, text, width):
    """A text that is too long for one of the page's lines goes on in the next one"""
    lay, out = widget.create_pango_layout(''), ['']
    for word in text.split():
        more = (out[-1] + ' ' + word).strip()
        lay.set_text(more)
        if out[-1] and lay.get_pixel_size()[0] > width:
            out.append(word)
        else:
            out[-1] = more
    return out


def size_kb(path, budget=4.0):
    """du -s with a time budget (home folders can be huge)."""
    try:
        return int(run(['du', '-sk', '--one-file-system', path], budget).split()[0])
    except (IndexError, ValueError):
        return None


def field(_ctrl):
    """An edit field without a frame that is only read: its text can be selected and copied"""
    lab = Gtk.Label(xalign=0, yalign=0, selectable=True, ellipsize=Pango.EllipsizeMode.END)
    return lab


# ----------------------------------------------------------------------------- the sheet
class SystemProperties(cpl.Sheet):
    def __init__(self, tab=None):
        super().__init__(S('sysdm', 3, 'System Properties'), 'paneless-sysdm')
        first = self.general()
        self.identification()
        self.hardware()
        self.profiles()
        self.advanced()
        self.computer(first)                                    # the lines break by the font, which all pages decide together
        fit_sheet(self)
        self.show_all()
        self.show_netid()
        pick_tab(self, tab)

    def general(self):
        c = conf()
        p = add_page(self, DlgPage('sysdm', '101', custom={i: field for i in (54, 55, 56, 57)}))
        p.icon(51, 'sysdm-computer', 'img')
        for how in (p.w[51].set_halign, p.w[51].set_valign):                    # SS_CENTERIMAGE
            how(Gtk.Align.CENTER)
        # presentation only (like winver): the real system and kernel stay untouched in /etc/os-release and uname
        p.text(11, c.get('system1', p.text(11)))
        p.text(52, c.get('system2', '5.00.2195'))
        p.text(53, c.get('system3', paneless_release.service_pack()))
        p.text(54, c.get('registered1', full_name()))
        p.text(55, c.get('registered2', ''))
        p.text(56, c.get('product_id', product_id()))
        return p

    def computer(self, p):
        c, w = conf(), p.outer[61]._w2k_rect[2]
        lines = lines_of(p, c.get('computer1', processor()), w) + [c.get('computer2', 'AT/AT COMPATIBLE'), S('sysdm', 5, '%s KB RAM') % memory()]
        for cid, line in zip(range(61, 67), lines):
            p.text(cid, line)

    # ---- Network Identification
    def identification(self):
        p = self.netid = add_page(self, DlgPage('netid', '112', custom={1001: field, 116: field}))
        p.icon(1026, 'netid-102-16')
        self.known, self.restart = self.identity(), False
        p.click(115, lambda: self.dialog('sysdlg', 'computername', done=self.renamed))
        p.click(119, lambda: self.dialog('sysdlg', 'networkid', done=self.renamed))
        p.sensitive(119, w2kdomain.possible())
        self.connect('destroy', self.ask_restart)

    @staticmethod
    def identity():
        return cpl.identification(), w2kdomain.state().get('realm')

    def show_netid(self):
        p = self.netid
        p.text(1001, cpl.full_name_of(*cpl.identification()))
        d = w2kdomain.state()
        p.text(117, S('netid', 6, 'Domain:') if d else S('netid', 5, 'Workgroup:'))
        p.text(116, d['realm'] if d else cpl.workgroup())
        p.outer[1017].hide()                                    # reasons why the name cannot be changed: there are none here
        for cid in (1026, 1019):
            p.outer[cid].set_visible(os.path.exists(cpl.NETID_STAMP))

    def renamed(self):
        self.show_netid()
        if self.identity() != self.known:                       # asked when the window closes, as in the original
            self.known, self.restart = self.identity(), True

    def ask_restart(self, *_):
        if not self.restart:
            return
        d = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=(
            'You must restart your computer before the new settings will take effect.\n\nDo you want to restart your computer now?'))
        d.set_title('System Settings Change')
        if d.run() == Gtk.ResponseType.YES:
            spawn(['paneless-shutdown', '--reboot'])
        d.destroy()

    # ---- Hardware
    def hardware(self):
        p = add_page(self, DlgPage('sysdm', '2000'))
        for cid, name in ((2001, 'paneless-hdwwiz'), (2004, 'paneless-devmgr')):    # newdev.dll and devmgr.dll bring these two
            p.w[cid].set_from_icon_name(name, Gtk.IconSize.DND)
            p.w[cid].set_pixel_size(32)
            p.w[cid].set_halign(Gtk.Align.START)
            p.w[cid].set_valign(Gtk.Align.START)
        p.click(2003, lambda: spawn(['paneless-cpl2', 'hdwwiz']))
        p.click(2010, lambda: self.dialog('sysdlg', 'signing'))
        p.click(2006, lambda: spawn(['paneless-cpl', 'devmgr']))

    # ---- User Profiles
    def profiles(self):
        store = Gtk.ListStore(str, str, str, str, str)          # the four columns, the folder

        p = add_page(self, DlgPage('sysdm', '100'))
        tv = self.users = p.w[1000]
        for col in tv.get_columns():
            tv.remove_column(col)
        tv.set_model(store)
        tv.get_style_context().add_class('w2k-flathead')
        for i, (sid, width, right) in enumerate(((9, 153, 0), (10, 62, 1), (11, 68, 0), (12, 58, 1))):
            cell = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, xalign=right)
            col = Gtk.TreeViewColumn(S('sysdm', sid), cell, text=i)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(width)
            col.set_resizable(True)
            col.set_alignment(right)
            tv.append_column(col)
        rest = Gtk.TreeViewColumn('')                         # GTK would make the last column wider
        rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        rest.set_fixed_width(1)
        rest.set_expand(True)
        rest.pack_start(BareCell(), True)
        tv.append_column(rest)
        p.click(1001, lambda: self.delete_profile(store))
        p.sensitive(1001, False)
        sel = self.users.get_selection()
        sel.connect('changed', lambda s: p.sensitive(1001, s.get_selected()[1] is not None and      # never the one in use, as in Windows 2000
                                                     store[s.get_selected()[1]][4] != os.path.expanduser('~')))
        host, rows = socket.gethostname().split('.')[0].upper(), []
        for pw in sorted(pwd.getpwall() + w2kdomain.profiles(), key=lambda u: u.pw_name.lower()):
            if (1000 <= pw.pw_uid < 60000 or pw.pw_uid >= w2kdomain.FIRST_ID) and os.path.isdir(pw.pw_dir) and not pw.pw_shell.endswith('/subiquity-shell'):
                rows.append((store.append(['%s\\%s' % (host, pw.pw_name) if '\\' not in pw.pw_name else pw.pw_name, '', S('sysdm', 14, 'Local'), self.day(pw.pw_dir), pw.pw_dir]), pw.pw_dir))
        if rows:
            sel.select_path(Gtk.TreePath.new_first())

        def measure():
            for it, d in rows:
                kb = size_kb(d) if os.access(d, os.R_OK) else None      # not ours to look into: no number instead of a wrong one
                if kb is not None:
                    GLib.idle_add(lambda it=it, kb=kb: store.set_value(it, 1, S('sysdm', 13, '%d KB') % kb) and False)
        threading.Thread(target=measure, daemon=True).start()

    @staticmethod
    def day(folder):
        return time.strftime('%-m/%-d/%Y', time.localtime(os.stat(folder).st_mtime))

    def delete_profile(self, store):
        it = self.users.get_selection().get_selected()[1]
        name = store[it][0]
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              title=S('sysdm', 18, 'Confirm Delete'), text=S('sysdm', 17, "Are you sure you want to delete %s's profile?") % name)
        d.set_default_response(Gtk.ResponseType.NO)
        ok = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if not ok:
            return

        def work():
            try:
                far = name.rpartition('\\')[0] != w2kdomain.computer()
                r = subprocess.run(['pkexec', w2kdomain.HELPER if far else PROFILE_HELPER], capture_output=True, text=True,
                                   input=json.dumps({'do': 'profile-delete', 'account' if far else 'name': name if far else name.rpartition('\\')[2]}))
                err = '' if r.returncode in (126, 127) or r.returncode == 0 and (not far or '"ok"' in r.stdout) else r.stderr.strip() or 'Access is denied.'
            except OSError as e:
                err = e.strerror
            GLib.idle_add(done, err)

        def done(err):
            if err:
                message(self, err, Gtk.MessageType.ERROR, title=S('sysdm', 20, 'Profile Error'))
            for r in store:
                if r[0] == name and os.path.isdir(r[4]):
                    r[3] = self.day(r[4])
                elif r[0] == name:                              # of a domain account nothing stays
                    store.remove(r.iter)
                    break
        threading.Thread(target=work, daemon=True).start()

    # ---- Advanced
    def advanced(self):
        p = add_page(self, DlgPage('sysdm', '115'))
        p.click(110, lambda: self.dialog('sysdlg', 'performance'))
        p.click(130, lambda: self.dialog('envvars'))
        p.click(150, lambda: self.dialog('sysdlg', 'startup'))

    def dialog(self, *what, done=None):
        """One of System's dialogs, a program of its own so that this window goes on being drawn; modal: a grab keeps input from
        this window until it closes."""
        grab = Gtk.Invisible()
        try:
            pid = GLib.spawn_async(['paneless-cpl2', *what, str(self.get_window().get_xid())],
                                   flags=GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.DO_NOT_REAP_CHILD)[0]
        except GLib.Error:
            return
        grab.show()
        grab.grab_add()
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, lambda *_: (grab.grab_remove(), grab.destroy(), self.present(), done and done()))
