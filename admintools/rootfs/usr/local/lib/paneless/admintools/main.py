#!/usr/bin/python3
"""Entry point of the PANELESS Administrative Tools.

usage: main.py compmgmt|devmgmt|diskmgmt|services|eventvwr|regedit|regedt32|msinfo32|perfmon|
               dxdiag|sigverif|drwtsn32 [args]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

sys.path.append('/usr/local/lib/paneless')
import policy  # noqa: E402

TOOLS = {
    'compmgmt': ('snap_compmgmt', 'Computer Management'),
    'devmgmt': ('snap_devmgr', 'Device Manager'),
    'diskmgmt': ('snap_disk', 'Disk Management'),
    'services': ('snap_services', 'Services'),
    'eventvwr': ('snap_events', 'Event Viewer'),
    'regedit': ('regedit', 'Registry Editor'),
    'regedt32': ('regedt32', 'Registry Editor'),
    'msinfo32': ('snap_sysinfo', 'System Information'),
    'perfmon': ('snap_perf', 'Performance'),
    'dxdiag': ('dxdiag', 'DirectX Diagnostic Tool'),
    'sigverif': ('sigverif', 'File Signature Verification'),
    'drwtsn32': ('drwtsn32', 'Dr. Watson for Windows 2000'),
}
ALIASES = {'compmgmt.msc': 'compmgmt', 'devmgmt.msc': 'devmgmt', 'diskmgmt.msc': 'diskmgmt',
           'services.msc': 'services', 'eventvwr.msc': 'eventvwr',
           'msinfo32.exe': 'msinfo32', 'winmsd': 'msinfo32'}


def autotest():
    """Test hook: PANELESS_ADMIN_AUTOTEST=<python file> is run inside the GTK main loop."""
    path = os.environ.get('PANELESS_ADMIN_AUTOTEST')
    if not path:
        return
    shot = os.environ.get('PANELESS_ADMIN_SHOT', '/tmp/paneless-admin-shot.png')

    def finish(delay=700):
        """Dump the geometry of the visible windows (for the test frame painter) and
        tell the harness to take the screenshot."""
        import json

        def go():
            wins = []
            for w in Gtk.Window.list_toplevels():
                if w.get_visible() and w.get_mapped() and w.get_title() \
                        and w.get_window_type() == Gtk.WindowType.TOPLEVEL \
                        and w.get_window() is not None:
                    x, y = w.get_window().get_origin()[1:]
                    a = w.get_allocation()
                    wins.append({'title': w.get_title(), 'x': x, 'y': y, 'w': a.width,
                                 'h': a.height, 'dialog': w.get_transient_for() is not None,
                                 'icon': getattr(w, 'icon_name', ''),
                                 'buttons': getattr(w, 'title_buttons', '')})
            wins.sort(key=lambda d: d['dialog'])
            with open(shot + '.json', 'w') as f:
                json.dump(wins, f)
            open(shot + '.done', 'w').close()
            return False
        GLib.timeout_add(delay, go)

    def run():
        code = open(path).read()
        exec(compile(code, path, 'exec'), {'Gtk': Gtk, 'GLib': GLib, 'finish': finish,
                                           'os': os})
        return False
    GLib.timeout_add(int(os.environ.get('PANELESS_ADMIN_AUTOTEST_DELAY', '1500')), run)


def main():
    tool = os.path.basename(sys.argv[0])
    args = sys.argv[1:]
    if tool in ('main.py', 'python3') or tool not in TOOLS and tool not in ALIASES:
        tool = args.pop(0) if args else 'compmgmt'
    tool = ALIASES.get(tool, tool)
    if tool not in TOOLS:
        sys.exit(__doc__)
    GLib.set_prgname('paneless-' + tool)
    GLib.set_application_name(TOOLS[tool][1])
    if tool in ('regedit', 'regedt32') and policy.on('DisableRegistryTools'):
        policy.refuse('DisableRegistryTools')
        sys.exit(1)
    mod = __import__(TOOLS[tool][0])
    autotest()
    mod.main(*args) if args else mod.main()


if __name__ == '__main__':
    main()
