"""'TCP/IP Filtering' and 'Add Filter' (netcfgx.dll dialogs 2332 and 2333) and the switch of the network client for one card.

paneless-tcpfilter-helper checks, keeps and applies the settings; it asks for the password when OK is clicked and something was changed.
/etc/paneless/tcpfilter.json (everybody may read it) is what is in effect."""
import json

from cplbase import DRY, Gtk, GLib, log, message, sunken
from gi.repository import Gio
import w2kdlg
from w2kdlg import S

HELPER, LIST = '/usr/local/libexec/paneless-tcpfilter-helper', '/etc/paneless/tcpfilter.json'
TITLE = 'Microsoft TCP/IP'
# kind, Permit All, Permit Only, list, Add, Remove, heading, text above the field, highest number
COLUMNS = (('tcp', 1041, 1042, 1043, 1044, 1045, 23054, 23055, 65535), ('udp', 1046, 1047, 1048, 1049, 1050, 23056, 23057, 65535),
           ('ip', 1051, 1052, 1053, 1054, 1055, 23048, 23049, 255))
T = lambda n, d='': S('netcfgx', n, d)


def load():
    try:
        with open(LIST) as f:
            d = json.load(f)
        cards = {c: {k: list(v[k]) if v.get(k) is not None else None for k in ('tcp', 'udp', 'ip')} for c, v in d.get('cards', {}).items()}
        return {'on': d.get('on') is True, 'cards': cards, 'client_off': list(d.get('client_off', []))}
    except (OSError, ValueError, AttributeError, TypeError):
        return {'on': False, 'cards': {}, 'client_off': []}


def client_on(card):
    return card not in load()['client_off']


def helper(request, parent):
    """True when it is done; says what went wrong, nothing after Cancel in the password question. The window stays alive meanwhile."""
    if DRY:
        log('would run', HELPER, request)
        return True
    try:
        p = Gio.Subprocess.new(['pkexec', HELPER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        message(parent, e.message, Gtk.MessageType.ERROR, TITLE)
        return False
    loop, got = GLib.MainLoop(), []

    def done(q, res):
        try:
            err = q.communicate_utf8_finish(res)[2]
        except GLib.Error as e:
            err = e.message
        got.append((q.get_exit_status() if q.get_if_exited() else 1, err or ''))
        loop.quit()
    p.communicate_utf8_async(json.dumps(request), None, done)
    block = parent.connect('delete-event', lambda *_: True)
    parent.get_child().set_sensitive(False)          # not the window itself: a modal one would lose its hold on the keyboard and the mouse
    loop.run()
    parent.get_child().set_sensitive(True)
    parent.disconnect(block)
    rc, err = got[0]
    if rc not in (0, 126, 127):                      # those two: the question was closed
        message(parent, err.strip() or 'The settings could not be put into effect.', Gtk.MessageType.ERROR, TITLE)
    return rc == 0


def one_number(parent, text, most, have):
    """'Add Filter': a number, or None"""
    d = w2kdlg.dialog(parent, 'netcfgx', '2333')
    p = d.page
    p.text(1060, text)
    p.w[1060].set_mnemonic_widget(p.w[1061])
    p.w[1061].set_max_length(5)
    p.w[1061].set_activates_default(True)
    d.set_default_response(Gtk.ResponseType.OK)

    def digits(e, new, _n, _pos):
        if not new.isdigit():
            e.stop_emission_by_name('insert-text')
            e.error_bell()
    p.w[1061].connect('insert-text', digits)
    d.show_all()
    p.w[1061].grab_focus()
    out = None
    while out is None and d.run() == Gtk.ResponseType.OK:
        t = p.text(1061).strip()
        if not t.isdigit() or not 1 <= int(t) <= most:
            message(d, T(23041).replace('%1', t or '0').replace('%2', '1').replace('%3', str(most)), Gtk.MessageType.ERROR, TITLE)
        elif int(t) in have:
            message(d, T(23050), Gtk.MessageType.ERROR, TITLE)
        else:
            out = int(t)
            break
        p.w[1061].grab_focus()
    d.destroy()
    return out


def show(parent, card):
    """the window for one network card"""
    now = load()
    mine = now['cards'].get(card, {})

    def one(n):
        def build(_c):
            tv = Gtk.TreeView(model=Gtk.ListStore(int), enable_search=False)
            col = Gtk.TreeViewColumn(T(n), Gtk.CellRendererText(), text=0)
            tv.append_column(col)
            sw = sunken(tv)
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            sw.view = tv
            return sw
        return build
    d = w2kdlg.dialog(parent, 'netcfgx', '2332', custom={c[3]: one(c[6]) for c in COLUMNS})
    p = d.page
    p.check(1040, now['on'])

    def wire(kind, every, only, lst, add, rem, _head, text, most):
        tv = p.w[lst].view
        m, sel = tv.get_model(), tv.get_selection()
        m.set_sort_column_id(0, Gtk.SortType.ASCENDING)
        have = mine.get(kind)
        for n in have or []:
            m.append([n])
        p.check(only if have is not None else every, True)

        def look(*_):
            on = p.check(only)
            p.sensitive(lst, on)
            p.sensitive(add, on)
            p.sensitive(rem, on and sel.get_selected()[1] is not None)

        def put():
            n = one_number(d, T(text), most, {r[0] for r in m})
            if n is not None:
                sel.select_iter(m.append([n]))
            look()

        def drop():
            it = sel.get_selected()[1]
            at = m.get_path(it)[0]
            m.remove(it)
            if len(m):
                sel.select_path(min(at, len(m) - 1))
            look()
        p.click(add, put)
        p.click(rem, drop)
        p.w[only].connect('toggled', look)
        sel.connect('changed', look)
        look()
        return lambda: sorted(r[0] for r in m) if p.check(only) else None
    read = {c[0]: wire(*c) for c in COLUMNS}
    d.show_all()
    ok = False
    while not ok and d.run() == Gtk.ResponseType.OK:
        new = {k: f() for k, f in read.items()}
        if p.check(1040) == now['on'] and new == {k: mine.get(k) for k in new}:
            break
        ok = helper(dict(new, do='filter', on=p.check(1040), card=card), d)
    d.destroy()
    return ok


def set_client(parent, card, on):
    return helper({'do': 'client', 'card': card, 'on': on}, parent)
