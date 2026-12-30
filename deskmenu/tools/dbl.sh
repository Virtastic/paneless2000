#!/bin/bash
# dbl NAME X Y : double-click a desktop icon, report new windows, close them
cd "$(dirname "$0")/.."; R=tools/run.sh; O=${O:-/tmp/paneless-scratch/dmact}; mkdir -p $O
before=$($R x xdotool search --onlyvisible --name . 2>/dev/null | sort)
$R x xdotool mousemove $2 $3 click --repeat 2 --delay 80 1; sleep ${WAIT:-4}
$R shot $O/$1.png
after=$($R x xdotool search --onlyvisible --name . 2>/dev/null | sort)
new=$(comm -13 <(echo "$before") <(echo "$after"))
[ -z "$new" ] && echo "$1: NO new window"
for w in $new; do echo "$1: new window: $($R x xdotool getwindowname $w)"; done
[ -n "$KEEP" ] || for w in $new; do $R x xdotool windowclose $w 2>/dev/null; done
$R x xdotool mousemove 900 700 click 1; sleep 0.3
