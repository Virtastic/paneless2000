import sys; sys.path.insert(0,'/usr/lib/paneless-explorer'); sys.path.insert(0,'/usr/lib/paneless')
import gi; gi.require_version('Gtk','3.0')
from gi.repository import Gio
import fileops
try: Gio.File.new_for_path('/opt/big.bin').copy(Gio.File.new_for_path('/var/tmp/bobbig'),0,None,None)
except Exception as e: print(repr(str(e))); print(fileops._win_reason(e))
