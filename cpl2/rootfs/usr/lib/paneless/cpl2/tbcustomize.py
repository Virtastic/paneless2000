"""View > Toolbars > Customize... of Explorer and Internet Explorer: comctl32's dialog 200 with browselc's Text options and Icon options (256) below it.
run() is the dialog; ietoolbar() is the one Internet Explorer starts (its toolbar is Firefox's): every change is one line of JSON on its output."""
import json
import os
import sys

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkX11', '3.0')
from gi.repository import Gdk, GdkPixbuf, GdkX11, GLib, Gtk, Pango  # noqa: E402

import w2kdlg  # noqa: E402

SEP = '-'
TEXT = [('under', 'Show text labels'), ('right', 'Selective text on right'), ('none', 'No text labels')]
ICONS = [('small', 'Small icons'), ('large', 'Large icons')]


def run(parent, catalogue, default, now, text, icons, changed, over=None):
    """catalogue: (key, name, picture file); changed(buttons, text, icons) is called for every change, as in Windows"""
    d = w2kdlg.dialog(parent, 'comctl32', '200')
    p = d.page
    opt = w2kdlg.DlgPage('browselc', '256')
    d.get_content_area().pack_start(opt, False, False, 0)
    p.hide(205)                                                  # Help: comctl32's own topic is not on the CD
    now, names, files = list(now), {k: n for k, n, _f in catalogue}, {k: f for k, _n, f in catalogue}
    opt.combo(4096, TEXT, text)
    opt.combo(4097, ICONS, icons)
    left, right = p.w[201], p.w[203]
    theme = {}

    def pixbuf(k):
        if k not in theme and k in names:
            try:
                theme[k] = GdkPixbuf.Pixbuf.new_from_file(files[k])
            except GLib.Error:
                theme[k] = None
        return theme.get(k)
    stores = {}
    for tv in (left, right):
        st = stores[tv] = Gtk.ListStore(str, GdkPixbuf.Pixbuf, str)
        for c in tv.get_columns():
            tv.remove_column(c)
        col, r, t = Gtk.TreeViewColumn(), Gtk.CellRendererPixbuf(width=24, height=20), Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        r.set_alignment(.5, .5)
        col.pack_start(r, False); col.add_attribute(r, 'pixbuf', 1)
        col.pack_start(t, True); col.add_attribute(t, 'text', 2)
        tv.append_column(col)
        tv.set_model(st)
    END = '.'                                                    # the empty separator at the end of the right list: new buttons go in front of it
    name = lambda k: 'Separator' if k in (SEP, END) else names[k]
    row = lambda k: [k, pixbuf(k), name(k)]

    def fill(at=0, lat=0):
        stores[left].clear(); stores[right].clear()
        stores[left].append(row(SEP))
        for k in names:
            if k not in now:
                stores[left].append(row(k))
        for k in now + [END]:
            stores[right].append(row(k))
        for tv, n in ((left, lat), (right, at)):
            n = max(0, min(n, len(stores[tv]) - 1))
            tv.set_cursor(n)
            tv.scroll_to_cell(n)
        look()

    def at(tv):
        m, it = tv.get_selection().get_selected()
        return m.get_path(it)[0] if it else -1

    def look(*_):
        r = at(right)
        p.sensitive(1, at(left) >= 0)
        p.sensitive(204, 0 <= r < len(now))
        p.sensitive(206, 0 < r < len(now))
        p.sensitive(207, 0 <= r < len(now) - 1)

    def save():
        changed(list(now), opt.w[4096].get_active_id(), opt.w[4097].get_active_id())

    def add(*_):
        k, r, n = stores[left][at(left)][0], at(right), at(left)
        r = len(now) if r < 0 else r
        now.insert(r, k)
        fill(r + 1, n)
        save()

    def drop(*_):
        r = at(right)
        if 0 <= r < len(now):
            now.pop(r)
            fill(r, at(left))
            save()

    def shift(by):
        r = at(right)
        now[r], now[r + by] = now[r + by], now[r]
        fill(r + by, at(left))
        save()

    def reset():
        now[:] = default
        fill()
        save()
    d.connect('response', lambda _d, r: (add(), d.stop_emission_by_name('response')) if r == Gtk.ResponseType.OK else None)
    p.click(204, drop)
    p.click(206, lambda: shift(-1))
    p.click(207, lambda: shift(1))
    p.click(202, reset)
    left.connect('row-activated', add)
    right.connect('row-activated', drop)
    for tv in (left, right):
        tv.get_selection().connect('changed', look)
    for c in (4096, 4097):
        opt.w[c].connect('changed', lambda *_: save())
    fill()
    if over:
        over(d)
    d.show_all()
    GLib.idle_add(lambda: [tv.get_vadjustment().set_value(0) for tv in (left, right)] and False)      # the lists begin at their first row
    left.grab_focus()
    d.run()
    d.destroy()


IE = [('back', 'Back'), ('forward', 'Forward'), ('stop', 'Stop'), ('refresh', 'Refresh'), ('home', 'Home'), ('search', 'Search'), ('favorites', 'Favorites'),
      ('history', 'History'), ('mail', 'Mail'), ('print', 'Print'), ('full', 'Full Screen'), ('size', 'Size'), ('cut', 'Cut'), ('copy', 'Copy'), ('paste', 'Paste')]
IE_DEFAULT = ['back', 'forward', 'stop', 'refresh', 'home', SEP, 'search', 'favorites', 'history', SEP, 'mail', 'print']


def ietoolbar(state='{}', *_):
    try:
        s = json.loads(state)
        s = s if isinstance(s, dict) else {}
    except ValueError:
        s = {}
    known = {k for k, _n in IE} | {SEP}
    now = [k for k in s['buttons'] if k in known] if isinstance(s.get('buttons'), list) else list(IE_DEFAULT)
    here = '/usr/share/paneless/ie5/skin/ieb'

    def changed(buttons, text, icons):
        print(json.dumps({'buttons': None if buttons == IE_DEFAULT else buttons, 'text': text, 'icons': icons}), flush=True)

    active = Gdk.Screen.get_default().get_active_window()

    def over(d):
        d.realize()
        if isinstance(active, GdkX11.X11Window):
            d.get_window().set_transient_for(active)              # stays above the Internet Explorer window it belongs to
    run(None, [(k, n, os.path.join(here, k + '-hot-16.png')) for k, n in IE], IE_DEFAULT, now, s.get('text') if s.get('text') in dict(TEXT) else 'right',
        s.get('icons') if s.get('icons') in dict(ICONS) else 'small', changed, over)
    sys.exit(0)
