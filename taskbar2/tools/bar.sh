#!/bin/bash
# bar.sh OUT.png [K]: the taskbar menu with its Toolbars submenu open
P="$(cd "$(dirname "$0")/../.." && pwd)"; H=$P/tray/tools/h; K=${2:-1}; HH=$((600*K))
$H x xdotool key Escape; $H x xdotool key Escape; $H x xdotool mousemove $((20*K)) $((HH-13*K)) click 3; sleep .5; $H x xdotool key Down; $H x xdotool key Right; sleep .6; $H shot $1
