# inside the sandbox: the image's own session environment, settings daemon and window manager
for f in /etc/X11/Xsession.d/6[0-9]paneless-* /etc/X11/Xsession.d/9[0-9]paneless-gtk-theme; do [ -r "$f" ] && . "$f"; done
export GDK_SCALE=$SC
[ "$SC" = 2 ] && export XCURSOR_SIZE=48
xfconf-query -c xsettings -p /Net/ThemeName --create -t string -s PANELESS
xfconf-query -c xsettings -p /Net/IconThemeName --create -t string -s Win2K
xfconf-query -c xsettings -p /Gtk/FontName --create -t string -s "Tahoma 8"
xfconf-query -c xsettings -p /Gtk/MonospaceFontName --create -t string -s "Monospace 9"
gsettings set org.mate.interface window-scaling-factor $SC
xfsettingsd --replace --no-daemon >/tmp/t/xfs.log 2>&1 &
xsetroot -solid '#3a6ea5' 2>/dev/null
marco --replace --no-composite >/tmp/t/marco.log 2>&1 &
[ -n "$PANEL" ] && { sleep 1; xfce4-panel >/tmp/t/panel.log 2>&1 & }
while true; do if read -r line < /tmp/t/cmdfifo; then bash -c "$line" >>/tmp/t/cmd.log 2>&1 & fi; done
