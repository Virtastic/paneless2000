#!/usr/bin/python3 -I
"""The Discord program's own boxes: permission questions, Options, About, "cannot connect", removal, and the icon by the clock.
Started by discord-window.js:  discord_dialogs.py ask|options|about|neterror|tray|front|remove|restore [--query JSON] [--parent PID]
The answer is one line on standard output. No answer (closed, killed, broken) always means "no".
It gets only labels and settings from the window: never anything from Discord's page."""
import json, os, sys
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

args = sys.argv[1:]
CMD = args.pop(0) if args else ''
OPT = {args[i]: args[i + 1] for i in range(0, len(args) - 1, 2)}
Q = json.loads(OPT.get('--query') or '{}')
PARENT = int(OPT.get('--parent', '0') or 0)
ICON = 'paneless-discord'


def mx(v): return (v * 6 + 2) // 4                         # MS Shell Dlg 8: a dialog unit is 6/4 x 13/8 px
def my(v): return (v * 13 + 4) // 8


def parent_window():
    """Discord's window, so that the box belongs to it (stays in front of it, no taskbar button of its own)."""
    if not PARENT:
        return None
    try:
        gi.require_version('Wnck', '3.0'); gi.require_version('GdkX11', '3.0')
        from gi.repository import GdkX11, Wnck
        s = Wnck.Screen.get_default(); s.force_update()
        normal = [w for w in s.get_windows() if w.get_window_type() == Wnck.WindowType.NORMAL]
        w = [w for w in normal if w.get_pid() == PARENT] or [w for w in normal if w.get_class_group_name() == 'Discord']
        act = s.get_active_window()
        w = act if act in w else (w[-1] if w else None)
        return GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), w.get_xid()) if w else None
    except (ImportError, ValueError, AttributeError, TypeError):
        return None


class Text(Gtk.Label):
    """STATIC control: wraps inside a fixed width; its height is asked for once."""
    def __init__(self, s, width, bold=False):
        super().__init__(label=s, xalign=0, yalign=0)
        self.w = width
        self.set_line_wrap(True); self.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        if bold:
            a = Pango.AttrList(); a.insert(Pango.attr_weight_new(Pango.Weight.BOLD)); self.set_attributes(a)

    def do_get_request_mode(self): return Gtk.SizeRequestMode.CONSTANT_SIZE
    def do_get_preferred_width(self): return self.w, self.w

    def height(self):
        lay = self.create_pango_layout(self.get_text()); lay.set_width(self.w * Pango.SCALE); lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        if self.get_attributes():
            lay.set_attributes(self.get_attributes())
        return lay.get_pixel_size()[1]


class Box(Gtk.Window):
    """A Windows dialog box: fixed size, title and [X] only, over the program's window."""
    def __init__(self, title, width, quiet=False):
        super().__init__(title=title, resizable=False, icon_name=ICON)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_skip_taskbar_hint(True)
        self.set_modal(True)
        self.width, self.result, self.over = width, None, None
        self.fixed = Gtk.Fixed(); self.fixed.get_style_context().add_class('paneless-dlg')
        self.fixed.get_style_context().add_class('paneless-no-letter-keys')      # a stray letter never answers a box
        css = Gtk.CssProvider(); css.load_from_data(b'.paneless-dlg button { min-width: 0; min-height: 0; padding: 0 2px; }')
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.add(self.fixed)
        self.connect('realize', self._frame)
        self.connect('delete-event', lambda *_: self.end(None) or True)
        self.connect('key-press-event', lambda _w, e: e.keyval == Gdk.KEY_Escape and (self.end(None) or True))

    def _frame(self, *_):
        w = self.get_window()
        w.set_decorations(Gdk.WMDecoration.BORDER | Gdk.WMDecoration.TITLE | Gdk.WMDecoration.MENU)
        w.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)
        self.over = parent_window()
        if self.over:
            w.set_transient_for(self.over)

    def end(self, r):
        self.result = r
        Gtk.main_quit()

    def put(self, w, x, y, width=-1, height=-1):
        if width > 0:
            w.set_size_request(width, height)
        self.fixed.put(w, x, y)
        return w

    def text(self, x, y, width, s, bold=False):
        t = Text(s, width, bold)
        h = t.height()
        self.put(t, x, y, width, h)
        return h

    def picture(self, name, x=11, y=11):
        im = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DIALOG); im.set_pixel_size(32)
        return self.put(im, x, y)

    def button(self, x, y, label, what, default=False, width=75):
        b = Gtk.Button.new_with_mnemonic(label)
        b.connect('clicked', lambda *_: self.end(what() if callable(what) else what))
        self.put(b, x, y, width, 23)
        if default:
            b.set_can_default(True); self.set_default(b); b.grab_focus()
        return b

    def ask(self, height):
        self.fixed.set_size_request(self.width, height)
        self.fixed.show_all(); self.realize()
        if self.over:                                      # over the middle of the program's window, as Windows does
            _z, ox, oy = self.over.get_origin(); w, h = self.width + 8, height + 27        # with frame and caption
            m = Gdk.Display.get_default().get_monitor_at_window(self.over).get_workarea()
            self.move(min(max(m.x, ox + (self.over.get_width() - w) // 2), m.x + m.width - w),
                      min(max(m.y, oy + (self.over.get_height() - h) // 2), m.y + m.height - h))
        else:
            self.set_position(Gtk.WindowPosition.CENTER)
        self.present_with_time(Gdk.CURRENT_TIME)
        Gtk.main()
        return self.result


def combo(items, active=0):
    c = Gtk.ComboBoxText()
    for v, label in items:
        c.append(str(v), label)
    c.set_active_id(str(active)) if active not in (0, None) else c.set_active(0)
    for cell in c.get_cells():
        cell.set_property('ellipsize', Pango.EllipsizeMode.END)
    return c


# ------------------------------------------------------------------ "discord.com wants to use your microphone"
WANTS = {'web-notifications': 'show a notice by the clock when you get a message or a call',
         'desktop-notification': 'show a notice by the clock when you get a message or a call',
         'persistent-storage': 'keep more data on this computer', 'geolocation': 'know where this computer is',
         'midi': 'use your MIDI devices', 'xr': 'use your headset', 'webauthn': None}


def ask():
    lists, host = Q.get('lists') or {}, Q.get('host') or 'discord.com'
    dev = [n for k, n in (('mic', 'your microphone'), ('cam', 'your camera')) if k in lists]
    if 'screen' in lists:
        line = f'{host} wants to see a window or your whole screen, and to show it to the people you talk to.'
        pic = 'dialog-warning'
    elif dev:
        line = f'{host} wants to use {" and ".join(dev)}.'; pic = 'dialog-question'
    elif 'speaker' in lists:
        line = f'{host} wants to choose the speakers it plays sound on.'; pic = 'dialog-question'
    else:
        w = WANTS.get(Q.get('id')); line = f'{host} wants to {w}.' if w else (Q.get('text') or f'{host} asks for a permission.'); pic = 'dialog-question'
    b = Box('Discord', 350)
    b.picture(pic)
    y = 11 + b.text(56, 11, 283, line) + 9
    got = {}
    for k, label in (('mic', '_Microphone:'), ('cam', '_Camera:'), ('screen', '_Show:'), ('speaker', '_Speakers:')):
        if k not in lists:
            continue
        c = combo(([['', '(Choose what to show)']] if k == 'screen' else []) + lists[k]); got[k] = c
        lab = Gtk.Label.new_with_mnemonic(label); lab.set_xalign(0); lab.set_mnemonic_widget(c)
        b.put(lab, 56, y + 4, 70, 13); b.put(c, 128, y, 211, 21); y += 27
    y += b.text(56, y, 283, 'Do you want to allow this?') + 10
    rem = None
    if Q.get('remember'):
        rem = Gtk.CheckButton.new_with_mnemonic('_Do not ask me again'); b.put(rem, 56, y - 2, 283, 17); y += 24
    ans = lambda ok: {'allow': ok, 'remember': bool(rem and rem.get_active()), **{k: c.get_active_id() for k, c in got.items()}}
    x = (350 - 75 * 2 - 6) // 2
    yes = b.button(x, y + 3, '_Yes', lambda: ans(True)); b.button(x + 81, y + 3, '_No', lambda: ans(False), default=True)
    empty = any(not lists[k] for k in got)                 # no microphone in this computer: there is nothing to allow
    yes.set_sensitive(False)
    late = {'ok': False}
    can = lambda *_: yes.set_sensitive(late['ok'] and not empty and not ('screen' in got and not got['screen'].get_active_id()))
    if 'screen' in got:
        got['screen'].connect('changed', can)
    GLib.timeout_add(700, lambda: late.update(ok=True) or can() or False)      # a click meant for the page must not land on Yes
    return b.ask(y + 3 + 23 + 11)


# ------------------------------------------------------------------ Tools > Options
def options():
    b = Box('Options', 357)
    nb = Gtk.Notebook(); b.put(nb, 7, 7, 343, 256)

    def group(page, title, y, h):
        f = Gtk.Frame(label=title); f.set_label_align(0.02, 0.5); page.put(f, 9, y); f.set_size_request(320, h)

    def note(page, x, y, w, s):
        t = Text(s, w); t.set_size_request(w, t.height()); page.put(t, x, y); return t
    gen, sec = Gtk.Fixed(), Gtk.Fixed()
    nb.append_page(gen, Gtk.Label(label='General')); nb.append_page(sec, Gtk.Label(label='Security'))
    group(gen, 'Window', 9, 94)
    sb = Gtk.CheckButton.new_with_mnemonic('Show the status _bar'); sb.set_active(bool(Q.get('statusbar', True))); gen.put(sb, 22, 26)
    tray = Gtk.CheckButton.new_with_mnemonic('Keep _running by the clock when I close the window'); tray.set_active(bool(Q.get('tray'))); gen.put(tray, 22, 46)
    note(gen, 41, 67, 277, 'You still get messages and calls then. This uses more of the battery.')
    group(sec, 'What discord.com may use', 9, 118)
    perms, combos = Q.get('perms') or {}, {}
    for i, (k, label) in enumerate((('microphone', '_Microphone:'), ('camera', '_Camera:'), ('notifications', '_Notices by the clock:'))):
        c = combo(((0, 'Ask me every time'), (1, 'Allow'), (2, 'Never allow')), perms.get(k, 0) if perms.get(k, 0) in (0, 1, 2) else 0); combos[k] = c
        lab = Gtk.Label.new_with_mnemonic(label); lab.set_xalign(0); lab.set_mnemonic_widget(c); sec.put(lab, 22, 35 + 29 * i); c.set_size_request(170, 21); sec.put(c, 146, 31 + 29 * i)
    group(sec, 'Saved sign-in', 136, 84)
    note(sec, 22, 154, 296, 'Discord keeps you signed in on this computer. Delete the saved sign-in if other people use it.')
    forget = {'on': False}
    d = Gtk.Button.new_with_mnemonic('De_lete...'); d.set_size_request(75, 23); sec.put(d, 243, 186)

    def ask_delete(*_):
        if message('warning', 'This signs you out of Discord on this computer and deletes all that Discord saved on it.\n\n'
                   'Do you want to continue?', Gtk.ButtonsType.YES_NO, b, no=True) == Gtk.ResponseType.YES:
            forget['on'] = True; d.set_sensitive(False)
    d.connect('clicked', ask_delete)
    done = lambda: {'statusbar': sb.get_active(), 'tray': tray.get_active(),
                    'perms': {k: int(c.get_active_id()) for k, c in combos.items()}, 'forget': forget['on']}
    b.button(194, 270, 'OK', done, default=True); b.button(275, 270, 'Cancel', None)
    return b.ask(300)


# ------------------------------------------------------------------ message boxes
def message(kind, text, buttons=Gtk.ButtonsType.OK, over=None, no=False, extra=()):
    """user32's MessageBox: laid out by theme-fixes' message box module."""
    m = Gtk.MessageDialog(transient_for=over, modal=True, title='Discord', text=text, buttons=buttons,
                          message_type={'warning': Gtk.MessageType.WARNING, 'error': Gtk.MessageType.ERROR, 'info': Gtk.MessageType.INFO, 'question': Gtk.MessageType.QUESTION}[kind])
    m.set_icon_name(ICON); m.get_style_context().add_class('paneless-no-letter-keys')
    for label, r in extra:
        m.add_button(label, r)
    if extra or no:
        m.set_default_response(Gtk.ResponseType.NO if no else extra[-1][1])       # the message box module puts the last one first, as Windows does
    if not over:
        m.set_position(Gtk.WindowPosition.CENTER)

        def belong(*_):
            p = parent_window()
            if p:
                m.get_window().set_transient_for(p)
        m.connect('realize', belong)
    r = m.run(); m.destroy()
    return r


def neterror():
    why = 'This computer is not connected to a network.' if Q.get('offline') else 'discord.com did not answer.'
    r = message('error', f'Discord cannot connect.\n\n{why} Check the network connection, and then click Retry.', Gtk.ButtonsType.NONE,
                extra=(('Cancel', Gtk.ResponseType.CANCEL), ('_Retry', Gtk.ResponseType.OK)))
    return 'retry' if r == Gtk.ResponseType.OK else 'cancel'


def about():
    b = Box('About Discord', 350)
    b.picture(ICON)
    y = 11 + b.text(56, 11, 283, 'Discord') + 2
    y += b.text(56, y, 283, 'Web version (discord.com) in a program window') + 13
    y += b.text(56, y, 283, "This window shows Discord's own web page. Your sign-in, messages and calls go straight to discord.com; "
                            'this program does not read or keep them.') + 9
    y += b.text(56, y, 283, 'Discord and its mark belong to Discord Inc., which did not make this window and does not support it.') + 13
    s = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL); b.put(s, 56, y, 283, 2); y += 12
    b.button(264, y, 'OK', None, default=True)
    return b.ask(y + 23 + 11)


# ------------------------------------------------------------------ the icon by the clock (only when the owner turned it on)
def tray():
    out = []

    def end(what):
        out.append(what); Gtk.main_quit()
    try:                                                   # the panel orders icons by the title they dock with
        sys.path.insert(0, '/usr/local/lib/paneless/tray')
        import trayconf
        ic = trayconf.status_icon('Discord')
    except (ImportError, AttributeError):
        ic = Gtk.StatusIcon(); ic.set_title('Discord')
    ic.set_from_icon_name(ICON); ic.set_name('paneless-discord'); ic.set_tooltip_text('Discord')
    m = Gtk.Menu()
    for label, what in (('_Open Discord', 'open'), (None, None), ('E_xit', 'exit')):
        i = Gtk.MenuItem.new_with_mnemonic(label) if label else Gtk.SeparatorMenuItem()
        if what == 'open':                                 # Windows shows the double-click command in bold
            a = Pango.AttrList(); a.insert(Pango.attr_weight_new(Pango.Weight.BOLD)); i.get_child().set_attributes(a)
        if what:
            i.connect('activate', lambda _i, w=what: end(w))
        m.append(i)
    m.show_all()
    ic.connect('activate', lambda *_: end('open'))
    ic.connect('popup-menu', lambda i, button, t: m.popup(None, None, Gtk.StatusIcon.position_menu, i, button, t))
    Gtk.main()
    return out[0] if out else ''


def front():
    """Makes Discord's window the active one after a click on its icon by the clock."""
    gi.require_version('Wnck', '3.0'); gi.require_version('GdkX11', '3.0')
    from gi.repository import GdkX11, Wnck
    s = Wnck.Screen.get_default()
    n = [0]

    def go():
        s.force_update(); n[0] += 1
        w = [w for w in s.get_windows() if w.get_class_group_name() == 'Discord' and w.get_window_type() == Wnck.WindowType.NORMAL]
        if w:
            w[-1].activate(GdkX11.x11_get_server_time(Gdk.get_default_root_window())); Gdk.flush()
        if w or n[0] > 20:
            GLib.timeout_add(50, Gtk.main_quit); return False
        return True
    GLib.timeout_add(50, go); Gtk.main()


# ------------------------------------------------------------------ Add/Remove Programs
def tell_start_menu():
    """The resident Start menu reads its programs again (its own watch can miss the first file in a new folder)."""
    try:
        from gi.repository import Gio
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync('org.paneless.StartMenu', '/org/paneless/StartMenu', 'org.gtk.Actions', 'Activate',
            GLib.Variant('(sava{sv})', ('rebuild', [], {})), None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None)
    except GLib.Error:
        pass


def remove():
    """Takes Discord away for this user: shortcuts, settings, saved sign-in. The program's files belong to the system."""
    import shutil
    base = GLib.get_user_config_dir() + '/paneless'
    lock = os.path.join(base, 'discord', 'lock')
    if os.path.islink(lock):                               # Firefox's profile lock: "127.0.1.1:+PID"
        pid = os.readlink(lock).rpartition('+')[2]
        if pid.isdigit() and os.path.exists('/proc/' + pid):
            message('error', 'Discord is running. Close it, and then try again.'); return 'running'
    shutil.rmtree(os.path.join(base, 'discord'), ignore_errors=True)
    apps = GLib.get_user_data_dir() + '/applications'; os.makedirs(apps, exist_ok=True)
    with open(apps + '/discord-win2k.desktop', 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=Discord\nExec=/usr/local/bin/paneless-discord\nIcon=paneless-discord\nHidden=true\nNoDisplay=true\n')
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
    for p in ([desk + '/discord-win2k.desktop'] if desk else []) + [GLib.get_user_config_dir() + '/autostart/discord-win2k.desktop']:
        if os.path.lexists(p):
            os.unlink(p)
    tell_start_menu()
    return 'removed'


def restore():
    """Discord was removed for this user and then started by name (Start > Run > discord)."""
    if message('question', 'Discord is not installed for this user.\n\nDo you want to install it now?', Gtk.ButtonsType.YES_NO) != Gtk.ResponseType.YES:
        return 'no'
    os.unlink(GLib.get_user_data_dir() + '/applications/discord-win2k.desktop')
    tell_start_menu()
    return 'yes'


if __name__ == '__main__':
    GLib.set_prgname('paneless-discord'); GLib.set_application_name('Discord'); Gdk.set_program_class('Discord')
    fn = {'ask': ask, 'options': options, 'neterror': neterror, 'about': about, 'tray': tray, 'front': front, 'remove': remove, 'restore': restore}.get(CMD)
    if not fn:
        sys.exit(__doc__)
    if PARENT:                                             # Discord is gone: so are its boxes and its icon (no answer = no)
        pp = os.getppid()
        GLib.timeout_add_seconds(5, lambda: os.getppid() == pp or os._exit(1))
    r = fn()
    if r is not None:
        print(r if isinstance(r, str) else json.dumps(r), flush=True)
