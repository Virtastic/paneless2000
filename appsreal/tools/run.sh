#!/bin/bash
# appsreal harness (from accessories2/tools/run.sh): Xvfb on its own display + the real Ubuntu 26.04 userland with every
# module's rootfs stacked on it in chroot-setup.sh's order (bwrap overlay, nothing is written back) + marco + the session's
# GTK modules. Changed files (WORK/tree/MODULE/rootfs) and appsreal/rootfs come on top unless BEFORE=1.
# A private cupsd with two queues is started by `cups`. No sound device and no network are reachable.
# usage: NAME=x [BEFORE=1] [RES=WxH] run.sh start [scale] | cmd 'shell' | shot out.png | win TITLE out.png | x CMD.. | log | stop
S=/tmp/paneless-scratch; TF=$S/tf; FULL=$TF/full
NAME=${NAME:-ar}; T=$S/ar/run-$NAME
A="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$A")"
WORK=${WORK:-$S/ar/tree}
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1280x1024}      # Xvfb tells RandR 1280x1024 whatever its size is
  "$0" stop; mkdir -p $T
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp +extension GLX 5>$T/dispno >$T/xvfb.log 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  [ -n "$KEEPHOME" ] || rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents/My Pictures"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\n' > $T/home/.config/user-dirs.dirs
  sed "s#</fontconfig>#<dir>/usr/share/fonts/truetype/paneless-win2k</dir></fontconfig>#" $TF/fonts.conf > $T/fonts.conf
  L=(--overlay-src $FULL); W=(); [ -d $S/ar/image ] && L+=(--overlay-src $S/ar/image)      # media plugins of the image that the userland copy lacks
  for d in rootfs branding screensavers apps2 systools cmd admintools network everyday accessories accessories2 startmenu security fonts theme-fixes helpbtn hidpi2 whatsthis iefonts inetcpl sounds apps cpl2 explorer shellfolders shell2 combos winelook deskmenu keys office linuxapps filedlg pkginstall tray winupdate popups wine futureapps perf; do
    r=$P/$d/rootfs; [ $d = rootfs ] && r=$P/rootfs
    [ -d $r ] && L+=(--overlay-src $r)
    [ -z "$BEFORE" ] && [ -d $WORK/$d/rootfs ] && W+=(--overlay-src $WORK/$d/rootfs); done
  L+=("${W[@]}"); [ -z "$BEFORE" ] && L+=(--overlay-src $A/rootfs)
  M=/usr/local/lib/paneless; MODS=${MODS:-$M/futureapps/libpaneless-apps3.so:$M/branding/libpaneless-about.so:$M/theme-fixes/libpaneless-msgbox.so:$M/filedlg/libpaneless-filedlg.so:$M/combos/libpaneless-combos.so:$M/deskmenu/libpaneless-deskmenu.so:$M/keys/libpaneless-keys.so}
  bwrap --unshare-net --unshare-pid --info-fd 6 "${L[@]}" --tmp-overlay / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /home --bind $T/home /home/User \
    --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $S/combos-t/themes /usr/share/themes --overlay-src $P/icons/theme/Win2K --overlay-src $P/apps2/rootfs/usr/share/icons/Win2K --ro-overlay /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf --bind $T /tmp/t --ro-bind $A /tmp/ar --ro-bind $P/theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css /usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css $EXTRA_BINDS \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG en_US.UTF-8 --setenv LC_ALL C.UTF-8 \
    --setenv GSETTINGS_BACKEND keyfile --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv GTK3_MODULES "$MODS" \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv CUPS_SERVER 127.0.0.1:8631 \
    --setenv LIBGL_ALWAYS_SOFTWARE 1 --setenv PULSE_SERVER none --setenv PYTHONDONTWRITEBYTECODE 1 --setenv PANELESS_NO_WINVER "$NO_WINVER" \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; xsetroot -solid '#3a6ea5' 2>/dev/null; GTK3_MODULES= LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 6>$T/bw.info &
  echo $! > $T/bw.pid; sleep 2.5; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
win) OUT=$3; export DISPLAY=$(cat $T/display)
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -z "$id" ] && { echo "no window $2"; exit 1; }
  f=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null); eval $(xdotool getwindowgeometry --shell $id)
  set -- $(echo "$f" | grep -o '[0-9]*'); L=${1:-0}; R=${2:-0}; Tp=${3:-0}; B=${4:-0}
  import -window root -crop $((WIDTH+L+R))x$((HEIGHT+Tp+B))+$((X-L))+$((Y-Tp)) +repage "$OUT";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
log) cat $T/cmd.log;;
cups) cp $A/tools/cupsd-test.sh $T/; "$0" cmd "bash /tmp/t/cupsd-test.sh";;
stop)  # only what this harness started, by recorded PID; the child is init of its own PID namespace, so all of it ends
  c=$(grep -o '"child-pid": *[0-9]*' $T/bw.info 2>/dev/null | grep -o '[0-9]*$')
  [ -n "$c" ] && [ -f $T/bw.pid ] && [ "$(ps -o ppid= -p $c | tr -d ' ')" = "$(cat $T/bw.pid)" ] && kill -9 $c 2>/dev/null
  [ -f $T/xvfb.pid ] && [ "$(ps -o comm= -p $(cat $T/xvfb.pid))" = Xvfb ] && kill $(cat $T/xvfb.pid) 2>/dev/null
  rm -f $T/bw.pid $T/bw.info $T/xvfb.pid; true;;
esac
