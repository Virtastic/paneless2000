"""org.gtk.MountOperationHandler: what GTK 3 and GTK 4 programs (Explorer, Open/Save, Notepad...) ask when a drive or a
network folder needs a password, has a question or is still in use. GTK sends its questions to this name when somebody owns
it (it never starts a service for it, so paneless-tray owns it, through traywatch) and draws its own window when nobody does:
if this file fails or the tray is not running everything still works, with GTK's look.
Layout: "Enter Network Password", wininet.dll dialog 124; the busy box is a message box.
The answer goes back to the program that asked, over the user's own session bus, exactly as GTK defines it (this is how
GNOME Shell does it too). Nothing is stored or logged here. popups/"""
import os
import re
import sys

from gi.repository import Gdk, Gio, GLib, Gtk

NAME, PATH = 'org.gtk.MountOperationHandler', '/org/gtk/MountOperationHandler'
XML = '''<node><interface name="org.Gtk.MountOperationHandler">
<method name="AskPassword"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
 <arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="u" direction="in"/>
 <arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
<method name="AskQuestion"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
 <arg type="as" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
<method name="ShowProcesses"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
 <arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
<method name="Close"/></interface></node>'''
HANDLED, ABORTED = int(Gio.MountOperationResult.HANDLED), int(Gio.MountOperationResult.ABORTED)
F = Gio.AskPasswordFlags

open_ = {}                 # id of the asking program's operation -> (invocation, dialog)


def reply(oid, code, details=None):
    inv, _d = open_.pop(oid, (None, None))
    if inv is not None:
        inv.return_value(GLib.Variant('(ua{sv})', (code, details or {})))


def reword(message):
    """(sentence, label, what it is for). A text no rule knows is shown whole, as it came."""
    m = ' '.join(message.split('\n', 1)[-1].split())
    r = re.match(r'^A passphrase is needed to access encrypted data on ["“](.+)["”]\.?$', m)
    if r:
        return 'This disk is protected by a password. Please type the password.', 'Disk:', re.sub(r'^QEMU (?=QEMU )', '', r[1])
    r = re.match(r'^Enter passphrase for secure key for “([^“”]+)”(?: on “([^“”]+)”)?:?$', m)
    if r:
        return 'Please type the password for your private key.', 'Site:', '%s as %s' % (r[2], r[1]) if r[2] else r[1]
    r = re.match(r'^Enter (?:user and )?password for (share )?“([^“”]+)”(?: on “([^“”]+)”)?:?$', m)
    if r and r[1] and r[3]:                                # a Windows share
        return None, 'Site:', '\\\\%s\\%s' % (r[3], r[2])
    if r:                                                  # “user” on “server”, or just the server
        return None, 'Site:', '%s as %s' % (r[3], r[2]) if r[3] else r[2]
    return m, '', ''


def front(d):
    """The user has just opened the drive in another program: the box belongs in front, with the keyboard."""
    try:
        import gi
        gi.require_version('GdkX11', '3.0')
        from gi.repository import GdkX11
        w = d.get_window()
        w.set_events(w.get_events() | Gdk.EventMask.PROPERTY_CHANGE_MASK)      # or the server's answer never comes
        d.present_with_time(GdkX11.x11_get_server_time(w))
    except (ImportError, ValueError, AttributeError, TypeError):
        d.present()
    return d


def ask_password(oid, message, user, domain, flags):
    need_user = bool(flags & int(F.NEED_USERNAME))
    need_domain = bool(flags & int(F.NEED_DOMAIN))
    save = bool(flags & int(F.SAVING_SUPPORTED))
    say, label, what = reword(message)
    say = say or ('Please type your user name and password.' if need_user else 'Please type your password.')
    import popdlg
    d = popdlg.Dialog('Enter Network Password' if need_user or need_domain else 'Enter Password', 264, 136, None,
                      icon='dialog-password', above=True)
    d.icon('dialog-password', 15, 12)
    long = len(say) > 90
    d.text(42, 13, 216, 34 if long else 15, say)
    y = 49
    if what and not long:
        d.text(42, 31, 39, 8, label)
        t = d.text(89, 31, 168, 16, what)
        t.set_tooltip_text(what)
    fields = {}
    for key, name, on, hidden, val in (('username', '_User Name', need_user, False, user), ('password', '_Password', True, True, ''),
                                        ('domain', '_Domain', need_domain, False, domain)):
        if not on:
            continue
        e = Gtk.Entry(activates_default=True)
        e.set_text(val)
        if hidden:
            e.set_visibility(False)
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        d.text(42, y + 2, 44, 9, name, e)
        d.put(e, 89, y - 2, 140, 14)
        fields[key] = e
        y += 18
    keep = d.check(42, 100, 200, 10, '_Save this password in your password list') if save else None

    def ok():
        out = {k: GLib.Variant('s', e.get_text()) for k, e in fields.items()}
        out['anonymous'] = GLib.Variant('b', False)
        out['password_save'] = GLib.Variant('u', int(Gio.PasswordSave.PERMANENTLY if keep and keep.get_active() else Gio.PasswordSave.NEVER))
        d.on_answer = None
        d.answer('ok')
        reply(oid, HANDLED, out)
    d.button(143, 115, 50, 14, 'OK', 'ok', default=True, action=ok)
    d.button(207, 115, 50, 14, 'Cancel', 'cancel')
    d.on_answer = lambda _w: reply(oid, ABORTED)
    d.popup()
    first = fields.get('username')
    (first if first is not None and not first.get_text() else fields['password']).grab_focus()
    return front(d)


def exe(pid):
    """the name a user knows for a running program"""
    try:
        with open('/proc/%d/comm' % pid) as f:
            comm = f.read().strip()
        with open('/proc/%d/cmdline' % pid) as f:
            args = [os.path.basename(a) for a in f.read().split('\0')[:5]]
    except OSError:
        return ''
    for w, n in (('explorer', 'Windows Explorer'), ('paneless-cmd', 'Command Prompt'), ('bash', 'Command Prompt'), ('soffice', 'Microsoft Office'),
                 ('notepad', 'Notepad'), ('wordpad', 'WordPad'), ('mspaint', 'Paint'), ('mplayer', 'Windows Media Player'),
                 ('firefox', 'Internet Explorer'), ('thunderbird', 'Outlook Express')):
        if any(w in a for a in [comm] + args):
            return n
    return comm


def question(oid, title, text, choices):
    """every choice the program offers, in its order and words; closing the box chooses nothing"""
    import popdlg
    n = len(choices)

    def answered(what):
        reply(oid, *((HANDLED, {'choice': GLib.Variant('i', what)}) if isinstance(what, int) else (ABORTED, {})))
    d = popdlg.message(title, text, 'warning', [(c, i) for i, c in enumerate(choices)] or [('OK', 'close')], default=max(0, n - 1),
                          on_answer=answered, above=True)
    return front(d)


def busy(pids):
    names = sorted({n for n in map(exe, pids) if n})
    return ('The device cannot be stopped right now because files on it are still open.' +
            (' It is being used by:\n\n%s\n\n' % '\n'.join(names) if names else ' ') +
            'Close the programs that may be using the device, and then try again.')


def close(oid, answer):
    inv, d = open_.pop(oid, (None, None))
    if d is not None:
        if hasattr(d, 'answered'):
            d.answered = True
        d.destroy()
    if inv is not None and answer:
        inv.return_value(GLib.Variant('(ua{sv})', (int(Gio.MountOperationResult.UNHANDLED), {})))


def call(_c, sender, _p, _i, method, params, inv):
    a = params.unpack()
    if method == 'Close':                                  # the program gave up (or the busy disk is free now)
        for k in [k for k in open_ if k[0] == sender]:
            close(k, True)
        inv.return_value(None)
        return
    key = (sender, a[0])
    old = key in open_
    try:
        if method == 'AskPassword':
            close(key, True)
            open_[key] = (inv, None)
            open_[key] = (inv, ask_password(key, a[1], a[3], a[4], a[5]))
        elif method == 'AskQuestion':
            close(key, True)
            open_[key] = (inv, None)
            title = 'Security Alert' if re.search(r'identity|certificate|authenticity', a[1], re.I) else 'Windows'
            open_[key] = (inv, question(key, title, a[1].strip(), a[3]))
        else:                                              # called again each time the list of programs changes
            close(key, old)
            open_[key] = (inv, None)
            open_[key] = (inv, question(key, 'Problem Ejecting Device', busy(a[3]), a[4]))
    except Exception as e:  # noqa: BLE001 - never leave the asking program waiting
        print('mountop: %r' % e, file=sys.stderr)
        if open_.pop(key, None):
            inv.return_dbus_error('org.freedesktop.DBus.Error.Failed', 'no window')


def serve():
    """Own the name for as long as this process runs."""
    node = Gio.DBusNodeInfo.new_for_xml(XML)

    def ready(conn, _n):
        conn.register_object(PATH, node.interfaces[0], call, None, None)
        conn.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', None, None, 0, gone)

    def gone(_c, _s, _p, _i, _n, v):                       # the program that asked has ended: its box goes too
        name, _old, new = v.unpack()
        for k in [k for k in open_ if k[0] == name and not new]:
            close(k, False)
    return Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, ready, None, None)
