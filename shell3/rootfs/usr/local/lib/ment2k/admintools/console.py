#!/usr/bin/python3
"""lusrmgr.msc and fsmgmt.msc: one part of Computer Management in a console window of its own, as in Windows 2000."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import GLib  # noqa: E402

import mmc  # noqa: E402
import snap_misc  # noqa: E402

CONSOLES = {'lusrmgr': ('Local Users and Groups', 'lusrmgr', snap_misc.users_node),
            'fsmgmt': ('Shared Folders', 'shares', snap_misc.shares_node)}


def main():
    name = (sys.argv[1] if len(sys.argv) > 1 else '').lower().removesuffix('.msc')
    if name not in CONSOLES:
        sys.exit(__doc__)
    title, icon, node = CONSOLES[name]
    GLib.set_prgname('ment2k-' + name)
    GLib.set_application_name(title)
    mmc.run_console(mmc.MMCWindow(title, icon, [node()], show_tree=True, size=(640, 480)))


if __name__ == '__main__':
    main()
