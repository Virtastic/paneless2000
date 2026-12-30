#!/bin/bash
# tour.sh LIST: "name|command|seconds" each: start, picture, kill
t=update/tests/vm/t.sh
while IFS='|' read -r n c s; do
 $t audit r "asowner '($c) >/dev/null 2>&1 &'" 5 >/dev/null </dev/null; sleep ${s:-3}; $t audit pic $n </dev/null >/dev/null
 $t audit r "asowner 'wmctrl -l | cut -c1-120'" 5 </dev/null | sed "s/^/$n: /" | tr -d '\r' | grep 0x
 $t audit r "asowner 'for i in \$(wmctrl -l | grep -v -iE \"xfce4-panel|Desktop\" | cut -d\" \" -f1); do wmctrl -ic \$i; done; sleep .7; pkill -x atril; pkill -x engrampa; pkill -x xfburn; pkill -x parole'" 5 >/dev/null </dev/null
done
