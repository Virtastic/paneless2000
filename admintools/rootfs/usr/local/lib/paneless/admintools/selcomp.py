"""Select Computer: the three windows with which Windows 2000 asks for a computer.

net_dialog()   Registry Editor (netui2.dll 15002): a name or one of the computers of the network
browse()       the consoles (objsel.dll 101 with 104, one name): a name that is not in the network is refused there
page()         "Local computer / Another computer" (els.dll 970 and 971, mycomput.dll 970)

This computer can be chosen. Any other one: these consoles manage the computer they run on, and no computer of the network can be asked
for its registry, services or logs from here. So the original's own error follows, with the reason that is true: why()."""
import re
import socket
import sys
import threading

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import tpl  # noqa: E402
import w2kdlg  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Select Computer'


def own():
    return socket.gethostname().split('.')[0].upper()


def bare(name):
    return name.strip().lstrip('\\')


def is_local(name):
    n = bare(name).lower()
    return not n or n in ('.', 'localhost', '127.0.0.1', own().lower(), socket.gethostname().lower())


def others(changed=None):
    """The computers that announce themselves in the network, as Computers Near Me shows them"""
    sys.path.append('/usr/lib/paneless-explorer')
    try:
        import nearby
        n = nearby.get()
    except Exception:                                   # noqa: BLE001: no list then
        return []
    if changed and changed not in n.listeners:
        n.listeners.append(changed)
    return [c[0].upper() for c in n.computers() if c[0].upper() != own()]


def quiet(changed):
    try:
        import nearby
        nearby.get().listeners.remove(changed)
    except (ImportError, ValueError):
        pass


def found(name, parent=None):
    """Is there such a computer in the network? Asked beside the window."""
    n = bare(name)
    if is_local(n) or n.upper() in others():
        return True
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,253}', n):
        return False
    loop, out = GLib.MainLoop(), []

    def ask():
        for m in (n, n + '.local'):
            try:
                out.append(bool(socket.getaddrinfo(m, None)))
                break
            except OSError:
                continue
        GLib.idle_add(loop.quit)
    if parent is not None:                              # what is in it, not the window: that would end its being modal
        focus = parent.get_focus()
        parent.get_child().set_sensitive(False)
    threading.Thread(target=ask, daemon=True).start()
    loop.run()
    if parent is not None:
        parent.get_child().set_sensitive(True)
        if focus is not None:
            focus.grab_focus()
    return bool(out)


def why(name, parent=None):
    """The system's text for what keeps this computer from being managed"""
    return 'The RPC server is unavailable.' if found(name, parent) else 'The network path was not found.'


def _computers(columns):
    import aclui
    store = Gtk.ListStore(str, object, str, str)
    tv = aclui.names_view(store, columns)
    tv.get_selection().set_mode(Gtk.SelectionMode.SINGLE)

    def fill(*_):
        store.clear()
        import w2kicons
        for n in [own()] + others():
            store.append([n, w2kicons.surface('dev-computer', 16), n, 'WORKGROUP'])
        tv.get_selection().unselect_all()
    return tv, fill


def _follow(d, fill):
    """The list grows while the window is open"""
    def tell():
        fill()
    others(tell)
    fill()
    d.connect('destroy', lambda *_: quiet(tell))


def net_dialog(parent):
    """A name, or None"""
    import cplbase
    tv, fill = _computers([('', 0)])
    d = tpl.dlg(parent, 'netui2', 15002, custom={106: lambda _c: cplbase.sunken(tv)})
    p = d.page
    for c in (80, 108, 109, 110, 111):                  # the other uses of this window
        p.hide(c)
    e = p.w[104]
    p.sensitive(1, False)
    e.set_activates_default(True)

    def typed(*_):
        p.sensitive(1, bool(bare(e.get_text())))
        if p.w[1].get_sensitive():
            p.w[1].set_can_default(True)
            d.set_default(p.w[1])
    e.connect('changed', typed)

    def picked(*_):
        m, it = tv.get_selection().get_selected()
        if it:
            e.set_text('\\\\' + m[it][2])
    tv.get_selection().connect('changed', picked)
    tv.connect('row-activated', lambda *_: d.response(tpl.OK))
    _follow(d, fill)
    d.show_all()
    e.grab_focus()
    out = bare(e.get_text()) if d.run() == tpl.OK else None
    d.destroy()
    return out or None


def browse(parent, text=''):
    """The name of a computer that is there, or None"""
    import aclui
    import cplbase
    tv, fill = _computers([('Name', 200), ('In Folder', 170)])
    d = w2kdlg.dialog(parent, 'objsel', '101', title=TITLE, custom={1005: aclui._look_in})
    p = d.page
    p.combo(1005, ['WORKGROUP'], 0)
    p.hide(207)
    box, label, e = cplbase.sunken(tv), Gtk.Label.new_with_mnemonic('_Name:'), Gtk.Entry(text=text, activates_default=True, width_chars=1)
    label.set_xalign(0)
    label.set_mnemonic_widget(e)
    for w, (x, y, ww, h) in ((box, (7, 27, 273, 116)), (label, (7, 154, 22, 8)), (e, (32, 151, 248, 13))):
        w._w2k_rect = w2kdlg.rect(x, y, ww, h)
        w.set_size_request(*w._w2k_rect[2:])
        p.put(w, *w._w2k_rect[:2])
    d.set_default_response(tpl.OK)

    def picked(*_):
        m, it = tv.get_selection().get_selected()
        if it:
            e.set_text(m[it][2])
    tv.get_selection().connect('changed', picked)
    tv.connect('row-activated', lambda *_: d.response(tpl.OK))
    _follow(d, fill)
    d.show_all()
    e.grab_focus()
    out = None
    while d.run() == tpl.OK:
        n = bare(e.get_text())
        if not n:
            w2kui.msgbox(d, 'Nothing is selected.  Type the name of an object, or select a different area to look in and click an object, then click OK. '
                         'Or click Cancel to exit.', TITLE, 'info')
        elif '\\' in n or '/' in n:
            w2kui.msgbox(d, 'The name %s is invalid.  To specify an object on a computer, use COMPUTER\\ITEM.  To specify a computer, use \\\\COMPUTER.' % n, TITLE, 'error')
        elif not found(n, d):
            w2kui.msgbox(d, 'Computer %s was not found.  Check the spelling of the computer name.' % n, TITLE, 'error')
        else:
            out = n
            break
        e.grab_focus()
    d.destroy()
    return out


def _choice(p, win):
    """The two choices of the page: name() is '' for this computer"""
    p.check(972, True)
    e = p.w[974]

    def look(*_):
        on = p.check(973)
        p.sensitive(974, on)
        p.sensitive(975, on)
        if on and win.get_visible():
            e.grab_focus()

    def pick():
        n = browse(win, e.get_text())
        if n:
            e.set_text(n)
    for c in (972, 973):
        p.w[c].connect('toggled', look)
    p.click(975, pick)
    look()
    return lambda: bare(e.get_text()) if p.check(973) else ''


def page(parent, module, wizard, refused):
    """Which computer? True: this one was chosen; False: cancelled. Another one ends in refused(window, name), and the window stays."""
    if not wizard:
        d = tpl.dlg(parent, module, 971)
        name = _choice(d.page, d)
        d.show_all()
        while d.run() == tpl.OK:
            n = name()
            if is_local(n):
                d.destroy()
                return True
            refused(d, n)
        d.destroy()
        return False
    d = Gtk.Dialog(title=TITLE, transient_for=parent, modal=True)
    d.set_resizable(False)
    p = d.page = w2kdlg.DlgPage(module, 970)
    p.sensitive(976, False)                             # the command line cannot name another computer either
    box = d.get_content_area()
    box.set_border_width(0)
    box.pack_start(p, False, False, 0)
    box.pack_start(Gtk.Separator(), False, False, 0)
    row = Gtk.Box(halign=Gtk.Align.END, margin=10)
    for label, r, gap in (('< _Back', None, 0), ('Finish', tpl.OK, 0), ('Cancel', tpl.CANCEL, 7)):
        b = w2kui.button(label)
        b.set_margin_start(gap)
        b.set_sensitive(r is not None)
        if r is not None:
            b.connect('clicked', lambda _b, r=r: d.response(r))
        row.pack_start(b, False, False, 0)
        if r == tpl.OK:
            b.set_can_default(True)
            finish = b
    box.pack_start(row, False, False, 0)
    d.get_action_area().set_no_show_all(True)
    name = _choice(p, d)
    p.w[974].set_activates_default(True)
    d.show_all()
    finish.grab_default()
    while True:
        r = d.run()
        n = name()
        if r != tpl.OK or is_local(n):
            d.destroy()
            return r == tpl.OK
        refused(d, n)
