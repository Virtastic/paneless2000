# MENT2K shell2 - the Windows 2000 "Open With" dialog.
#
#   [type icon]  Click the program you want to use to open the file 'readme.txt'.
#                If the program you want is not in the list, click Other.
#   Description of '.xyz' files:  [            ]      (unregistered types only)
#   Choose the program you want to use:
#   [ list of programs, 16x16 icons, A-Z                        ]
#   [x] Always use this program to open these files
#                                         [ OK ] [ Cancel ] [ Other... ]
#
# Programs come from the XDG .desktop database; "Always use" writes the xdg default
# (~/.config/mimeapps.list) exactly like `xdg-mime default`.
import os
import re
import shlex

from w2kui import Gtk, Gdk, GLib, Gio, Pango, button, label, sunken, no_min_max, message

try:
    gi_unix = __import__('gi.repository.GioUnix', fromlist=['DesktopAppInfo'])
    DesktopAppInfo = gi_unix.DesktopAppInfo
except (ImportError, ValueError, AttributeError):
    DesktopAppInfo = Gio.DesktopAppInfo

import sys
sys.path.append('/usr/lib/ment2k-explorer')
try:
    import openlist                     # what Explorer's menu Open With > offers next time
except ImportError:
    openlist = None

STRIP = ('Xfce4 ', 'Xfce ', 'XFCE ', 'Xubuntu ', 'Ubuntu ')
# MENT2K replicas carry the Win2K names already; a few stock ones get them here
W2K_NAMES = {'org.xfce.mousepad.desktop': 'Notepad', 'mousepad.desktop': 'Notepad',
             'org.xfce.ristretto.desktop': 'Imaging', 'firefox.desktop': 'Internet Explorer',
             'firefox_firefox.desktop': 'Internet Explorer', 'thunar.desktop': 'Windows Explorer'}


# stock programs whose place another window of ours has; Windows does not list its Help either
NOT_LISTED = {'org.gnome.font-viewer.desktop', 'org.xfce.Catfish.desktop', 'ment2k-help.desktop'}


def win_name(app):
    n = W2K_NAMES.get(app.get_id() or '', app.get_display_name() or app.get_name() or '')
    for w in STRIP:
        n = n.replace(w, '')
    return n.strip()


def takes_files(app):
    cl = app.get_commandline() or ''
    return any(c in cl for c in ('%f', '%F', '%u', '%U'))


def program_list():
    seen, out = set(), []
    for a in sorted(Gio.AppInfo.get_all(), key=lambda a: not (a.get_id() or '').startswith('ment2k-')):     # ours before a stock namesake
        if not a.should_show() or not takes_files(a) or a.get_id() in NOT_LISTED:
            continue
        n = win_name(a)
        if not n or n.lower() in seen:
            continue
        seen.add(n.lower())
        out.append((n, a))
    out.sort(key=lambda x: GLib.utf8_casefold(x[0], -1))
    return out


def custom_app_for(path, name=None):
    """A user .desktop for an arbitrary program (the 'Other...' button), like Win2K's
    Applications\\<exe> registry key."""
    d = os.path.join(GLib.get_user_data_dir(), 'applications')
    os.makedirs(d, exist_ok=True)
    base = re.sub(r'[^A-Za-z0-9_.-]', '_', os.path.basename(path))
    did = 'ment2k-openwith-%s.desktop' % base
    with open(os.path.join(d, did), 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=%s\nExec=%s %%f\nNoDisplay=true\n'
                'Icon=application-x-executable\nMimeType=\n' % (name or os.path.basename(path),
                                                               shlex.quote(path)))
    try:
        return DesktopAppInfo.new_from_filename(os.path.join(d, did))
    except TypeError:
        return None


class OpenWithDialog(Gtk.Dialog):
    """files: list of Gio.File (may be empty when choosing for a type); ctype: content type.
    association=True (Folder Options > File Types > Change...): no launch, checkbox hidden,
    the choice becomes the default."""

    def __init__(self, parent=None, files=(), ctype=None, association=False):
        super().__init__(title='Open With', transient_for=parent, modal=parent is not None)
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
        name = self.files[0].get_basename() if self.files else ''
        ext = os.path.splitext(name)[1]
        self.unregistered = (Gio.content_type_is_unknown(self.ctype) or
                             self.ctype in ('application/octet-stream', 'text/plain') and not
                             Gio.AppInfo.get_default_for_type(self.ctype, False)) and bool(ext)

        box = self.get_content_area()
        box.set_spacing(0)
        box.set_border_width(0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        body.set_margin_start(11); body.set_margin_end(11); body.set_margin_top(11)
        box.pack_start(body, True, True, 0)

        top = Gtk.Box(spacing=11)
        img = Gtk.Image.new_from_gicon(Gio.content_type_get_icon(self.ctype), Gtk.IconSize.DIALOG)
        img.set_pixel_size(32)
        img.set_valign(Gtk.Align.START)
        top.pack_start(img, False, False, 0)
        if self.files:
            t1 = "Click the program you want to use to open the file '%s'." % name
        else:
            t1 = "Click the program you want to use to open files of type '%s'." % \
                (Gio.content_type_get_description(self.ctype) or self.ctype)
        tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        tb.pack_start(label(t1, wrap=True, width=44), False, False, 0)
        tb.pack_start(label('If the program you want is not in the list, click Other.', wrap=True, width=44),
                      False, False, 0)
        top.pack_start(tb, True, True, 0)
        body.pack_start(top, False, False, 0)

        self.desc = None
        if self.unregistered:
            body.pack_start(label("Description of '%s' files:" % ext), False, False, 0)
            self.desc = Gtk.Entry()
            body.pack_start(self.desc, False, False, 0)
            body.get_children()[-2].set_margin_top(12)
            self.desc.set_margin_top(3)

        lb = label('Choose the program you want to use:')
        lb.set_margin_top(12)
        body.pack_start(lb, False, False, 0)
        self.store = Gtk.ListStore(object, str, object)      # gicon, name, appinfo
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
        sw.set_size_request(282, 160)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        sw.set_margin_top(3)
        body.pack_start(sw, True, True, 0)

        self.always = Gtk.CheckButton.new_with_mnemonic('_Always use this program to open these files')
        self.always.set_margin_top(9)
        body.pack_start(self.always, False, False, 0)
        if association:
            self.always.set_active(True)
            self.always.set_no_show_all(True)
        else:
            # Win2K: checked for unregistered types (it registers them), unchecked otherwise
            self.always.set_active(self.unregistered)

        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.END)
        row.set_margin_top(10); row.set_margin_bottom(11); row.set_margin_end(11)
        self.ok = button('OK', lambda: self.response(Gtk.ResponseType.OK))
        row.pack_start(self.ok, False, False, 0)
        row.pack_start(button('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL)), False, False, 0)
        row.pack_start(button('_Other...', self.other), False, False, 0)
        box.pack_start(row, False, False, 0)
        self.ok.set_can_default(True)
        self.ok.grab_default()

        self.fill()
        self.connect('response', self.on_response)
        self.show_all()

    def fill(self, select=None):
        self.store.clear()
        default = select or Gio.AppInfo.get_default_for_type(self.ctype, False)
        did = default.get_id() if default else None
        sel = None
        for n, a in program_list():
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
        self.tv.grab_focus()

    def other(self):
        fc = Gtk.FileChooserDialog(title='Open With...', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons('_Open', Gtk.ResponseType.ACCEPT, 'Cancel', Gtk.ResponseType.CANCEL)
        fc.set_current_folder('/usr/bin')
        flt = Gtk.FileFilter()
        flt.set_name('Programs')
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
            elif os.access(p, os.X_OK):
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
        if self.files and openlist and self.ctype != 'application/octet-stream':
            openlist.remember(self.ctype, app)
        if self.always.get_active() or self.association:
            try:
                app.set_as_default_for_type(self.ctype)
                ext = os.path.splitext(self.files[0].get_basename())[1][1:] if self.files else ''
                if ext and Gio.content_type_is_unknown(self.ctype):
                    app.set_as_default_for_extension(ext)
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


def main(argv):
    ctype = None
    files = []
    assoc = False
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ('--type', '-t') and args:
            ctype = args.pop(0)
            assoc = True
        elif a == '--association':
            assoc = True
        elif a.startswith('-'):
            continue
        else:
            files.append(Gio.File.new_for_commandline_arg(a))
    if not files and not ctype:
        print('usage: ment2k-openwith FILE...  |  ment2k-openwith --type MIME/TYPE')
        return 2
    d = OpenWithDialog(None, files, ctype, assoc)
    d.run()
    res = getattr(d, 'result', None)
    if res is not None and assoc:
        print(res.get_id())
    d.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return 0 if res is not None else 1
