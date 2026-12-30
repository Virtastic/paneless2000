"""Map Network Drive, Disconnect Network Drive, Connect As, Enter Network Password and the Add Network Place Wizard: the Windows 2000
dialogs (netplwiz.dll, mprui.dll) over GVfs mounts. A password goes to GVfs only; it is never written to a file here."""
import os
import re
import sys
import threading
from urllib.parse import quote

from cplbase import Gtk, Gdk, GLib, message, spawn, image
from gi.repository import Gio
import w2kdlg
from w2kdlg import DlgPage, S, mx, my, Etched

sys.path.append('/usr/lib/paneless-explorer')
import netdrives as ND  # noqa: E402
import netpath  # noqa: E402
plain = getattr(Gio.File.new_for_uri, 'plain', Gio.File.new_for_uri)          # the server itself, never the offline files that stand in for it

WARN = Gtk.MessageType.WARNING
TITLE = 'Map Network Drive'


# ------------------------------------------------------------------------------ addresses
def to_uri(text):
    """\\\\server\\share -> smb://server/share; web and FTP addresses as typed; None when it is neither"""
    t = text.strip().strip('"')
    m = re.match(r'^(?:\\\\|//)([^\\/]+)[\\/]+(.+)$', t)
    if m:
        return 'smb://%s/%s' % (m.group(1), quote(m.group(2).replace('\\', '/').strip('/')))
    m = re.match(r'^(https?|ftps?|sftp|davs?|smb|nfs)://[^/]+', t, re.I)
    if m:
        kind = m.group(1).lower()
        return {'http': 'dav', 'https': 'davs'}.get(kind, kind) + t[len(m.group(1)):]
    return None


def free_letters():
    used = {d['letter'] for d in ND.load()['drives']} | {'A', 'B', 'C'}
    try:
        used |= {x for x in os.listdir('/run/paneless-drives') if len(x) == 1}
    except OSError:
        pass
    try:
        import shellns
        used |= {d[0] for d in shellns.DRIVES.list()}
    except Exception as e:
        print('netdrive: letters of My Computer not known:', e, file=sys.stderr)
    return [c for c in 'ZYXWVUTSRQPONMLKJIHGFED' if c not in used]


# ------------------------------------------------------------------------------ small dialogs
def connect_as(parent, folder, user=''):
    """(user, password) or None"""
    d = w2kdlg.dialog(parent, 'netplwiz', '124')
    p = d.page
    me = os.environ.get('USER') or GLib.get_user_name()
    p.text(4509, ('By default, you will connect to %s as %s. To connect as another user, enter their user name and password below.'
                  % (folder, me)) if folder else S('netplwiz', 12156).replace('%1', me) or
           'By default, you will connect to the network folder as %s. To connect as another user, enter their user name and password below.' % me)
    p.text(1010, user)
    for i in (1010, 1013):
        p.w[i].set_activates_default(True)
    d.get_style_context().add_class('paneless-no-letter-keys')
    d.show_all()
    p.w[1010].grab_focus()
    r = d.run()
    out = (p.text(1010).strip(), p.text(1013))
    d.destroy()
    return out if r == Gtk.ResponseType.OK and out[0] else None


def ask_password(parent, where, user, again):
    """Enter Network Password: the password, or None"""
    d = w2kdlg.dialog(parent, 'mprui', '7008')
    p = d.page
    if not again:
        for w in p.get_children():
            if isinstance(w, Gtk.Label) and w.get_text().startswith('Incorrect password'):
                w.set_text('Enter the password for:')
    p.text(7010, where)
    p.text(7012, user)
    p.w[7011].set_activates_default(True)
    d.get_style_context().add_class('paneless-no-letter-keys')
    d.show_all()
    p.w[7011].grab_focus()
    r = d.run()
    pw = p.text(7011)
    d.destroy()
    return pw if r == Gtk.ResponseType.OK else None


class Connecting(Gtk.Dialog):
    """'Attempting to connect to \\\\server\\share...' with a Cancel button (netplwiz dialog 112)"""

    def __init__(self, parent, what, title=TITLE):
        super().__init__(title=title, transient_for=parent, modal=parent is not None)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        f = Gtk.Fixed()
        f.set_size_request(mx(212), my(53))
        t = Gtk.Label(label=S('netplwiz', 12213, 'Attempting to connect to %1...').replace('%1', what), xalign=0, yalign=0)
        t.set_line_wrap(True); t.set_max_width_chars(1); t.set_size_request(mx(198), my(16))
        f.put(t, mx(7), my(7))
        b = Gtk.Button(label='Cancel')
        b.get_style_context().add_class('paneless-button')
        b.set_size_request(75, 23)
        b.connect('clicked', lambda *_: self.response(Gtk.ResponseType.CANCEL))
        f.put(b, mx(80), my(30))
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.get_content_area().set_border_width(0)
        self.get_content_area().pack_start(f, False, False, 0)
        f.show_all()


def by_name(uri):
    """\\\\NAME typed by hand: computers without a name server answer to NAME.local"""
    import socket
    m = re.match(r'^(smb://(?:[^/@]*@)?)([^/:.]+)(.*)$', uri)
    if not m:
        return uri
    got = {}

    def ask():
        for n in (m.group(2), m.group(2) + '.local'):
            try:
                socket.getaddrinfo(n, 445)
                got['uri'] = m.group(1) + n + m.group(3)
                break
            except OSError:
                pass
        GLib.idle_add(loop.quit)
    loop = GLib.MainLoop()
    threading.Thread(target=ask, daemon=True).start()
    GLib.timeout_add(8000, lambda: loop.quit() and False)
    loop.run()
    return got.get('uri', uri)


def reachable(uri, dlg):
    """GVfs would ask for a password before it finds out that there is no such server: try its port first, as Win2K does"""
    m = re.match(r'^smb://(?:[^/@]*@)?([^/:]+)', uri)
    if not m:
        return True
    res = {}

    def probe(ports):
        def connected(c, r):
            try:
                c.connect_to_host_finish(r).close(None)
                res['ok'] = True
            except GLib.Error:
                if ports[1:] and 'stop' not in res:
                    probe(ports[1:])
                    return
            dlg.response(Gtk.ResponseType.APPLY)
        Gio.SocketClient(timeout=5).connect_to_host_async(m.group(1), ports[0], None, connected)
    probe([445, 139])
    if dlg.run() != Gtk.ResponseType.APPLY:
        res['stop'] = True
        return None
    return res.get('ok', False)


def mount(parent, uri, user=None, password=None, quiet=False, title=TITLE):
    """Connect to a share, asking for a password when the server wants one. None = connected, else the error text ('' = cancelled)."""
    f = plain(uri)
    try:
        f.find_enclosing_mount(None)
        return None
    except GLib.Error:
        pass
    shown = ND.unc(uri)
    dlg = Connecting(parent, shown, title)
    if quiet:                                                     # at logon: no window unless a password is needed
        dlg.set_modal(False)
    ok = True if quiet else reachable(uri, dlg)
    if not ok:
        dlg.destroy()
        return '' if ok is None else S('netplwiz', 12124, 'The network path %1 could not be found.').replace('%1', shown)
    cancel, res, tries = Gio.Cancellable(), {}, [0]

    def ask(o, msg, duser, ddomain, flags):
        tries[0] += 1
        who = user or duser or GLib.get_user_name()
        if '\\' in who:
            dom, who = who.split('\\', 1)
            o.set_domain(dom)
        elif ddomain:
            o.set_domain(ddomain)
        o.set_username(who)
        if tries[0] == 1 and user and password is not None:
            o.set_password(password)
        elif tries[0] == 1 and not user and flags & Gio.AskPasswordFlags.ANONYMOUS_SUPPORTED and not res.get('no guests'):
            o.set_anonymous(True)
            res['guest'] = True
        else:
            res.pop('guest', None)
            pw = None if tries[0] > 4 else ask_password(dlg if dlg.get_visible() else parent, shown, who, bool(res.get('tried')) or tries[0] == 2 and password is not None)
            if pw is None:
                res['err'] = ''
                o.reply(Gio.MountOperationResult.ABORTED)
                return
            res['tried'] = True
            o.set_anonymous(False)
            o.set_password(pw)
        o.set_password_save(Gio.PasswordSave.FOR_SESSION)
        o.reply(Gio.MountOperationResult.HANDLED)

    def question(o, msg, choices):
        # a server's identity (ssh key, certificate): the full text and every choice; Enter alone never says yes
        new = uri.startswith('sftp:') and len(choices) == 2 and new_key(msg)
        d = Gtk.MessageDialog(transient_for=dlg, modal=True, message_type=WARN, buttons=Gtk.ButtonsType.NONE, text=new or msg)
        d.set_title(title)
        d.get_style_context().add_class('paneless-no-letter-keys')
        for i, c in reversed(list(enumerate(('_Yes', '_No') if new else choices))):      # GTK's order: libpaneless-msgbox.so turns it round
            d.add_button(c, i)
        d.set_default_response(len(choices) - 1)
        r = d.run()
        d.destroy()
        if r < 0 or new and r == 1:                             # No: say nothing more
            res['err'] = ''
            o.reply(Gio.MountOperationResult.ABORTED)
        else:
            o.set_choice(r)
            o.reply(Gio.MountOperationResult.HANDLED)

    def done(src, r):
        try:
            src.mount_enclosing_volume_finish(r)
            res['ok'] = True
        except GLib.Error as e:
            if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.ALREADY_MOUNTED):
                res['ok'] = True
            elif res.pop('guest', None):                          # refused without a name: GVfs gives up here, so begin again and ask
                res['no guests'], tries[0] = True, 0
                start()
                return
            elif 'err' not in res:
                res['err'] = '' if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED) else explain(e, shown)
        dlg.response(Gtk.ResponseType.CLOSE)

    def start():
        op = Gio.MountOperation()
        op.connect('ask-password', ask)
        op.connect('ask-question', question)
        f.mount_enclosing_volume(Gio.MountMountFlags.NONE, op, cancel, done)
    start()
    if quiet:
        loop = GLib.MainLoop()
        dlg.connect('response', lambda *_: loop.quit())
        loop.run()
    elif dlg.run() != Gtk.ResponseType.CLOSE:
        cancel.cancel()
        res.pop('ok', None)
        res['err'] = ''
    dlg.destroy()
    return None if res.get('ok') else res.get('err', '')


def new_key(msg):
    """GVfs' "Identity Verification Failed" question about an SSH server seen for the first time, in the words of Windows; None: some other question.
    GVfs does not understand the wording of newer ssh programs and then has no fingerprint ("???"): said openly, never left out."""
    m = re.search(r'identity of \W?([^\s\u201c\u201d"]+)\W? failed, this happens when you log in to a computer the first time', msg)
    if not m:
        return None
    key = re.search(r'sent by the remote computer is \W?((?:SHA256:|MD5:)?[\w+/=:]{16,})', msg)
    return ('This computer has not connected to %s before, so the identity of that computer cannot be verified.\n\n%s\n\n'
            'If you continue, its key is remembered. Do you want to continue?') % (
        m.group(1), 'The fingerprint of its key is %s.' % key.group(1) if key else
        'The fingerprint of its key could not be read. If you are not sure that this is the right computer, click No and ask its administrator.')


def explain(e, shown):
    q = Gio.io_error_quark()
    if 'Host key verification failed' in e.message:              # GVfs has no number of its own for it; the key is not the remembered one
        return ('The key of this computer is not the one that was remembered when you connected to it before. Either the computer was set up again, '
                'or another computer is answering in its place. No connection was made.\n\nAsk the administrator of that computer before you try again.')
    if e.matches(q, Gio.IOErrorEnum.PERMISSION_DENIED):
        return 'Access is denied.'
    if e.matches(q, Gio.IOErrorEnum.NOT_SUPPORTED):
        return S('netplwiz', 12126, 'The drive could not be mapped because no network was found.')
    if e.matches(q, Gio.IOErrorEnum.NOT_FOUND) or e.matches(q, Gio.IOErrorEnum.HOST_NOT_FOUND) or \
            e.matches(q, Gio.IOErrorEnum.INVALID_ARGUMENT) or re.search(r'mount|such file|timed out|refused|unreachable|cannot find|failed to respond|network path|network location', e.message, re.I):
        return S('netplwiz', 12124, 'The network path %1 could not be found.').replace('%1', shown)
    return S('netplwiz', 12228, 'The mapped network drive could not be created because the following error has occurred:\n\n%1').replace('%1', e.message)


# ------------------------------------------------------------------------------ the wizard frame
def link(ctrl, cb):
    """'Connect using a <A>different user name</A>.'"""
    m = re.match(r'^(.*)<A>(.*)</A>(.*)$', ctrl.text)
    box = Gtk.Box()
    box.pack_start(Gtk.Label(label=m.group(1)), False, False, 0)
    ev = Gtk.EventBox()
    ev.set_visible_window(False)
    ev.set_can_focus(True)
    lab = Gtk.Label()
    lab.set_markup('<span foreground="#0000ff" underline="single">%s</span>' % GLib.markup_escape_text(m.group(2)))
    ev.add(lab)
    ev.connect('button-release-event', lambda *_: cb() or True)
    ev.connect('key-press-event', lambda w, e: (cb(), True)[1] if e.keyval in (Gdk.KEY_Return, Gdk.KEY_space) else False)
    ev.connect('realize', lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), 'pointer')))
    box.pack_start(ev, False, False, 0)
    box.pack_start(Gtk.Label(label=m.group(3)), False, False, 0)
    return box


class Wizard(Gtk.Window):
    """A property-sheet wizard with netplwiz' picture on the left; pages are its dialog templates."""

    def __init__(self, title):
        super().__init__(title=title)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name('drive-network' if 'Drive' in title else 'network-workgroup')
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stack = Gtk.Stack()
        self.stack.set_margin_start(3)
        v.pack_start(self.stack, False, False, 0)
        v.pack_start(Etched('horz'), False, False, 0)
        self.bar = Gtk.Box()
        self.bar.set_margin_top(10); self.bar.set_margin_bottom(11); self.bar.set_margin_end(11)
        v.pack_start(self.bar, False, False, 0)
        self.add(v)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.connect('destroy', lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
        self.connect('key-press-event', lambda w, e: (self.destroy(), True)[1] if e.keyval == Gdk.KEY_Escape else False)

    def page(self, dlg, title_id=None, custom=None):
        p = DlgPage('netplwiz', dlg, custom=custom)
        pic = image('netplwiz-101')
        p.put(pic, 0, 0)
        pic._w2k_rect = (0, 0, 132, 252)
        if title_id:
            p.w[title_id].set_markup('<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288">%s</span>'
                                     % GLib.markup_escape_text(p.w[title_id].get_text()))
        self.stack.add(p)
        return p

    def button(self, text, cb, gap=0):
        b = Gtk.Button.new_with_mnemonic(text)
        b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-wizard-button')
        b.set_size_request(75, 23)
        b.set_can_default(True)
        b.set_margin_start(gap)
        b.connect('clicked', lambda *_: cb())
        if not self.bar.get_children():
            b.set_halign(Gtk.Align.END)
            self.bar.pack_start(b, True, True, 0)
        else:
            self.bar.pack_start(b, False, False, 0)
        return b


def browse(parent, title):
    """the common Browse for Folder dialog, at the network"""
    d = Gtk.FileChooserDialog(title=title, transient_for=parent, action=Gtk.FileChooserAction.SELECT_FOLDER)
    d.add_buttons('OK', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
    d.set_local_only(False)
    d.set_current_folder_uri('network:///')
    r = d.run()
    u = d.get_uri() if r == Gtk.ResponseType.OK else None
    d.destroy()
    return u


# ------------------------------------------------------------------------------ Map Network Drive
class MapDrive(Wizard):
    def __init__(self, *args):
        super().__init__(TITLE)
        self.who = None
        p = self.p = self.page('106', custom={1044: lambda c: link(c, self.other_user), 1045: lambda c: link(c, self.place)})
        letters = free_letters()
        p.combo(1036, [x + ':' for x in letters], letters[0] + ':' if letters else None)
        self.conf = ND.load()
        p.combo(1034, [ND.unc(u) for u in self.conf['recent']])
        entry = p.w[1034].get_child()
        if args:
            entry.set_text(ND.unc(args[0]))
        entry.connect('changed', self.check)
        entry.set_activates_default(True)
        p.on(1035, 'clicked', self.browse)
        p.check(1038, True)
        self.button('< _Back', lambda: None).set_sensitive(False)
        self.finish = self.button('Finish', self.go)
        self.button('Cancel', self.destroy, 10)
        self.set_default(self.finish)
        self.check(entry)
        self.show_all()
        entry.grab_focus()

    def check(self, *_):
        self.finish.set_sensitive(bool(self.p.w[1034].get_child().get_text().strip() and self.p.text(1036)))

    def browse(self, *_):
        u = browse(self, S('netplwiz', 12210, 'Select a shared network folder'))
        if u:
            self.p.w[1034].get_child().set_text(ND.unc(u))

    def other_user(self):
        r = connect_as(self, self.p.w[1034].get_child().get_text().strip(), self.who[0] if self.who else '')
        if r:
            self.who = r

    def place(self):
        spawn(['paneless-cpl2', 'addplace'])
        self.destroy()

    def go(self):
        folder = self.p.w[1034].get_child().get_text().strip()
        letter = self.p.text(1036)[:1]
        uri = to_uri(folder)
        if not uri:
            message(self, S('netplwiz', 12124, 'The network path %1 could not be found.').replace('%1', folder), Gtk.MessageType.ERROR, TITLE)
            return
        uri = by_name(uri)
        old = ND.for_uri(uri, self.conf['drives'])
        if old:
            message(self, S('netplwiz', 12066, 'The device %1 is already connected to %2.').replace('%1', old['letter'] + ':').replace('%2', ND.unc(uri)), WARN, TITLE)
            return
        user, pw = self.who or (None, None)
        err = mount(self, uri, user, pw)
        if err:
            message(self, err, Gtk.MessageType.ERROR, TITLE)
        if err is not None:
            return
        c = ND.load()
        c['drives'] = [d for d in c['drives'] if d['letter'] != letter] + [
            {'letter': letter, 'uri': uri, 'user': user or '', 'reconnect': self.p.check(1038)}]
        c['recent'] = [uri] + [u for u in c['recent'] if u != uri][:9]
        ND.save(c)
        spawn(['paneless-explorer', uri])
        self.destroy()


# ------------------------------------------------------------------------------ Disconnect Network Drive
def disconnect(*args):
    c = ND.load()
    if not c['drives']:
        message(None, S('netplwiz', 12002, 'There are no network connections to disconnect.'), Gtk.MessageType.INFO, 'Disconnect Network Drive')
        return None
    d = w2kdlg.dialog(None, 'mprui', '7002')
    p = d.page
    tv = p.w[7006]
    store = tv.get_model()
    for x in sorted(c['drives'], key=lambda x: x['letter']):
        store.append(['', '%s:      %s' % (x['letter'], ND.unc(x['uri'])), x])
    tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
    tv.connect('row-activated', lambda *_: d.response(Gtk.ResponseType.OK))
    tv.get_selection().connect('changed', lambda s: p.w[1].set_sensitive(s.count_selected_rows() > 0))
    if args:
        for i, r in enumerate(store):
            if r[2]['letter'] == args[0][:1].upper():
                tv.get_selection().select_path(i)
    p.w[1].set_sensitive(tv.get_selection().count_selected_rows() > 0)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.show_all()
    gone = []
    if d.run() == Gtk.ResponseType.OK:
        m, rows = tv.get_selection().get_selected_rows()
        gone = [m[r][2] for r in rows]
    for x in gone:
        if unmount(d, x):
            c['drives'].remove(x)
    if gone:
        ND.save(c)
    d.destroy()
    return None


def unmount(parent, x):
    try:
        m = plain(x['uri']).find_enclosing_mount(None)
    except GLib.Error:
        return True                                              # not connected now: only the letter goes
    loop, res = GLib.MainLoop(), {}

    def done(o, r):
        try:
            res['ok'] = o.unmount_with_operation_finish(r)
        except GLib.Error as e:
            res['err'] = e
        loop.quit()
    for flag in (Gio.MountUnmountFlags.NONE, Gio.MountUnmountFlags.FORCE):
        m.unmount_with_operation(flag, None, None, done)
        loop.run()
        if res.pop('ok', False):
            return True
        if flag == Gio.MountUnmountFlags.NONE:
            q = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=WARN, buttons=Gtk.ButtonsType.YES_NO,
                                  text=S('netplwiz', 12064, '').replace('%1', x['letter'] + ':').replace('%2', ND.unc(x['uri'])))
            q.set_title('Disconnect Network Drive')
            q.set_default_response(Gtk.ResponseType.NO)
            r = q.run()
            q.destroy()
            if r != Gtk.ResponseType.YES:
                return False
    message(parent, res['err'].message, Gtk.MessageType.ERROR, 'Disconnect Network Drive')
    return False


def there(uri):
    import socket
    m = re.match(r'^smb://(?:[^/@]*@)?([^/:]+)', uri)
    try:
        socket.create_connection((m[1], 445), 2).close()
        return True
    except (OSError, TypeError):
        return False


def restore(*args):
    """at logon: connect the drives that were mapped with 'Reconnect at logon'; with a letter: connect that one and open it"""
    for x in ND.load()['drives']:
        if x['letter'] == args[0][:1].upper() if args else x['reconnect']:
            if netpath.kept(x['uri']) and not (args and there(x['uri'])):     # its offline files are used, and they ask for the password themselves (once)
                if args:
                    spawn(['paneless-explorer', x['uri']])
                continue
            err = mount(None, x['uri'], x['user'] or None, None, quiet=not args)
            if err is None and args:
                spawn(['paneless-explorer', x['uri']])
            if err:
                message(None, S('netplwiz', 12004, '%4').replace('%1', x['letter'] + ':').replace('%2', ND.unc(x['uri']))
                        .replace('%3 %4: %5', err), WARN, 'Restoring Network Connections')
    return None


def open_place(uri, *args):
    """a network place was opened: connect (asking for the password if it needs one), then show the folder"""
    err = mount(None, uri)
    if err is None:
        spawn(['paneless-explorer', uri])
    elif err:
        message(None, S('netplwiz', 12227, '%1').replace('%1', err), Gtk.MessageType.ERROR, ND.unc(uri))
    return None


# ------------------------------------------------------------------------------ Add Network Place Wizard
def web_name(uri):
    """'projects on www.example.com', as Win2K names a Web folder or FTP site"""
    host, _, path = re.sub(r'^[a-z]+://(?:[^/@]*@)?', '', uri).rstrip('/').partition('/')
    return '%s on %s' % (GLib.uri_unescape_string(path.rsplit('/', 1)[-1], None), host) if path else host


class AddPlace(Wizard):
    def __init__(self, *args):
        super().__init__('Add Network Place Wizard')
        self.first = self.page('121', 1000, custom={1056: lambda c: link(c, self.examples)})
        self.ftp = self.page('123')
        self.last = self.page('120', 1055)
        self.ftp.hide(4250); self.ftp.hide(4510)
        self.first.on(1011, 'clicked', self.browse)
        self.where = self.first.w[4199]
        self.where.connect('changed', self.check)
        self.name = self.last.w[1004]
        self.name.connect('changed', self.check)
        for e in (self.where, self.name, self.ftp.w[1010]):
            e.set_activates_default(True)
        self.ftp.check(4249, True)
        self.ftp.on(4249, 'toggled', lambda *_: self.anon())
        self.back = self.button('< _Back', self.prev)
        self.next = self.button('_Next >', self.fwd)
        self.button('Cancel', self.destroy, 10)
        self.show_all()
        self.anon()
        self.show(self.first)

    def show(self, p):
        self.stack.set_visible_child(p)
        self.back.set_sensitive(p is not self.first)
        self.next.set_label('Finish' if p is self.last else '_Next >')
        self.set_default(self.next)
        (self.where if p is self.first else self.name if p is self.last else self.ftp.w[4249]).grab_focus()
        self.check()

    def anon(self):
        a = self.ftp.check(4249)
        self.ftp.sensitive(1010, not a); self.ftp.sensitive(4251, not a)
        self.ftp.outer[4252].set_visible(not a)

    def check(self, *_):
        p = self.stack.get_visible_child()
        self.next.set_sensitive(bool((self.where if p is self.first else self.name).get_text().strip()) if p is not self.ftp else True)

    def examples(self):
        message(self, 'You can type the name of a network folder, for example\n\n\\\\server\\share\n\nor the address of a Web folder or FTP '
                'site, for example\n\nhttp://www.microsoft.com/webfolder\nftp://ftp.microsoft.com', Gtk.MessageType.INFO, self.get_title())

    def browse(self, *_):
        u = browse(self, S('netplwiz', 12210, 'Select a shared network folder'))
        if u:
            self.where.set_text(ND.unc(u))

    def prev(self):
        self.show(self.ftp if self.stack.get_visible_child() is self.last and self.uri.startswith('ftp') else self.first)

    def fwd(self):
        p = self.stack.get_visible_child()
        if p is self.first:
            self.uri = to_uri(self.where.get_text())
            if not self.uri:
                message(self, S('netplwiz', 12159, 'The name you entered for this network place is not valid.'), Gtk.MessageType.ERROR, self.get_title())
                return
            if self.uri.startswith('ftp'):
                self.show(self.ftp)
                return
        if p in (self.first, self.ftp):
            if p is self.ftp and not self.ftp.check(4249) and self.ftp.text(1010).strip():
                self.uri = re.sub(r'://(?:[^/@]*@)?', '://%s@' % quote(self.ftp.text(1010).strip()), self.uri, count=1)
            err = mount(self, self.uri)
            if err:
                message(self, S('netplwiz', 12227, '%1').replace('%1', err), Gtk.MessageType.ERROR, self.get_title())
            if err is not None:
                return
            self.last.text(4221, S('netplwiz', 12110, 'You are ready to connect to %1.').replace('%1', ND.unc(self.uri)))
            m = re.match(r'^\\\\([^\\]+)\\(.+)$', ND.unc(self.uri))
            self.name.set_text('%s on %s' % (m.group(2).rsplit('\\', 1)[-1], m.group(1)) if m else
                               web_name(self.uri))
            self.show(self.last)
            return
        name = self.name.get_text().strip()
        if '/' in name or name.startswith('.'):
            message(self, S('netplwiz', 12159, 'The name you entered for this network place is not valid.'), Gtk.MessageType.ERROR, self.get_title())
            return
        os.makedirs(ND.PLACES, exist_ok=True)
        path = os.path.join(ND.PLACES, name + '.desktop')
        if os.path.exists(path):
            message(self, S('netplwiz', 12239, 'A network place named "%1" already exists.').replace('%1', name), WARN, self.get_title())
            return
        kf = GLib.KeyFile()
        for k, v in (('Type', 'Link'), ('Name', name), ('URL', self.uri), ('Icon', 'folder-remote')):
            kf.set_string('Desktop Entry', k, v)
        kf.save_to_file(path)
        spawn(['paneless-explorer', self.uri])
        self.destroy()
