#!/bin/bash
# paint.sh OUT.png: the test menu (Paint's File menu as a GtkMenu) with the work copy of the theme
. "$(dirname "$0")/env.sh"
P="$(cd "$(dirname "$0")/../.." && pwd)"; cp $P/taskbar2/work/b/theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css /var/tmp/paneless-tray/root/usr/share/themes/PANELESS/gtk-3.0/
$P/tray/tools/h x xdotool mousemove 700 300; $P/tray/tools/in 'python3 /w/paint.py' >/dev/null 2>&1 & sleep 2.5; $P/tray/tools/h shot $1; wait
