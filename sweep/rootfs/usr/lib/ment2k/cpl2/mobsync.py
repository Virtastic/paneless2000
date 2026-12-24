"""Items to Synchronize (mobsync.exe, dialog 102). Win2K lists the offline files and offline Web pages here; this system keeps neither,
so the list says there is nothing to synchronize, in Win2K's own words, and only Close works."""
from cplbase import Gtk
import w2kdlg


class Synchronize:
    def __init__(self, *_):
        d = w2kdlg.dialog(None, 'mobsync', '102', buttons=())
        p = d.page
        tv = p.w[1]
        store = Gtk.ListStore(str, str)
        store.append([w2kdlg.S('mobsync', 11, 'There are no offline items to synchronize.'), ''])
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_model(store)
        for i, (t, w) in enumerate((('Name', 236), ('Last Updated', 110))):
            c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            tv.append_column(c)
        tv.set_headers_visible(True)
        tv.get_selection().set_mode(Gtk.SelectionMode.NONE)
        p.w[1501].set_from_icon_name('emblem-synchronizing', Gtk.IconSize.DIALOG)
        p.w[1501].set_pixel_size(32)
        for i in (1013, 1009, 1007):
            p.sensitive(i, False)
        p.click(1010, lambda: d.response(Gtk.ResponseType.CLOSE))
        d.set_position(Gtk.WindowPosition.CENTER)
        d.connect('response', lambda *_: Gtk.main_quit())
        d.show_all()
        p.w[1010].grab_focus()
