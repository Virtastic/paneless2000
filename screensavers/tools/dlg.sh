#!/bin/bash
# dlg.sh "<command>" out.png [window-name] : run a GTK dialog under marco (PANELESS theme, Win2K frames)
# on the private Xvfb, screenshot it (cropped to the named window if given).
D=$(dirname "$0"); T=/tmp/paneless-scratch/ss
RES=${RES:-1400x1000} $D/ub.sh -r ${RES:-1400x1000} dbus-run-session -- bash -c "LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/dev/null 2>&1 & sleep 1.5; $1" >$T/dlg.log 2>&1 &
BW=$!
sleep ${WAIT:-6}
export DISPLAY=$(cat $T/display)
if [ -n "$3" ]; then
  id=$(xdotool search --name "^$3\$" | tail -1)
  if [ -n "$id" ]; then
    xdotool windowmove $id 40 40; sleep 0.8
    eval $(xdotool getwindowgeometry --shell $id)
    import -window root -crop $((WIDTH+60))x$((HEIGHT+70))+20+10 "$2"
  else echo "window '$3' not found"; import -window root "$2"; fi
else import -window root "$2"; fi
kill $BW 2>/dev/null; pkill -f "^/usr/bin/python3 /usr/local/sbin/paneless-ssaver"; pkill -f "^/tmp/x/bin/marco"; true
