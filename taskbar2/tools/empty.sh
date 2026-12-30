#!/bin/bash
# empty.sh OUTDIR [K]: Start > Programs > Startup, Start > Documents with nothing in it, Settings > Printers / Network (filled on hover)
P="$(cd "$(dirname "$0")/../.." && pwd)"; H=$P/tray/tools/h; O=$1; K=${2:-1}; mkdir -p $O; export DISPLAY=$(cat /var/tmp/paneless-tray/w/display)
open() { xdotool key Escape Escape Escape Escape; sleep .3; xdotool mousemove $((30*K)) $((587*K)) click 1; sleep .8; }
at() { xdotool mousemove $(($1*K)) $(($2*K)); sleep .15; xdotool mousemove $((($1+2)*K)) $((($2+1)*K)); sleep ${3:-.9}; }
open; at 100 358; at 230 380; $H shot $O/startup.png
open; at 100 390; $H shot $O/documents.png
open; at 100 422; $H shot $O/settings.png; at 230 442; $H shot $O/settings2.png; at 230 462; $H shot $O/settings3.png
xdotool key Escape Escape Escape Escape
