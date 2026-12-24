#!/bin/bash
# cplshot.sh NAME WAIT CMD... : launch, screenshot, close the new window
D=$(dirname "$0"); n=$1; w=$2; shift 2
before=$($D/g 'wmctrl -l | cut -d" " -f1' )
$D/app $n $w "$@" >/dev/null
after=$($D/g 'wmctrl -l | cut -d" " -f1')
for id in $after; do echo "$before" | grep -q $id || $D/g "wmctrl -l | grep $id; wmctrl -i -c $id" ; done
$D/g "kill \$(cat /tmp/app-$n.pid) 2>/dev/null" >/dev/null
