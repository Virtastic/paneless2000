#!/bin/bash
# vm.sh [SECONDS] < python code      runs the code in the test machine (interactive.py) and prints what it answers
D=/path/to/paneless2000/toolsreal/work/dbg
n=$(date +%s%N); cat > $D/$n.tmp; mv $D/$n.tmp $D/$n.cmd
for i in $(seq $(( ${1:-100} * 4 ))); do [ -e $D/$n.out ] && { cat $D/$n.out; exit; }; sleep 0.25; done; echo "no answer yet: $n"
