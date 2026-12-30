"""The dialogs of Windows 2000 by their templates (cpl2's w2kdlg), for the consoles.

dlg(parent, module, number) gives a modal dialog whose OK and Cancel answer; page(sheet, module, number) puts a property
page into a w2kui.PropertySheet. Both keep the sizes, texts and underlined letters of the original.
"""
import sys

sys.path.append('/usr/lib/paneless/cpl2')        # behind our own folder: names like users.py exist there too

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gtk  # noqa: E402

import w2kdlg  # noqa: E402
import w2kui  # noqa: E402

OK, CANCEL = Gtk.ResponseType.OK, Gtk.ResponseType.CANCEL
DlgPage, mx, my, surface = w2kdlg.DlgPage, w2kdlg.mx, w2kdlg.my, None


def dlg(parent, module, number, title=None, custom=None):
    d = w2kdlg.dialog(parent, module, number, title=title, custom=custom)
    d.set_default_response(OK)
    for w in d.page.w.values():
        if isinstance(w, Gtk.Entry):            # Enter in a text field presses OK
            w.set_activates_default(True)

    d.page.set_focus_chain(d.page.get_children())       # Tab goes in the template's order, not by position

    def key(_w, ev):
        first = d.page.w.get(1) or next((w for c, w in d.page.w.items() if isinstance(w, Gtk.Button) and d.page.ctrl[c].kind == 1), None)
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and first is not None and (
                isinstance(d.get_focus(), Gtk.TreeView) or isinstance(d.get_focus(), Gtk.ToggleButton) and w2kui.enter_is_ok(d)):
            if first.get_sensitive():           # a greyed button is not pressed by Enter either
                first.clicked()
            return True
        return False
    d.connect('key-press-event', key)
    return d


def page(sheet, module, number, title=None, custom=None):
    p = DlgPage(module, number, custom=custom)
    p.set_valign(Gtk.Align.START)
    p.set_halign(Gtk.Align.START)
    p.set_focus_chain(p.get_children())
    sheet.nb.append_page(p, Gtk.Label(label=title or p.title))
    return p


def icon(page_, cid, surf):
    """An icon in a static control"""
    w = page_.w.get(cid)
    if isinstance(w, Gtk.Image) and surf is not None:
        w.set_from_surface(surf)
        w.set_halign(Gtk.Align.START)
        w.set_valign(Gtk.Align.START)


def static_icons(page_, surf):
    """Icons without a number of their own (the picture at the top left)"""
    for w in page_.get_children():
        if isinstance(w, Gtk.Image) and surf is not None:
            w.set_from_surface(surf)
            w.set_halign(Gtk.Align.START)
            w.set_valign(Gtk.Align.START)


def listbox(page_, cid, rows):
    """Fill a list box with texts; (view, model)"""
    tv = page_.w[cid]
    m = tv.get_model()
    m.clear()
    for r in rows:
        m.append(['', r, r])
    return tv, m
