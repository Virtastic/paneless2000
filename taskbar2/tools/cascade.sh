#!/bin/bash
# cascade.sh OUTDIR [K]: the Start menu, Programs, Accessories, Documents (empty), Settings > Printers / Network
P="$(cd "$(dirname "$0")/../.." && pwd)"; H=$P/tray/tools/h; O=$1; K=${2:-1}; mkdir -p $O; export DISPLAY=$(cat /var/tmp/paneless-tray/w/display); k() { for i; do xdotool key $i; sleep ${PAUSE:-.25}; done; }
open() { xdotool key Escape Escape Escape Escape; sleep .3; xdotool mousemove $((30*K)) $((587*K)) click 1; sleep .8; xdotool mousemove $((700*K)) $((40*K)); sleep .3; }
open; $H shot $O/main.png
for i in p d s; do open; k $i; sleep .7; $H shot $O/$i.png; done
open; k s n; sleep 1; $H shot $O/network.png; open; k s p; sleep 1; $H shot $O/printers.png
xdotool key Escape Escape Escape Escape
