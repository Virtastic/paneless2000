import gi, sys
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib
GLib.set_prgname(sys.argv[1] if len(sys.argv)>1 else 'nm-applet')
si = Gtk.StatusIcon(); si.set_name(sys.argv[1] if len(sys.argv)>1 else 'nm-applet'); si.set_from_icon_name('network-idle'); si.set_title(sys.argv[1] if len(sys.argv)>1 else 'nm-applet')
Gtk.main()
