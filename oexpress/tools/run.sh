#!/bin/bash
# Outlook Express test harness: Xvfb + the real Ubuntu 26.04 userland + the PANELESS layer of the built ISO + this
# folder's working tree, as overlay layers in bwrap. No network at all (--unshare-net): the mock mail server
# (mockmail.py) and Thunderbird share a private loopback, so a real mail server can never be reached.
# usage: NAME=x tools/run.sh start [scale] | stop | js 'code' | jsf file.js | shot out.png [window-id] | x cmd... | sh 'cmd'
#  env for start: LAYERS="dir dir" (more rootfs folders, e.g. filedlg/rootfs)  GTK3MODS=<value of GTK3_MODULES>  RES=1024x768  PROFILE=<dir to keep>  NOSKIN=1  TREE=<oe tree> (default: patched tree from mktree.sh)
S=/tmp/paneless-scratch; FULL=$S/tf/full
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
W=/var/tmp/paneless-oexpress; NAME=${NAME:-oe}; T=$W/run-$NAME; TREE=${TREE:-$W/tree}
export PATH=/usr/bin:$PATH
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop; mkdir -p "$T"; rm -f "$T"/{dispno,sock,fifo}; mkfifo "$T/fifo"; : >"$T/cmd.log"; : >"$T/oe.log"
  setsid Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -dpi $((96*SC)) 5>"$T/dispno" >/dev/null 2>&1 & echo $! >"$T/xvfb.pid"
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo "$D" >"$T/display"
  [ -n "${KEEP:-}" ] || rm -rf "$T/home"
  mkdir -p "$T/home/.config/gtk-3.0"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' >"$T/home/.config/gtk-3.0/settings.ini"
  setsid bwrap --overlay-src $FULL --overlay-src $W/tbx $(for l in ${LAYERS:-}; do echo --overlay-src "$l"; done) --overlay-src "$TREE" --ro-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /home --bind "$T/home" /home/User \
    --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group --ro-bind "$FD/tools" /mnt --bind "$T" /media \
    --unshare-net --unshare-pid \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY "$D" --setenv GTK_THEME PANELESS \
    --setenv GTK3_MODULES "${GTK3MODS:-}" --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv LANG C.UTF-8 --setenv XDG_RUNTIME_DIR /tmp \
    --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/bin --setenv GDK_SCALE "$SC" --setenv GDK_BACKEND x11 \
    --setenv MOZ_ENABLE_WAYLAND 0 --setenv MOZ_CRASHREPORTER_DISABLE 1 --setenv PANELESS_OE_DEBUG /media/oe.log --setenv TZ America/New_York \
    --setenv TBARGS "${TBARGS:-}" --setenv MOCKARGS "${MOCKARGS:-}" --setenv NOSKIN "${NOSKIN:-}" \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash /mnt/inside.sh "$SC" >"$T/bw.log" 2>&1 & echo $! >"$T/bw.pid"
  for i in $(seq 120); do [ -S "$T/sock" ] && [ -f "$T/ready" ] && break; sleep 0.25; done
  echo "started $D";;
js) shift; python3 "$FD/tools/mn.py" "$T/sock" -c "$1";;
jsf) shift; python3 "$FD/tools/mn.py" "$T/sock" "$@";;
sh) shift; timeout 5 bash -c 'echo "$1" >"$2"' _ "$2$1" "$T/fifo";;
shot) DISPLAY=$(cat "$T/display") import -window "${3:-root}" "$2";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
stop)
  desc() { local c; for c in $(ps -o pid= --ppid "$1"); do desc "$c"; echo "$c"; done; }   # only our own tree, by PID
  # the inner bwrap is process 1 of the sandbox and ignores a plain TERM: it needs KILL, which ends everything in the sandbox with it
  [ -f "$T/bw.pid" ] && { B=$(cat "$T/bw.pid"); D=$(desc "$B"); kill $D 2>/dev/null; sleep 0.3; kill -9 $D "$B" 2>/dev/null; sleep 0.2; }
  [ -f "$T/xvfb.pid" ] && kill "$(cat "$T/xvfb.pid")" 2>/dev/null; rm -f "$T"/{bw.pid,xvfb.pid,ready,sock}; true;;
esac
