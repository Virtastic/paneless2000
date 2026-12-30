#!/bin/bash
# nbtry.sh CSSFILE -> measurements of the NBTest window at 1x
P=/path/to/paneless2000
T=/tmp/paneless-scratch/hb-f4; F=/var/tmp/paneless-fidelity4
cp "$1" $T/x.css
export NAME=f4
$P/helpbtn/tools/run.sh x xdotool search --name NBTest windowclose 2>/dev/null; sleep 0.5
$P/helpbtn/tools/run.sh cmd "python3 /tmp/t/nb.py /tmp/t/x.css"; sleep 1.5
$P/helpbtn/tools/run.sh win NBTest $F/nb1.png
cd $F
sel=$(./py col.py nb1.png 15 20 70 | tr ' ' '\n' | grep ffffff | head -1)
un=$(./py col.py nb1.png 75 20 70 | tr ' ' '\n' | grep ffffff | tr '\n' ' ')
echo "sel-top $sel | unsel $un | text sel $(./py rowscan.py nb1.png 18 50 25 50) unsel $(./py rowscan.py nb1.png 66 98 25 50)"
