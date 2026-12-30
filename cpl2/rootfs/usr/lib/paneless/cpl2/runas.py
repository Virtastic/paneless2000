"""Run as...: another user of this computer runs a program on this desktop (shell32 dialog 1007, "Run As Other User").

  paneless-cpl2 runas SHORTCUT            the program of a .desktop file, or a Windows program (.exe)
  paneless-cpl2 runas -- COMMAND ...      a shortcut whose "Run as different user" is ticked

`su` checks the password against the system, as at logon; it goes to su's own terminal, never on a command line, into the
environment or into a file.  The program gets the other user's folders and rights and a key to this screen (xauth), which is
thrown away when the program ends."""
import base64
import grp
import json
import os
import pty
import pwd
import re
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time

WINE_RUN = '/usr/lib/paneless/wine/paneless-wine'
READY = b'paneless-runas-ready'
KEEP = re.compile(r'(DISPLAY|LANG|LC_\w+|LANGUAGE|GTK\w*|GDK_\w+|XCURSOR_\w+|QT_\w+|XDG_(DATA|CONFIG)_DIRS|XDG_CURRENT_DESKTOP|XDG_MENU_PREFIX|'
                  r'DESKTOP_SESSION|SAL_\w+|NO_AT_BRIDGE|MOZ_\w+)$')


# ------------------------------------------------------------------ the other user's side
def child():
    """started by su as the other user: takes the program over the terminal and runs it"""
    import termios
    fd = sys.stdin.fileno()
    a = termios.tcgetattr(fd)
    a[3] &= ~termios.ECHO
    termios.tcsetattr(fd, termios.TCSANOW, a)
    os.write(1, READY + b'\n')
    text = ''
    while True:
        line = sys.stdin.readline().strip()
        if not line or line == '.':
            break
        text += line
    job = json.loads(base64.b64decode(text))
    def end(*_):                                                         # logged off: tidy up, then go
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        sys.exit(0)
    signal.signal(signal.SIGHUP, end)
    signal.signal(signal.SIGTERM, end)
    null = os.open('/dev/null', os.O_RDWR)
    with tempfile.TemporaryDirectory(prefix='runas-', ignore_cleanup_errors=True) as d:              # only for this user
        run = os.path.join(d, 'run')
        os.mkdir(run, 0o700)
        env = {k: v for k, v in os.environ.items() if k in ('HOME', 'USER', 'LOGNAME', 'SHELL', 'PATH')}
        env.update(job['env'])
        env.update(XAUTHORITY=os.path.join(d, 'key'), XDG_RUNTIME_DIR=run, GVFS_DISABLE_FUSE='1')       # a mount would keep the folder
        subprocess.run(['xauth', '-q', 'nmerge', '-'], input=job['key'], text=True, env=env, stdout=null, stderr=null)
        cwd = job['cwd'] if job['cwd'] and os.access(job['cwd'], os.X_OK) else env.get('HOME', '/')
        p = subprocess.Popen(['dbus-run-session', '--'] + job['argv'], env=env, cwd=cwd if os.path.isdir(cwd) else '/',
                             stdin=null, stdout=null, stderr=null, start_new_session=True)
        os.write(1, b'started\n')
        try:
            p.wait()                    # su and its session last as long as the program: at the end of a session its programs are ended
        finally:
            if p.poll() is None:
                p.terminate()


# ------------------------------------------------------------------ this user's side
def run_as(user, password, argv, cwd=None):
    """su's terminal (a number): it runs, for as long as somebody holds this. Else why not."""
    env = {k: v for k, v in os.environ.items() if KEEP.match(k)}
    key = subprocess.run(['xauth', 'nlist', os.environ.get('DISPLAY', ':0')], capture_output=True, text=True).stdout
    job = base64.b64encode(json.dumps({'argv': argv, 'env': env, 'key': key, 'cwd': cwd}).encode())
    pid, fd = pty.fork()
    if pid == 0:
        for s in (signal.SIGCHLD, signal.SIGINT, signal.SIGPIPE):
            signal.signal(s, signal.SIG_DFL)
        os.chdir('/')
        os.execve('/usr/bin/su', ['su', '-l', '-s', '/bin/sh', '-c', 'exec /usr/bin/python3 -I -B %s --child' % shlex.quote(os.path.abspath(__file__)),
                                  '--', user], {'LC_ALL': 'C', 'PATH': '/usr/bin:/bin', 'TERM': 'dumb'})
    got, asked, sent, end = b'', False, False, time.monotonic() + 25
    try:
        while time.monotonic() < end:
            if not select.select([fd], [], [], .5)[0]:
                continue
            try:
                b = os.read(fd, 4096)
            except OSError:
                break
            if not b:
                break
            got += b
            if READY in got and not sent:
                sent = True
                for i in range(0, len(job), 900):
                    os.write(fd, job[i:i + 900] + b'\n')
                os.write(fd, b'.\n')
            elif sent and b'started' in got:
                return fd
            elif not asked and re.search(rb'assword:\s*$', got):
                asked, got = True, b''
                os.write(fd, password.encode() + b'\n')
        if b'xpired' in got or b'New password' in got or b'urrent password' in got:
            why = 'Logon failure: the specified account password has expired.'
        else:
            why = 'Logon failure: unknown user name or bad password.'
    except OSError as e:
        why = e.strerror
    os.close(fd)
    try:
        os.kill(pid, signal.SIGHUP)
        os.waitpid(pid, 0)
    except OSError:
        pass
    return why


def hold(fd):
    """wait for the program's end in as little memory as possible"""
    null = os.open('/dev/null', os.O_RDWR)
    os.dup2(fd, 0)
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.execv('/usr/bin/cat', ['cat'])


def accounts():
    return [p.pw_name for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000 and not p.pw_shell.endswith(('nologin', 'false'))]


def administrators():
    out = []
    for g in ('sudo', 'admin', 'wheel'):
        try:
            out += [m for m in grp.getgrnam(g).gr_mem if m not in out]
        except KeyError:
            pass
    return [u for u in out if u in accounts()]


def account(text):
    """what was typed -> a user of this computer.  Administrator stands for the first account that may administer it."""
    n = text.strip().split('\\')[-1].split('@')[0]
    if n.lower() == 'administrator' and not any(a.lower() == 'administrator' for a in accounts()):
        return next(iter(administrators()), None)
    return next((a for a in accounts() if a.lower() == n.lower()), None)


def far(text, dom):
    """the account of the domain that is meant, None: one of this computer"""
    sys.path.append('/usr/local/lib/paneless/domain')
    try:
        import w2kdomain
    except ImportError:
        return None
    n = w2kdomain.account(text, dom) if w2kdomain.member() else ''
    return n if '\\' in n else None


def command(path):
    """-> (words, folder to start in)"""
    if not path.endswith('.desktop'):
        return ([WINE_RUN, 'open', os.path.realpath(path)] if os.path.exists(WINE_RUN) else [os.path.realpath(path)]), os.path.dirname(path)
    from cplbase import GLib
    kf = GLib.KeyFile()
    kf.load_from_file(path, GLib.KeyFileFlags.NONE)
    have = kf.get_keys('Desktop Entry')[0]
    get = lambda k: kf.get_string('Desktop Entry', k) if k in have else ''
    words = [w.replace('%%', '%') for w in shlex.split(get('Exec')) if not re.fullmatch(r'%[a-zA-Z]', w)]
    if words[:2] == ['paneless-cpl2', 'runas'] and '--' in words:
        words = words[words.index('--') + 1:]
    if get('Terminal').lower() == 'true':
        words = ['paneless-console', '-x'] + words
    return words, get('Path') or None


def show(*argv):
    if not argv or argv == ('--',):
        sys.exit('paneless-cpl2 runas SHORTCUT | runas -- COMMAND ...')
    from cplbase import Gtk, Gdk, GLib, cpl
    import w2kdlg
    if argv[:1] == ('--',):
        words, cwd, name = list(argv[1:]), None, os.path.basename(argv[1])
    else:
        name = os.path.splitext(os.path.basename(argv[0]))[0]
        try:
            words, cwd = command(argv[0]) if os.path.exists(argv[0]) else ([], None)
        except (GLib.Error, ValueError):
            words = []
        if not words:
            d = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK, title=name,
                                  text="Cannot find the file '%s' (or one of its components). Make sure the path and filename are correct "
                                       'and that all required libraries are available.' % name)               # shell32 8449
            d.run()
            d.destroy()
            raise SystemExit(1)
    import socket
    machine = socket.gethostname().split('.')[0].upper()
    me = pwd.getpwuid(os.getuid()).pw_name
    me = me if '\\' in me else '%s\\%s' % (machine, me)
    win = Gtk.Window(title='Run As Other User')
    win.set_resizable(False)
    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_icon_name('dialog-password')
    pg = w2kdlg.DlgPage('shell32', '1007')
    box = Gtk.EventBox()
    box.add(pg)
    win.add(box)
    pg.text(256, pg.ctrl[256].text.replace('%s', me))
    pg.w[259].set_label(pg.w[259].get_label().replace('%s', me))
    for rid in (259, 260):
        lab = pg.w[rid].get_child()
        if isinstance(lab, Gtk.Label):
            lab.set_line_wrap(False)
            lab.set_max_width_chars(-1)
    pg.w[260].set_active(True)
    pg.w[257].set_text('Administrator')
    pg.w[261].set_text(machine)

    def sync(*_):
        for cid in (257, 258, 261, 262, 263, 264):
            pg.outer[cid].set_sensitive(pg.w[260].get_active())

    def failed(why):
        d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK,
                              title=name, text='Unable to logon:\n' + why)                                    # shell32 6442
        d.run()
        d.destroy()
        pg.w[258].set_text('')
        pg.w[258].grab_focus()

    def done(why):
        busy[0] = False
        win.get_window().set_cursor(None)
        box.set_sensitive(True)
        if isinstance(why, str):
            failed(why)
        else:
            win.destroy()
            Gdk.Display.get_default().close()
            hold(why)
        return False
    busy = [False]

    def ok(*_):
        if busy[0]:
            return
        if not pg.w[260].get_active():
            GLib.spawn_async(words, working_directory=cwd if cwd and os.path.isdir(cwd) else GLib.get_home_dir(), flags=GLib.SpawnFlags.SEARCH_PATH)
            win.destroy()
            return
        user, pw = account(pg.w[257].get_text()), pg.w[258].get_text()
        dom = pg.w[261].get_text().strip()
        there = far(pg.w[257].get_text(), dom)
        busy[0] = True
        box.set_sensitive(False)
        win.get_window().set_cursor(Gdk.Cursor.new_from_name(win.get_display(), 'wait'))

        def work():
            if there:
                import w2kdomain
                status = w2kdomain.reason(there, pw)
                why = w2kdomain.LOGON.get(status, 'Logon failure: unknown user name or bad password.') if status else run_as(there, pw, words, cwd)
            elif user is None or dom and dom.upper() not in (machine, '.', 'LOCALHOST'):
                time.sleep(1)
                why = 'Logon failure: unknown user name or bad password.'
            else:
                why = run_as(user, pw, words, cwd)
            GLib.idle_add(done, why)
        threading.Thread(target=work, daemon=False).start()
    for rid in (259, 260):
        pg.w[rid].connect('toggled', sync)
    pg.click(1, ok)
    pg.click(2, lambda *_: win.destroy())
    pg.w[258].set_activates_default(True)
    pg.w[257].set_activates_default(True)
    pg.w[261].set_activates_default(True)
    pg.w[1].set_can_default(True)
    win.connect('key-press-event', lambda w, ev: ev.keyval == Gdk.KEY_Escape and not busy[0] and (win.destroy(), True)[1])
    win.connect('delete-event', lambda *_: busy[0])
    win.connect('destroy', lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    win.realize()
    win.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)             # no minimize box
    win.show_all()
    pg.w[1].grab_default()
    pg.w[258].grab_focus()
    sync()
    return win


if __name__ == '__main__' and sys.argv[1:] == ['--child']:
    child()
