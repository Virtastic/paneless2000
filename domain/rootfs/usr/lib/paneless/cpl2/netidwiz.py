"""Network Identification Wizard (System Properties > Network Identification > Network ID): the pages of netplwiz.dll 4420 to 4434 with its own
texts and pictures. Sizes from the CD's pictures of the wizard (JNDOMWIZ): 497 x 337 above the line, a header of 82."""
import sys

import wizard97
from cplbase import Gdk, Gtk, cpl, message, spawn, paint
from hdwwiz import text, _area, _white
from w2kdlg import DlgPage, Etched, S
import domainusers
import netid
from domainusers import SAY

import gi
gi.require_version('GdkX11', '3.0')
from gi.repository import GdkX11  # noqa: E402

sys.path.append('/usr/local/lib/paneless/domain')
import w2kdomain  # noqa: E402

W, HEAD = wizard97.W, 82
wizard97.H = 337
css = Gtk.CssProvider()
css.load_from_data(b'.netid-face, .netid-face * { font-family: Tahoma; font-size: 8pt; } '
                   b'.netid-face .netid-top > radio { margin-bottom: 18px; }')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)

# page: (template, title, line below it)
PAGES = {'use': ('4433', 4477, 4478), 'kind': ('4424', 4458, 4459), 'group': ('4425', 4451, 4460), 'info': ('4421', 4461, 4462),
         'user': ('4422', 4465, 4466), 'computer': ('4429', 4463, 4464), 'add': ('4434', 12218, 12219), 'level': ('4420', 4456, 4457)}


def art_keys(cr, c):
    """the pictures of the CD are used"""


def black(w, cr):
    cr.set_source_rgb(0, 0, 0)
    cr.paint()
    return True


class Interior(wizard97.PPage):
    def __init__(self, title, sub):
        super().__init__()

        def head(w, cr):
            paint(cr, 'wizard-netid-head', 0, 0)
            return True
        self.put(_area(W, HEAD, _white), 0, 0)
        self.put(text(title, bold=True), 22, 10)
        self.put(text(sub, 380), 44, 25)
        self.put(_area(49, 49, head), W - 54, 5)
        e = Etched('horz')
        e.set_size_request(W, 2)
        self.put(e, 0, HEAD)


class NetworkIdentificationWizard(wizard97.Wizard):
    title = property(lambda self: S('netplwiz', 4450))
    art, big = staticmethod(art_keys), staticmethod(art_keys)
    icon_name = 'system'

    def __init__(self, *_):
        self.changed, self.member = False, w2kdomain.state()
        super().__init__()
        c = self.get_style_context()
        c.remove_class('w97-face')
        c.add_class('netid-face')

    def pages(self):
        wizard97.PICTURES[art_keys] = 'wizard-netid'
        for name, dlg in (('welcome', '4427'), ('finish', '4423')):
            title = {'welcome': 'Welcome to the\nNetwork Identification Wizard', 'finish': 'Completing the\nNetwork Identification Wizard'}[name]
            p = self.exterior(name, title)
            p.put(_area(164, wizard97.H - 314, black), 0, 314)       # the page is taller than the picture
            page = DlgPage('netplwiz', dlg, skip=(4508,))
            p.put(page, 0, 0)
            setattr(self, 'p_' + name, page)
        self.p = {}
        for name, (dlg, title, sub) in PAGES.items():
            p = Interior(S('netplwiz', title), S('netplwiz', sub))
            self.stack.add_named(p, name)
            self.p[name] = DlgPage('netplwiz', dlg)
            p.put(self.p[name], 11, HEAD + 11)
        d = w2kdomain.possible()
        p = self.p['use']
        p.check(1021, True)
        for cid in (1021, 1022):                             # BS_TOP: two lines high, the circle beside the first
            p.w[cid].get_style_context().add_class('netid-top')
            p.w[cid].get_child().set_valign(Gtk.Align.START)
        p = self.p['kind']
        p.check(1028 if d else 4504, True)
        p.sensitive(1028, d)
        self.p['group'].text(4504, 'WORKGROUP' if self.member else cpl.workgroup())
        self.p['group'].w[4504].set_max_length(15)
        p = self.p['user']
        p.text(1028, self.member.get('domain', ''))
        p.hide(4501)                                         # no dial-up connections here
        self.p['computer'].text(4505, cpl.identification()[0].upper())
        self.p['computer'].w[4505].set_max_length(63)
        p = self.p['add']
        p.check(1051, True)

        def who(*_):
            for cid in (1010, 1028):
                p.sensitive(cid, p.check(1051))
        p.w[1051].connect('toggled', who)
        domainusers.level(self.p['level'])
        for page, cids in (('group', (4504,)), ('user', (1010, 1013, 1028)), ('computer', (4505, 1028)), ('add', (1010, 1028))):
            for cid in cids:
                self.p[page].w[cid].set_activates_default(True)
                self.p[page].w[cid].connect('changed', self.update)
        self.p['add'].w[1051].connect('toggled', self.update)

    # ---- the order of the pages
    def ready(self, name):
        v = lambda *ids: all(self.p[name].text(i).strip() for i in ids)
        if name == 'group':
            return v(4504)
        if name == 'user':
            return v(1010, 1028)
        if name == 'computer':
            return v(4505, 1028)
        if name == 'add':
            return not self.p['add'].check(1051) or v(1010, 1028)
        return True

    def entered(self, name):
        if name == 'finish':
            self.p_finish.text(1057, SAY(4480 if self.changed else 4481))
            self.cancel.set_sensitive(False)
            self.history.clear()
            return self.next
        first = {'group': 4504, 'user': 1010, 'computer': 4505, 'add': 1010}.get(name)
        if name in ('use', 'kind'):
            return next(self.p[name].w[c] for c in ((1021, 1022) if name == 'use' else (1028, 4504)) if self.p[name].check(c))
        return self.p[name].w[first] if first else None

    def fail(self, sid, *a):
        message(self, SAY(sid, *a) if isinstance(sid, int) else sid, Gtk.MessageType.ERROR, title=S('netplwiz', 4450))

    def next_page(self, name):
        p = self.p.get(name)
        if name == 'welcome':
            return 'use'
        if name == 'use':
            if p.check(1021):
                return 'kind'
            return self.workgroup('WORKGROUP')
        if name == 'kind':
            return 'info' if p.check(1028) else 'group'
        if name == 'group':
            return self.workgroup(p.text(4504).strip())
        if name == 'info':
            return 'user'
        if name == 'user':
            return self.look()
        if name == 'computer':
            return self.join_as()
        if name == 'add':
            return self.add_user()
        if name == 'level':
            return self.grant()
        if self.changed:
            spawn(['paneless-shutdown', '--reboot'])
        self.destroy()

    def on_cancel(self):
        if self.changed:
            message(self, S('netplwiz', 4482), Gtk.MessageType.INFO, title=S('netplwiz', 4450))
        self.destroy()

    # ---- what they do
    def workgroup(self, group):
        if not netid.re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 !@#$^&()_.{}~-]{0,14}', group):
            return self.fail(12241, group)
        if self.member:
            if not netid.leave(self, group):
                return None
            self.member, self.changed = {}, True
        elif group.upper() != cpl.workgroup():
            rc, out = netid.act([cpl.SHARE_HELPER], root=True, input=netid.json.dumps({'do': 'workgroup', 'name': group.upper()}))
            if rc:
                return self.fail(SAY(12011, group) + '\n\n' + netid.why(rc, out))
        return 'finish'

    def account(self):
        """-> (user, domain of the user) as typed on the page "User Account and Domain Information"; user@domain says it itself"""
        user, dom = self.p['user'].text(1010).strip(), self.p['user'].text(1028).strip()
        if '\\' in user:
            dom, _, user = user.partition('\\')
        elif '@' in user:
            user, _, dom = user.rpartition('@')
        return user, dom

    def look(self):
        """the user's own domain is asked whether the password is right and whether it has an account for this computer"""
        user, typed = self.account()
        dom = netid.certain(self, typed)                     # before the password goes anywhere
        if dom is None:
            return None
        self.password = self.p['user'].w[1013].get_text()
        name = cpl.identification()[0][:15].upper() + '$'
        try:
            self.found = netid.busy(self, w2kdomain.ask, dom, user, self.password, (name,))
        except w2kdomain.Fault as e:
            return self.fail(12015, typed) if e.error == 1355 else self.fail(12013) if e.error == 1326 else self.fail(str(e))
        self.p['add'].text(1010, user)
        self.p['add'].text(1028, self.found['domain'])
        self.p['computer'].text(4253, SAY(4479, self.found['domain']))
        self.p['computer'].text(1028, self.found['domain'])
        if self.member and self.member['domain'] == self.found['domain']:
            return 'add'                                     # already in: only somebody more is to use this computer
        if self.found['known']:
            q = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                                  title=S('netplwiz', 4450), text=SAY(4471, self.found['domain']))
            r = q.run()
            q.destroy()
            if r == Gtk.ResponseType.YES:
                return self.join(self.found['realm'], None, (user, self.found['realm']), self.password)
        return 'computer'

    def join_as(self):
        p = self.p['computer']
        name, dom = p.text(4505).strip(), p.text(1028).strip()
        if not netid.ok_name(self, name, dom.split('.')[0], True):
            return None
        full = netid.certain(self, dom)
        return self.join(full, name, None, None, dom) if full else None

    def join(self, dom, name, who, password, typed=None):
        """who None: "Domain User Name and Password" asks; so it does when the first account may not do it. dom: the full name"""
        while True:
            if who is None:
                got = self.credentials(typed or self.found['domain'])
                if got is None:
                    return None
                who, password = got[:2], got[2]
            now = cpl.identification()[0]
            a = netid.domain_do(self, do='join', domain=dom, user='@'.join(who) if who[1] else who[0], password=password,
                                name=name if name and name.upper() != now.upper() else None, suffix=True)
            if a.get('ok'):
                break
            self.fail(12229, netid.said(a))
            if a['error'] not in (5, 1326):
                return None
            who = None
            if not a.get('text') and a['error'] == 5:            # the question for this computer's administrator was closed
                return None
        self.changed, self.member = True, w2kdomain.state()
        self.password = None
        self.p['user'].w[1013].set_text('')
        self.history.clear()                                 # it is done: there is no way back to the questions
        self.goto('add', remember=False)
        return None

    def credentials(self, dom):
        d = netid.dialog(self, 'netplwiz', '4428')
        for cid in (1010, 1013, 1028):
            d.page.w[cid].set_activates_default(True)
        d.page.text(1028, dom)
        d.show_all()
        d.page.w[1010].grab_focus()
        got = None
        if d.run() == Gtk.ResponseType.OK:
            user, where = d.page.text(1010).strip(), d.page.text(1028).strip() or dom
            got = [user, '', d.page.w[1013].get_text()]
        d.page.w[1013].set_text('')
        d.destroy()
        if got and '@' not in user and '\\' not in user:
            got[1] = netid.certain(self, where)              # Kerberos wants the long name
            if got[1] is None:
                return None
        return got

    def add_user(self):
        p = self.p['add']
        if not p.check(1051):
            return 'finish'
        user, dom = p.text(1010).strip(), p.text(1028).strip()
        if domainusers.bad_name(user):
            return self.fail(12240)
        self.new = w2kdomain.account(user, dom)
        if not w2kdomain.is_domain(self.new):
            return self.fail(12010, user, dom)
        self.p['level'].text(1054, SAY(12220, user))
        return 'level'

    def grant(self):
        why = netid.busy(self, lambda: domainusers.ask(do='access', account=self.new, groups=domainusers.groups_of(self.p['level'])))
        if why is None:
            return 'finish'
        if why:
            dom, user = w2kdomain.split(self.new)
            self.fail(SAY(12010, user, dom) if why == w2kdomain.ERRORS[1317] else SAY(12232, why))


def show(parent='0'):
    w = NetworkIdentificationWizard()
    if int(parent, 0):
        top = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), int(parent, 0))
        if top is not None:
            w.get_window().set_transient_for(top)
    Gtk.main()
