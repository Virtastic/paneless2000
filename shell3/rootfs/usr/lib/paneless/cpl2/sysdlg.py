"""System Properties' dialogs on their original templates: Performance Options, Virtual Memory, Startup and Recovery
(sysdm.cpl) and Driver Signing Options (sigtab.dll).

They show this computer's real settings. Virtual Memory gives the paging file (/swap.img) another size. Startup and Recovery
changes which operating system starts, how long their list is shown and whether the computer restarts after a system failure
(the administrators' helper asks for the password); what this system does not have, or what is not for these dialogs to write, is greyed."""
import glob
import os
import re
import subprocess

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11, Gdk, GLib, Gtk  # noqa: E402

import paneless_pagefile as pagefile  # noqa: E402
from cplbase import message, read, spawn  # noqa: E402,F401
from w2kdlg import S, dialog, mx  # noqa: E402

PAGEFILE = '/swap.img'
KEEP_FREE, LARGEST = 500, 16777215        # MB; the helper checks the same numbers again
SMALLEST = 2                              # MB, Windows 2000's own


def for_services():
    """True when the services get more of a busy processor than the desktop's programs: asked of the kernel, not of a settings file"""
    share = [read('/sys/fs/cgroup/%s.slice/cpu.weight' % s).strip() for s in ('system', 'user')]
    return all(s.isdecimal() for s in share) and int(share[0]) > int(share[1])


def performance(d):
    """Applications / Background services: systemd's processor shares (the kernel's own switch, sched_autogroup, reaches no program here:
    measured in qa/round20/system/tests/sched.py)."""
    p = d.page
    was = for_services()
    p.check(205 if was else 204, True)

    def total():
        p.text(202, '%d %s' % (pagefile.total() // 1024, S('sysdm', 128, 'MB')))
    total()
    p.click(201, lambda: (virtual_memory(d), total()))
    d.save = lambda: p.check(205) == was or admin(d, 'optimize', 'services' if p.check(205) else 'applications')
    return () if os.path.exists('/sys/fs/cgroup/system.slice/cpu.weight') else (204, 205)


# ----------------------------------------------------------------------------- Virtual Memory
def root_fs():
    """the kind of file system C: is on"""
    kinds = [l.split(' - ')[1].split()[0] for l in read('/proc/self/mountinfo').splitlines() if l.split()[4] == '/']
    return kinds[-1] if kinds else ''


def drives():
    """[(letter, label, folder)]: C: and the other built-in drives in use, as in My Computer"""
    out = []
    names = subprocess.run(['lsblk', '-Pno', 'KNAME,LABEL,RM,HOTPLUG,MOUNTPOINT'], capture_output=True, text=True).stdout
    given = {}
    for l in glob.glob('/run/paneless-drives/[C-Z]'):
        given[read(l).strip()] = os.path.basename(l)
    for line in names.splitlines():
        r = dict(re.findall(r'(\w+)="([^"]*)"', line))
        letter = 'C' if r['MOUNTPOINT'] == '/' else given.get(r['KNAME'])
        if letter and r['MOUNTPOINT'] and '1' not in (r['RM'], r['HOTPLUG']):
            out.append((letter, r['LABEL'], r['MOUNTPOINT']))
    if not any(l == 'C' for l, _n, _m in out):                                  # the try-out session: no disk of its own
        out.append(('C', '', '/'))
    return sorted(out)


def page_size():
    """MB of C:'s paging file, 0 without one"""
    return next((kb // 1024 for path, kb, _u in pagefile.files() if path == PAGEFILE), 0)


def room(folder):
    """(MB free, MB of the whole drive). As in the original the paging file counts as free: it is what a new one takes the place of."""
    v = os.statvfs(folder)
    own = os.stat(PAGEFILE).st_size >> 20 if folder == '/' and os.path.exists(PAGEFILE) else 0
    return (v.f_bavail * v.f_frsize >> 20) + own, v.f_blocks * v.f_frsize >> 20


def judge(initial, maximum, letter, free, whole):
    """What Set says about two typed numbers: (initial, maximum) or (control, number of the text, its arguments). The order and the
    texts are sysdm.cpl's. The maximum is what the file gets, so it has to fit now: "will only grow to the size of the available
    free space" (130) can never happen here."""
    if not initial.strip():
        return 0, 0
    if not initial.strip().isdecimal():
        return 1163, 150, ()
    a = int(initial)
    if a == 0:
        return 0, 0
    if a < SMALLEST or a > LARGEST:
        return 1163, 123, (LARGEST,)
    if not maximum.strip().isdecimal():
        return 1164, 151, ()
    b = int(maximum)
    if b < a or b > LARGEST:
        return 1164, 124, (LARGEST,)
    if b > whole:
        return 1164, 126, (letter,)
    if a > free:
        return 1163, 125, ()
    if free - b < KEEP_FREE:
        return 1163 if free - a < KEEP_FREE else 1164, 136, (KEEP_FREE,)
    return a, b


def virtual_memory(parent):
    """sysdm.cpl 41. Linux gives a paging file its whole size at once and never lets it grow: the maximum is what is allocated, and
    Set shows it as both numbers. Set only notes the size; OK makes the change, at once and for every later start."""
    d = dialog(parent, 'sysdm', '41')
    p = d.page
    mb, title = S('sysdm', 128, 'MB'), S('sysdm', 101, 'System Control Panel Applet')
    rows, was = drives(), page_size()
    size = {'C': was}
    real = root_fs() == 'ext4' and os.path.isdir('/boot/grub') and not os.path.isdir('/run/casper')

    tv = p.w[1160]
    store = Gtk.ListStore(str, str, str)
    for col in tv.get_columns():
        tv.remove_column(col)
    tv.set_model(store)
    for i, width in enumerate((mx(22), mx(100), -1)):                            # the original's tab stops: 22 and 122
        cell = Gtk.CellRendererText(xpad=2 if i == 0 else 0, ypad=0)
        cell.set_fixed_size(-1, 13)                                              # a list box's row is as high as its font
        col = Gtk.TreeViewColumn('', cell, text=i)
        col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        if width > 0:
            col.set_fixed_width(width)
        else:
            col.set_expand(True)
        tv.append_column(col)
    for letter, label, _m in rows:
        store.append([letter + ':', '[%s]' % label if label else '', ''])
    css = Gtk.CssProvider()
    css.load_from_data(b'treeview { -GtkTreeView-vertical-separator: 0; -GtkTreeView-expander-size: 8; }')
    tv.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    p.move_ctrl(1160, h=3 * 13 + 4)                                              # and the box as high as whole rows
    p.w[1140].set_mnemonic_widget(tv)
    ram = int(re.search(r'MemTotal:\s*(\d+)', read('/proc/meminfo')).group(1)) // 1024
    p.text(1166, '%d %s' % (SMALLEST, mb))
    p.text(1167, '%d %s' % (max(22, ram * 3 // 2), mb))
    p.text(1168, '%d %s' % (pagefile.total() // 1024, mb))

    def chosen():
        it = tv.get_selection().get_selected()[1]
        return rows[store.get_path(it).get_indices()[0]] if it else rows[0]

    def fill(*_):
        for row, (letter, _n, _m) in zip(store, rows):
            row[2] = '%d - %d' % (size[letter], size[letter]) if size.get(letter) else ''
        letter, label, folder = chosen()
        p.text(1161, letter + ':' + ('  [%s]' % label if label else ''))
        p.text(1162, '%d %s' % (room(folder)[0], mb))
        for c in (1163, 1164):
            p.w[c].set_text(str(size[letter]) if size.get(letter) else '')
        for c in (1163, 1164, 1165):
            p.sensitive(c, real and letter == 'C')
        p.w[1].grab_default()

    def say(number, args, kind, buttons=Gtk.ButtonsType.OK):
        text = S('sysdm', number).replace('%c', '%s') % args
        b = Gtk.MessageDialog(transient_for=d, modal=True, message_type=kind, buttons=buttons, text=text)
        b.set_title(title)
        answer = b.run()
        b.destroy()
        return answer

    def set_size():
        letter, _n, folder = chosen()
        r = judge(p.w[1163].get_text(), p.w[1164].get_text(), letter, *room(folder))
        focus = r[0] if len(r) == 3 else None
        if focus:
            say(r[1], r[2], Gtk.MessageType.WARNING)
        elif r[1] < SMALLEST and size[letter] and say(139, (letter, SMALLEST), Gtk.MessageType.WARNING, Gtk.ButtonsType.YES_NO) != Gtk.ResponseType.YES:
            focus = 1163
        if focus:
            p.w[focus].grab_focus()
            return
        size[letter] = r[1]
        fill()
        tv.grab_focus()

    def save():
        return size['C'] == was or admin(d, 'paging-file', str(size['C']), title=title)

    tv.get_selection().connect('changed', fill)
    tv.connect('key-press-event', lambda _w, e: e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (d.activate_default() or True))

    def typed(w):
        if not w.has_focus():
            return
        only = re.sub('[^0-9]', '', w.get_text())
        if only != w.get_text():
            at = w.get_position()
            w.set_text(only)
            w.set_position(max(0, at - 1))
        p.w[1165].grab_default()                                                 # Enter is Set while one types

    for c in (1163, 1164):
        p.w[c].set_max_length(8)
        p.w[c].set_activates_default(True)
        p.w[c].connect('changed', typed)
    p.click(1165, set_size)
    p.w[1165].set_can_default(True)
    # Registry size: the settings here are files without a common limit
    for c in (1154, 1156, 1173):
        p.sensitive(c, False)
    tv.get_selection().select_path(Gtk.TreePath.new_first())
    fill()
    d.show_all()
    tv.grab_focus()
    until_saved(d, save)


def until_saved(d, save):
    """Show the dialog; OK closes it only when save() has done its work"""
    d.connect('response', lambda _d, r: r == Gtk.ResponseType.OK and not save() and d.stop_emission_by_name('response'))
    d.run()
    d.destroy()


# ----------------------------------------------------------------------------- Startup and Recovery
def systems():
    """[(id, name)]: the rows of the start menu, as update-grub (42_paneless_f8) has written them down"""
    rows = [l.split('\t', 1) for l in read('/boot/grub/paneless-systems').splitlines() if '\t' in l]
    short = [re.sub(r' \(on /dev/[^)]*\)$', '', n) for _i, n in rows]                  # without the disk's name where that is clear enough
    return [(i, s if short.count(s) == 1 else n) for (i, n), s in zip(rows, short)]


def startup(d):
    p = d.page
    grub = {}
    for f in ['/etc/default/grub'] + sorted(glob.glob('/etc/default/grub.d/*.cfg')):
        grub.update(re.findall(r'^\s*(GRUB_TIMEOUT|GRUB_DEFAULT|PANELESS_TITLE)=["\']?([^"\'\n]*)', read(f), re.M))
    title = grub.get('PANELESS_TITLE') or 'Microsoft Windows 2000 Professional'
    rows = systems()
    several = len(rows) > 1
    if not several:
        rows = [('0', title)]
    ids = [i for i, _n in rows]
    first = grub.get('GRUB_DEFAULT', '0')
    first = first if first in ids else ids[0]                                   # one that is gone: the first one starts, as GRUB does it
    p.combo(300, [(i, '"%s"' % n) for i, n in rows], first)
    secs = grub.get('GRUB_TIMEOUT', '0')
    if several and not os.path.exists('/etc/default/grub.d/95-paneless-startup.cfg'):
        secs = '30'                                                             # what 42_paneless_f8 gives a list with several systems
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

    def values():
        n = p.w[301].get_text().strip() if p.check(303) else '0'
        return (str(int(n)) if n.isdecimal() else n, p.check(608), p.w[300].get_active_id())
    was = values()

    def save():
        now = values()
        if not now[0].isdecimal() or int(now[0]) > 500:
            message(d, S('sysdm', 69), Gtk.MessageType.WARNING, title=S('sysdm', 63, 'Warning'))
            p.w[301].grab_focus()
            return False
        return now == was or admin(d, 'startup-options', now[0], 'true' if now[1] else 'false', *(now[2:] if several else ()))
    d.save = save
    return (603, 604, 610, 611, 606, 607) + (() if several else (300,))


def admin(d, *args, title=None):
    """the Administrative Tools' helper, with the password question; True when it is done"""
    loop = GLib.MainLoop()
    d.page.set_sensitive(False)
    stay = d.connect('delete-event', lambda *_: True)        # not in the middle of a change
    p = subprocess.Popen(['pkexec', '/usr/local/libexec/paneless-admintools-helper'] + list(args), stderr=subprocess.PIPE,
                         stdin=subprocess.DEVNULL, text=True)
    GLib.timeout_add(100, lambda: p.poll() is None or bool(loop.quit()))
    loop.run()
    d.disconnect(stay)
    d.page.set_sensitive(True)
    if p.returncode and p.returncode not in (126, 127):      # those two: the question was cancelled
        message(d, p.stderr.read().strip() or 'Access is denied.', Gtk.MessageType.ERROR, title=title or d.get_title())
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
    if which == 'networkid':                                 # Network Identification > Network ID
        import netidwiz
        return netidwiz.show(parent)
    module, dlg, fill = DIALOGS[which]
    d = dialog(None, module, dlg)
    for cid in fill(d):
        d.page.sensitive(cid, False)
    d.show_all()
    if int(parent, 0):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(parent, 0))
        if top is not None:
            d.get_window().set_transient_for(top)
    until_saved(d, getattr(d, 'save', lambda: True))
