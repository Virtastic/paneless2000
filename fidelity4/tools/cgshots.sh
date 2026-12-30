#!/bin/bash
P=/path/to/paneless2000
F=/var/tmp/paneless-fidelity4; export NAME=f4; H=$P/helpbtn/tools/run.sh; PFX=${1:-cg}; K=$(cat /tmp/paneless-scratch/hb-f4/scale)
mv1() { id=$($H x xdotool search --name "$1" | tail -1); $H x xdotool windowmove $id $2 $3; }
$H cmd "python3 /tmp/t/wins.py normal"; sleep 1.5; mv1 "Untitled - Notepad" $((10*K)) $((40*K))
$H cmd "python3 /tmp/t/wins.py fixed Calculator"; sleep 1.5; mv1 "Calculator" $((520*K)) $((40*K))
$H cmd "GTK3_MODULES=/usr/local/lib/paneless/combos/libpaneless-combos.so python3 /usr/local/lib/paneless/shutdown-dialog-f4.py"; sleep 2.5; mv1 "Shut Down Windows" $((10*K)) $((400*K)); sleep 0.5
for t in "Untitled - Notepad:notepad" "Calculator:calc"; do $H win "${t%%:*}" $F/$PFX-${t##*:}-unf.png; done
$H win "Shut Down Windows" $F/$PFX-shutdown.png
$H x xdotool search --name "Untitled - Notepad" windowactivate; sleep 0.8
$H win "Untitled - Notepad" $F/$PFX-notepad.png
$H win "Shut Down Windows" $F/$PFX-shutdown-unf.png
$H x xdotool search --name "Calculator" windowactivate; sleep 0.8
$H win "Calculator" $F/$PFX-calc.png
$H cmd "python3 /tmp/t/wins.py max Maximized"; sleep 2
$H shot $F/$PFX-max-root.png
$H x xdotool search --name "Maximized" windowclose 2>/dev/null
