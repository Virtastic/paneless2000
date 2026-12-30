"""The permissions page of Windows 2000 (aclui.dll, dialog 103) and its user list (objsel.dll, dialog 101).

AclPage edits [Entry]; what an entry means is the caller's business: sharing.py stores share permissions, security.py
the rights of files and folders."""
import grp
import pwd
import socket
import sys
import threading

from cplbase import Gtk, Gdk, GLib, message, sunken, surface
import w2kdlg
from w2kdlg import DlgPage, S, mx, my

EVERYONE = 'Everyone'
ICON = {'user': 'objsel-102', 'group': 'objsel-105', EVERYONE: 'objsel-105'}
BUILTIN = {'sudo': 'Administrators', 'users': 'Users'}


sys.path.append('/usr/local/lib/paneless/domain')
try:
    import w2kdomain
except ImportError:
    w2kdomain = None


def wait(fn, *args):
    """ask the domain in a thread; the windows go on drawing"""
    out, loop = [], GLib.MainLoop()

    def work():
        try:
            out.append(fn(*args))
        except Exception:                                                    # noqa: BLE001 - no answer
            out.append(None)
        GLib.idle_add(loop.quit)
    threading.Thread(target=work, daemon=True).start()
    loop.run()
    return out[0]


def computer():
    return socket.gethostname().split('.')[0].upper()


def shown(who):
    """('user:mary') -> 'mary (COMPUTER\\mary)', as Windows writes it"""
    kind, _, n = who.replace('user:root', 'group:sudo').partition(':')      # the system's own account: Administrators, as in Explorer's Owner column
    if not n:
        return who
    if '\\' in n:                                                            # an account of the domain
        return '%s (%s)' % (n.rpartition('\\')[2], n)
    n = BUILTIN.get(n, n) if kind == 'group' else n
    return '%s (%s\\%s)' % (n, computer(), n)


def picture(who, size=16):
    return surface('%s-%d' % ('objsel-105' if who == 'user:root' else ICON.get(who.partition(':')[0], 'objsel-105'), size), 'ico')


def people():
    """Everyone, the accounts and the groups people make: no system accounts."""
    out = [EVERYONE] + ['user:' + p.pw_name for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000]
    own = {p.pw_gid for p in pwd.getpwall()}
    return out + ['group:' + g.gr_name for g in grp.getgrall() if g.gr_name in BUILTIN or 1000 <= g.gr_gid < 60000 and g.gr_gid not in own]


def names_view(store, columns):
    """a white list: icon + text columns; store = (key, surface, text, ...)"""
    tv = Gtk.TreeView(model=store, enable_search=False, headers_visible=bool(columns[0][0]))
    for n, (title, width) in enumerate(columns):
        col = Gtk.TreeViewColumn(title)
        if n == 0:
            r = Gtk.CellRendererPixbuf()
            col.pack_start(r, False)
            col.set_cell_data_func(r, lambda _c, cell, m, it, _d: cell.set_property('surface', m[it][1]))
        t = Gtk.CellRendererText()
        col.pack_start(t, True)
        col.add_attribute(t, 'text', 2 + n)
        if width:
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(width)
            col.set_resizable(True)
        tv.append_column(col)
    return tv


def _look_in(_c):
    cb = Gtk.ComboBoxText.new_with_entry()
    w2kdlg.list_only(cb)
    cb._fixed_h = w2kdlg.COMBO_H
    return cb


def pick(parent, title='Select Users, Computers, or Groups', only=None, many=True, items=None, domain=True):
    """The chosen names of people(), [] after Cancel. items: [(name, text shown)] in place of people(). domain: accounts of the domain too,
    where this computer is a member of one: 'user:KESTREL\\ann'"""
    joined = w2kdomain.member() if domain and w2kdomain else {}
    d = w2kdlg.dialog(parent, 'objsel', '101', title=title, custom={1005: _look_in})
    p = d.page
    d.get_style_context().add_class('paneless-no-letter-keys')
    p.combo(1005, [computer()] + ([joined['domain']] if joined else []))
    p.w[1005].set_active(1 if joined and w2kdomain.is_domain(GLib.get_user_name()) else 0)
    where = lambda: p.w[1005].get_active_text()
    p.hide(207)
    store = Gtk.ListStore(str, object, str, str)

    def fill():
        """the accounts of the place in "Look in". The domain is asked in the background; who is not in the list yet can be typed"""
        at = where()
        store.clear()
        if at == computer():
            for w, label in items if items is not None else [(w, shown(w).split(' (')[0]) for w in people() if only is None or only(w)]:
                store.append([w, picture(w), label, '' if w == EVERYONE else computer()])
            return

        def came(names):
            if where() == at and store.get_iter_first() is None:
                for w in names:
                    if only is None or only(w):
                        store.append([w, picture(w), w.rpartition('\\')[2], joined['realm'] if at == joined['domain'] else at])
            return False
        threading.Thread(target=lambda: GLib.idle_add(came, ['user:' + n for n in w2kdomain.users(at)] + ['group:' + n for n in w2kdomain.groups(at)]),
                         daemon=True).start()

    def trusted(more):
        for t in more[1:]:
            p.w[1005].append_text(t)
        return False
    if joined:
        threading.Thread(target=lambda: GLib.idle_add(trusted, w2kdomain.domains()), daemon=True).start()
    fill()
    p.w[1005].connect('changed', lambda *_: fill())
    label_of = lambda w: w.partition(':')[2] if '\\' in w else next((r[2] for r in store if r[0] == w),
                                                                             shown(w).partition(' (')[2].rstrip(')') or w)
    tv = names_view(store, [('Name', 200), ('In Folder', 170)])
    tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE if many else Gtk.SelectionMode.BROWSE)
    box = sunken(tv)
    box.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    text = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, accepts_tab=False)
    tbox = sunken(text)
    add, check = Gtk.Button.new_with_mnemonic('_Add'), Gtk.Button.new_with_mnemonic('Chec_k Names')
    for w, (x, y, ww, h) in ((box, (7, 27, 273, 70)), (add, (7, 102, 50, 14)), (check, (64, 102, 61, 14)), (tbox, (7, 121, 273, 48))):
        w._w2k_rect = w2kdlg.rect(x, y, ww, h)
        w.set_size_request(*w._w2k_rect[2:])
        p.put(w, *w._w2k_rect[:2])
    for b in (add, check):
        b.get_style_context().add_class('paneless-button')
    buf = text.get_buffer()
    hint = S('objsel', 206, '<< Type names separated by semicolons or choose from list >>')
    buf.set_text(hint)
    typed = lambda: [t.strip() for t in buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).split(';') if t.strip() and t.strip() != hint]

    def put(*_):
        m, rows = tv.get_selection().get_selected_rows()
        new = [label_of(m[r][0]) for r in rows]
        buf.set_text('; '.join(new[:1] if not many else typed() + [n for n in new if n not in typed()]))

    def resolve():
        out = []
        for t in typed():
            n, hit = t.split('\\')[-1].split(' (')[0].lower(), None
            far = w2kdomain.account(t, where()) if joined else ''
            if '\\' in far:
                d.set_sensitive(False)
                known = wait(w2kdomain.sid, far)
                d.set_sensitive(True)
                text.grab_focus()
                hit = known and '%s:%s' % (known[1], far)
                hit = hit if hit and (only is None or only(hit)) else None
            elif where() == computer():
                hit = next((r[0] for r in store if r[2].lower() == n), None)
            else:                                                            # TEST-PC\mary while the list shows the domain
                here = items if items is not None else [(w, shown(w).split(' (')[0]) for w in people() if only is None or only(w)]
                hit = next((w for w, label in here if label.lower() == n), None)
            if hit is None:
                message(d, S('objsel', 156, 'Cannot find %1.  Correct the spelling or click Remove to delete the item.').replace('%1', '"%s"' % t),
                        Gtk.MessageType.ERROR, 'Name Not Found')
                return None
            out.append(hit)
        return out

    def names(*_):
        r = resolve()
        if r:
            buf.set_text('; '.join(label_of(w) for w in r))
    add.connect('clicked', put)
    check.connect('clicked', names)
    tv.connect('row-activated', put)
    text.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (d.response(Gtk.ResponseType.OK), True)[1])
    d.show_all()
    text.grab_focus()
    buf.select_range(buf.get_start_iter(), buf.get_end_iter())        # typing takes the hint's place
    out = []
    while d.run() == Gtk.ResponseType.OK:
        if not typed():
            put()
        if not typed():
            message(d, 'Nothing is selected.  Select an object or type in its name, and click OK. Or click Cancel to exit.', Gtk.MessageType.INFO, title)
            continue
        out = resolve()
        if out is not None:
            break
        out = []
    d.destroy()
    return out[:1] if not many else out


class Entry:
    """who: 'Everyone', 'user:NAME', 'group:NAME'; allow, deny: bits of the page's rights"""

    def __init__(self, who, allow=0, deny=0, fixed=False, name=None):
        self.who, self.allow, self.deny, self.fixed, self.name = who, allow, deny, fixed, name or shown(who)


class AclPage(DlgPage):
    """rights: [(text, bits)], the strongest first. new: bits a new entry gets."""

    def __init__(self, rights, entries, new, changed, can_deny=True, editable=True, title='Security', keep=lambda e: False, limit=None):
        self.rights, self.entries, self.new, self.changed = rights, entries, new, changed
        self.can_deny, self.editable, self.keep, self.limit = can_deny, editable, keep, limit or (lambda e: 0)
        super().__init__('aclui', '103', custom={1000: self._names, 1004: self._rights})
        self.title = title
        for i in (1003, 1005, 1006, 1007, 1012):
            self.hide(i)
        self.click(1001, self.add_people)
        self.click(1002, self.remove)
        self.tv.get_selection().connect('changed', self.show_entry)
        self.fill()

    def _names(self, _c):
        self.store = Gtk.ListStore(str, object, str)
        self.tv = names_view(self.store, [('Name', 0)])
        return sunken(self.tv)

    def _rights(self, _c):
        self.rstore = Gtk.ListStore(str, bool, bool, bool, bool)              # text, allow, deny, allow can change, deny can change
        self.rv = tv = Gtk.TreeView(model=self.rstore, headers_visible=False, enable_search=False)
        t = Gtk.CellRendererText()
        t.set_fixed_size(-1, 16)                                               # rows of 16 px, so that "Write" is not cut off
        col = Gtk.TreeViewColumn('', t, text=0)
        col.set_expand(True)
        tv.append_column(col)
        for n in (1, 2):
            r = Gtk.CellRendererToggle()
            r.set_fixed_size(-1, 16)
            r.connect('toggled', self.toggled, n)
            col = Gtk.TreeViewColumn('', r, active=n, sensitive=n + 2, activatable=n + 2)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(mx(32))
            tv.append_column(col)
        sw = sunken(tv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        return sw

    # ---- entries
    def fill(self, select=0):
        self.store.clear()
        for e in self.entries:
            self.store.append([e.who, picture(e.who), e.name])
        if self.entries:
            self.tv.get_selection().select_path(min(select, len(self.entries) - 1))
        self.show_entry()

    def current(self):
        m, it = self.tv.get_selection().get_selected()
        return self.entries[m.get_path(it)[0]] if it else None

    def show_entry(self, *_):
        e = self.current()
        self.rstore.clear()
        for text, bits in self.rights:
            a, d = (e is not None and v & bits == bits for v in (e.allow if e else 0, e.deny if e else 0))
            free = e is not None and self.editable and not e.fixed
            self.rstore.append([text, a, d, free and not self.limit(e) & bits, free and self.can_deny])
        self.sensitive(1001, self.editable)
        self.sensitive(1002, self.editable and e is not None and not self.keep(e))
        self.sensitive(1004, e is not None)

    def toggled(self, _r, path, n):
        e, bits = self.current(), self.rights[int(path)][1]
        mine, other = ('allow', 'deny') if n == 1 else ('deny', 'allow')
        if getattr(e, mine) & bits == bits:
            setattr(e, mine, self.without(getattr(e, mine), bits))
        else:
            setattr(e, mine, getattr(e, mine) | bits)
            setattr(e, other, getattr(e, other) & ~bits)        # no right is allowed and denied at once
        at = self.rv.get_cursor()[0]
        self.show_entry()
        if at:
            self.rv.set_cursor(at)
        self.changed()

    def without(self, have, bits):
        """unticking takes away what is ticked and contains this right; the weaker ones stay"""
        left = 0
        for _t, b in self.rights:
            if have & b == b and b & bits != bits:
                left |= b
        return left

    def add_people(self):
        have = {e.who for e in self.entries}
        new = [w for w in pick(self.get_toplevel()) if w not in have]
        if new:
            self.entries += [Entry(w, self.new) for w in new]
            self.fill(len(self.entries) - 1)
            self.changed()

    def remove(self):
        e = self.current()
        if e is not None:
            n = self.entries.index(e)
            self.entries.remove(e)
            self.fill(n)
            self.changed()
