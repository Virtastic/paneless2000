"""Content Advisor (Internet Options > Content): approved and blocked Web sites with a supervisor password, after msrating.dll.
Ratings of pages are not there: no page of today carries them. The settings are files of the system, /etc/paneless/content-advisor.*;
only paneless-advisor-helper writes them, through pkexec, which asks for an administrator's password every time."""
import json
import os
import re

from cplbase import Gtk, Gdk, GLib
from gi.repository import Gio
from ui import Page, check, dialog, edit, group, icon, plain_content, push, run, tell, text, custom

HELPER = '/usr/local/libexec/paneless-advisor-helper'
CONF, KEY = '/etc/paneless/content-advisor.json', '/etc/paneless/content-advisor.key'
TITLE, WARN = 'Content Advisor', Gtk.MessageType.WARNING
SITE = re.compile(r'(?:https?://)?(?:[a-z0-9_-]+(?:\.[a-z0-9_-]+)*|\[[0-9a-f:]+\])(?::\d{1,5})?(?:/[!-~]*)?')


def state():
    """What counts now: {'on', 'unrated', 'sites'}"""
    try:
        with open(CONF, encoding='utf-8') as f:
            o = json.load(f)
    except (OSError, ValueError):
        o = {}
    return {'on': o.get('on') is True, 'unrated': o.get('unrated') is True, 'sites': [list(x) for x in o.get('sites') or []]}


def installed():
    return os.path.exists(KEY)


class Helper:
    """The helper as long as the dialogs are open. None from say(): the question for the administrator was closed."""

    def __init__(self, parent):
        self.parent, self.p = parent, None

    def say(self, **rq):
        if self.p is None:
            try:
                self.p = Gio.Subprocess.new(['pkexec', HELPER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
            except GLib.Error:
                return {'ok': False, 'why': 'start'}
            self.out = Gio.DataInputStream.new(self.p.get_stdout_pipe())
        got, loop = [], GLib.MainLoop()

        def done(src, res):
            try:
                got.append(src.read_line_finish_utf8(res)[0])
            except GLib.Error:
                got.append(None)
            loop.quit()
        self.parent.set_sensitive(False)
        try:
            self.p.get_stdin_pipe().write_all((json.dumps(rq) + '\n').encode(), None)
            self.p.get_stdin_pipe().flush(None)
            self.out.read_line_async(GLib.PRIORITY_DEFAULT, None, done)
            loop.run()
        except GLib.Error:
            got.append(None)
        self.parent.set_sensitive(True)
        if got[0] is None:
            self.p.wait(None)
            code = self.p.get_exit_status() if self.p.get_if_exited() else 1
            self.p = None
            return None if code in (126, 127) else {'ok': False, 'why': 'ended'}
        return json.loads(got[0])

    def close(self):
        if self.p is not None:
            try:
                self.p.get_stdin_pipe().close(None)
            except GLib.Error:
                pass
            self.p = None


def failed(parent, r):
    """True if something went wrong; says it, unless the question was only closed"""
    if r is None:
        return True
    if not r.get('ok'):
        tell(parent, 'Could not save settings to the Approved Sites List.' if r.get('why') != 'exists' else
             'Content Advisor has been set up by someone else meanwhile. Click Settings to change it.', WARN, TITLE)
        return True
    return False


def supervisor(parent, h):
    """Supervisor Password Required (dialog 130). True when it was right."""
    p = Page('advisor-password', 'Supervisor Password Required', 206, 52, [
        text(7, 7, 137, 21, 'The supervisor password is required before you can continue.'),
        text(7, 33, 33, 8, '&Password:'), edit(131, 44, 31, 93, 14, password=True), push(1, 149, 7, 50, 14, 'OK'), push(2, 149, 24, 50, 14, 'Cancel')])
    d = dialog(parent, p)

    def accept():
        r = h.say(op='check', password=p.text(131)) if p.text(131) else {'why': 'wrong'}
        if r is None:
            return False
        if not r.get('ok'):
            tell(d, 'The password you typed in is incorrect.', WARN, TITLE)
            p.text(131, '')
            p.w[131].grab_focus()
            return False
        return True
    return run(d, accept)


def new_password(parent, do, change=False):
    """Create (129) or Change Supervisor Password (137). do(dialog, old, new) carries it out; False keeps the window"""
    if change:
        rows = [text(7, 10, 54, 8, '&Old password:'), edit(138, 85, 7, 80, 14, password=True), text(7, 26, 54, 8, '&New password:'),
                edit(170, 85, 23, 80, 14, password=True), text(7, 42, 74, 8, '&Confirm new password:'), edit(132, 85, 39, 80, 14, password=True)]
        w, height, title = 231, 60, 'Change Supervisor Password'
    else:
        rows = [text(7, 7, 159, 59, 'To prevent children from changing their Content Advisor settings or turning it off, you must create a supervisor password.\n\n'
                     'Content Advisor settings can be changed or turned on or off only by people who know the password.'),
                text(7, 71, 54, 8, '&Password:'), edit(170, 72, 69, 80, 14, password=True), text(7, 87, 63, 8, '&Confirm password:'), edit(132, 72, 85, 80, 14, password=True)]
        w, height, title = 231, 106, 'Create Supervisor Password'
    p = Page('advisor-new-%d' % change, title, w, height, rows + [push(1, 174, 7, 50, 14, 'OK'), push(2, 174, 24, 50, 14, 'Cancel')])
    d = dialog(parent, p)

    def accept():
        bad = ('You must type in the old supervisor password.' if change and not p.text(138) else 'You must type in a password.' if not p.text(170) else
               'You must type in a confirmation password.' if not p.text(132) else 'Your password and confirmation password do not match.' if p.text(170) != p.text(132) else None)
        if bad:
            tell(d, bad, WARN, TITLE)
            return False
        return do(d, p.text(138) if change else None, p.text(170))
    return run(d, accept)


class Sites(Gtk.TreeView):
    """The list of approved and disapproved sites: a green tick or a red sign in front, as in the original"""

    def __init__(self):
        super().__init__(model=Gtk.ListStore(str, bool), headers_visible=False)
        col, sign, name = Gtk.TreeViewColumn(), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(sign, False)
        col.pack_start(name, True)
        col.add_attribute(name, 'text', 0)
        col.set_cell_data_func(sign, lambda _c, cell, m, it, _d: cell.set_property('surface', self.sign(m[it][1])))
        self.append_column(col)

    @staticmethod
    def sign(ok):
        from ui import surface
        return surface('trusted' if ok else 'restricted', 16)


def settings(parent, h, s):
    """The property sheet: General and Approved Sites. None (Cancel) or the new settings."""
    tree = Sites()
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC, shadow_type=Gtk.ShadowType.IN)
    sw.add(tree)
    sites = Page('advisor-sites', 'Approved Sites', 252, 212, [
        icon(7, 7, 'links'), text(34, 7, 211, 20, 'You can create a list of Web sites that are always viewable or never viewable regardless of how they are rated.'),
        text(13, 33, 100, 8, 'Allow &this Web site:'), edit(1011, 13, 47, 176, 14), push(1012, 195, 37, 50, 14, 'Al&ways'), push(1018, 195, 57, 50, 14, '&Never'),
        text(13, 67, 170, 8, '&List of approved and disapproved Web sites:'), custom(1014, 13, 81, 176, 124), push(1015, 195, 81, 50, 14, '&Remove')],
        custom={1014: lambda c: sw})
    gen = Page('advisor-general', 'General', 252, 212, [
        group(7, 7, 239, 50, 'User options'), check(115, 14, 20, 190, 10, '&Users can see sites that have no rating'),
        check(116, 14, 32, 224, 20, '&Supervisor can type a password to allow users to view restricted content'),
        group(7, 61, 239, 75, 'Supervisor password'), icon(13, 76, 'certificate'),
        text(40, 74, 190, 33, 'The supervisor password allows you to change Content Advisor settings or turn Content Advisor on or off. To change the '
                              'supervisor password, click Change Password.'), push(119, 163, 114, 75, 14, '&Change Password...'),
        group(7, 140, 239, 56, 'Rating systems', 164), icon(13, 158, 'internet'),
        text(41, 152, 192, 25, 'Web sites no longer carry ratings, so every Web site counts as one that has no rating.', 166),
        push(1000, 82, 177, 75, 14, '&Find Rating Systems'), push(155, 163, 177, 75, 14, '&Rating Systems...')])
    gen.check(115, s['unrated'])
    for cid in (116, 1000, 155):
        gen.sensitive(cid, False)
    gen.sensitive(119, installed())
    gen.help({115: 'When this is on, only the Web sites marked Never are blocked. When it is off, only the Web sites marked Always can be opened.',
              116: 'Not available. To allow a Web site, add it on the Approved Sites tab.'})
    m = tree.get_model()
    for a, ok in s['sites']:
        m.append([a, ok])

    d = Gtk.Dialog(title=TITLE, transient_for=parent, modal=True)
    d.set_resizable(False)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    area = d.get_content_area()
    area.set_border_width(0)
    plain_content(d, area)
    nb = Gtk.Notebook()
    nb.set_border_width(6)
    for page in (sites, gen):
        nb.append_page(page, Gtk.Label(label=page.title))
    area.pack_start(nb, True, True, 0)
    row = Gtk.Box(spacing=6, halign=Gtk.Align.END)
    row.set_border_width(6)
    for lab, resp in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL)):
        b = Gtk.Button(label=lab)
        for c in ('paneless-button', 'paneless-cpl2-sized'):
            b.get_style_context().add_class(c)
        b.set_size_request(75, 23)
        b.connect('clicked', lambda _b, r=resp: d.response(r))
        row.pack_start(b, False, False, 0)
        if resp == Gtk.ResponseType.OK:
            b.set_can_default(True)
            d.set_default(b)
    area.pack_start(row, False, False, 0)

    def put(ok):
        a = sites.text(1011).strip()
        a = re.sub(r'^([a-z]+://)?[^/]+', lambda x: x.group(0).lower(), a)
        if not SITE.fullmatch(a) or len(a) > 500 or '.' not in a.split('://')[-1] and ':' not in a and not a.startswith('http') and '/' in a:
            tell(d, 'The Web Site you have entered is not valid.', WARN, 'Invalid Web Site')
            return
        if any(r[0].rstrip('/') == a.rstrip('/') for r in m):
            tell(d, 'The Web Site you have entered already exists in your list of approved and disapproved Web sites.', WARN, 'Duplicate Web Site')
            return
        tree.get_selection().select_iter(m.append([a, ok]))
        sites.text(1011, '')
        sites.w[1011].grab_focus()

    def remove():
        _m, it = tree.get_selection().get_selected()
        if it:
            m.remove(it)
    sites.click(1012, lambda: put(True))
    sites.click(1018, lambda: put(False))
    sites.click(1015, remove)

    def grey(*_):
        for cid in (1012, 1018):
            sites.sensitive(cid, bool(sites.text(1011).strip()))
        sites.sensitive(1015, tree.get_selection().get_selected()[1] is not None)
    sites.on(1011, 'changed', grey)
    tree.get_selection().connect('changed', grey)
    grey()

    def change():
        def do(w, old, new):
            a = h.say(op='check', password=old)
            if a is not None and not a.get('ok'):
                tell(w, 'The password you typed in is incorrect.', WARN, TITLE)
            return bool(a and a.get('ok')) and not failed(w, h.say(op='password', password=new))
        if new_password(d, do, True):
            tell(d, 'The password was successfully changed.', title=TITLE)
    gen.click(119, change)
    if not run(d):
        return None
    return {'unrated': gen.check(115), 'sites': [[r[0], r[1]] for r in m]}


CLOSE = 'To ensure that recently viewed sites cannot be viewed if they do not meet your criteria, please close any Internet Explorer windows, and then open a new one.'


def enable(parent):
    """Enable... or Disable...: True if something changed"""
    h, s = Helper(parent), state()
    try:
        if not installed():
            new = settings(parent, h, s)
            if not new or not new_password(parent, lambda w, _old, pw: not failed(w, h.say(op='create', password=pw, set=new))):
                return False
            tell(parent, 'Content Advisor has been enabled. If you want to change the settings later, click Settings.\n\n' + CLOSE, title=TITLE)
            return True
        if not supervisor(parent, h) or failed(parent, h.say(op='off' if s['on'] else 'on')):
            return False
        tell(parent, 'Content Advisor has been turned off. Make sure you turn it on again before you allow someone else to use your computer.' if s['on'] else
             'Content Advisor has been turned on.\n\n' + CLOSE, title=TITLE)
        return True
    finally:
        h.close()


def change(parent):
    """Settings..."""
    h = Helper(parent)
    try:
        if supervisor(parent, h):
            new = settings(parent, h, state())
            if new:
                failed(parent, h.say(op='set', set=new))
    finally:
        h.close()
