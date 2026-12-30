# PANELESS shell2 - the Windows 2000 "Open With" dialog: shell32 1063, and 1070 (with a description) for a file type nobody knows.
#
# Programs come from the XDG .desktop database; "Always use" writes the xdg default
# (~/.config/mimeapps.list) exactly like `xdg-mime default`.
import os
import re
import shlex

from w2kui import Gtk, Gdk, GLib, Gio, Pango, sunken, no_min_max, message

try:
    gi_unix = __import__('gi.repository.GioUnix', fromlist=['DesktopAppInfo'])
    DesktopAppInfo = gi_unix.DesktopAppInfo
except (ImportError, ValueError, AttributeError):
    DesktopAppInfo = Gio.DesktopAppInfo

import sys
sys.path.append('/usr/lib/paneless/cpl2')
import w2kdlg  # noqa: E402
sys.path.append('/usr/lib/paneless-explorer')
try:
    import exts
    import openlist                     # what Explorer's menu Open With > offers next time
except ImportError:
    openlist = None

STRIP = ('Xfce4 ', 'Xfce ', 'XFCE ', 'Xubuntu ', 'Ubuntu ')
# PANELESS replicas carry the Win2K names already; a few stock ones get them here
W2K_NAMES = {'org.xfce.mousepad.desktop': 'Notepad', 'mousepad.desktop': 'Notepad',
             'org.xfce.ristretto.desktop': 'Imaging', 'firefox.desktop': 'Internet Explorer',
             'firefox_firefox.desktop': 'Internet Explorer', 'thunar.desktop': 'Windows Explorer'}


# stock programs whose place another window of ours has; Windows does not list its Help either
NOT_LISTED = {'org.gnome.font-viewer.desktop', 'org.xfce.Catfish.desktop', 'paneless-help.desktop'}


def win_name(app):
    n = W2K_NAMES.get(app.get_id() or '', app.get_display_name() or app.get_name() or '')
    for w in STRIP:
        n = n.replace(w, '')
    return n.strip()


def takes_files(app):
    cl = app.get_commandline() or ''
    return any(c in cl for c in ('%f', '%F', '%u', '%U'))


def of_windows(app):
    """an entry of an installed Windows program (wine-types.py); it is hidden from the menus but belongs into this list"""
    try:
        return app.get_boolean('X-PANELESS-OpenWith')
    except AttributeError:
        return False


def program_list(first=None):
    """first: id of the entry that must be the one shown if several have the same name"""
    seen, out = set(), []
    for a in sorted(Gio.AppInfo.get_all(), key=lambda a: (a.get_id() != first, not (a.get_id() or '').startswith('paneless-'))):     # ours before a stock namesake
        if not (a.should_show() or of_windows(a)) or not takes_files(a) or a.get_id() in NOT_LISTED:
            continue
        n = win_name(a)
        if not n or n.lower() in seen:
            continue
        seen.add(n.lower())
        out.append((n, a))
    out.sort(key=lambda x: GLib.utf8_casefold(x[0], -1))
    return out


WINDOWS = re.compile(r'\.(exe|com|bat|cmd|pif)$', re.I)
WINE = '/usr/lib/paneless/wine/paneless-wine'


def windows_name(path):
    """how a Windows program calls itself"""
    try:
        sys.path.append('/usr/lib/paneless/wine')
        import peinfo
        pe = peinfo.PE(path)
        return re.sub(r'\s+', ' ', pe.version_string('FileDescription', 'ProductName')).strip() if pe.ok else ''
    except Exception:
        return ''


def custom_app_for(path, name=None):
    """A user .desktop for an arbitrary program (the 'Other...' button), like Win2K's
    Applications\\<exe> registry key."""
    d = os.path.join(GLib.get_user_data_dir(), 'applications')
    os.makedirs(d, exist_ok=True)
    base = re.sub(r'[^A-Za-z0-9_.-]', '_', os.path.basename(path))
    did = 'paneless-openwith-%s.desktop' % base
    line = shlex.quote(path).replace('%', '%%')
    if WINDOWS.search(path):                          # never started as a program of this system
        line, name = '%s open %s' % (WINE, line), name or windows_name(path)
    with open(os.path.join(d, did), 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=%s\nExec=%s %%f\nNoDisplay=true\n'
                'Icon=application-x-executable\nMimeType=\n' % (name or os.path.basename(path), line))
    try:
        return DesktopAppInfo.new_from_filename(os.path.join(d, did))
    except TypeError:
        return None


class OpenWithDialog(Gtk.Dialog):
    """files: list of Gio.File (may be empty when choosing for a type); ctype: content type; name: what the text calls it.
    association=True (Folder Options > File Types > Change..., Properties > Change...): no launch, the choice becomes the default."""

    def __init__(self, parent=None, files=(), ctype=None, association=False, name=None):
        super().__init__(title='Open With', transient_for=parent, modal=parent is not None)
        self.set_skip_taskbar_hint(True)            # it belongs to the folder window or the desktop
        self.files = list(files)
        self.association = association
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_icon_name('system-run')
        no_min_max(self)
        if ctype is None and self.files:
            try:
                info = self.files[0].query_info('standard::content-type', 0, None)
                ctype = info.get_content_type()
            except GLib.Error:
                ctype = Gio.content_type_guess(self.files[0].get_basename(), None)[0]
        self.ctype = ctype or 'application/octet-stream'
        name = name or (self.files[0].get_basename() if self.files else '')
        if self.files and self.ctype == 'text/plain' and exts.ending(name) in exts.NOOPEN:       # Explorer's file_type()
            self.ctype = 'application/octet-stream'
        self.ext = name[1:] if name.startswith('.') and name.count('.') == 1 else os.path.splitext(name)[1][1:]
        self.unregistered = bool(self.ext) and not exts.registered(self.ctype, 'x.' + self.ext)      # what Explorer shows in full, too
        p = self.pg = w2kdlg.DlgPage('shell32', '1070' if self.unregistered else '1063', custom={13829: self.program_box})
        self.set_title(p.title)
        box = self.get_content_area()
        box.set_spacing(0)
        box.set_border_width(0)
        box.pack_start(p, False, False, 0)
        self.connect('show', lambda w: w.get_action_area().hide())
        p.icon(12297, 'shell32-134-32')
        p.text(12291, p.text(12291).replace('%s', name or Gio.content_type_get_description(self.ctype) or self.ctype))
        self.desc = p.w.get(13574)
        if self.desc is not None:
            self.desc.set_activates_default(True)
        self.always = p.w[13577]
        # ticked for a type nobody knows (it registers it); where the choice is made for the type itself it is always kept
        self.always.set_active(self.unregistered or association)
        p.sensitive(13577, not association)
        p.click(1, lambda: self.response(Gtk.ResponseType.OK))
        p.click(2, lambda: self.response(Gtk.ResponseType.CANCEL))
        p.click(13575, self.other)
        p.w[1].grab_default()
        self.fill()
        self.connect('response', self.on_response)
        self.show_all()
        (self.desc or self.tv).grab_focus()

    def program_box(self, _ctrl):
        self.store = Gtk.ListStore(Gio.Icon, str, object)      # gicon, name, appinfo
        self.tv = Gtk.TreeView(model=self.store)
        self.tv.set_headers_visible(False)
        col = Gtk.TreeViewColumn()
        pr = Gtk.CellRendererPixbuf()
        pr.set_property('stock-size', Gtk.IconSize.MENU)
        tr = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        tr.set_padding(3, 0)
        col.pack_start(pr, False)
        col.pack_start(tr, True)
        col.add_attribute(pr, 'gicon', 0)
        col.add_attribute(tr, 'text', 1)
        self.tv.append_column(col)
        self.tv.connect('row-activated', lambda *a: self.response(Gtk.ResponseType.OK))
        sw = sunken(self.tv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        return sw

    def described(self):
        """a type nobody knows gets the description as its name, as in Windows; True: it is a type of its own now"""
        words = self.desc.get_text().strip() if self.desc is not None else ''
        shared = self.ext.lower() in exts.LIBRARY + exts.NOOPEN and self.ext.lower() != self.ctype.rpartition('-')[2]
        if shared and not words:                    # .dll and .sys have the type of .exe: a program chosen for them must not take programs over
            import shellns
            words = shellns.type_name(None, 'x.' + self.ext)
        if not words:
            return False
        if not shared and not Gio.content_type_is_unknown(self.ctype):
            if openlist:
                openlist.put(openlist.NAMES, self.ctype, words)
            return False
        import folderoptions
        self.ctype = 'application/x-paneless-%s' % re.sub(r'[^a-z0-9]', '-', self.ext.lower())
        folderoptions.add_user_extension(self.ext, self.ctype, words)
        if openlist:
            openlist.put(openlist.NAMES, self.ctype, words)      # the Type column and Properties
        return True

    def fill(self, select=None):
        self.store.clear()
        default = select or Gio.AppInfo.get_default_for_type(self.ctype, False)
        did = default.get_id() if default else None
        sel = None
        for n, a in program_list(did):
            it = self.store.append([a.get_icon() or Gio.ThemedIcon.new('application-x-executable'), n, a])
            if did and a.get_id() == did:
                sel = it
        if select is not None and sel is None:
            sel = self.store.prepend([select.get_icon() or Gio.ThemedIcon.new('application-x-executable'),
                                      win_name(select), select])
        if sel is None:
            sel = self.store.get_iter_first()
        if sel is not None:
            self.tv.get_selection().select_iter(sel)
            GLib.idle_add(lambda: self.tv.scroll_to_cell(self.store.get_path(sel), None, True, 0.5, 0) and False)

    def other(self):
        fc = Gtk.FileChooserDialog(title='Open With...', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons('_Open', Gtk.ResponseType.ACCEPT, 'Cancel', Gtk.ResponseType.CANCEL)
        programs = os.path.expanduser('~/.wine/drive_c/Program Files')
        fc.set_current_folder(programs if os.path.isdir(programs) else '/usr/bin')
        flt = Gtk.FileFilter()
        flt.set_name('Programs')
        for ext in ('exe', 'com', 'bat', 'cmd', 'pif'):
            flt.add_pattern('*.' + ext)
            flt.add_pattern('*.' + ext.upper())
        flt.add_mime_type('application/x-executable')
        flt.add_mime_type('application/x-sharedlib')
        flt.add_mime_type('application/x-shellscript')
        flt.add_mime_type('application/x-desktop')
        fc.add_filter(flt)
        all_ = Gtk.FileFilter()
        all_.set_name('All Files')
        all_.add_pattern('*')
        fc.add_filter(all_)
        if fc.run() == Gtk.ResponseType.ACCEPT:
            p = fc.get_filename()
            app = None
            if p.endswith('.desktop'):
                try:
                    app = DesktopAppInfo.new_from_filename(p)
                except TypeError:
                    app = None
            elif os.access(p, os.X_OK) or WINDOWS.search(p):
                app = custom_app_for(p)
            if app:
                self.fill(select=app)
            else:
                message(self, "'%s' is not a valid program." % os.path.basename(p), Gtk.MessageType.ERROR)
        fc.destroy()

    def chosen(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it][2] if it else None

    def on_response(self, d, r):
        self.result = None
        if r != Gtk.ResponseType.OK:
            return
        app = self.chosen()
        if not app:
            return
        self.result = app
        if self.files and openlist and self.ctype != 'application/octet-stream' and self.ext.lower() not in exts.LIBRARY:
            openlist.remember(self.ctype, app)
        if self.always.get_active() or self.association:
            try:
                self.described()
                app.set_as_default_for_type(self.ctype)
                if self.ext and Gio.content_type_is_unknown(self.ctype):
                    app.set_as_default_for_extension(self.ext)
            except GLib.Error as e:
                message(self, e.message, Gtk.MessageType.ERROR)
        if self.files and not self.association:
            try:
                ctx = Gdk.Display.get_default().get_app_launch_context()
                ctx.set_timestamp(Gtk.get_current_event_time())      # else the window opens unfocused
                if app.supports_uris():
                    app.launch_uris([f.get_uri() for f in self.files], ctx)
                else:
                    app.launch(self.files, ctx)
                if openlist:
                    openlist.opened(self.files)
            except GLib.Error as e:
                message(self, e.message, Gtk.MessageType.ERROR)


def caution(name):
    """shell32's "Caution" before a file like a .dll is opened; True: Open With was clicked"""
    import exts
    import shellns
    ext = name.rpartition('.')[2].lower()
    d = w2kdlg.dialog(None, 'shell32', '1103')
    p = d.page
    p.text(12292, p.ctrl[12292].text.replace('%s', shellns.type_name(None, name), 1).replace('%s', '.' + ext, 1))
    if ext == 'ocx':                                # NOOPEN_OCXFILE of shell32's own registry script
        p.text(12293, 'These files are small helper programs that can be used by other programs. Modifying them could make your computer less functional.')
    ctype = Gio.content_type_guess(name, None)[0]       # the original asks SHGetFileInfo: the file's own icon, no warning sign
    p.w[12297].set_from_gicon(exts.icon(ctype, name) or Gio.content_type_get_icon(ctype), Gtk.IconSize.DIALOG)
    p.w[12297].set_pixel_size(32)
    p.click(13169, lambda: d.response(Gtk.ResponseType.OK))
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_skip_taskbar_hint(True)                   # it belongs to the folder window
    d.show_all()
    ok = d.run() == Gtk.ResponseType.OK
    d.destroy()
    return ok


def main(argv):
    ctype = None
    files = []
    assoc = False
    name = None
    args = list(argv)
    careful = False
    while args:
        a = args.pop(0)
        if a in ('--type', '-t') and args:
            ctype = args.pop(0)
            assoc = True
        elif a == '--name' and args:
            name = args.pop(0)
        elif a == '--caution':                      # a double-click on a file of Windows itself
            careful = True
        elif a == '--association':
            assoc = True
        elif a.startswith('-'):
            continue
        else:
            files.append(Gio.File.new_for_commandline_arg(a))
    if not files and not ctype:
        print('usage: paneless-openwith FILE...  |  paneless-openwith --type MIME/TYPE [--name FILE]')
        return 2
    if careful and files and not caution(files[0].get_basename() or ''):
        return 1
    d = OpenWithDialog(None, files, ctype, assoc, name)
    d.run()
    res = getattr(d, 'result', None)
    if res is not None and assoc:
        print(res.get_id())
    d.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return 0 if res is not None else 1
