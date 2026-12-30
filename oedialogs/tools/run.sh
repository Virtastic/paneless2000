#!/bin/bash
# Outlook Express test harness: Xvfb + the real Ubuntu 26.04 userland + the PANELESS layer of the built ISO + this
# folder's working tree, as overlay layers in bwrap. No network at all (--unshare-net): the mock mail server
# (mockmail.py) and Thunderbird share a private loopback, so a real mail server can never be reached.
# usage: NAME=x tools/run.sh start [scale] | stop | js 'code' | jsf file.js | shot out.png [window-id] | x cmd... | sh 'cmd'
#  env for start: FF=1 (adds the image's Firefox, tools/README in ff layer: usr/lib/firefox + logon-browser/)  RES=1024x768  PROFILE=<dir to keep>  NOSKIN=1  TREE=<oe tree> (default: patched tree from mktree.sh)
S=/tmp/paneless-scratch; FULL=$S/tf/full
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
W=/var/tmp/paneless-oedialogs; TBX=/var/tmp/paneless-oexpress/tbx; NAME=${NAME:-dlg}; T=$W/run-$NAME; TREE=${TREE:-$W/tree}
export PATH=/usr/bin:$PATH
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop; mkdir -p "$T"; rm -f "$T"/{dispno,sock,fifo}; mkfifo "$T/fifo"; : >"$T/cmd.log"; : >"$T/oe.log"
  setsid Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -dpi $((96*SC)) 5>"$T/dispno" >/dev/null 2>&1 & echo $! >"$T/xvfb.pid"
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo "$D" >"$T/display"
  [ -n "${KEEP:-}" ] || rm -rf "$T/home"
  [ -f "$W/certs/server.pem" ] || bash "$FD/tools/mkcert.sh" "$W/certs"; mkdir -p "$T/certs"; cp "$W/certs"/{ca.pem,server.pem} "$T/certs/"
  mkdir -p "$T/home/.config/gtk-3.0"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' >"$T/home/.config/gtk-3.0/settings.ini"
  if [ -n "${NET:-}" ]; then PRE=(); else PRE=(unshare -Urn bash -c 'echo 0 >/proc/sys/net/ipv4/ip_unprivileged_port_start; ip link set lo up; exec "$@"' _); fi   # own network with loopback only
  setsid "${PRE[@]}" bwrap --overlay-src $FULL ${FF:+--overlay-src $W/ff/layer} --overlay-src $TBX --overlay-src "$TREE" --ro-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /home --bind "$T/home" /home/User \
    --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group --ro-bind "$FD/tools" /mnt --bind "$T" /media \
    --ro-bind "$FD/tools/hosts" /etc/hosts ${NET:+--dir /run/systemd/resolve --ro-bind /etc/resolv.conf /run/systemd/resolve/stub-resolv.conf --ro-bind /etc/hosts /etc/hosts} --unshare-user --uid 1000 --gid 1000 --unshare-pid \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY "$D" --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv LANG C.UTF-8 --setenv XDG_RUNTIME_DIR /tmp \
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
  desc() { for c in $(ps -o pid= --ppid "$1"); do desc "$c"; echo "$c"; done; }   # only our own tree, by PID
  [ -f "$T/bw.pid" ] && { kill $(desc "$(cat "$T/bw.pid")") 2>/dev/null; kill "$(cat "$T/bw.pid")" 2>/dev/null; sleep 0.5; }
  # setsid may have started the sandbox under another PID: find it by the run directory that only this harness binds
  for p in $(pgrep -u "$(id -u)" -x bwrap); do case "$(tr '\0' ' ' <"/proc/$p/cmdline" 2>/dev/null)" in *"--bind $T /media "*) kill $(desc "$p") "$p" 2>/dev/null;; esac; done
  [ -f "$T/xvfb.pid" ] && kill "$(cat "$T/xvfb.pid")" 2>/dev/null; rm -f "$T"/{bw.pid,xvfb.pid,ready,sock}; true;;
esac
