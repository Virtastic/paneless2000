#!/bin/bash
# installer3 test harness: the REAL built PANELESS root (Ubuntu userland + the ISO's minimal.standard.paneless
# layer + this folder's changes, as a read-only overlay in bwrap) under its own Xvfb, with the session's own
# marco, xfsettingsd, xfdesktop and xfce4-panel. /snap is a stand-in for the installer (tools/snap).
# No network, no real /dev, no sound socket, private PID namespace; everything dies with "stop".
# usage: NAME=x RES=1280x800 tools/run.sh start | cmd 'shell line' | shot out.png | x CMD... | stop
S=/tmp/paneless-scratch
FULL=$S/tf/full; LAYER=$S/i3/iso/paneless-layer
NAME=${NAME:-a}; T=$S/i3/h-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOP=${TOP:-$S/i3/top}          # changed/new files (made by tools/mktop.sh)
case "$1" in
start)
  RES=${RES:-1280x800}
  "$0" stop
  mkdir -p $T $TOP; : > $T/dispno
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -extension RANDR 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home $T/run; mkdir -p $T/home $T/run
  cp -a $LAYER/etc/skel/. $T/home/ 2>/dev/null; cp -an $FULL/etc/skel/. $T/home/ 2>/dev/null
  printf 'root:x:0:0:root:/root:/bin/bash\nxubuntu:x:1000:1000:Live session user:/home/xubuntu:/bin/bash\n' > $T/passwd
  printf 'root:x:0:\nxubuntu:x:1000:\n' > $T/group
  bwrap --overlay-src $FULL --overlay-src $LAYER --overlay-src $TOP --ro-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --bind $T/run /run/user \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/xubuntu --ro-bind $T/passwd /etc/passwd --ro-bind $T/group /etc/group \
    --ro-bind $FD/tools/snap /snap --bind $T /tmp/t --ro-bind $FD /tmp/fd \
    --unshare-net --unshare-pid --unshare-ipc --clearenv \
    --setenv HOME /home/xubuntu --setenv USER xubuntu --setenv LOGNAME xubuntu --setenv DISPLAY $D \
    --setenv GTK_THEME PANELESS --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /run/user --setenv XDG_CURRENT_DESKTOP XFCE --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg \
    --setenv XDG_DATA_DIRS /usr/share/xubuntu:/usr/local/share:/usr/share \
    --setenv PATH /usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin --setenv GDK_BACKEND x11 \
    ${ENVS} \
    dbus-run-session -- bash /tmp/fd/tools/session.sh >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid
  for i in $(seq ${WAIT:-40}); do [ -e $T/ready ] && break; sleep 0.5; done; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
stop) if [ -f $T/bw.pid ]; then b=$(cat $T/bw.pid); for c in $(pgrep -P $b); do kill -9 $c; done; kill $b; fi 2>/dev/null; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null
  rm -f $T/bw.pid $T/xvfb.pid $T/ready; true;;
esac
