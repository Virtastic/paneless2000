#!/bin/bash
# oesweep harness for both programs: private Xvfb + Ubuntu userland + the newest trial image's own layer + the project's current files.
# Its own network with loopback only: no real mail or web server can be reached.  First: tools/mktree.sh
# usage: APP=tb|ff [NAME=x] [RES=1024x768] [KEEP=1] [NOSKIN] tools/run.sh start [scale] | stop | restart | js 'code' | jsf file.js | shot out.png [win] | x cmd | sh 'cmd'
S=/tmp/paneless-scratch; FULL=$S/tf/full
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
W=/var/tmp/paneless-oesweep; APP=${APP:-ff}; NAME=${NAME:-$APP}; T=$W/run-$NAME; TREE=${TREE:-$W/cur-$APP}
export PATH=/usr/bin:$PATH
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop; mkdir -p "$T"; rm -f "$T"/{dispno,sock,fifo,ready}; mkfifo "$T/fifo"; : >"$T/cmd.log"; : >"$T/oe.log"
  setsid Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -dpi $((96*SC)) 5>"$T/dispno" >/dev/null 2>&1 & echo $! >"$T/xvfb.pid"
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo "$D" >"$T/display"
  [ -n "${KEEP:-}" ] || rm -rf "$T/home"
  [ -f "$W/certs/server.pem" ] || bash "$FD/tools/mkcert.sh" "$W/certs"; mkdir -p "$T/certs"; cp "$W/certs"/{ca.pem,server.pem} "$T/certs/"
  mkdir -p "$T/home/.config/gtk-3.0"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' >"$T/home/.config/gtk-3.0/settings.ini"
  setsid unshare -Urn bash -c 'echo 0 >/proc/sys/net/ipv4/ip_unprivileged_port_start; ip link set lo up; exec "$@"' _ \
    bwrap --overlay-src $FULL --overlay-src $W/layer --overlay-src "$TREE" --ro-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /home --bind "$T/home" /home/User \
    --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group --ro-bind "$FD/tools" /mnt --bind "$T" /media \
    --ro-bind "$FD/tools/hosts" /etc/hosts --unshare-user --uid 1000 --gid 1000 --unshare-pid \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY "$D" --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv LANG C.UTF-8 --setenv XDG_RUNTIME_DIR /tmp \
    --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/bin --setenv GDK_SCALE "$SC" --setenv GDK_BACKEND x11 \
    --setenv MOZ_ENABLE_WAYLAND 0 --setenv MOZ_CRASHREPORTER_DISABLE "${CRASH:-1}" --setenv PANELESS_OE_DEBUG /media/oe.log --setenv TZ America/New_York \
    --setenv MOZ_REMOTE_ALLOW_SYSTEM_ACCESS 1 --setenv APP "$APP" --setenv APPARGS "${APPARGS:-}" --setenv MOCKARGS "${MOCKARGS:-}" ${PLAIN:+--setenv PANELESS_OE_PLAIN 1 --setenv PANELESS_IE_PLAIN 1} \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    --unsetenv DCONF_PROFILE --unsetenv XDG_CONFIG_DIRS --unsetenv XDG_CACHE_HOME --unsetenv XDG_DATA_HOME --unsetenv XDG_SESSION_TYPE --unsetenv GTK_MODULES --unsetenv GTK3_MODULES \
    dbus-run-session -- bash /mnt/inside.sh "$SC" >"$T/bw.log" 2>&1 & echo $! >"$T/bw.pid"
  for i in $(seq 160); do [ -S "$T/sock" ] && [ -f "$T/ready" ] && break; sleep 0.25; done
  echo "started $D"; cat "$T/bw.log" | head -5;;
restart) rm -f "$T/ready"; "$0" sh 'pkill -x "firefox|thunderbird" ; for i in $(seq 50); do pgrep -x "firefox|thunderbird" >/dev/null || break; sleep 0.1; done; app & for i in $(seq 200); do bash -c "exec 3<>/dev/tcp/127.0.0.1/2828" 2>/dev/null && break; sleep 0.2; done; touch /media/ready; wait'
  for i in $(seq 200); do [ -f "$T/ready" ] && break; sleep 0.2; done;;
js) shift; python3 "$FD/tools/mn.py" "$T/sock" -c "$@";;
jsf) shift; python3 "$FD/tools/mn.py" "$T/sock" "$@";;
sh) shift; timeout 5 bash -c 'echo "$1" >"$2"' _ "$1" "$T/fifo";;
shot) DISPLAY=$(cat "$T/display") import -window "${3:-root}" "$2";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
stop)
  desc() { local c; for c in $(ps -o pid= --ppid "$1"); do desc "$c"; echo "$c"; done; }   # only our own tree, by PID
  [ -f "$T/bw.pid" ] && { B=$(cat "$T/bw.pid"); D=$(desc "$B"); kill $D 2>/dev/null; sleep 0.3; kill -9 $D "$B" 2>/dev/null; sleep 0.2; }
  for p in $(pgrep -u "$(id -u)" -x bwrap); do case "$(tr '\0' ' ' <"/proc/$p/cmdline" 2>/dev/null)" in *"--bind $T /media "*) kill -9 $(desc "$p") "$p" 2>/dev/null;; esac; done
  [ -f "$T/xvfb.pid" ] && kill "$(cat "$T/xvfb.pid")" 2>/dev/null; rm -f "$T"/{bw.pid,xvfb.pid,ready,sock}; true;;
esac
