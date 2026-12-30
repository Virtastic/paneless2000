#!/bin/bash
# the Unplug or Eject Hardware icon and what it opens, then the on-screen keyboard: t-hotplug.sh SCALE OUTDIR
cd "$(dirname "$0")"; sc=$1 O=$2; k() { ./run.sh x xdotool "$@"; }; ./cycle.sh $sc balloon tray >/dev/null
./run.sh in 'python3 /tmp/k/ctl.py add usb 1'; sleep 2; ./run.sh shot $O/usb.png; read -r X Y < <(./iconpos.sh $sc $O/usb.png)
k mousemove $X $Y; sleep 1.2; ./run.sh shot $O/hp-tip.png; k click 1; sleep 1; ./run.sh shot $O/hp-left.png; k key Escape; sleep .5
k click --repeat 2 --delay 90 1; sleep 2; ./run.sh shot $O/hp-main.png; k key Escape; sleep .3; k key Escape; sleep .5
./run.sh bg 'exec onboard' >/dev/null; sleep 6; ./run.sh shot $O/onboard.png; cat "$(ls -t ${K:-/tmp/paneless-scratch/popups}/run-pop/c/*.out | head -4 | tail -1)" | head -5; ./run.sh stop
