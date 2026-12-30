"""Entry points.  One Gtk.Application per tool (unique on the session bus), so a second
launch just presents the existing window, like Win2K's single folder/status windows.

  paneless-nettray [--demo]              tray icons (network + Bluetooth) + BlueZ pairing agent
  paneless-ncpa                          Network and Dial-up Connections folder
  paneless-netstatus [ADAPTER]           <Connection> Status (ADAPTER = interface, e.g. wlan0)
  paneless-wireless [ADAPTER]            Connect to Wireless Network
  paneless-bluetooth [--add]             Bluetooth Devices / Add Bluetooth Device Wizard

Environment: PANELESS_NET_MOCK=1 (fake hardware), PANELESS_NET_READONLY=1 (refuse all changes).
"""
import os
import shutil
import subprocess
import sys

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gio, GLib  # noqa: E402

from . import common  # noqa: E402

TOOLS = {
    'ncpa': 'org.paneless.NetworkConnections',
    'status': 'org.paneless.NetworkStatus',
    'wireless': 'org.paneless.WirelessNetworks',
    'bluetooth': 'org.paneless.BluetoothDevices',
    'bluetooth-add': 'org.paneless.BluetoothWizard',
    'tray': 'org.paneless.NetTray',
}
BIN = {'ncpa': 'paneless-ncpa', 'status': 'paneless-netstatus', 'wireless': 'paneless-wireless',
       'bluetooth': 'paneless-bluetooth', 'bluetooth-add': 'paneless-bluetooth'}


def launch(tool, arg=None):
    """Open another tool as its own process (keeps the tray light and crash-proof)."""
    exe = BIN[tool]
    here = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), exe)
    cmd = [here if os.path.exists(here) else (shutil.which(exe) or exe)]
    if tool == 'bluetooth-add':
        cmd.append('--add')
    elif arg:
        cmd.append(arg)
    try:
        subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL)
    except OSError as e:
        common.message(None, "Windows cannot find '%s'. %s" % (cmd[0], e.strerror),
                       Gtk.MessageType.ERROR)


class ToolApp(Gtk.Application):
    def __init__(self, tool):
        super().__init__(application_id=TOOLS[tool],
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.tool = tool
        self.windows_by_key = {}
        self._net = self._bt = None

    @property
    def net(self):
        if self._net is None:
            from . import nm_backend
            self._net = nm_backend.backend()
        return self._net

    @property
    def bt(self):
        if self._bt is None:
            from . import bt_backend
            self._bt = bt_backend.backend()
        return self._bt

    def do_startup(self):
        Gtk.Application.do_startup(self)
        common.setup_css()

    def do_command_line(self, cl):
        args = cl.get_arguments()[1:]
        key = next((a for a in args if not a.startswith('-')), None)
        try:
            self.open(key, args)
        except GLib.Error as e:
            common.message(None, e.message, Gtk.MessageType.ERROR)
        return 0

    def _present(self, key, factory):
        w = self.windows_by_key.get(key)
        if w is not None and w.get_visible():
            w.present()
            return w
        w = factory()
        self.add_window(w)
        self.windows_by_key[key] = w
        w.connect('destroy', lambda *_: self.windows_by_key.pop(key, None))
        w.present()
        return w

    def open(self, key, args):
        t = self.tool
        if t == 'ncpa':
            from .folder import FolderWindow
            self._present('ncpa', lambda: FolderWindow(self.net, self, {
                'status': lambda k: launch('status', k), 'wireless': lambda k: launch('wireless', k)}))
        elif t == 'status':
            from .status import StatusWindow
            ads = self.net.adapters()
            if not key:
                a = next((a for a in ads if a.state == 'connected'), ads[0] if ads else None)
                key = a.key if a else None
            if not key:
                return common.message(None, 'There are no network connections on this computer.')
            self._present(key, lambda: StatusWindow(self.net, key, self))
        elif t == 'wireless':
            from .wireless import WirelessWindow
            w = self._present('wireless', lambda: WirelessWindow(self.net, key, self))
            w.show_network(next((a[7:] for a in args if a.startswith('--ssid=')), ''))
        elif t == 'bluetooth':
            if '--add' in args:
                return self._wizard()
            if not self.bt.adapter():
                return common.message(None, 'No Bluetooth radio was found on this computer.',
                                      Gtk.MessageType.WARNING, 'Bluetooth Devices')
            from .bluetooth import DevicesSheet
            self._present('devices', lambda: DevicesSheet(self.bt, self,
                                                          {'wizard': self._wizard}))

    def _wizard(self):
        from .bluetooth import AddDeviceWizard
        if not self.bt.adapter():
            return common.message(None, 'No Bluetooth radio was found on this computer.',
                                  Gtk.MessageType.WARNING, 'Add Bluetooth Device Wizard')
        self._present('wizard', lambda: AddDeviceWizard(self.bt, self))


def main_tool(tool):
    if tool == 'bluetooth' and '--add' in sys.argv:
        app = ToolApp('bluetooth')
        app.set_application_id(TOOLS['bluetooth-add'])
    else:
        app = ToolApp(tool)
    return app.run(sys.argv)


def main_tray():
    demo = '--demo' in sys.argv
    app = Gtk.Application(application_id=TOOLS['tray'] + ('.Demo' if demo else ''),
                          flags=Gio.ApplicationFlags.FLAGS_NONE)
    state = {}

    def activate(a):
        if state:
            return
        from . import nm_backend, bt_backend
        from .tray import NetTray, demo_host
        common.setup_css()
        bt = None
        if '--no-bluetooth' not in sys.argv:
            try:
                bt = bt_backend.backend()
            except Exception as e:      # no system bus
                print('paneless-nettray: Bluetooth unavailable:', e, file=sys.stderr)
        # the icons do not wait for each other: without NetworkManager there is still Bluetooth, and
        # NetworkManager is tried again until it is there (a slow first start, or one that failed)
        tray = state['tray'] = NetTray(None, bt, launch, demo_host() if demo else None)

        def connect():
            try:
                tray.set_net(nm_backend.backend())
                if not demo and not common.MOCK:
                    from .wlanagent import Balloons
                    state['agent'] = Balloons(common.spawn, tray.net)
            except Exception as e:
                if not state.get('told'):
                    state['told'] = print('paneless-nettray: NetworkManager unavailable, trying again:', e,
                                          file=sys.stderr) or True
                return True
            return False
        if connect():
            GLib.timeout_add_seconds(5, connect)
        a.hold()
    app.connect('activate', activate)
    return app.run([sys.argv[0]])
