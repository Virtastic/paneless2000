#!/bin/bash
# others.sh OUTDIR [K]: menus with CSS of their own: desktop (+ Arrange Icons), Start menu, Notepad's edit menu, a console window's system menu
P="$(cd "$(dirname "$0")/../.." && pwd)"; H=$P/tray/tools/h; O=$1; K=${2:-1}; mkdir -p $O; export DISPLAY=$(cat /var/tmp/paneless-tray/w/display)
xdotool mousemove $((300*K)) $((100*K)) click 3; sleep .8; $H shot $O/desk.png; xdotool key Down Right; sleep .7; $H shot $O/desk2.png; xdotool key Escape Escape; sleep .3
xdotool mousemove $((30*K)) $((587*K)) click 1; sleep .8; $H shot $O/start.png; xdotool key Escape; sleep .3
