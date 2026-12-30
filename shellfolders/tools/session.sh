#!/bin/bash
# runs inside the sandbox: the desktop session, then a command loop
mkdir -p -m700 /tmp/rt; cp -a /etc/skel/. "$HOME/" 2>/dev/null
mkdir -p ~/.config/gtk-3.0 ~/.config/xfce4 ~/Desktop "$HOME/My Documents/My Pictures" ~/.local/share/Trash/{files,info}
printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\nXDG_DOWNLOAD_DIR="$HOME/My Documents"\n' > ~/.config/user-dirs.dirs
glib-compile-schemas /usr/share/glib-2.0/schemas 2>/tmp/t/schemas.log
printf '#!/bin/sh\necho "canberra $*" >> /tmp/t/sound.log\n' > /usr/local/bin/canberra-gtk-play; chmod +x /usr/local/bin/canberra-gtk-play
cd ~
xfconf-query -c xfce4-panel -p /panels/panel-1/output-name -n -t string -s Automatic   # harness only: Xvfb has no primary output
# the real session sets 2x through xsettings and leaves GDK_SCALE unset (hidpi2/)
[ "${SC:-1}" = 1 ] || xfconf-query -c xsettings -p /Gdk/WindowScalingFactor -n -t int -s "$SC"
xfsettingsd --disable-wm-check >/tmp/t/xfsettingsd.log 2>&1 &
marco --no-composite >/tmp/t/marco.log 2>&1 &
sleep 1; xfce4-panel >/tmp/t/panel.log 2>&1 &
xfdesktop >/tmp/t/xfdesktop.log 2>&1 &
paneless-startmenu >/tmp/t/startmenu.log 2>&1 &
sleep 2; paneless-session-setup --force >/tmp/t/setup.out 2>&1
[ -x /usr/lib/paneless-shell2/session-setup ] && /usr/lib/paneless-shell2/session-setup >/tmp/t/shell2.out 2>&1
touch /tmp/t/ready
while true; do
  read -r n < /tmp/t/fifo || { [ -p /tmp/t/fifo ] || exit 0; sleep 0.2; continue; }
  [ -f "/tmp/t/c/$n.sh" ] && ( bash "/tmp/t/c/$n.sh" > "/tmp/t/c/$n.out" 2>&1; touch "/tmp/t/c/$n.done" ) &
done
