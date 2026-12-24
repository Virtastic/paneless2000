#!/bin/bash
# flow.sh CMD TITLE DX DY OUTPREFIX : open CMD, click "?", click at client (DX,DY), grab;
# click again (popup closes), grab; "?" then Esc, grab. Checks marco is still alive.
R="$(dirname "$0")/run.sh"; C=$1; TI=$2; DX=$3; DY=$4; O=$5
$R cmd "$C"; for i in $(seq 40); do sleep 0.25; $R x xdotool search --onlyvisible --name "$TI" >/dev/null 2>&1 && break; done; sleep 1.5
K=${SCALE:-1}   # harness scale (2 for a "start 2" session)
read X Y W H L RR T B < <($R geom "$TI")
$R shot $O-0.png
$R help "$TI"; sleep 0.6
$R x xdotool mousemove $((X+DX*K)) $((Y+DY*K)) click 1; sleep 0.8; $R shot $O-1.png
$R x xdotool mousemove $((X+DX)) $((Y+(DY+40)*K)) click 1; sleep 0.6; $R shot $O-2.png
$R help "$TI"; sleep 0.6; $R x xdotool key Escape; sleep 0.3
$R x xdotool mousemove $((X+DX*K)) $((Y+DY*K)) click 1; sleep 0.6; $R shot $O-3.png
pgrep -f "mbin/marco|bin/marco" >/dev/null && echo "marco alive" || echo "MARCO DEAD"
echo "$X $Y $W $H"
