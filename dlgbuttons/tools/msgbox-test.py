#!/usr/bin/env python3
# A plain GtkMessageDialog (what apps and scripts produce), for the message-box caption test.
import gi; gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
d = Gtk.MessageDialog(message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK, text='Test message box.')
d.set_title('Windows'); d.run()
