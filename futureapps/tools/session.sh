# inside the sandbox: the image's own session environment, settings daemon, HiDPI step and window manager
for f in /etc/X11/Xsession.d/6[0-9]paneless-* /etc/X11/Xsession.d/9[0-9]*paneless-*; do [ -r "$f" ] && . "$f"; done
export DBUS_SYSTEM_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS
# rebuilt caches (the chroot build and dpkg triggers do this on the real system)
glib-compile-schemas /usr/share/glib-2.0/schemas 2>/dev/null
xfconf-query -c xsettings -p /Net/ThemeName --create -t string -s PANELESS
xfconf-query -c xsettings -p /Net/IconThemeName --create -t string -s Win2K
xfconf-query -c xsettings -p /Gtk/FontName --create -t string -s "Tahoma 8"
xfconf-query -c xsettings -p /Gtk/MonospaceFontName --create -t string -s "Monospace 9"
xfsettingsd --replace --no-daemon >/tmp/t/xfs.log 2>&1 &
paneless-hidpi --apply
marco --replace --no-composite >/tmp/t/marco.log 2>&1 &
xrdb -merge /etc/X11/Xresources/paneless-futureapps 2>/dev/null
xsetroot -solid '#3a6ea5' 2>/dev/null
env | sort > /tmp/t/env.txt; touch /tmp/t/ready
while true; do if read -r line < /tmp/t/cmdfifo; then bash -c "$line" >>/tmp/t/cmd.log 2>&1 & fi; done
