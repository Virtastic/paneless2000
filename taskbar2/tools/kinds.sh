#!/bin/bash
# kinds.sh OUT.png: plain, check, radio, picture and submenu items side by side, with the work copy of the theme
. "$(dirname "$0")/env.sh"
P="$(cd "$(dirname "$0")/../.." && pwd)"; cp $P/taskbar2/work/b/theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css /var/tmp/paneless-tray/root/usr/share/themes/PANELESS/gtk-3.0/
$P/tray/tools/in 'python3 /w/kinds.py' 2>&1 | grep minimum & sleep 2.2; $P/tray/tools/h shot $1; wait
