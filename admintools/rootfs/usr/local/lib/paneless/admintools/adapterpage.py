"""The Advanced page of a network adapter's Properties (netcfgx.dll dialog 1505)."""
import json

from gi.repository import Gio, GLib, Gtk

import adapter
import tpl
import w2kui

HELPER = '/usr/local/libexec/paneless-adapter-helper'


def helper(sheet, request):
    """True when it is done; says what went wrong, nothing after Cancel in the password question"""
    try:
        p = Gio.Subprocess.new(['pkexec', HELPER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        w2kui.msgbox(sheet, e.message, sheet.d.name, 'error')
        return False
    loop, got = GLib.MainLoop(), []

    def done(q, res):
        try:
            err = q.communicate_utf8_finish(res)[2]
        except GLib.Error as e:
            err = e.message
        got.append((q.get_exit_status() if q.get_if_exited() else 1, (err or '').strip()))
        loop.quit()
    p.communicate_utf8_async(json.dumps(request), None, done)
    block = sheet.connect('delete-event', lambda *_: True)
    sheet.get_child().set_sensitive(False)
    loop.run()
    sheet.get_child().set_sensitive(True)
    sheet.disconnect(block)
    rc, err = got[0]
    if rc not in (0, 126, 127):                                  # those two: the question was closed
        w2kui.msgbox(sheet, err or 'The settings could not be changed.', sheet.d.name, 'error')
    return rc == 0


def add(sheet, d):
    """puts the page into the sheet; -> what Apply has to do, None without anything to change"""
    card = adapter.card_of(d.syspath) if d.cls == 'Network adapters' and d.syspath else ''
    props = {p.key: p for p in adapter.read(card)} if card else {}
    if not props:
        return None
    p, new = tpl.page(sheet, 'netcfgx', 1505), {}
    for i in (1105, 1106, 1111):                                 # "Present / Not Present": values that need not be there; no driver here has one
        p.hide(i)
    tv, m = tpl.listbox(p, 1101, [])
    for k, x in props.items():
        m.append(['', x.label, k])
    combo, edit = p.w[1103], p.w[1102]
    edit.set_max_length(6)
    state = {'loading': False}

    def current():
        mm, it = tv.get_selection().get_selected()
        return props[mm[it][2]] if it else None

    def show(*_):
        x = current()
        state['loading'] = True
        number = x is not None and x.values is None
        for i in (1102, 1104):
            p.w[i].set_visible(number)
        combo.set_visible(x is not None and not number)
        if x is not None:
            v = new.get(x.key, x.value)
            if number:
                edit.set_text(v)
            else:
                p.combo(1103, [t for _v, t in x.values], None)
                combo.set_active(next((n for n, (k, _t) in enumerate(x.values) if k == v), -1))
        state['loading'] = False

    def put(v):
        x = current()
        if state['loading'] or x is None or v is None:
            return
        new[x.key] = v
        if v == x.value:
            del new[x.key]
        sheet.changed()

    def chosen(c):
        x = current()
        if x is not None and x.values and c.get_active() >= 0:
            put(x.values[c.get_active()][0])

    def digits(e, t, _n, _pos):
        if not t.isdigit():
            e.stop_emission_by_name('insert-text')
            e.error_bell()
    combo.connect('changed', chosen)
    edit.connect('insert-text', digits)
    edit.connect('changed', lambda e: put(e.get_text()))
    p.updown(1104, 1102, 1, max(x.most for x in props.values()))
    tv.get_selection().connect('changed', show)
    p.connect('map', show)                                       # show_all() of the sheet brings both fields back
    tv.get_selection().select_path(0)

    def apply():
        for k, v in new.items():
            if not props[k].right(v):
                w2kui.msgbox(sheet, 'The value of "%s" must be a number between 1 and %d.' % (props[k].label, props[k].most), d.name, 'error')
                sheet.nb.set_current_page(sheet.nb.page_num(p))
                tv.get_selection().select_path(list(props).index(k))
                edit.grab_focus()
                return False
        if new and not helper(sheet, {'card': card, 'set': new}):
            return False
        if new:
            new.clear()
            for x in adapter.read(card):                         # what the driver made of it
                if x.key in props:
                    props[x.key].value = x.value
            show()
        return True
    return apply
