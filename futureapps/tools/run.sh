#!/bin/bash
# futureapps test harness (from linuxapps/tools/run.sh): Xvfb (-displayfd, never an existing display) + the real image
# userland: bwrap overlay (tmpfs upper) of the extracted 26.04 rootfs, the PANELESS layer from the ISO, the test packages
# (PK="qt5 vlc", Ubuntu archive .debs extracted by fetch.py) and, unless OLD=1, futureapps/rootfs. The image's own
# Xsession.d environment, marco, xfsettingsd and a private D-Bus session. Nothing on the host is written except $T.
# usage: NAME=x PK="qt5" [OLD=1] [RES=WxH] tools/run.sh start [scale] | cmd 'shell line' | shot out.png | win 'title' out.png | x CMD... | log | stop
S=/tmp/paneless-scratch
FULL=$S/tf/full; LAYER=$S/la/layer
NAME=${NAME:-fa}; T=$S/fa/t-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "$1" in
start)
  SC=${2:-1}; if [ -z "$RES" ]; then [ "$SC" = 2 ] && RES=2048x1536 || RES=1024x768; fi
  "$0" stop; mkdir -p "$T"; rm -f "$T/dispno"
  for n in $(seq 31 59); do [ -e /tmp/.X11-unix/X$n ] || [ -e /tmp/.X$n-lock ] || break; done   # own range, never :5 or a running display
  Xvfb :$n -screen 0 ${RES}x24 -nolisten tcp -extension RANDR >/dev/null 2>&1 & echo $! > "$T/xvfb.pid"; echo $n > "$T/dispno"
  for i in $(seq 80); do [ -e /tmp/.X11-unix/X$n ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo "$D" > "$T/display"
  rm -f "$T/cmdfifo"; mkfifo "$T/cmdfifo"; : > "$T/cmd.log"; rm -f "$T/ready"
  chmod -R u+w "$T/home" 2>/dev/null; rm -rf "$T/home"; mkdir -p "$T/home"; cp -a "$LAYER/etc/skel/." "$T/home/"; mkdir -p "$T/home/My Documents"
  OV=(--overlay-src "$FULL" --overlay-src "$LAYER"); for p in $PK; do OV+=(--overlay-src "$S/fa/pk/$p"); done
  if [ -z "$OLD" ]; then
    rm -rf "$S/fa/new-$NAME"; mkdir -p "$S/fa/new-$NAME"; cp -a "$FD/rootfs/." "$S/fa/new-$NAME/"; [ -d "$S/fa/merged" ] && cp -a "$S/fa/merged/." "$S/fa/new-$NAME/"
    [ -d "$S/fa/new-$NAME/etc/skel" ] && cp -a "$S/fa/new-$NAME/etc/skel/." "$T/home/"
    OV+=(--overlay-src "$S/fa/new-$NAME"); fi
  ( bwrap "${OV[@]}" --tmp-overlay / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --bind "$T" /tmp/t --ro-bind "$FD" /tmp/fd \
    --tmpfs /home --bind "$T/home" /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    $EXTRA_BINDS --unshare-net --unshare-pid --die-with-parent --clearenv \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY "$D" --setenv LANG C.UTF-8 --setenv LANGUAGE en_US --setenv SC "$SC" \
    --setenv XDG_RUNTIME_DIR /run --setenv XDG_CURRENT_DESKTOP XFCE --setenv DESKTOP_SESSION xubuntu --setenv XDG_SESSION_TYPE x11 --setenv PANELESS_SCALE "$SC" \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/share/xubuntu:/usr/share/xfce4:/usr/local/share/:/usr/share/:/var/lib/snapd/desktop \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin --setenv NO_AT_BRIDGE 1 --setenv LIBGL_ALWAYS_SOFTWARE 1 \
    dbus-run-session -- bash /tmp/fd/tools/session.sh >"$T/bw.log" 2>&1; true ) &   # the subshell is the parent: killing it kills the sandbox (--die-with-parent)
  echo $! > "$T/bw.pid"; for i in $(seq 120); do [ -e "$T/ready" ] && break; sleep 0.5; done; sleep 1; echo "started $D";;
cmd) shift; timeout 30 bash -c 'echo "$1" > "$2"' _ "$*" "$T/cmdfifo";;
shot) DISPLAY=$(cat "$T/display") import -window root "$2";;
win) export DISPLAY=$(cat "$T/display"); OUT=$3
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -n "$id" ] || { echo "no window $2"; exit 1; }
  fe=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null | grep -o '[0-9]*'); set -- $fe; L=${1:-0}; R=${2:-0}; U=${3:-0}; B=${4:-0}
  eval "$(xdotool getwindowgeometry --shell $id)"
  import -window root -crop $((WIDTH+L+R))x$((HEIGHT+U+B))+$((X-L))+$((Y-U)) +repage "$OUT"; echo "$OUT ${WIDTH}x${HEIGHT} frame $L,$R,$U,$B";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
log) cat "$T/bw.log" "$T/cmd.log";;
stop) [ -f "$T/bw.pid" ] && kill $(cat "$T/bw.pid") 2>/dev/null; [ -f "$T/xvfb.pid" ] && kill $(cat "$T/xvfb.pid") 2>/dev/null; rm -f "$T/bw.pid" "$T/xvfb.pid"; true;;
esac
