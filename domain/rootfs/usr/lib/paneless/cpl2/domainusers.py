"""Accounts of the domain in Users and Passwords and in the Network Identification Wizard: "Add New User" (netplwiz.dll 111, 4430), the
level of access and who has one. What an account may do is written by paneless-domain-helper; the account itself belongs to the domain."""
import grp
import json
import re
import sys

from cplbase import Gtk, Gdk, act, message, image
from w2kdlg import DlgPage, Etched, S
from wizard97 import sized

sys.path.append('/usr/local/lib/paneless/domain')
import w2kdomain  # noqa: E402

TITLE = lambda: S('netplwiz', 12182, 'Users and Passwords')
POWER, RESTRICTED = 'adm cdrom dip plugdev lpadmin netdev users'.split(), 'cdrom plugdev users'.split()     # Standard user, Restricted user
SAY = lambda sid, *a: re.sub(r'%(\d)', lambda m: str(a[int(m.group(1)) - 1]), S('netplwiz', sid)).replace('\\n', '\n')


def ask(**request):
    """One change through the helper, which asks for the password. None: done; '': the question was closed; else what went wrong."""
    rc, out = act([w2kdomain.HELPER], root=True, input=json.dumps(request))
    if rc:
        return '' if rc in (126, 127) else 'Access is denied.'
    try:
        a = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        a = {}
    return None if a.get('ok') else w2kdomain.ERRORS.get(a.get('error'), w2kdomain.ERRORS[5])


def rows():
    """[(account, group label)] of the people of the domain that were given something here, as Users and Passwords lists them"""
    return sorted((a, label(x.get('groups', []))) for a, x in w2kdomain.access().items() if x.get('kind') == 'user') if w2kdomain.state() else []


def label(groups):
    return S('netplwiz', 12179, 'Administrators') if 'sudo' in groups else 'Power Users' if 'lpadmin' in groups or 'adm' in groups else 'Users'


def level(p, current='Power Users'):
    """the choice between Standard user, Restricted user and Other on 114, 4420 and 4430"""
    from users import GROUP_NAMES
    have = {g.gr_name for g in grp.getgrall() if g.gr_gid < 1000}
    names = [(g, n) for g, n in GROUP_NAMES.items() if g in have or g == 'sudo']
    try:
        with open('/usr/share/paneless/groups.tsv', encoding='utf-8') as f:
            what = {c[0]: c[2] for c in (l.rstrip('\n').split('\t') for l in f) if len(c) == 3}
    except OSError:
        what = {}
    p.combo(1024, names, 'sudo')
    p.check(1026 if current == 'Users' else 1050 if current == 'Power Users' else 1053, True)

    def show(*_):
        p.text(1025, what.get(p.w[1024].get_active_id(), '') + ('.' if what else ''))
        for cid in (1024, 1025):
            p.sensitive(cid, p.check(1053))
    p.w[1053].connect('toggled', show)
    p.w[1024].connect('changed', show)
    show()
    return p


def groups_of(p):
    if p.check(1050):
        return POWER
    if p.check(1026):
        return RESTRICTED
    g = p.w[1024].get_active_id() or 'sudo'
    return POWER + ['sudo'] if g == 'sudo' else sorted({g, 'users'})


def browse(parent):
    import aclui
    return next(iter(aclui.pick(parent, 'Select User', only=lambda w: w.startswith('user:'), many=False)), '').partition(':')[2]


def properties(parent, account, now):
    """what an account of the domain may do here; its name and password belong to the domain, so there is no General page"""
    d = Gtk.Dialog(title='%s Properties' % account, transient_for=parent, modal=True)
    d.set_resizable(False)
    p = level(DlgPage('netplwiz', '114'), now)
    nb, area = Gtk.Notebook(), d.get_content_area()
    nb.append_page(p, Gtk.Label(label=p.title.strip()))
    area.set_border_width(5)
    area.pack_start(nb, False, False, 0)
    d.add_buttons('OK', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL, '_Apply', Gtk.ResponseType.APPLY)
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_response_sensitive(Gtk.ResponseType.APPLY, False)
    was = [groups_of(p)]
    change = lambda *_: d.set_response_sensitive(Gtk.ResponseType.APPLY, groups_of(p) != was[0])
    for cid in (1050, 1026, 1053):
        p.w[cid].connect('toggled', change)
    p.w[1024].connect('changed', change)
    d.show_all()
    while True:
        r, new = d.run(), groups_of(p)
        if r not in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
            break
        if new != was[0]:
            why = ask(do='access', account=account, groups=new)
            if why is not None:
                if why:
                    message(d, SAY(12201, account) + '\n\n' + why, Gtk.MessageType.ERROR, title=d.get_title())
                continue
            was[0] = new
            change()
        if r == Gtk.ResponseType.OK:
            break
    d.destroy()


def bad_name(user):
    return bool(re.search(r'[*+,/:;<=>?\[\\\]|]', user))


class AddNewUser(Gtk.Dialog):
    """Users and Passwords > Add on a member of a domain"""

    def __init__(self, parent, browse=None):
        super().__init__(title='Add New User', transient_for=parent, modal=True)
        self.at = 0
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        area = self.get_content_area()
        area.set_border_width(0)
        self.p1, self.p2 = self.pages = [self.page(i) for i in ('111', '4430')]
        level(self.p2)
        self.stack = Gtk.Stack()
        for i, p in enumerate(self.pages):
            self.stack.add_named(p, str(i))
        area.pack_start(self.stack, False, False, 0)
        line = Etched('horz')
        line.set_size_request(-1, 2)
        area.pack_start(line, False, False, 0)
        row = Gtk.Box()
        row.set_border_width(11)
        self.back, self.next = sized('< _Back', lambda: self.show(0)), sized('_Next >', self.go)
        cancel = sized('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL))
        row.pack_end(cancel, False, False, 0)
        row.pack_end(Gtk.Box(), False, False, 5)
        row.pack_end(self.next, False, False, 0)
        row.pack_end(self.back, False, False, 0)
        area.pack_start(row, False, False, 0)
        self.get_action_area().hide()
        self.get_action_area().set_no_show_all(True)
        self.next.set_can_default(True)
        for cid in (1010, 1028):
            self.p1.w[cid].set_activates_default(True)
            self.p1.w[cid].connect('changed', self.ready)
        self.p1.text(1028, w2kdomain.state().get('domain', ''))
        self.p1.sensitive(1027, browse is not None)
        if browse:
            self.p1.click(1027, lambda: self.browsed(browse(self)))
        self.show_all()
        self.show(0)

    @staticmethod
    def page(dlg):
        p = DlgPage('netplwiz', dlg)
        p.put(image('wizard-adduser'), 0, 0)
        return p

    def browsed(self, account):
        if account:
            dom, user = w2kdomain.split(account)
            self.p1.text(1028, dom or w2kdomain.computer())
            self.p1.text(1010, user)

    def show(self, i=None):
        if i is None:
            return Gtk.Dialog.show(self)
        self.at = i
        self.stack.set_visible_child_name(str(i))
        self.back.set_sensitive(i > 0)
        self.next.set_label('Finish' if i else '_Next >')
        self.next.grab_default()
        self.ready()
        (self.next if i else self.p1.w[1010]).grab_focus()

    def ready(self, *_):
        self.next.set_sensitive(bool(self.at or self.p1.text(1010).strip()))

    def go(self):
        typed, dom = self.p1.text(1010).strip(), self.p1.text(1028).strip()
        name = w2kdomain.account(typed, dom)
        if self.at == 0:
            if bad_name(w2kdomain.split(name)[1]):
                return self.say(12240)
            if not w2kdomain.is_domain(name):               # an account of this computer is made by the other wizard
                return self.say(12180)
            if name in w2kdomain.access():
                return self.say(12188, typed)
            return self.show(1)
        why = ask(do='access', account=name, groups=groups_of(self.p2))
        if why is None:
            self.response(Gtk.ResponseType.OK)
        elif why == w2kdomain.ERRORS[1317]:
            self.say(12010, typed, dom)
            self.show(0)
        elif why:
            message(self, SAY(12232, why), Gtk.MessageType.ERROR, title=TITLE())

    def say(self, sid, *a):
        message(self, SAY(sid, *a), Gtk.MessageType.ERROR, title=TITLE())
