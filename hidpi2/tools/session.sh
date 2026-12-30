#!/bin/bash
export PANELESS_SCALE=${PANELESS_SCALE:-2}
rm -f /w/bus; dbus-daemon --session --address=unix:path=/w/bus --fork --nopidfile
sleep 0.5
eval "$(paneless-hidpi --env)"
[ -e ~/.config/paneless/applied-v1 ] || paneless-session-setup > /w/setup.log 2>&1
xfconf-query -c xsettings -p /Gdk/WindowScalingFactor --create -t int -s $PANELESS_SCALE
gsettings set org.mate.interface window-scaling-factor $PANELESS_SCALE
xfsettingsd --replace --no-daemon > /w/xfsettingsd.log 2>&1 &
sleep 1
paneless-hidpi --apply
xsetroot -solid '#3a6ea5'
marco --no-composite > /w/marco.log 2>&1 &
sleep 1
xfce4-panel > /w/panel.log 2>&1 &
sleep 2
paneless-tray > /w/tray.log 2>&1 &
[ -n "$FAKENM" ] && python3 /w/fakenm.py nm-applet > /w/fakenm.log 2>&1 &
wait
