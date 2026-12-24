#!/usr/bin/python3
"""The window nm-applet opens when a Wi-Fi network lacks or rejects its key: the real libnma dialog, for a connection made up here
(mock_nm.py must run: it needs a Wi-Fi card). nm-applet itself cannot be asked in the harness: libnm talks only to a NetworkManager run by root."""
import ctypes, gi
from gi.repository import GLib
GLib.set_prgname('nm-applet')                    # before GTK starts: the message box module looks at the name
gi.require_version('Gtk', '3.0'); gi.require_version('NM', '1.0')
from gi.repository import Gtk, NM
s = NM.SettingConnection.new(); s.set_property('id', 'linksys'); s.set_property('uuid', NM.utils_uuid_generate()); s.set_property('type', '802-11-wireless')
w = NM.SettingWireless.new(); w.set_property('ssid', GLib.Bytes.new(b'linksys'))
k = NM.SettingWirelessSecurity.new(); k.set_property('key-mgmt', 'wpa-psk')
c = NM.SimpleConnection.new()
for x in (s, w, k): c.add_setting(x)
cl = NM.Client.new(None)
l = ctypes.CDLL('libnma.so.0'); f = l.nma_wifi_dialog_new_for_secrets
f.restype = ctypes.c_void_p; f.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p]
d = f(hash(cl), hash(c), b'802-11-wireless-security', None)
g = ctypes.CDLL('libgtk-3.so.0'); g.gtk_window_present.argtypes = [ctypes.c_void_p]; g.gtk_widget_show.argtypes = [ctypes.c_void_p]
g.gtk_widget_show(d); g.gtk_window_present(d)
Gtk.main()
