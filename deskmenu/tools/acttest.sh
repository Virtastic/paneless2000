#!/bin/bash
# act NAME X Y KEYS... : right-click (X,Y), press the mnemonic keys, wait, screenshot, close new windows
cd "$(dirname "$0")/.."; R=tools/run.sh; O=${O:-/tmp/paneless-scratch/dmact}; mkdir -p $O
n=$1 x=$2 y=$3; shift 3
before=$($R x xdotool search --onlyvisible --name . 2>/dev/null | sort)
$R x xdotool mousemove $x $y click 3; sleep 0.8
for k in "$@"; do $R x xdotool key $k; sleep 0.5; done
sleep ${WAIT:-4}
$R shot $O/$n.png
after=$($R x xdotool search --onlyvisible --name . 2>/dev/null | sort)
for w in $(comm -13 <(echo "$before") <(echo "$after")); do echo "$n: new window: $($R x xdotool getwindowname $w)"; done
[ -n "$KEEP" ] || for w in $(comm -13 <(echo "$before") <(echo "$after")); do $R x xdotool windowclose $w 2>/dev/null || $R x xdotool windowkill $w; done
[ -n "$KEEP" ] || { $R x xdotool key Escape; sleep 0.3; }
