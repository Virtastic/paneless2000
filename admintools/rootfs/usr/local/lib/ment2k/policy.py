#!/usr/bin/python3 -I
"""Group Policy of this computer (gpedit.msc): what an administrator has switched off for everybody.

The settings are in /etc/ment2k/policies.json, under the names Windows 2000 gives them in the registry
({"NoRun": 1}); only ment2k-admintools-helper writes it, with the password. Every program reads its own ones here.

  policy.py NAME [TITLE]    for scripts: exit code 0, or the message Windows shows and exit code 1
"""
import json
import os
import sys

FILE = '/etc/ment2k/policies.json'
TEXT = {'DisableTaskMgr': ('Task Manager', 'Task Manager has been disabled by your administrator.'),
        'DisableRegistryTools': ('Registry Editor', 'Registry editing has been disabled by your administrator.'),
        'DisableCMD': ('Command Prompt', 'The command prompt has been disabled by your administrator.'),
        'RestrictAuthorMode': ('Microsoft Management Console', 'Current policies prevent the Microsoft Management Console from opening in '
                               'author mode. Contact your administrator for details.')}
GENERAL = ('Restrictions', 'This operation has been cancelled due to restrictions in effect on this computer. Please contact your '
           'system administrator.')


def value(name):
    """1 (or 2) = enabled, 0 = disabled, None = not configured"""
    try:
        with open(FILE, encoding='utf-8') as f:
            v = json.load(f).get(name)
    except (OSError, ValueError, AttributeError):
        return None
    return v if isinstance(v, int) else None


def on(name):
    return bool(value(name))


def stamp():
    try:
        return os.stat(FILE).st_mtime_ns
    except OSError:
        return 0


def refuse(name='', parent=None):
    """the message; needs GTK"""
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
    title, text = TEXT.get(name, GENERAL)
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK, text=text, title=title)
    d.run()
    d.destroy()


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if on(sys.argv[1]):
        refuse(sys.argv[1])
        sys.exit(1)
