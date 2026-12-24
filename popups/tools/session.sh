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
glib-compile-schemas /usr/share/glib-2.0/schemas 2>/tmp/t/schemas.log
printf '#!/bin/sh\necho "canberra $*" >> /tmp/t/sound.log\n' > /usr/local/bin/canberra-gtk-play; chmod +x /usr/local/bin/canberra-gtk-play
cd ~
gsettings set org.mate.interface window-scaling-factor $SC 2>/dev/null
xsetroot -solid '#3a6ea5' 2>/dev/null
[ -n "$PRE" ] && bash "$PRE"
if [ "$MODE" = bare ]; then
  marco --no-composite >/tmp/t/marco.log 2>&1 &
elif [ "$MODE" != login ]; then
  xfconf-query -c xfce4-panel -p /panels/panel-1/output-name -n -t string -s Automatic   # harness only: Xvfb has no primary output
  xfsettingsd --disable-wm-check >/tmp/t/xfsettingsd.log 2>&1 &
  marco --no-composite >/tmp/t/marco.log 2>&1 &
  sleep 1; ( o=$(xrandr | sed -n "s/ connected.*//p"); [ "$(xrandr | grep -o "[0-9x]*+0+0")" = "$RES+0+0" ] || { w=${RES%x*}; h=${RES#*x}; xrandr --newmode "$RES" 300 $w $((w+48)) $((w+80)) $((w+160)) $h $((h+3)) $((h+6)) $((h+40)); xrandr --addmode "$o" "$RES"; xrandr --output "$o" --mode "$RES"; } ) >/tmp/t/xrandr.log 2>&1;   # Xvfb starts at 1280x1024 whatever -screen says
   sleep 1; xfce4-panel >/tmp/t/panel.log 2>&1 &
  xfdesktop >/tmp/t/xfdesktop.log 2>&1 &
  sleep 2
fi
touch /tmp/t/ready
while true; do
  read -r n < /tmp/t/fifo || { [ -p /tmp/t/fifo ] || exit 0; sleep 0.2; continue; }
  [ -f "/tmp/t/c/$n.sh" ] && ( bash "/tmp/t/c/$n.sh" > "/tmp/t/c/$n.out" 2>&1; touch "/tmp/t/c/$n.done" ) &
done
