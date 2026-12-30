#!/bin/bash
# inside the sandbox: private buses, stub hardware, xsettings, marco, panel, tray programs (as at a real login)
export PANELESS_SCALE=${PANELESS_SCALE:-1}
NETTRAY=${NETTRAY:-paneless-nettray}; [ -n "$MOCKNET" ] && NETTRAY="/usr/lib/paneless/pyrun /p/tray/tools/nettray-mock.py"
mkdir -p -m 700 /w/rt; rm -f /w/bus /w/sysbus
dbus-daemon --session --address=unix:path=/w/bus --fork --nopidfile
cat > /tmp/sys.conf <<X
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><listen>unix:path=/w/sysbus</listen><policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy></busconfig>
X
dbus-daemon --config-file=/tmp/sys.conf --fork --nopidfile
sleep 0.3
if [ -n "$RES" ]; then   # Xvfb's RandR output starts at 1280x1024: make it the size of the screen
  w=${RES%x*} h=${RES#*x}; xrandr --newmode $RES 0 $w $w $w $w $h $h $h $h; xrandr --addmode screen $RES; xrandr --output screen --mode $RES --primary
fi
if [ ! -e ~/.config/paneless/applied-v1 ]; then
  mkdir -p ~/.config/paneless ~/.config/xfce4; cp -a /etc/skel/. ~/ 2>/dev/null; touch ~/.config/paneless/applied-v1
  # the Start button's look, as startmenu-panel-setup writes it at the first login
  sed "s/#launcher-5/#launcher-5/g" /usr/share/paneless/startmenu/panel-start-button.css > ~/.config/paneless/panel-start-button.css
  mkdir -p ~/.config/gtk-3.0; echo "@import url(\"file://$HOME/.config/paneless/panel-start-button.css\");" >> ~/.config/gtk-3.0/gtk.css
  paneless-network-setup > /w/setup.log 2>&1; paneless-everyday-setup >> /w/setup.log 2>&1
fi
[ -z "$NOHW" ] && { python3 /p/tray/tools/fakehw.py > /w/fakehw.log 2>&1 & sleep 1; }
xfconf-query -c xsettings -p /Gdk/WindowScalingFactor --create -t int -s $PANELESS_SCALE
gsettings set org.mate.interface window-scaling-factor $PANELESS_SCALE
xfsettingsd --replace --no-daemon > /w/xfsettingsd.log 2>&1 &
sleep 1
paneless-hidpi --apply
xsetroot -solid '#3a6ea5'
marco --no-composite > /w/marco.log 2>&1 &
sleep 0.5
[ -n "$TRAYFIRST" ] && { paneless-tray > /w/tray.log 2>&1 & $NETTRAY > /w/nettray.log 2>&1 & sleep 2; }
PANEL_DEBUG=$PANEL_DEBUG xfce4-panel > /w/panel.log 2>&1 &
sleep 2
[ -z "$TRAYFIRST" ] && { paneless-tray > /w/tray.log 2>&1 & $NETTRAY > /w/nettray.log 2>&1 & }
[ -n "$XCMD" ] && bash -c "$XCMD" > /w/xcmd.log 2>&1 &
wait
