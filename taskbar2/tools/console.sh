#!/bin/bash
# console.sh OUT.png [K]: the Command Prompt's own system menu with Edit open
P="$(cd "$(dirname "$0")/../.." && pwd)"; . "$(dirname "$0")/env.sh"; export DISPLAY=$(cat /var/tmp/paneless-tray/w/display); K=${2:-1}
$P/tray/tools/in "paneless-console" >/dev/null 2>&1 & sleep 4; W=$(xdotool search --onlyvisible --name "Command Prompt|cmd" | tail -1); eval $(xdotool getwindowgeometry --shell $W); echo $X $Y
xdotool mousemove $((X+12*K)) $((Y+12*K)) click 1; sleep .7; xdotool key e; sleep .6; $P/tray/tools/h shot $1; xdotool key Escape Escape Escape; xdotool windowclose $W
