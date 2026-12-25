"""System Properties > Network Identification > Properties: "Identification Changes" (netid.dll 103) and behind More "DNS Suffix and NetBIOS
Computer Name" (104). Name and suffix are real (ment2k-netid-helper, password every time) and take effect at the next start; the workgroup is
Samba's (ment2k-share-helper). Joining a domain is not possible here: greyed."""
import json
import os
import re
import socket

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11  # noqa: E402

from cplbase import Gdk, Gtk, act, cpl, message, read  # noqa: E402
from w2kdlg import S, dialog  # noqa: E402

HELPER = '/usr/local/libexec/ment2k-netid-helper'
TITLE = 'Network Identification'
LABEL = r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?'
fill = lambda sid, *a: re.sub(r'%(\d)(?:!d!)?', lambda m: str(a[int(m.group(1)) - 1]), S('netid', sid))


def names():
    """(computer name, primary DNS suffix) as they are from the next start on"""
    return cpl.identification()


def full(name, suffix):
    return cpl.full_name_of(name, suffix)


def ok_name(d, name, group):
    e = lambda sid, *a: message(d, fill(sid, *a), Gtk.MessageType.ERROR, title=TITLE)
    if len(name) > 63:
        return e(10, name, 63)
    if name.isdigit():
        return e(1029, name)
    if not re.fullmatch(LABEL, name):
        return e(11)
    if name.upper() == group.upper():
        return e(1033)
    if len(name) > 15:
        q = Gtk.MessageDialog(transient_for=d, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK_CANCEL,
                              text=fill(28, 15, name[:15].upper()))
        q.set_title(TITLE)
        r = q.run()
        q.destroy()
        return r == Gtk.ResponseType.OK
    return True


def ok_suffix(d, s):
    e = lambda sid, *a: message(d, fill(sid, *a), Gtk.MessageType.ERROR, title=TITLE)
    if not s:
        return True
    if len(s) > 155:
        return e(9, s, 155)
    parts = s.split('.')
    if not all(parts) or any(len(p) > 63 for p in parts):
        return e(8, s, 63)
    if parts[0].isdigit() or parts[-1].isdigit():
        return e(1031, s)
    if not all(re.fullmatch(LABEL, p) for p in parts):
        return e(1032, s)
    return True


def more(d, name, suffix):
    m = dialog(d, 'netid', '104')
    p = m.page
    p.text(1011, suffix)
    p.text(1013, name[:15].upper())
    p.w[1013].get_style_context().add_class('ment2k-cpl2-readonly')
    p.check(115, True)
    p.sensitive(115, False)                                  # only a domain could change it
    m.show_all()
    while m.run() == Gtk.ResponseType.OK:
        new = p.text(1011).strip().strip('.')
        if ok_suffix(m, new):
            suffix = new
            break
    m.destroy()
    return suffix


def why(rc, out):
    """the second half of a failure's message. 126 and 127: the password question was cancelled, not answered or refused; to Windows that is
    error 5. (127 is also a helper that is not there.)"""
    if rc == 126 or rc == 127 and 'no such file' not in out.lower():
        return 'Access is denied.'
    return out.strip() or 'Access is denied.'


def save(d, name, suffix, group):
    """True when the window can close"""
    now, now_suffix = names()
    renamed = (name, suffix) != (now, now_suffix)
    if renamed and not ok_name(d, name, group):
        return False
    if group.upper() != cpl.workgroup():
        if not re.fullmatch(r'[A-Z0-9][A-Z0-9 !@#$^&()_.{}~-]{0,14}', group.upper()):
            message(d, 'The workgroup name "%s" is not valid.' % group, Gtk.MessageType.ERROR, title=TITLE)
            return False
        rc, out = act([cpl.SHARE_HELPER], root=True, input=json.dumps({'do': 'workgroup', 'name': group.upper()}))
        if rc:
            message(d, fill(18, group) + '\n\n' + why(rc, out), Gtk.MessageType.ERROR, title=TITLE)
            return False
        message(d, fill(22, group.upper()), Gtk.MessageType.INFO, title=TITLE)
    if renamed:
        rc, out = act([HELPER], root=True, input=json.dumps({'name': name, 'suffix': suffix}))
        if rc:
            message(d, fill(14 if name != now else 16, name if name != now else suffix) + '\n\n' + why(rc, out),
                    Gtk.MessageType.ERROR, title=TITLE)
            return False
        message(d, S('netid', 24), Gtk.MessageType.INFO, title=TITLE)
    return True


def show(parent='0'):
    d = dialog(None, 'netid', '103', custom={1001: lambda c: Gtk.Label(xalign=0, yalign=0, selectable=True)})     # an edit field without a frame
    p = d.page
    name, suffix = names()
    state = {'suffix': suffix}
    p.text(1017, S('netid', 25))
    p.w[1002].set_max_length(63)
    p.w[1007].set_max_length(15)
    say = lambda *_: p.text(1001, full(p.text(1002).strip(), state['suffix']))
    p.text(1002, name)
    p.text(1007, cpl.workgroup())
    say()
    p.w[1002].connect('changed', say)

    def on_more():
        state['suffix'] = more(d, p.text(1002).strip(), state['suffix'])
        say()
    p.click(1003, on_more)
    p.check(1004, True)
    for cid in (1008, 116):
        p.sensitive(cid, False)
    if not (os.path.exists(cpl.SHARE_HELPER) and os.path.exists('/usr/sbin/smbd')):
        p.sensitive(1007, False)
    d.show_all()
    p.w[1002].grab_focus()
    if int(parent, 0):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(parent, 0))
        if top is not None:
            d.get_window().set_transient_for(top)
    while d.run() == Gtk.ResponseType.OK and not save(d, p.text(1002).strip(), state['suffix'], p.text(1007).strip()):
        pass
    d.destroy()
