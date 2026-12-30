#!/bin/bash
# charge drops straight to critical, six times: only the Critical Battery box may be on screen. t-critical.sh [SCALE]
cd "$(dirname "$0")"; ./cycle.sh ${1:-1} balloon tray xfpm >/dev/null; sleep 4; c() { ./run.sh in "python3 /tmp/k/ctl.py $*"; }
n() { ./run.sh x xdotool search --onlyvisible --name "$1" 2>/dev/null | wc -l; }
for i in 1 2 3 4 5 6; do c ac 0; c batt 3 2 4; sleep 2.5; ./run.sh shot ${K:-/tmp/paneless-scratch/popups}/crit$i.png; a="low $(n 'Low Battery') critical $(n 'Critical Battery')"; c ac 1; c batt 40 1 1; sleep 1.5; echo "$i: $a | charging: low $(n 'Low Battery') critical $(n 'Critical Battery')"; done
c ac 0; c batt 10 2 3; sleep 2; echo "low first: low $(n 'Low Battery')"; c batt 3 2 4; sleep 2; echo "then critical: low $(n 'Low Battery') critical $(n 'Critical Battery')"; ./run.sh stop
