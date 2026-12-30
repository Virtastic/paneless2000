"""System Properties > Network Identification > Properties: "Identification Changes" (netid.dll 103) and behind More "DNS Suffix and NetBIOS
Computer Name" (104). Name and suffix are real (paneless-netid-helper, password every time) and take effect at the next start; the workgroup is
Samba's (paneless-share-helper), the domain is winbind's (domain/, paneless-domain-helper): joining, leaving and renaming a member ask for an
account of the domain first, "Domain Username And Password" (105)."""
import json
import os
import re
import sys
import threading

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11  # noqa: E402

from cplbase import Gdk, GLib, Gtk, act, cpl, message, read  # noqa: E402
from w2kdlg import S, dialog  # noqa: E402

sys.path.append('/usr/local/lib/paneless/domain')
import w2kdomain  # noqa: E402

HELPER = '/usr/local/libexec/paneless-netid-helper'
TITLE = 'Network Identification'
LABEL = r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?'
fill = lambda sid, *a: re.sub(r'%(\d)(?:!d!)?', lambda m: str(a[int(m.group(1)) - 1]), S('netid', sid))


def names():
    """(computer name, primary DNS suffix) as they are from the next start on"""
    return cpl.identification()


def full(name, suffix):
    return cpl.full_name_of(name, suffix)


def ok_name(d, name, group, domain=False):
    e = lambda sid, *a: message(d, fill(sid, *a), Gtk.MessageType.ERROR, title=TITLE)
    if len(name) > 63:
        return e(10, name, 63)
    if name.isdigit():
        return e(1029, name)
    if not re.fullmatch(LABEL, name):
        return e(11)
    if name.upper() == group.upper():
        return e(1034 if domain else 1033)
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


def more(d, name, suffix, follow):
    m = dialog(d, 'netid', '104')
    p = m.page
    p.text(1011, suffix)
    p.w[1011].set_activates_default(True)
    p.text(1013, name[:15].upper())
    p.w[1013].get_style_context().add_class('paneless-cpl2-readonly')
    p.check(115, follow)
    p.sensitive(115, w2kdomain.possible())                   # only a domain changes it
    m.show_all()
    while m.run() == Gtk.ResponseType.OK:
        new = p.text(1011).strip().strip('.')
        if ok_suffix(m, new):
            suffix, follow = new, p.check(115)
            break
    m.destroy()
    return suffix, follow


def why(rc, out):
    """the second half of a failure's message. 126 and 127: the password question was cancelled, not answered or refused; to Windows that is
    error 5. (127 is also a helper that is not there.)"""
    if rc == 126 or rc == 127 and 'no such file' not in out.lower():
        return 'Access is denied.'
    return out.strip() or 'Access is denied.'


def busy(d, fn, *a):
    """fn in a thread: a domain that does not answer takes its time, and the window goes on being drawn. Clicks and keys wait."""
    out, loop = [], GLib.MainLoop()

    def run():
        try:
            out.append(fn(*a))
        except Exception as e:                               # raised again below, where the window is
            out.append(e)
        GLib.idle_add(loop.quit)
    win = d.get_window()
    if win:
        win.set_cursor(Gdk.Cursor.new_from_name(d.get_display(), 'wait'))
    focus = d.get_focus()
    d.set_sensitive(False)
    threading.Thread(target=run, daemon=True).start()
    loop.run()
    d.set_sensitive(True)
    if focus is not None:
        focus.grab_focus()
    if win:
        win.set_cursor(None)
    if isinstance(out[0], Exception):
        raise out[0]
    return out[0]


def domain_do(d, **request):
    """the helper's answer; {'error': 5} when the password question was cancelled"""
    rc, out = busy(d, lambda: act([w2kdomain.HELPER], root=True, input=json.dumps(request), timeout=400))
    try:
        answer = json.loads(out.strip().splitlines()[-1]) if rc == 0 else {}
    except (ValueError, IndexError):
        answer = {}
    return answer if answer.get('ok') or answer.get('error') else {'error': 5}


def said(answer):
    return w2kdomain.ERRORS.get(answer.get('error'), w2kdomain.ERRORS[5])


def credentials(d, text=None):
    """(user name, password) of an account of the domain, None for Cancel"""
    m = dialog(d, 'netid', '105')
    if text:
        m.page.text(1017, text)
    for cid in (1014, 1015):
        m.page.w[cid].set_activates_default(True)
    m.show_all()
    m.page.w[1014].grab_focus()
    ok = m.run() == Gtk.ResponseType.OK
    got = m.page.text(1014).strip(), m.page.w[1015].get_text()
    m.page.w[1015].set_text('')
    m.destroy()
    return got if ok else None


def certain(d, typed):
    """-> the full name of the domain that was typed, None: it was not found, or it is not the one that was meant. A short name is completed with
    what the network says (the DNS suffixes of the DHCP server, a broadcast), so somebody else's domain can answer to it. The full name is shown
    before anybody's password goes there; a full name that was typed needs no question."""
    known = d.__dict__.setdefault('certain', {})
    now = w2kdomain.state()
    if now and typed.upper() in (now['domain'], now['realm'].upper()):
        return now['realm']
    if typed.upper() in known:
        return known[typed.upper()]
    try:
        found = busy(d, w2kdomain.look_up, typed)
    except w2kdomain.Fault as e:
        message(d, fill(13, typed) + '\n\n' + str(e), Gtk.MessageType.ERROR, title=TITLE)
        return None
    if '.' not in typed:
        q = Gtk.MessageDialog(transient_for=d, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.YES_NO, title=TITLE,
                              text='The full name of the domain "%s" is "%s".\nThe domain controller "%s" answered for it.\n\n'
                                   'Your user name and password will be sent to this domain. Do you want to continue?' % (typed, found['realm'], found['dc']))
        q.set_default_response(Gtk.ResponseType.NO)
        r = q.run()
        q.destroy()
        if r != Gtk.ResponseType.YES:
            return None
    known[typed.upper()] = known[found['realm'].upper()] = known[found['domain']] = found['realm']
    return found['realm']


def join(d, domain, name, suffix, follow):
    """into the domain, or a member gets another name. True when the window can close"""
    now = w2kdomain.state()
    same = bool(now) and domain.upper() in (now['domain'], now['realm'].upper())
    old = names()[0]
    full_name = certain(d, domain)                           # a name that nobody answers to is said before anybody types a password
    if full_name is None:
        return False
    who = credentials(d, S('netid', 27) if same else None)
    if who is None:
        return False
    answer = domain_do(d, do='join', domain=full_name, user=who[0], password=who[1], name=name if name != old else None, suffix=follow)
    if not answer.get('ok'):
        message(d, (fill(19, name) if same else fill(13, domain)) + '\n\n' + said(answer), Gtk.MessageType.ERROR, title=TITLE)
        return False
    if not same:
        message(d, fill(23, domain), Gtk.MessageType.INFO, title=TITLE)
    message(d, S('netid', 24), Gtk.MessageType.INFO, title=TITLE)
    return True


def leave(d, group):
    """out of the domain, True when it is done. A domain that is gone or out of reach holds nobody: the computer leaves all the same."""
    now = w2kdomain.state()
    if not valid_group(d, group):
        return False
    who = credentials(d)
    if who is None:
        return False
    answer = domain_do(d, do='leave', workgroup=group.upper(), user=who[0], password=who[1])
    if not answer.get('ok'):
        message(d, fill(17, now['realm']) + '\n\n' + said(answer), Gtk.MessageType.ERROR, title=TITLE)
        return False
    if not answer.get('told'):
        message(d, fill(20, now['realm']), Gtk.MessageType.WARNING, title=TITLE)
    message(d, fill(22, group.upper()), Gtk.MessageType.INFO, title=TITLE)
    return True


def valid_group(d, group):
    if re.fullmatch(r'[A-Z0-9][A-Z0-9 !@#$^&()_.{}~-]{0,14}', group.upper()):
        return True
    message(d, 'The workgroup name "%s" is not valid.' % group, Gtk.MessageType.ERROR, title=TITLE)
    return False


def save(d, name, suffix, group, domain=None, follow=True):
    """True when the window can close. domain: what was typed there, None for a workgroup"""
    now, now_suffix = names()
    member = w2kdomain.state()
    if domain is not None:
        same = bool(member) and domain.upper() in (member['domain'], member['realm'].upper())
        if not ok_name(d, name, domain.split('.')[0], True):
            return False
        if same and (name, suffix) == (now, now_suffix):
            return True
        if not same or name != now:
            return join(d, domain, name, suffix, follow)
    elif member:
        if name != now and not ok_name(d, name, group) or not leave(d, group):
            return False
        now, now_suffix = names()                            # the suffix went with the domain
        suffix = now_suffix
    renamed = (name, suffix) != (now, now_suffix)
    if domain is None and renamed and not ok_name(d, name, group):
        return False
    if domain is None and group.upper() != cpl.workgroup():
        if not valid_group(d, group):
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
    state = {'suffix': suffix, 'follow': True}
    member = w2kdomain.state()
    p.text(1017, S('netid', 25))
    for cid in (1002, 116, 1007):
        p.w[cid].set_activates_default(True)
    p.w[1002].set_max_length(63)
    p.w[1007].set_max_length(15)
    say = lambda *_: p.text(1001, full(p.text(1002).strip(), state['suffix']))
    p.text(1002, name)
    p.text(1007, '' if member else cpl.workgroup())
    p.text(116, member.get('realm', ''))
    say()
    p.w[1002].connect('changed', say)

    def on_more():
        state['suffix'], state['follow'] = more(d, p.text(1002).strip(), state['suffix'], state['follow'])
        say()
    p.click(1003, on_more)
    samba = os.path.exists(cpl.SHARE_HELPER) and os.path.exists('/usr/sbin/smbd')
    p.check(1008 if member else 1004, True)
    p.sensitive(1008, w2kdomain.possible())                  # without winbind there is no way into a domain
    p.w[116].set_max_length(155)

    def which(*_):
        p.sensitive(116, p.check(1008))
        p.sensitive(1007, p.check(1004) and samba)
    p.w[1008].connect('toggled', which)
    which()

    def ready(*_):                                           # OK needs a name in the box that is chosen
        p.sensitive(1, bool(p.text(1002).strip()) and (not samba or bool(p.text(116 if p.check(1008) else 1007).strip())))
    for cid, signal in ((1002, 'changed'), (116, 'changed'), (1007, 'changed'), (1008, 'toggled')):
        p.w[cid].connect(signal, ready)
    ready()
    d.show_all()
    p.w[1002].grab_focus()
    if int(parent, 0):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(parent, 0))
        if top is not None:
            d.get_window().set_transient_for(top)
    while d.run() == Gtk.ResponseType.OK and not save(
            d, p.text(1002).strip(), state['suffix'], p.text(1007).strip(), p.text(116).strip().strip('.') if p.check(1008) else None, state['follow']):
        pass
    d.destroy()
