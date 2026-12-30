#!/bin/bash
# accessories2 harness: Xvfb (-displayfd, never an existing display) + the real Ubuntu 26.04 userland with the build's
# rootfs folders stacked on it (bwrap overlay, nothing is written back) + marco + PANELESS theme.
# On top come the working copies WORK/{accessories,screensavers}/rootfs (before = pristine) and accessories2/rootfs.
# No audio: PULSE/PIPEWIRE/ALSA are unreachable in the sandbox (no /run, no /dev/snd).
# usage: NAME=x [BEFORE=1 WORK=pristine-dir] [WORK=dir] [RES=WxH] run.sh start [scale] | cmd 'shell' | shot out.png | win TITLE out.png | x CMD.. | stop
S=/tmp/paneless-scratch; TF=$S/tf; FULL=$TF/full
NAME=${NAME:-a2}; T=$S/acc2/run-$NAME
A="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$A")"
WORK=${WORK:-$S/acc2/work/new}
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1000x760}
  "$0" stop; mkdir -p $T
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp +extension GLX 5>$T/dispno >$T/xvfb.log 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents/My Pictures"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\n' > $T/home/.config/user-dirs.dirs
  cp $TF/fonts.conf $T/fonts.conf
  L=(--overlay-src $FULL)
  for d in rootfs screensavers/rootfs apps2/rootfs accessories/rootfs branding/rootfs helpbtn/rootfs whatsthis/rootfs apps/rootfs cpl2/rootfs filedlg/rootfs combos/rootfs everyday/rootfs; do
    [ -d $P/$d ] && L+=(--overlay-src $P/$d); done
  L+=(--overlay-src $WORK/accessories/rootfs --overlay-src $WORK/screensavers/rootfs)
  [ -z "$BEFORE" ] && L+=(--overlay-src $A/rootfs)
  bwrap --unshare-net --unshare-pid --info-fd 6 "${L[@]}" --tmp-overlay / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /home --bind $T/home /home/User \
    --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $S/combos-t/themes /usr/share/themes --overlay-src $P/icons/theme/Win2K --overlay-src $P/apps2/rootfs/usr/share/icons/Win2K --ro-overlay /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf --bind $T /tmp/t --ro-bind $A /tmp/a2 --ro-bind $P/theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css /usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css $EXTRA_BINDS \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 \
    --setenv GSETTINGS_BACKEND keyfile --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --setenv LIBGL_ALWAYS_SOFTWARE 1 --setenv PULSE_SERVER none --setenv PYTHONDONTWRITEBYTECODE 1 --setenv PANELESS_NO_WINVER "$NO_WINVER" \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; xsetroot -solid '#3a6ea5' 2>/dev/null; LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 6>$T/bw.info &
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
stop)  # only what this harness started, by recorded PID; the child is init of its own PID namespace, so all of it ends
  c=$(grep -o '"child-pid": *[0-9]*' $T/bw.info 2>/dev/null | grep -o '[0-9]*$')
  [ -n "$c" ] && [ -f $T/bw.pid ] && [ "$(ps -o ppid= -p $c | tr -d ' ')" = "$(cat $T/bw.pid)" ] && kill -9 $c 2>/dev/null
  [ -f $T/xvfb.pid ] && [ "$(ps -o comm= -p $(cat $T/xvfb.pid))" = Xvfb ] && kill $(cat $T/xvfb.pid) 2>/dev/null
  rm -f $T/bw.pid $T/bw.info $T/xvfb.pid; true;;
esac
