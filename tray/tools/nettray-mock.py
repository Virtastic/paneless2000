#!/usr/bin/python3
"""paneless-nettray with fake adapters read from /w/hw.json, re-read when it changes:
{"lan": "connected"|"unplugged"|"disabled"|"connecting"|null, "lan2": same, "wifi": 0-100 | "off" | "disabled" | null,
 "bt": "paired"|"on"|"off"|null, "traffic": true, "nm": false (NetworkManager not there yet)}"""
import json, os, sys, time
sys.path.insert(0, '/usr/lib/paneless/network')
from gi.repository import Gio, GLib
from panelessnet import app, bt_backend, nm_backend
HW = '/w/hw.json'
def hw():
    try: return json.load(open(HW))
    except (OSError, ValueError): return {}
class Net(nm_backend.MockBackend):
    def __init__(self):
        if hw().get('nm') is False: raise RuntimeError('NetworkManager is not running (mock)')
        super().__init__(); self.n = [225068, 217996]
        self.mon = Gio.File.new_for_path(HW).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.mon.connect('changed', lambda *_: self._changed())
    def adapters(self):
        h, res = hw(), []
        for k, dev in (('lan', 'enp0s3'), ('lan2', 'enx00e04c680001')):
            if h.get(k): res.append(nm_backend.Adapter(key=dev, iface=dev, kind='ethernet', product='LAN', state=h[k], speed_kbit=100000 if h[k] == 'connected' else 0))
        w = h.get('wifi')
        if w is not None:
            on = not isinstance(w, str)
            res.append(nm_backend.Adapter(key='wlan0', iface='wlan0', kind='wifi', product='Intel Wireless 7265', state='connected' if on else 'disabled' if w == 'disabled' else 'disconnected',
                                          ssid='HomeNet' if on else '', strength=w if on else None, speed_kbit=54000 if on else 0))
        nm_backend.win2k_names(res); return res
    def packets(self, a):
        if hw().get('traffic'): self.n = [self.n[0] + 3, self.n[1] + 5]
        return tuple(self.n)
class BT(bt_backend.MockBT):
    def __init__(self):
        super().__init__()
        self.mon = Gio.File.new_for_path(HW).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.mon.connect('changed', lambda *_: self._changed())
    def adapter(self):
        a = super().adapter(); b = hw().get('bt')
        return dict(a, powered=b != 'off') if a and b else None
    def devices(self, p=None): return super().devices(p) if hw().get('bt') == 'paired' else []
nm_backend.backend, bt_backend.backend = Net, BT
sys.argv = ['paneless-nettray'] + sys.argv[1:]; GLib.set_prgname('paneless-nettray')
sys.exit(app.main_tray())
