#!/bin/bash
# runs inside the sandbox: private system bus, the desktop session, then a command loop
mkdir -p -m700 /tmp/rt; cp -a /etc/skel/. "$HOME/" 2>/dev/null
cat > /tmp/sys.conf <<'X'
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><listen>unix:path=/run/dbus/system_bus_socket</listen><auth>EXTERNAL</auth>
<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/><allow user="*"/></policy></busconfig>
X
dbus-daemon --config-file=/tmp/sys.conf --fork
mkdir -p ~/.config/gtk-3.0 ~/.config/xfce4 ~/Desktop "$HOME/My Documents/My Pictures" ~/.local/share/Trash/{files,info}
printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\nXDG_DOWNLOAD_DIR="$HOME/My Documents"\n' > ~/.config/user-dirs.dirs
# test display only: glycin starts its picture loaders with bwrap, which cannot nest in ours; start them directly
printf '#!/bin/bash\nwhile [ $# -gt 0 ]; do case "$1" in /usr/libexec/glycin*) exec "$@";; esac; shift; done; exit 1\n' > /usr/bin/bwrap; chmod +x /usr/bin/bwrap
glib-compile-schemas /usr/share/glib-2.0/schemas 2>/tmp/t/schemas.log
printf '#!/bin/sh\necho "canberra $*" >> /tmp/t/sound.log\n' > /usr/local/bin/canberra-gtk-play; chmod +x /usr/local/bin/canberra-gtk-play
cd ~
printf 'gtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\ngtk-font-name=Tahoma 8\n' >> ~/.config/gtk-3.0/settings.ini
gsettings set org.mate.interface window-scaling-factor $SC 2>/dev/null
xsetroot -solid '#3a6ea5' 2>/dev/null
# test display only: Xvfb lists a single 1280x1024 mode and xfsettingsd would switch to it
W=${RES%x*}; H=${RES#*x}; [ $RES = 1280x1024 ] || { xrandr --newmode m2k 200 $W $((W+10)) $((W+20)) $((W+40)) $H $((H+5)) $((H+10)) $((H+20)); xrandr --addmode screen m2k; xrandr --output screen --mode m2k; }
[ -n "$PRE" ] && bash "$PRE"
if [ "$MODE" = bare ]; then
  xfsettingsd --disable-wm-check >/tmp/t/xfsettingsd.log 2>&1 &
  sleep 1
  while true; do marco --no-composite >>/tmp/t/marco.log 2>&1; sleep 0.5; done &   # it stops when a window has no icon (test display only)
elif [ "$MODE" != login ]; then
  xfconf-query -c xfce4-panel -p /panels/panel-1/output-name -n -t string -s Automatic   # harness only: Xvfb has no primary output
  xfsettingsd --disable-wm-check >/tmp/t/xfsettingsd.log 2>&1 &
  marco --no-composite >/tmp/t/marco.log 2>&1 &
  sleep 2; [ $RES = 1280x1024 ] || { xrandr --output screen --mode m2k; sleep 0.5; }; xfce4-panel >/tmp/t/panel.log 2>&1 &
  xfdesktop >/tmp/t/xfdesktop.log 2>&1 &
  sleep 2
fi
touch /tmp/t/ready
while true; do
  read -r n < /tmp/t/fifo || { [ -p /tmp/t/fifo ] || exit 0; sleep 0.2; continue; }
  [ -f "/tmp/t/c/$n.sh" ] && ( bash "/tmp/t/c/$n.sh" > "/tmp/t/c/$n.out" 2>&1; touch "/tmp/t/c/$n.done" ) &
done
