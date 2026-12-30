#!/bin/bash
# restoreloop.sh OUTDIR K N: N times "right click the button of a minimized window, Restore"; waits after the click as given in W1 (seconds)
P="$(cd "$(dirname "$0")/../.." && pwd)"; H="$P/tray/tools/h"; O=$1; K=$2; mkdir -p $O; HH=$((600*K)); export DISPLAY=$(cat /var/tmp/paneless-tray/w/display); . "$(dirname "$0")/env.sh"
$P/tray/tools/in 'paneless-notepad' >/dev/null 2>&1 & sleep 3; W=$(xdotool search --name 'Untitled - Notepad' | tail -1); ok=0
for i in $(seq $3); do
  xdotool windowminimize $W; sleep .4; xdotool mousemove $((190*K)) $((587*K)); sleep .15; xdotool click 3; sleep ${W1:-.5}; $H shot $O/r$i.png
  xdotool mousemove $((230*K)) $(((587-128+12)*K)); sleep .15; xdotool click 1; sleep .6
  xprop -id $W WM_STATE | grep -q Normal && { ok=$((ok+1)); rm $O/r$i.png; } || echo "round $i failed"
done; echo "$ok of $3"
