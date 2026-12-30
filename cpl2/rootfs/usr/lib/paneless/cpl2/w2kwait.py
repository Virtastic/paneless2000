"""A window that waits for something: for the password box and a root helper, or for work in a thread."""
import contextlib
import json

from cplbase import DRY, Gdk, GLib, log
from gi.repository import Gio


@contextlib.contextmanager
def waiting(win, pointer=None):
    """The window takes nothing until the work is done.  Its contents are greyed, not the window: GTK takes the keyboard and the mouse away from a modal window
    that is greyed itself and never gives them back."""
    was, box, gw = win.get_focus(), win.get_child(), win.get_window()
    shut = win.connect('delete-event', lambda *_: True)
    keys = win.connect('key-press-event', lambda *_: True)
    if pointer and gw:
        gw.set_cursor(Gdk.Cursor.new_from_name(gw.get_display(), pointer))
    box.set_sensitive(False)
    try:
        yield
    finally:
        box.set_sensitive(True)
        win.disconnect(shut)
        win.disconnect(keys)
        if was is not None and was.get_sensitive() and was.get_mapped():
            was.grab_focus()
        if pointer and win.get_window():
            win.get_window().set_cursor(None)


def ask(win, helper, job, pointer=None):
    """(exit code, error text) of a root helper that takes one JSON object; 126 and 127: the question was closed, say nothing"""
    if DRY:
        log('would run', helper, json.dumps(job))
        return 0, ''
    try:
        p = Gio.Subprocess.new(['pkexec', helper], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        return 1, e.message
    loop, got = GLib.MainLoop(), []

    def done(q, res):
        try:
            err = q.communicate_utf8_finish(res)[2]
        except GLib.Error as e:
            err = e.message
        got.append((q.get_exit_status() if q.get_if_exited() else 1, (err or '').strip()))
        loop.quit()
    p.communicate_utf8_async(json.dumps(job), None, done)
    with waiting(win, pointer):
        loop.run()
    return got[0]
