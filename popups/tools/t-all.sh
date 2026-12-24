#!/bin/bash
# every box that appears by itself, one picture each: t-all.sh SCALE OUTDIR   (RES=2400x1600 for scale 2)
cd "$(dirname "$0")"; sc=$1; o=$2; mkdir -p "$o"; c() { ./run.sh in "python3 /tmp/k/ctl.py $*"; }; s() { sleep ${2:-1.5}; ./run.sh shot "$o/$1.png"; }
esc() { ./run.sh x xdotool key Escape; sleep .5; }
export XCURSOR_SIZE=$((24*sc)); ./cycle.sh $sc balloon tray xfpm >/dev/null
c ac 0; c batt 10 2 3; s low 2; c ac 1; c batt 12 1 1; s charged
c ac 0; c batt 3 2 4; s critical 2; esc; c ac 1; c batt 40 1 1
c smart 1; s smart 2.5; esc; c smart 0
c sleep 1; c sleep 0; s standby 2.5; esc
c add usb 1; s usb 2; c rm usb; s unsafe 2; esc
./run.sh bg 'exec python3 /tmp/k/disktest.py 900' >/dev/null; s disklow 3; esc
./run.sh bg 'exec python3 /tmp/k/disktest.py 30' >/dev/null; s diskfull 3; esc
./run.sh bg 'echo $$ > /tmp/t/hang.pid; exec python3 /tmp/k/hang.py' >/dev/null; sleep 2; ./run.sh in 'kill -STOP $(cat /tmp/t/hang.pid)'
eval $(./run.sh x xdotool search --onlyvisible --name 'Untitled - Notepad' getwindowgeometry --shell | grep -E '^(X|Y|WIDTH)='); ./run.sh x xdotool mousemove $((X+WIDTH-8*sc)) $((Y-9*sc)); sleep .3; ./run.sh x xdotool click 1; s hang 9; esc
./run.sh in 'kill -9 $(cat /tmp/t/hang.pid)'; ./run.sh stop
