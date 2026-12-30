#!/bin/bash
# runs inside the sandbox: the live session's window manager, settings daemon, desktop and taskbar
cd ~; rm -f /tmp/t/ready
xfsettingsd --no-daemon >/tmp/t/xfsettingsd.log 2>&1 &
sleep 1
[ -n "$SCALE2" ] && { xfconf-query -c xsettings -p /Gdk/WindowScalingFactor --create -t int -s 2; gsettings set org.mate.interface window-scaling-factor 2; }
marco --no-composite >/tmp/t/marco.log 2>&1 &
sleep 1
xfdesktop >/tmp/t/xfdesktop.log 2>&1 &
xfce4-panel >/tmp/t/panel.log 2>&1 &
( sleep 2; paneless-session-setup --force; for q in $(xfconf-query -c xfce4-desktop -l | grep last-image); do xfconf-query -c xfce4-desktop -p $q -s /usr/share/paneless/Background.png; xfconf-query -c xfce4-desktop -p ${q%last-image}image-style --create -t int -s 2; done; [ -n "$SCALE2" ] && { sleep 1; xfconf-query -c xsettings -p /Gdk/WindowScalingFactor --create -t int -s 2; gsettings set org.mate.interface window-scaling-factor 2; sleep 2; setsid marco --no-composite --replace >/tmp/t/marco2.log 2>&1 & sleep 2; }; touch /tmp/t/ready ) >/tmp/t/setup.log 2>&1 &
while true; do if read -r line < /tmp/t/cmdfifo; then bash -c "$line" >>/tmp/t/cmd.log 2>&1 & fi; done
