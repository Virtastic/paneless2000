#!/bin/bash
# linuxapps test harness: Xvfb (-displayfd, never an existing display) + the real image userland:
# overlay (bwrap, tmpfs upper) of the extracted 26.04 rootfs and the PANELESS layer from the ISO, with the image's own
# Xsession.d environment, marco, xfsettingsd and a private D-Bus session. Nothing on the host is written except $T.
# usage: NAME=x [NEW=1] [RES=WxH] tools/run.sh start [scale] | cmd 'shell line' | shot out.png | win 'title' out.png | x CMD... | log | stop
#   NEW=1 lays linuxapps/rootfs over the image, as chroot-setup.sh does.
S=/tmp/paneless-scratch
FULL=$S/tf/full; LAYER=$S/la/layer
NAME=${NAME:-la}; T=$S/la/t-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop; mkdir -p "$T"
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -noreset 5>"$T/dispno" >/dev/null 2>&1 & echo $! > "$T/xvfb.pid"
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo "$D" > "$T/display"
  w=${RES%x*} h=${RES#*x}    # recent Xvfb gives its RandR output only a 1280x1024 mode: add the real one
  if [ $w -gt 1280 ]; then xrandr -display $D --newmode big 200 $w $((w+8)) $((w+16)) $((w+24)) $h $((h+1)) $((h+2)) $((h+3))
    xrandr -display $D --addmode screen big; xrandr -display $D --output screen --mode big; fi
  rm -f "$T/cmdfifo"; mkfifo "$T/cmdfifo"; : > "$T/cmd.log"; echo "$SC" > "$T/scale"
  chmod -R u+w "$T/home" 2>/dev/null; rm -rf "$T/home"; mkdir -p "$T/home"; cp -a "$LAYER/etc/skel/." "$T/home/"; mkdir -p "$T/home/My Documents"
  [ -d "$S/la/docs" ] && cp -a "$S/la/docs/." "$T/home/My Documents/"
  if [ -n "$NEW" ]; then     # private merged copy: rootfs + the schema cache glib-compile-schemas would write in the chroot
    rm -rf "$S/la/new"; mkdir -p "$S/la/new" "$S/la/sch"; cp -a "$FD/rootfs/." "$S/la/new/"; rm -f "$S/la/sch/"*
    cp "$FULL"/usr/share/glib-2.0/schemas/*.{xml,override} "$LAYER"/usr/share/glib-2.0/schemas/*.{xml,override} "$FD"/rootfs/usr/share/glib-2.0/schemas/*.override "$S/la/sch/" 2>/dev/null
    glib-compile-schemas --targetdir="$S/la/new/usr/share/glib-2.0/schemas" "$S/la/sch" 2>/dev/null
  fi
  OV=(--overlay-src "$FULL" --overlay-src "$LAYER"); [ -n "$NEW" ] && OV+=(--overlay-src "$S/la/new")
  ( bwrap "${OV[@]}" --tmp-overlay / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --bind "$T" /tmp/t --ro-bind "$FD" /tmp/fd --ro-bind-try "$S/la/loc" /tmp/fdloc \
    --tmpfs /home --bind "$T/home" /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    $EXTRA_BINDS --unshare-net --unshare-pid --die-with-parent --clearenv \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY "$D" --setenv LANG en_US.UTF-8 --setenv LOCPATH /tmp/fdloc --setenv LANGUAGE en_US --setenv SC "$SC" --setenv RES "$RES" \
    --setenv XDG_RUNTIME_DIR /run --setenv XDG_CURRENT_DESKTOP XFCE --setenv DESKTOP_SESSION xubuntu --setenv XDG_SESSION_TYPE x11 \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/share/xubuntu:/usr/share/xfce4:/usr/local/share/:/usr/share/ \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin --setenv GDK_BACKEND x11 --setenv NO_AT_BRIDGE 1 --setenv LIBGL_ALWAYS_SOFTWARE 1 \
    dbus-run-session -- bash /tmp/fd/tools/session.sh >"$T/bw.log" 2>&1; true ) &   # the subshell is the parent: killing it kills the sandbox (--die-with-parent)
  echo $! > "$T/bw.pid"; sleep 4; echo "started $D";;
cmd) shift; timeout 5 bash -c 'echo "$1" > "$2"' _ "$*" "$T/cmdfifo";;
shot) DISPLAY=$(cat "$T/display") import -window root "$2";;
win) export DISPLAY=$(cat "$T/display"); OUT=$3
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -n "$id" ] || { echo "no window $2"; exit 1; }
  fe=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null | grep -o '[0-9]*'); set -- $fe; L=${1:-0}; R=${2:-0}; U=${3:-0}; B=${4:-0}
  eval "$(xdotool getwindowgeometry --shell $id)"
  import -window root -crop $((WIDTH+L+R))x$((HEIGHT+U+B))+$((X-L))+$((Y-U)) +repage "$OUT"; echo "$OUT ${WIDTH}x${HEIGHT}";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
log) cat "$T/bw.log" "$T/cmd.log";;
stop) [ -f "$T/bw.pid" ] && kill $(cat "$T/bw.pid") 2>/dev/null; [ -f "$T/xvfb.pid" ] && kill $(cat "$T/xvfb.pid") 2>/dev/null; rm -f "$T/bw.pid" "$T/xvfb.pid"; true;;
esac
