# inside the sandbox: the image's own session environment, settings daemon and window manager
for f in /etc/X11/Xsession.d/6[0-9]paneless-* /etc/X11/Xsession.d/9[0-9]paneless-gtk-theme; do [ -r "$f" ] && . "$f"; done
# no system bus in the sandbox (HPLIP aborts without one); a virtual scanner from SANE's test backend
export DBUS_SYSTEM_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS SANE_CONFIG_DIR=/tmp/t/sane
mkdir -p /tmp/t/sane; echo test > /tmp/t/sane/dll.conf; cp /etc/sane.d/test.conf /tmp/t/sane/
[ "$SC" = 2 ] && export XCURSOR_SIZE=48
xfconf-query -c xsettings -p /Net/ThemeName --create -t string -s PANELESS
xfconf-query -c xsettings -p /Net/IconThemeName --create -t string -s Win2K
xfconf-query -c xsettings -p /Gtk/FontName --create -t string -s "Tahoma 8"
xfconf-query -c xsettings -p /Gtk/MonospaceFontName --create -t string -s "Monospace 9"
export PANELESS_SCALE=$SC
# scale exactly as the image does it: xsettings + marco, never GDK_SCALE
xfconf-query -c xsettings -p /Gdk/WindowScalingFactor --create -t int -s $SC
gsettings set org.mate.interface window-scaling-factor $SC
eval "$(paneless-hidpi --env)"
xfsettingsd --replace --no-daemon >/tmp/t/xfs.log 2>&1 &
sleep 1; paneless-hidpi --apply >/tmp/t/hidpi.log 2>&1
xsetroot -solid '#3a6ea5' 2>/dev/null
marco --replace --no-composite >/tmp/t/marco.log 2>&1 &
while true; do if read -r line < /tmp/t/cmdfifo; then bash -c "$line" >>/tmp/t/cmd.log 2>&1 & fi; done
