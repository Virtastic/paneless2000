# Explorer's part of the Encrypting File System: Encryption Warning (shell32 1104), "Applying Attributes..." and Error Applying Attributes (1058).
# The work is done by /usr/lib/paneless/efs.py in a process of its own: a window that is closed or crashes cannot stop it half way in a file.
import json
import os
import signal
import subprocess
import traceback

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib, Gtk
import efs
import shellns as ns

SETUP = '/usr/local/bin/paneless-efs'
STATE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'efs.json')


def _shown(path):
    return ns.win_path(Gio.File.new_for_path(path).get_uri(), full=True)


def _wait(win, proc):
    """until the program has ended; the window lives on, but takes nothing"""
    loop, code = GLib.MainLoop(), []

    def end(_pid, status):
        code.append(os.waitstatus_to_exitcode(status))
        loop.quit()
    GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid, end)
    if win:
        win.set_sensitive(False)
    loop.run()
    if win:
        win.set_sensitive(True)
    return code[0]


def ready(win):
    """True: this user has a key and it is open.  The first time his certificate and key are made (paneless-efs asks and explains)"""
    a = efs.account().get('policies', [])
    if a and efs.key_open(a[-1]):
        return True
    argv = [SETUP, 'unlock' if a else 'setup']
    w = win.get_window() if win else None
    if w is not None and hasattr(w, 'get_xid'):
        argv += ['--parent', str(w.get_xid())]
    try:
        rc = _wait(win, subprocess.Popen(argv, stdin=subprocess.DEVNULL))
    except OSError:
        rc = 1
    if rc not in (0, 3):                                    # 3: the user has given up, or he has read why it cannot be
        from fileops import msgbox, OK
        msgbox(win, 'Error Applying Attributes', 'The encryption could not be set up. The files were not changed.', 'dialog-error', (OK,))
    return rc == 0


def _always(value=None):
    """"Always encrypt only the file" """
    try:
        with open(STATE, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if value is not None:
        d['only-the-file'] = value
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE + '.new', 'w', encoding='utf-8') as f:
            json.dump(d, f)
        os.replace(STATE + '.new', STATE)
    return bool(d.get('only-the-file'))


def which(win, path):
    """a file in a folder that is not encrypted: [the file], [its folder] or [] = Cancel"""
    folder = os.path.dirname(path)
    if _always() or efs.encrypted(folder):
        return [path]
    import w2kdlg
    d = w2kdlg.dialog(win, 'shell32', '1104')
    p = d.page
    p.w[13057].set_from_icon_name('dialog-warning', Gtk.IconSize.DND)
    p.w[13057].set_pixel_size(32)
    p.check(14161, True)
    try:
        efs.refuse(folder)
    except OSError:                                        # the user's own folder, for example, cannot be encrypted as a whole
        p.check(14160, True)
        p.sensitive(14161, False)
        p.w[14161].set_tooltip_text(efs.WORDS[6010])
    p.w[14160 if p.check(14160) else 14161].grab_focus()
    d.show_all()
    ok, only, always = d.run() == Gtk.ResponseType.OK, p.check(14160), p.check(4610)
    d.destroy()
    if ok and only and always:
        _always(True)
    return [] if not ok else [path] if only else [folder]


def filled(path):
    """is something in this folder?"""
    try:
        with os.scandir(path) as it:
            return next(it, None) is not None
    except OSError:
        return False


def _failed(win, path, why):
    """-> 'ignore', 'all', 'retry', 'cancel'"""
    import w2kdlg
    d = w2kdlg.dialog(win, 'shell32', '1058')
    p = d.page
    for w in p.get_children():                             # the picture has no number of its own in the template
        if isinstance(w, Gtk.Image):
            w.set_from_icon_name('dialog-warning', Gtk.IconSize.DND)
            w.set_pixel_size(32)
    p.text(102, _shown(path))
    p.text(13168, why)
    p.w[102].set_tooltip_text(_shown(path))
    for n, a in ((5, 1), (10, 2), (4, 3)):
        p.click(n, lambda a=a: d.response(a))
    d.show_all()
    r = d.run()
    d.destroy()
    return {1: 'ignore', 2: 'all', 3: 'retry'}.get(r, 'cancel')


def apply(win, paths, on, deep):
    """True: done (what the user chose to ignore, too)"""
    from fileops import ProgressDialog
    proc = subprocess.Popen(['/usr/bin/python3', '-I', efs.__file__, 'job'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                            start_new_session=True)
    loop, st = GLib.MainLoop(), {'n': 0, 'total': 1, 'all': False, 'ok': None}
    dlg = ProgressDialog(win, 'Applying Attributes...', 'attributes')      # shell32 28958
    dlg.set_modal(True)
    dlg.l1.set_text('Applying attributes to:')

    def say(word):
        try:
            proc.stdin.write(word + '\n')
            proc.stdin.flush()
        except OSError:
            pass

    rest = [b'']

    def arrived(fd, _cond):
        """whatever has come: two lines often come together, and a buffered readline() would keep the second one to itself"""
        t = os.read(fd, 65536)
        *lines, rest[0] = (rest[0] + t).split(b'\n')
        try:
            for one in lines:
                line(json.loads(one))
        except Exception:                                  # noqa: BLE001: a window of ours failed; the program behind must not wait for its answer for ever
            traceback.print_exc()
            st['error'] = efs.WORDS[6000 if on else 6001]
            dlg.cancel.cancel()
        if not t:
            loop.quit()
        return bool(t)

    def line(m):
        if 'total' in m:
            st['total'] = max(1, m['total'])
        elif 'at' in m:
            st['n'] += 1
            dlg.l2.set_text(_shown(m['at']))
            dlg.bar.set_fraction(st['n'] / st['total'])
        elif 'ask' in m:
            if st['all'] and not dlg.cancel.is_cancelled():
                say('ignore')
                return
            up = dlg.get_visible()
            dlg.hide()
            ProgressDialog.asking += 1                             # the progress window stays away from the question
            try:
                a = 'cancel' if dlg.cancel.is_cancelled() else _failed(win, m['ask'], m['why'])
            finally:
                ProgressDialog.asking -= 1
            st['all'] = a == 'all'
            if up and a != 'cancel':
                dlg.show_all()
            say('ignore' if a == 'all' else a)
        elif 'done' in m or 'cancelled' in m:
            st['ok'] = 'done' in m
        elif 'error' in m:
            st['error'] = m['error']
    GLib.io_add_watch(proc.stdout.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, arrived)
    dlg.cancel.connect(lambda *_: proc.poll() is None and proc.send_signal(signal.SIGTERM))

    def show():
        if ProgressDialog.asking:
            return True                                            # when the question is answered
        dlg.show_all()
        gone.append(1)
        return False
    gone, later = [], GLib.timeout_add(400, show)
    say(json.dumps({'paths': paths, 'on': on, 'deep': bool(deep)}))
    if win:
        win.set_sensitive(False)
    loop.run()
    proc.wait()
    dlg.finish()
    if not gone:
        GLib.source_remove(later)
    if win:
        win.set_sensitive(True)
    if st['ok'] is None and 'error' not in st:                 # it ended without a word
        st['error'] = efs.WORDS[6000 if on else 6001]
    if 'error' in st:
        from fileops import OK, msgbox
        msgbox(win, 'Error Applying Attributes', 'An error occurred applying attributes to the file:\n\n%s\n\n%s' % (_shown(paths[0]), st['error']),
               'dialog-error', (OK,))
    return bool(st['ok'])
