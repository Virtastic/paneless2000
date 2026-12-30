#!/bin/bash
# x.sh < python : run lines in the live test machine (qa/smoke/interactive.py), print the result
D=/tmp/paneless-scratch/r11-tools/dbg; n=$(date +%s%N); cat > $D/$n.tmp; mv $D/$n.tmp $D/$n.cmd
for i in $(seq 1 ${X_WAIT:-900}); do [ -e $D/$n.out ] && { cat $D/$n.out; exit; }; sleep 0.2; done; echo TIMEOUT
