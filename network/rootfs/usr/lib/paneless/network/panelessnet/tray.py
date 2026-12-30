"""paneless-nettray: Win2K network connection icons + Bluetooth icon in the notification area.

XEmbed tray icons (Gtk.StatusIcon), which the xfce4-panel systray plugin hosts.
One icon per network adapter like Win2K, unless "Show icon in taskbar when connected" is switched
off in its Properties (trayconf.py). A disabled connection has no icon (KB 240395). Bluetooth, which
Windows 2000 did not have, shows an icon only once a device is paired.
two monitors whose screens light up on send/receive (netshell 190-193, polled every
500 ms like Win2K while there is traffic), the red-X icon (netshell 195) when the cable is
unplugged / not connected, no balloons, netshell.dll's tooltips (speed, packets).  Double-click = Status, right-click
= menu.  Battery: after 3 s without a packet the counters are read once a second, and not
at all while nothing is connected; connection changes arrive as NetworkManager signals.
"""
import sys
import time

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib  # noqa: E402

from . import common  # noqa: E402
from .common import popup_menu  # noqa: E402

sys.path.append('/usr/local/lib/paneless/tray')
import trayconf  # noqa: E402

import warnings  # noqa: E402
warnings.filterwarnings('ignore', category=DeprecationWarning)   # Gtk.StatusIcon is deprecated


def signal_words(p):
    if p is None:
        return ''
    return ('Excellent' if p > 80 else 'Very Good' if p > 60 else 'Good' if p > 40
            else 'Low' if p > 20 else 'Very Low')


class TrayItem:
    """Either a real Gtk.StatusIcon or (demo) an image inside a fake taskbar."""

    def __init__(self, host, title, tip, on_double, on_menu):
        self.on_double, self.on_menu = on_double, on_menu
        self.icon_name = None
        if host is None:
            self.si = trayconf.status_icon(title)
            self.si.connect('button-press-event', self._press)
            self.widget = None
        else:
            self.si = None
            self.img = Gtk.Image()
            self.widget = Gtk.EventBox()
            self.widget.add(self.img)
            self.widget.connect('button-press-event', self._press)
            host.pack_start(self.widget, False, False, 1)
            self.widget.show_all()
        # the text is made when the pointer rests on the icon: the packet counts are those of now
        w = self.si or self.widget
        w.set_has_tooltip(True)
        w.connect('query-tooltip', lambda _w, _x, _y, _k, tt: tt.set_text(tip()) or True)

    def set(self, icon_name):
        if icon_name != self.icon_name:
            self.icon_name = icon_name
            if self.si:
                self.si.set_from_icon_name(icon_name)
            else:
                self.img.set_from_icon_name(icon_name, Gtk.IconSize.MENU)
                self.img.set_pixel_size(16)

    def destroy(self):
        if self.si:
            self.si.set_visible(False)
            self.si = None
        elif self.widget:
            self.widget.destroy()

    def _press(self, w, ev):
        if ev.button == 1 and ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.on_double()
        elif ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            m = self.on_menu()
            m.connect('selection-done', lambda *_: GLib.timeout_add(500, m.destroy))
            m.popup_at_pointer(ev)
        return True


class NetTray:
    BUSY_MS, CALM_TICKS = 500, 6      # 6 x 500 ms without traffic -> one wakeup a second

    def __init__(self, net, bt, launch, host=None):
        self.net, self.bt, self.launch, self.host = net, bt, launch, host
        self.items = {}            # adapter key -> TrayItem
        self.prev = {}             # adapter key -> (tx, rx)
        self.adapters = []
        self.bt_item = None
        self.timer = self.rate = None
        self.calm = 0
        self.pending = {}
        # a Wi-Fi scan reports every access point on its own: one refresh per burst
        self.conf = trayconf.watch(lambda: self.soon(self.rebuild))
        if net is not None:
            self.set_net(net)
        if bt is not None:
            from .bluetooth import AgentUI
            bt.subscribe(lambda: self.soon(self.update_bt))
            bt.register_agent(AgentUI(), default=True)
            self.update_bt()

    def set_net(self, net):
        self.net = net
        net.subscribe(lambda: self.soon(self.rebuild))
        self.rebuild()

    def soon(self, fn):
        def run():
            self.pending.pop(fn, None)
            fn()
            return False
        if fn not in self.pending:
            self.pending[fn] = GLib.timeout_add(150, run)

    def pace(self, rate):
        """rate: 'busy' (500 ms), 'calm' (1 s, shared with other whole-second timers) or None (stopped)"""
        if rate == self.rate:
            return
        if self.timer:
            GLib.source_remove(self.timer)
        self.rate = rate
        self.timer = (GLib.timeout_add(self.BUSY_MS, self.tick) if rate == 'busy' else
                      GLib.timeout_add_seconds(1, self.tick) if rate == 'calm' else None)

    # ---------------------------------------------------------------- network
    def visible_adapters(self):
        return [a for a in self.adapters if a.product == 'incoming' or a.state != 'disabled' and trayconf.get('net.' + a.key)]

    @staticmethod
    def title(a, adapters):
        """The Windows name before any renaming: the panel keeps the icon's place under it."""
        same = [x.key for x in adapters if x.kind == a.kind]
        n = same.index(a.key) + 1
        return ({'wifi': 'Wireless Network Connection', 'dial': 'Dial-up Connection'}.get(a.kind, 'Local Area Connection') +
                (' %d' % n if n > 1 else ''))

    def rebuild(self):
        if self.net is None:
            return False
        self.adapters = self.net.adapters() + [a for a in self.net.dialups() if a.state == 'connected']
        shown = self.visible_adapters()
        want = {a.key for a in shown}
        for k in list(self.items):
            if k not in want:
                self.items.pop(k).destroy()
        for a in shown:
            if a.key not in self.items:
                self.items[a.key] = TrayItem(
                    self.host, self.title(a, self.adapters), lambda k=a.key: self.tooltip(self.find(k)),
                    lambda k=a.key: self.double(k), lambda k=a.key: self.menu(k))
        self.tick(force=True)
        return False

    def tooltip(self, a):
        """netshell.dll strings 2201-2206; the network's name and signal are what later Windows added for Wi-Fi"""
        if a is None:
            return ''
        if a.state == 'connecting':
            return '%s\nConnecting...' % a.name
        if a.state != 'connected':
            return '%s\n%s' % (a.name, 'Not connected' if a.kind == 'wifi' else 'Network cable unplugged')
        lines = [a.name + (' (%s)' % a.ssid if a.kind == 'wifi' and a.ssid else '')]
        if a.speed_kbit:
            lines.append('Speed: %s' % common.fmt_speed_kbit(a.speed_kbit))
        if a.kind == 'wifi' and a.strength is not None:
            lines.append('Signal Strength: %s' % signal_words(a.strength))
        tx, rx = self.net.packets(a)
        what = 'bytes' if a.kind == 'dial' else 'packets'
        return '\n'.join(lines + ['Sent: %s %s' % (common.fmt_int(tx), what), 'Received: %s %s' % (common.fmt_int(rx), what)])

    def tick(self, force=False):
        connected = traffic = False
        for a in self.visible_adapters():
            it = self.items.get(a.key)
            if not it:
                continue
            if a.state == 'connected':
                tx, rx = self.net.packets(a)
                p = self.prev.get(a.key)
                self.prev[a.key] = (tx, rx)
                connected = True
                st, sr = (tx > p[0], rx > p[1]) if p else (False, False)
                traffic = traffic or st or sr
                name = ('paneless-net-txrx' if st and sr else 'paneless-net-tx' if st else
                        'paneless-net-rx' if sr else 'paneless-net-idle')
            elif a.state == 'connecting':
                name = 'paneless-net-idle'
            else:
                name = 'paneless-net-offline'
            it.set(name)
        self.calm = 0 if traffic or force else self.calm + 1
        self.pace(None if not connected else 'busy' if self.calm < self.CALM_TICKS else 'calm')
        return True

    def find(self, key):
        return next((a for a in self.adapters if a.key == key), None)

    def double(self, key):
        a = self.find(key)
        if not a:
            return
        if a.kind == 'wifi' and a.state in ('disconnected',):
            return self.launch('wireless', key)
        self.launch('status', key)

    def menu(self, key):
        from .status import hang_up, toggle_enabled
        a = self.find(key)
        if a is None:
            return popup_menu([('_Open Network and Dial-up Connections', lambda: self.launch('ncpa'), True, False)])
        # netshell.dll menu 15101, 15100 for a dialled one; the wireless line is what Windows gained with Wi-Fi
        items = [('_Disconnect', lambda: hang_up(self.net, a), True, False) if a.kind == 'dial' else
                 ('_Disable', lambda: toggle_enabled(self.net, a), True, False),
                 ('_Status', lambda: self.launch('status', key), True, True)]
        if a.kind == 'wifi':
            items.append(('Connect to _Wireless Network...', lambda: self.launch('wireless', key), True, False))
        items += [None, ('_Open Network and Dial-up Connections', lambda: self.launch('ncpa'), True, False)]
        return popup_menu(items)

    # ---------------------------------------------------------------- bluetooth
    def update_bt(self):
        ad = self.bt.adapter()
        if not ad or not any(d.paired or d.connected for d in self.bt.devices(ad['path'])):
            if self.bt_item:
                self.bt_item.destroy()
                self.bt_item = None
            return False
        if not self.bt_item:
            self.bt_item = TrayItem(self.host, 'Bluetooth Devices', self.bt_tip,
                                    lambda: self.launch('bluetooth'), self.bt_menu)
        self.bt_item.set('paneless-bluetooth-tray' if ad['powered'] else 'paneless-bluetooth-tray-off')
        return False

    def bt_tip(self):
        ad = self.bt.adapter()
        if not ad or not ad['powered']:
            return 'Bluetooth Devices\nThe radio is off'
        on = [d.name for d in self.bt.devices(ad['path']) if d.connected]
        return '\n'.join(['Bluetooth Devices'] + ['Connected: %s' % n for n in on])

    def bt_menu(self):
        ad = self.bt.adapter() or {'powered': False}

        def toggle():
            if common.readonly_refused():
                return
            self.bt.set_powered(not ad['powered'], lambda ok, msg: ok or common.message(
                None, 'The Bluetooth radio could not be turned %s.\n\n%s' %
                ('on' if not ad['powered'] else 'off', msg), Gtk.MessageType.ERROR, 'Bluetooth'))
        return popup_menu([('_Show Bluetooth Devices', lambda: self.launch('bluetooth'), True, True),
                           ('_Add a Device...', lambda: self.launch('bluetooth-add'), ad['powered'], False),
                           None,
                           ('Turn Adapter O_ff' if ad['powered'] else 'Turn Adapter O_n', toggle, True, False)])


def demo_host():
    """A strip that looks like the Win2K taskbar's notification area (for tests/screenshots)."""
    common.setup_css()
    w = Gtk.Window(title='paneless-nettray demo')
    w.set_decorated(False)
    w.set_type_hint(Gdk.WindowTypeHint.DOCK)
    bar = Gtk.Box()
    bar.set_border_width(2)
    tray = Gtk.Box(spacing=0)
    tray.set_border_width(2)
    frame = Gtk.Box(spacing=4)
    frame.get_style_context().add_class('paneless-statusbar')
    frame.pack_start(tray, False, False, 2)
    clock = Gtk.Label(label=time.strftime('%I:%M %p').lstrip('0'))
    frame.pack_start(clock, False, False, 6)
    bar.pack_end(frame, False, False, 0)
    w.add(bar)
    w.show_all()
    scr = w.get_screen()
    w.set_size_request(scr.get_width(), 28)
    w.move(0, scr.get_height() - 28)
    return tray
