#!/bin/bash
# perf harness (from deskmenu/tools/run.sh): Xvfb + bwrap overlay of the real Ubuntu 26.04 userland and a
# composed PANELESS layer (mklayer.sh), marco, private D-Bus session. Nothing on the host is touched.
# usage: NAME=x LAYER=/path/layer tools/run.sh start [scale] | cmd 'line' | shot out.png | x CMD.. | stop
S=/tmp/paneless-scratch
TF=$S/tf; FULL=$TF/full; NAME=${NAME:-pf}; T=$S/perf/run-$NAME; LAYER=${LAYER:-$S/perf/layer0}
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop; mkdir -p $T; rm -f $T/dispno
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 100); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home $T/up $T/wk; mkdir -p $T/up $T/wk "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents/My Pictures" $T/home/.config/xfce4 $T/home/.config/paneless
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\nXDG_DOWNLOAD_DIR="$HOME/My Documents"\n' > $T/home/.config/user-dirs.dirs
  mkdir -p $T/home/.config/xfce4/xfconf; cp -a $LAYER/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml $T/home/.config/xfce4/xfconf/ 2>/dev/null
  for f in $LAYER/usr/share/paneless/desktop/*.desktop; do cp "$f" "$T/home/Desktop/"; chmod +x "$T/home/Desktop/$(basename "$f")"; done
  cp -a $LAYER/etc/skel/.config/. $T/home/.config/ 2>/dev/null
  sed -i "/output-name/d" $T/home/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml
  cp $TF/fonts.conf $T/fonts.conf
  MODS=/usr/local/lib/paneless/branding/libpaneless-about.so:/usr/local/lib/paneless/theme-fixes/libpaneless-msgbox.so:/usr/local/lib/paneless/filedlg/libpaneless-filedlg.so:/usr/local/lib/paneless/combos/libpaneless-combos.so:/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so
  bwrap --overlay-src $FULL --overlay-src $LAYER --overlay $T/up $T/wk / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --dir /run/user \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf --ro-bind $FD/tools /tmp/pf --bind $T /tmp/t $EXTRA_BINDS \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/local/share/:/usr/share/xubuntu:/usr/share \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv PF_MODS "$MODS" ${NOMODS:+--setenv PF_MODS ""} \
    --unsetenv DCONF_PROFILE --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; export GTK3_MODULES=\$PF_MODS; LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid; sleep 3; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
dir) echo $T;;
stop) [ -d $T ] && python3 $FD/tools/mine.py $T -k >/dev/null; [ -f $T/bw.pid ] && { pkill -P $(cat $T/bw.pid) 2>/dev/null; kill $(cat $T/bw.pid) 2>/dev/null; }; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
