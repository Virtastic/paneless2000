#!/bin/bash
# the on-screen keyboard: started from the Start menu (a window), then docked as pixelbook-tablet does it, with Num Lock and Shift pressed: t-osk.sh SCALE OUTDIR
cd "$(dirname "$0")"; ./cycle.sh $1 balloon >/dev/null; ./run.sh bg 'exec onboard' >/dev/null; sleep 5; ./run.sh shot $2/onboard-win.png
./run.sh in 'pkill -x onboard; sleep 1; for k in docking-enabled force-to-top; do gsettings set org.onboard.window $k true; done; gsettings set org.onboard.window window-decoration false; gsettings set org.onboard key-label-font "Arial bold"'
./run.sh bg 'exec onboard' >/dev/null; sleep 5; ./run.sh x xdotool key Num_Lock; sleep 1; ./run.sh shot $2/onboard-dock.png; [ -n "$KEEP" ] || ./run.sh stop
