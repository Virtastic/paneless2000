#!/bin/bash
# the sleep key while a program has asked not to suspend: xfce4-power-manager's own question: t-inhibit.sh SCALE OUTDIR
cd "$(dirname "$0")"; ./cycle.sh $1 balloon tray >/dev/null
./run.sh in 'mkdir -p /run/systemd/seats; xfconf-query -c xfce4-power-manager -n -p /xfce4-power-manager/sleep-button-action -t uint -s 1'
./run.sh bg 'exec xfce4-power-manager --no-daemon --debug >/tmp/t/xfpm.log 2>&1' >/dev/null; sleep 3; ./run.sh bg 'exec python3 /tmp/k/inhibit.py 60' >/dev/null; sleep 5   # it ignores the key for its first 6 seconds
./run.sh x xdotool key 150; sleep 2; ./run.sh shot $2/inhibit.png; ./run.sh x xdotool key Return; sleep 3; ./run.sh shot $2/standby2.png   # Yes: logind (stand-in) refuses
 [ -n "$KEEP" ] || ./run.sh stop
