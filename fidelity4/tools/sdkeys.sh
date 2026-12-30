#!/bin/bash
# sdkeys.sh SCRIPT MODE "keys..." -> printed choice + exit code (harness f4)
P=/path/to/paneless2000
export NAME=f4; H=$P/helpbtn/tools/run.sh; T=/tmp/paneless-scratch/hb-f4; K=$(cat $T/scale)
SCRIPT=$1; MODE=$2; KEYS=$3; TITLE=${4:-Shut Down Windows}
rm -f $T/k.out
$H cmd "GTK3_MODULES=/usr/local/lib/paneless/combos/libpaneless-combos.so python3 $SCRIPT $MODE > /tmp/t/k.out 2>/dev/null; echo exit=\$? >> /tmp/t/k.out"; sleep 2.5
id=$($H x xdotool search --name "$TITLE" | tail -1)
eval $($H x xdotool getwindowgeometry --shell $id)
$H x xdotool mousemove $((X+5*K)) $((Y+HEIGHT-4*K)) click 1; sleep 0.3
for k in $KEYS; do $H x xdotool key $k; sleep 0.4; done
sleep 1; echo "[$KEYS] -> $(tr '\n' ' ' < $T/k.out 2>/dev/null)"
$H x xdotool search --name "$TITLE" windowclose 2>/dev/null; true
