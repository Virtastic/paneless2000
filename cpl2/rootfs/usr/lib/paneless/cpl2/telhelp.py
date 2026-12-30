"""Changes of the computer-wide phone, modem and fax settings: one request to /usr/local/libexec/paneless-telephony-helper, which asks for
the administrator password every time."""
import json

from gi.repository import Gio, GLib

from cplbase import DRY, Gtk, cpl, log

HELPER = '/usr/local/libexec/paneless-telephony-helper'


def ask(jobs, parent=None, title=None):
    """True when it is done.  A closed password question says nothing and leaves everything as it was; a refusal is shown."""
    if not jobs:
        return True
    if DRY:
        log('would run', HELPER, json.dumps(jobs))
        return True
    try:
        p = Gio.Subprocess.new(['pkexec', HELPER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        cpl.message(parent, e.message, Gtk.MessageType.ERROR, title)
        return False
    loop, got = GLib.MainLoop(), []

    def done(q, res):
        try:
            err = q.communicate_utf8_finish(res)[2]
        except GLib.Error as e:
            err = e.message
        got.append((q.get_exit_status() if q.get_if_exited() else 1, err or ''))
        loop.quit()
    p.communicate_utf8_async(json.dumps({'do': 'many', 'jobs': jobs}), None, done)
    if parent is not None:
        parent.set_sensitive(False)
    loop.run()
    if parent is not None:
        parent.set_sensitive(True)
    rc, err = got[0]
    if rc in (126, 127):
        log('password question:', rc, err.strip())
    elif rc:
        cpl.message(parent, err.strip() or 'The settings could not be changed.', Gtk.MessageType.ERROR, title)
    return rc == 0
