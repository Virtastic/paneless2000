"""Send Console Message (sendcmsg.dll): a text to the computers of a list, through their Messenger service.
From Computer Management the list holds the computer that is managed, from Shared Folders and Services the computers that have a session with it."""
import sys
import threading

from gi.repository import GLib

import tpl
import w2kdlg
import w2kui

sys.path.append('/usr/lib/paneless')
import w2kmsg  # noqa: E402

TITLE = 'Send Console Message'


def say(n):
    return w2kdlg.strings('sendcmsg')[n].replace('\\n', '\n')


def connected():
    """the computers with a session here, as Shared Folders > Sessions has them (it asks for the password once)"""
    try:
        import snap_shares
        d = snap_shares.Status.data or {}
        return sorted({str(x.get('hostname') or x.get('remote_machine') or '').lstrip('\\').upper() for x in snap_shares._vals(d, 'sessions')} - {''})
    except ImportError:
        return []


def written(view):
    b = view.get_buffer()
    return b.get_text(*b.get_bounds(), False)


def add(parent, have):
    """names typed, one in a line or with commas between them"""
    d = tpl.dlg(parent, 'sendcmsg', 131)
    d.show_all()
    d.page.w[990].set_accepts_tab(False)
    # Enter is OK here, Ctrl+Enter a new line (the field has no ES_WANTRETURN)
    d.page.w[990].connect('key-press-event', lambda _w, e: e.keyval in (0xff0d, 0xff8d) and not e.state & 4 and (d.response(tpl.OK) or True))
    d.page.w[990].grab_focus()
    out = []
    while d.run() == tpl.OK:
        names = [n.strip().lstrip('\\').upper() for n in written(d.page.w[990]).replace(',', '\n').replace(';', '\n').split('\n') if n.strip()]
        if any(n in have for n in names):
            w2kui.msgbox(d, say(200), TITLE, 'warning')
            continue
        out = list(dict.fromkeys(names))
        break
    d.destroy()
    return out


def sending(parent, text, names):
    """the window that counts; the names that could not be reached"""
    d = tpl.dlg(parent, 'sendcmsg', 103)
    p, bad, stop = d.page, [], threading.Event()
    p.w[1016].set_no_show_all(True)

    def step(i, n):
        p.text(1014, 'Sending console message to %s...' % n)
        p.text(1015, 'Sending message %d of %d.' % (i + 1, len(names)))
        p.w[1013].set_fraction(i / len(names))
        if bad:
            p.text(1016, say(203) if len(bad) == 1 else '%d message recipients could not be contacted.' % len(bad))
            p.w[1016].show()

    def work():
        for i, n in enumerate(names):
            if stop.is_set():
                bad.extend(names[i:])
                break
            GLib.idle_add(step, i, n)
            if w2kmsg.send(n, text, w2kmsg.computer()):
                bad.append(n)
        GLib.idle_add(d.response, tpl.OK)
    d.show_all()
    t = threading.Thread(target=work, daemon=True)
    t.start()
    if d.run() != tpl.OK:
        stop.set()                                                              # what is on its way is not taken back
        d.destroy()
        return None
    d.destroy()
    return bad


def open_dialog(win, names):
    d = tpl.dlg(win, 'sendcmsg', 130)
    p = d.page
    view, m = tpl.listbox(p, 901, names)
    view.set_headers_visible(False)
    view.get_selection().set_mode(3)
    msg = p.w[900].get_buffer()

    def text():
        return msg.get_text(*msg.get_bounds(), False).strip()

    def look(*_):
        p.sensitive(1, bool(text()) and len(m) > 0)
        p.sensitive(904, view.get_selection().count_selected_rows() > 0)

    def more(*_):
        for n in add(d, [r[1] for r in m]):
            m.append(['', n, n])
        look()

    def less(*_):
        _m, paths = view.get_selection().get_selected_rows()
        for it in [m.get_iter(x) for x in paths]:
            m.remove(it)
        look()
    msg.connect('changed', look)
    view.get_selection().connect('changed', look)
    p.click(903, more)
    p.click(904, less)
    look()
    d.show_all()
    p.w[900].set_accepts_tab(False)
    p.w[900].grab_focus()
    while d.run() == tpl.OK:
        bad = sending(d, text(), [r[1] for r in m])
        if bad is None:
            continue
        if not bad:
            break
        w2kui.msgbox(d, say(202) if len(bad) == len(m) == 1 else say(201), TITLE, 'error')
        for r in list(m):                                                       # who has it does not get it again
            if r[1] not in bad:
                m.remove(r.iter)
        look()
    d.destroy()


def item(win, names):
    """the line of All Tasks; names: a list or what makes it"""
    return (say(105).replace('Send', 'S_end', 1), lambda: open_dialog(win, names() if callable(names) else names), True)
