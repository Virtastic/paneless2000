# PANELESS Explorer - the Send To menu: what lies in the user's SendTo folder, then the removable drives.  Put a shortcut to a
# folder or a program there and it is in the menu.  The desktop's own menu asks for the same list over D-Bus.
import os
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Gio, GLib
import shellns as ns
import dropping

DIR = os.path.join(ns.HOME, 'SendTo')
KEY = 'X-Send-To'
OURS = (('Desktop (create shortcut)', 'desktop', 'user-desktop'), ('Mail Recipient', 'mail', 'internet-mail'),
        ('My Documents', 'documents', 'folder-documents'))

XML = """
<node>
  <interface name="org.paneless.Shell">
    <method name="DesktopMenu"><arg type="s" name="undo" direction="out"/><arg type="a(sss)" name="send_to" direction="out"/></method>
    <method name="Clipboard"><arg type="as" name="files" direction="in"/><arg type="b" name="cut" direction="in"/></method>
    <method name="InfoTip"><arg type="s" name="file" direction="in"/><arg type="s" name="text" direction="out"/></method>
    <method name="TypeNames"><arg type="as" name="files" direction="in"/><arg type="as" name="types" direction="out"/></method>
    <method name="SendTo"><arg type="s" name="entry" direction="in"/><arg type="as" name="files" direction="in"/></method>
  </interface>
</node>
"""


def make_folder():
    """as Setup makes it: hidden, with these three"""
    if os.path.isdir(DIR):
        return
    import shortcuts
    from props import _set_hidden
    try:
        os.mkdir(DIR)
        _set_hidden(DIR, True)
        for name, what, icon in OURS:
            shortcuts.write(DIR, name, {'Type': 'Application', 'Exec': 'paneless-explorer --send=%s %%F' % what, 'Icon': icon, KEY: what})
    except (OSError, GLib.Error):
        pass


def entries():
    """[(name, icon, entry)]; entry is a path, or the address of a drive"""
    from model import item_from_info
    make_folder()
    out = []
    top = Gio.File.new_for_path(DIR)
    try:
        for info in top.enumerate_children('standard::*,time::*,access::*', 0, None):
            it = item_from_info(top, info)
            if not it.hidden:
                out.append((it.name, it.gicon, it.path))
    except GLib.Error:
        pass
    out.sort(key=lambda e: e[0].casefold())
    for letter, name, root, icon, kind, _obj in ns.DRIVES.list():
        if kind in ('Removable Disk', '3½-Inch Floppy Disk'):
            out.append((name, icon if isinstance(icon, Gio.Icon) else Gio.ThemedIcon.new(icon or 'drive-removable-media'), root.get_uri() if root else 'drive:' + letter))
    return out


def send(app, win, entry, uris):
    """what choosing an entry does: the same as dropping the files on it"""
    from model import item_from_info
    what = None
    if entry.startswith('drive:'):
        import fileops
        return fileops.at_drive(win, entry, lambda u: send(app, win, u, uris))
    if '://' in entry:
        what, dest = 'copy', entry
    else:
        gf = Gio.File.new_for_path(entry)
        if entry.endswith('.desktop'):
            what = ns.read_desktop(entry).get(KEY)
        if what in ('desktop', 'mail', 'documents'):
            return special(app, win, what, uris)
        try:
            it = item_from_info(gf.get_parent(), gf.query_info('standard::*,time::*,access::*', 0, None))
        except GLib.Error:
            return
        _, dest = dropping.item_dest(it)
        what = None
    if not dest:
        from fileops import msgbox
        msgbox(win, ns.shortcut_name(Gio.File.new_for_path(entry)), 'This program cannot open files that are sent to it.', 'dialog-error')
    elif dest.startswith('open:'):
        app.open_files_with(dest[5:], uris, win)
    else:
        A = Gdk.DragAction
        act = dropping.default_action(dest, uris)
        app.ops.transfer(win, uris, dest, what or ('link' if act == A.LINK else 'move' if act == A.MOVE else 'copy'))


def special(app, win, what, uris):
    if what == 'mail':
        app.mail_files(uris)
    elif what == 'desktop':
        app.ops.transfer(win, uris, Gio.File.new_for_path(ns.DESKDIR).get_uri(), 'link')
    elif what == 'documents':
        app.ops.transfer(win, uris, Gio.File.new_for_path(ns.DOCS).get_uri(), 'copy')


_css = Gtk.CssProvider()            # the theme hides pictures in menus, as most menus of Windows 2000 have none; these two have them
_css.load_from_data(b'image { opacity: 1; margin: 0; min-width: 16px; min-height: 16px; }')


def with_icon(mi, gicon):
    """the same menu item with a small picture at its left"""
    new = Gtk.ImageMenuItem.new_with_mnemonic(mi)
    if gicon == 'shortcut':
        import w2kdraw as D
        import cairo
        scale = new.get_scale_factor()
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16 * scale, 16 * scale)
        s.set_device_scale(scale, scale)
        cr = cairo.Context(s)
        page = D.icon_surface('application-octet-stream', 16, scale)
        if page is not None:
            D.paint_surface(cr, page, 0, 0)
        D.overlay_link(cr, 0, 0, 16, scale)
        new.set_image(Gtk.Image.new_from_surface(s))
    else:
        new.set_image(Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.MENU))
    new.get_image().get_style_context().add_provider(_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    new.set_always_show_image(True)
    return new


def tip(uri):
    import model
    import views
    try:
        gf = Gio.File.new_for_uri(uri)
        return views.info_tip(model.item_from_info(gf.get_parent(), gf.query_info(model.ATTRS, 0, None), model.ns.DESKTOP))
    except Exception:  # noqa: BLE001 - gone in the meantime
        return ''


def type_names(uris):
    """what the Type column of a folder window says about these files"""
    import model
    out = []
    for uri in uris:
        try:
            gf = Gio.File.new_for_uri(uri)
            out.append(model.item_from_info(gf.get_parent(), gf.query_info(model.ATTRS, 0, None), model.ns.DESKTOP).tname)
        except Exception:  # noqa: BLE001 - gone in the meantime
            out.append('')
    return out


def register(app, conn):
    def call(_c, _s, _p, _i, method, params, inv):
        if method == 'DesktopMenu':
            u = app.ops.undo
            inv.return_value(GLib.Variant('(sa(sss))', (u[0] if u else '', [(n, g.to_string() if g else '', e) for n, g, e in entries()])))
        elif method == 'InfoTip':                # the desktop's pop-up descriptions are the ones of a folder window
            inv.return_value(GLib.Variant('(s)', (tip(params.unpack()[0]),)))
        elif method == 'TypeNames':              # the desktop's Arrange Icons > by Type
            inv.return_value(GLib.Variant('(as)', (type_names(params.unpack()[0]),)))
        elif method == 'Clipboard':             # an Open window leaves: what was cut or copied there stays
            app.clip.set(*params.unpack())
            inv.return_value(None)
        else:
            inv.return_value(None)              # answer first: it may ask the user something
            entry, files = params.unpack()
            app.hold()                          # no window of its own: do not leave in the middle
            GLib.timeout_add_seconds(600, lambda: app.release() or False)
            if entry == 'print:':               # Print in the desktop's menu
                app.print_paths([p for p in (Gio.File.new_for_uri(u).get_path() for u in files) if p])
            else:
                send(app, None, entry, files)
    return conn.register_object('/org/paneless/Shell', Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], call, None, None)
