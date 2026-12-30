#!/bin/bash
# shell3 test harness (from linuxapps/tools/run.sh): Xvfb (-displayfd, never an existing display) + the real image userland:
# overlay (bwrap, tmpfs upper) of the extracted 26.04 rootfs, the PANELESS layer from the ISO, the tree's files that changed since
# that ISO ("cur"), and with NEW=1 the patched copies in shell3/work. Own Xsession.d environment, marco, xfsettingsd, private
# D-Bus. Nothing on the host is written except $T.
# usage: NAME=x [NEW=1] [RES=WxH] tools/run.sh start [scale] | cmd 'shell line' | shot out.png | win 'title' out.png | x CMD... | log | stop
S=/tmp/paneless-scratch
FULL=$S/tf/full; LAYER=$S/la/layer
NAME=${NAME:-s3}; B=$S/sh3; T=$B/t-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1280x1024}
  "$0" stop; mkdir -p "$T"
  # tree files newer than the ISO layer
  rm -rf $B/cur; mkdir -p $B/cur
  for d in tray admintools security inetcpl winupdate linuxapps winpaths fonts iefonts everyday network keys accessories accessories2 shellfolders deskmenu combos theme-fixes explorer shell2 cmd cpl2 apps startmenu sounds systools; do [ -d $P/$d/rootfs ] && cp -a $P/$d/rootfs/. $B/cur/; done
  cp -a $P/office/rootfs/usr/local/bin/paneless-office $B/cur/usr/local/bin/
  rm -rf $B/cur/etc $B/cur/usr/share/icons; chmod -R u+w $B/cur; rm -rf "$B/cur/usr/share/paneless/Control Panel"
  cp -a "$P/apps/rootfs/usr/share/paneless/Control Panel" "$B/cur/usr/share/paneless/"; cp -a "$P/cpl2/rootfs/usr/share/paneless/Control Panel/." "$B/cur/usr/share/paneless/Control Panel/"
  rm -rf $B/new; mkdir -p $B/new
  if [ -n "$NEW" ]; then for d in $FD/work/*/rootfs $FD/rootfs; do [ -d "$d" ] && cp -a "$d/." $B/new/; done; fi
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -noreset 5>"$T/dispno" >/dev/null 2>&1 & echo $! > "$T/xvfb.pid"
  for i in $(seq 40); do [ -s "$T/dispno" ] && break; sleep .1; done; DISPLAY=:$(cat "$T/dispno") xrandr --setmonitor eDP-1 ${RES%x*}/300x${RES#*x}/200+0+0 screen --fb $RES >/dev/null 2>&1 || true
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo "$D" > "$T/display"
  rm -f "$T/cmdfifo"; mkfifo "$T/cmdfifo"; : > "$T/cmd.log"
  chmod -R u+w "$T/home" 2>/dev/null; rm -rf "$T/home"; mkdir -p "$T/home"; cp -a "$LAYER/etc/skel/." "$T/home/"; mkdir -p "$T/home/My Documents/My Pictures"
  [ -n "$PREHOME" ] && cp -a "$PREHOME/." "$T/home/"
  ( bwrap --overlay-src "$FULL" --overlay-src "$LAYER" --overlay-src $B/cur --overlay-src $B/new --tmp-overlay / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --bind "$T" /tmp/t --ro-bind "$FD" /tmp/fd \
    --tmpfs /home --bind "$T/home" /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    $EXTRA_BINDS --unshare-net --unshare-pid --die-with-parent --clearenv \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY "$D" --setenv LANG C.UTF-8 --setenv LANGUAGE en_US --setenv SC "$SC" --setenv PANEL "$PANEL" \
    --setenv XDG_RUNTIME_DIR /run --setenv XDG_CURRENT_DESKTOP XFCE --setenv DESKTOP_SESSION xubuntu --setenv XDG_SESSION_TYPE x11 \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/share/xubuntu:/usr/share/xfce4:/usr/local/share/:/usr/share/ \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin --setenv GDK_BACKEND x11 --setenv NO_AT_BRIDGE 1 --setenv LIBGL_ALWAYS_SOFTWARE 1 \
    dbus-run-session -- bash /tmp/fd/tools/session.sh >"$T/bw.log" 2>&1; true ) &
  echo $! > "$T/bw.pid"; sleep 4; DISPLAY=$D display -window root -size 8x8 "xc:#3a6ea5" 2>/dev/null; echo "started $D";;
cmd) shift; timeout 5 bash -c 'echo "$1" > "$2"' _ "$*" "$T/cmdfifo";;
shot) DISPLAY=$(cat "$T/display") import -window root "$2";;
win) export DISPLAY=$(cat "$T/display"); OUT=$3
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -n "$id" ] || { echo "no window $2"; exit 1; }
  fe=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null | grep -o '[0-9]*'); set -- $fe; L=${1:-0}; R=${2:-0}; U=${3:-0}; Bt=${4:-0}
  eval "$(xdotool getwindowgeometry --shell $id)"
  import -window root -crop $((WIDTH+L+R))x$((HEIGHT+U+Bt))+$((X-L))+$((Y-U)) +repage "$OUT"; echo "$OUT client ${WIDTH}x${HEIGHT} frame $((WIDTH+L+R))x$((HEIGHT+U+Bt))";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
log) cat "$T/bw.log" "$T/cmd.log";;
stop) [ -f "$T/bw.pid" ] && { pkill -P $(cat "$T/bw.pid") 2>/dev/null; kill $(cat "$T/bw.pid") 2>/dev/null; }; [ -f "$T/xvfb.pid" ] && kill $(cat "$T/xvfb.pid") 2>/dev/null; rm -f "$T/bw.pid" "$T/xvfb.pid"; true;;
esac
