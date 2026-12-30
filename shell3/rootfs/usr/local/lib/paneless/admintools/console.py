#!/usr/bin/python3
"""lusrmgr.msc, fsmgmt.msc, secpol.msc, gpedit.msc, faxserv.msc, ntmsmgr.msc, wmimgmt.msc, ntmsoprq.msc and certmgr.msc: a console window of its own, as in Windows 2000.

usage: console.py NAME[.msc]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import GLib  # noqa: E402

import mmc  # noqa: E402
import snap_misc  # noqa: E402



def node(module):
    return lambda: __import__(module).make_node()


CONSOLES = {'lusrmgr': ('Local Users and Groups', 'lusrmgr', snap_misc.users_node),
            'fsmgmt': ('Shared Folders', 'shares', snap_misc.shares_node),
            'secpol': ('Local Security Settings', 'secpol', node('snap_secpol')),
            'ciadv': ('Indexing Service', 'indexing', snap_misc.indexing_node),
            'gpedit': ('Group Policy', 'gpedit', node('snap_gpedit')),
            'wmimgmt': ('Windows Management Instrumentation (WMI)', 'wmi', node('snap_wmi')),
            'ntmsmgr': ('Removable Storage', 'removable', snap_misc.removable_node),
            'ntmsoprq': ('Removable Storage Operator Requests', 'ntms-request', lambda: __import__('snap_removable').requests_node()),
            'faxserv': ('Fax Service Management', 'faxserv', node('snap_fax')),
            'certmgr': ('Certificates', 'certs', node('snap_certs'))}


def main():
    name = (sys.argv[1] if len(sys.argv) > 1 else '').lower().removesuffix('.msc')
    if name not in CONSOLES:
        sys.exit(__doc__)
    title, icon, make = CONSOLES[name]
    GLib.set_prgname('paneless-' + name)
    GLib.set_application_name(title)
    mmc.run_console(mmc.MMCWindow(title, icon, [make()], show_tree=True, size=(640, 480)))


if __name__ == '__main__':
    main()
