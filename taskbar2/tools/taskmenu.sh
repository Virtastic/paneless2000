#!/bin/bash
# taskmenu.sh OUTDIR [1|2]: right click on the taskbar button of a normal, maximized, minimized, inactive and dialog-like window
P="$(cd "$(dirname "$0")/../.." && pwd)"; H="$P/tray/tools/h"; O=$1; K=${2:-1}; mkdir -p $O; HH=$((600*K)); D=$(cat /var/tmp/paneless-tray/w/display); export DISPLAY=$D
. "$(dirname "$0")/env.sh"; win() { xdotool search --onlyvisible --name "$1" | head -1; }
st() { xprop -id $W WM_STATE _NET_WM_STATE | tr '\n' ' '; echo; }
rc() { xdotool mousemove $((X*K)) $((HH-13*K)); sleep .15; xdotool click 3; sleep .6; $H shot $O/$1.png; xdotool key Escape; sleep .3; }
$P/tray/tools/in 'paneless-notepad' >/dev/null 2>&1 & sleep 3; W=$(xdotool search --name 'Untitled - Notepad' | tail -1); X=${X:-190}
echo "normal: $(st)"; rc normal
xdotool windowminimize $W; sleep .5; echo "minimized: $(st)"; rc minimized
echo "after menu: $(st)"
