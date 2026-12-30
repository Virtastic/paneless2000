#!/bin/bash
# taskmenu2.sh OUTDIR [1|2]: choose items, other window states, a second window, a dialog
P="$(cd "$(dirname "$0")/../.." && pwd)"; H="$P/tray/tools/h"; O=$1; K=${2:-1}; mkdir -p $O; HH=$((600*K)); export DISPLAY=$(cat /var/tmp/paneless-tray/w/display); . "$(dirname "$0")/env.sh"
$P/tray/tools/in 'paneless-notepad' >/dev/null 2>&1 & sleep 3
W=$(xdotool search --name 'Untitled - Notepad' | tail -1)
st() { echo "$1: $(xprop -id $W WM_STATE _NET_WM_STATE 2>&1 | grep -oE 'Iconic|Normal|_NET_WM_STATE_[A-Z_]+' | tr '\n' ' ') active=$( [ "$(xdotool getactivewindow 2>/dev/null)" = "$W" ] && echo yes || echo no) $(xdotool getwindowgeometry $W 2>/dev/null | grep -o 'Position.*(' )"; }
rc() { xdotool mousemove $((${X:-190}*K)) $((HH-13*K)); sleep .15; [ -n "$MOD" ] && xdotool keydown $MOD; xdotool click 3; [ -n "$MOD" ] && xdotool keyup $MOD; sleep .5; }
item() { xdotool mousemove $(((${X:-190}+40)*K)) $((HH-13*K-128*K+$1*K)); sleep .15; xdotool click 1; sleep .7; }   # y in the menu: 12 restore 31 move 48 size 66 min 86 max 115 close
[ "$(xprop -id $W WM_STATE | grep -c Iconic)" = 1 ] || xdotool windowminimize $W; sleep .4; st start
rc; item 12; st "minimized > Restore"
rc; item 86; st "Maximize"
rc; $H shot $O/maximized.png; item 12; st "maximized > Restore"
rc; item 86; rc; item 66; st "Maximize, Minimize"; rc; item 12; st "minimized+maximized > Restore (stays maximized)"
rc; item 66; rc; item 86; st "minimized > Maximize"; rc; item 12; st "Restore"
rc; item 31; xdotool key Left Left Left Up Up Return; sleep .5; st "Move, 3x left, 2x up, Enter"
xdotool windowminimize $W; sleep .3; xdotool windowactivate $W; sleep .4
$P/tray/tools/in 'paneless-calc || paneless-calculator || gnome-calculator' >/dev/null 2>&1 & sleep 3; st "second window opened"
rc; $H shot $O/inactive.png; st "inactive, menu open"; xdotool key Escape; sleep .3
MOD=shift rc; $H shot $O/shift.png; xdotool key Escape; sleep .3
rc; xdotool mousemove $((600*K)) $((60*K)) click 1; sleep .4; $H shot $O/outside.png; st "click outside"
X=350 rc; $H shot $O/second.png; xdotool key Escape; sleep .3
rc; item 115; xdotool getwindowname $W 2>/dev/null || echo "Close: window gone"; $H shot $O/closed.png
