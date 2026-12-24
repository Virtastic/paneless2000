#!/bin/bash
export MENT2K_SCALE=${MENT2K_SCALE:-2}
rm -f /w/bus; dbus-daemon --session --address=unix:path=/w/bus --fork --nopidfile
sleep 0.5
eval "$(ment2k-hidpi --env)"
[ -e ~/.config/ment2k/applied-v1 ] || ment2k-session-setup > /w/setup.log 2>&1
xfconf-query -c xsettings -p /Gdk/WindowScalingFactor --create -t int -s $MENT2K_SCALE
gsettings set org.mate.interface window-scaling-factor $MENT2K_SCALE
xfsettingsd --replace --no-daemon > /w/xfsettingsd.log 2>&1 &
sleep 1
ment2k-hidpi --apply
xsetroot -solid '#3a6ea5'
marco --no-composite > /w/marco.log 2>&1 &
sleep 1
xfce4-panel > /w/panel.log 2>&1 &
sleep 2
ment2k-tray > /w/tray.log 2>&1 &
[ -n "$FAKENM" ] && python3 /w/fakenm.py nm-applet > /w/fakenm.log 2>&1 &
wait
