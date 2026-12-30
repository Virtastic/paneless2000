#!/usr/bin/env python3
"""Source edits behind dlgbuttons/patches (run in a copy of the project tree by mkpatches.sh)."""
import sys, os
os.chdir(sys.argv[1])

def sub(p, old, new):
    s = open(p).read()
    assert s.count(old) == 1, (p, old)
    open(p, 'w').write(s.replace(old, new))

C = "# Win2K: dialog caption has only Close (MWM functions; marco then drops _ and [])\n"
FN = 'lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))\n'

sub('branding/rootfs/usr/local/bin/winver',
    "    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n",
    "    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n    " + C + '    win.connect("realize", ' + FN)
sub('branding/rootfs/usr/local/bin/paneless-drive-properties',
    "    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n",
    "    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n    " + C + '    win.connect("realize", ' + FN)
sub('startmenu/rootfs/usr/local/bin/paneless-startmenu',
    "        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n        self.set_skip_taskbar_hint(False)\n        self.set_icon_name(\"system-run\")\n",
    "        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n        " + C + '        self.connect("realize", ' + FN +
    "        self.set_skip_taskbar_hint(False)\n        self.set_icon_name(\"system-run\")\n")
sub('everyday/rootfs/usr/local/bin/paneless-welcome',
    "        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n        self.set_wmclass(",
    "        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n        " + C + '        self.connect("realize", ' + FN +
    "        self.set_wmclass(")
sub('explorer/rootfs/usr/lib/paneless-explorer/props.py',
    "        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n        self.set_default_size(363, -1)\n",
    "        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)\n        " + C + "        self.connect('realize', " + FN +
    "        self.set_default_size(363, -1)\n")
