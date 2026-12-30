#!/bin/bash
# combos test harness (copied from filedlg/tools/run.sh): Xvfb (-displayfd, never an existing display) + the real Ubuntu 26.04
# userland (theme-fixes' extracted rootfs, read-only, via bwrap) + marco + PANELESS theme from the
# build tree + a private D-Bus session (dbus-run-session) + filedlg/rootfs bound in place.
# usage: NAME=x tools/run.sh start [scale] | cmd 'shell line' | shot out.png | stop
# Commands run inside the sandbox; their output goes to $T/cmd.log.
S=/tmp/paneless-scratch
TF=$S/tf; FULL=$TF/full
NAME=${NAME:-main}
T=$S/cbt-$NAME; THEMES=${THEMES:-$S/combos-t/themes}
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
P="$(dirname "$FD")"
R=$P/filedlg/rootfs
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1000x720}
  "$0" stop
  mkdir -p $T
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents/My Pictures" $T/home/.config/xdg-desktop-portal
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\nXDG_DOWNLOAD_DIR="$HOME/My Documents"\n' > $T/home/.config/user-dirs.dirs
  cp $R/etc/xdg/xdg-desktop-portal/xfce-portals.conf $T/home/.config/xdg-desktop-portal/ 2>/dev/null
  # XDG_DESKTOP_PORTAL_DIR makes xdg-desktop-portal read only that dir (portals + conf): stock + ours
  rm -rf $T/portals; mkdir -p $T/portals; cp $S/tf/full/usr/share/xdg-desktop-portal/portals/*.portal $R/usr/share/xdg-desktop-portal/portals/*.portal $R/etc/xdg/xdg-desktop-portal/xfce-portals.conf $T/portals/ 2>/dev/null
  cp $TF/fonts.conf $T/fonts.conf
  bwrap --ro-bind $FULL / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $THEMES /usr/share/themes \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf \
    --ro-bind $FD/rootfs/usr/local /usr/local --ro-bind $FD/tools /tmp/cb \
    --ro-bind $T/portals /tmp/x/portals \
    $EXTRA_BINDS \
    --bind $T /tmp/t --ro-bind $FD /tmp/fd --ro-bind $P/explorer/rootfs/usr/lib/paneless-explorer /tmp/x/explorer \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 --setenv GSETTINGS_BACKEND keyfile \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv PANELESS_EXPLORER_LIB /tmp/x/explorer --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv XDG_DESKTOP_PORTAL_DIR /tmp/x/portals \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; xsetroot -solid '#3a6ea5' 2>/dev/null; ${NOMARCO:+:} LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid; sleep 3; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
win) # shot of the window whose title matches $2 (with frame)
  OUT=$3
  DISPLAY=$(cat $T/display); export DISPLAY
  id=$(xdotool search --name "$2" | tail -1); f=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null)
  eval $(xdotool getwindowgeometry --shell $id)
  set -- $(echo "$f" | grep -o '[0-9]*' ); L=${1:-0}; Rr=${2:-0}; Tp=${3:-0}; B=${4:-0}
  import -window root -crop $((WIDTH+L+Rr))x$((HEIGHT+Tp+B))+$((X-L))+$((Y-Tp)) +repage "$OUT";;
client) DISPLAY=$(cat $T/display); export DISPLAY; id=$(xdotool search --name "$2" | tail -1); import -window $id "$3";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
stop) for p in $(pgrep -f "cbt-$NAME/cmdfifo"); do kill $p; done 2>/dev/null; [ -f $T/bw.pid ] && kill $(cat $T/bw.pid) 2>/dev/null; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
