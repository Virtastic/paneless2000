#!/bin/bash
# shellfolders/ harness (from keys/tools): Xvfb (-displayfd, never an existing display) + the real Ubuntu 26.04 userland with the merged build
# tree overlaid on it (tools/mkroot.sh) + a full desktop session: xfsettingsd (xfce4-keyboard-shortcuts), patched marco,
# xfce4-panel, xfdesktop + deskmenu, Start menu, tray, and the real paneless-session-setup.
# usage: tools/run.sh start [scale] | in 'shell line' (output printed) | bg 'shell line' | x CMD... | shot out.png | stop
#   PATCHED=dir   extra lower dir laid over the build tree (used to test keys/patches)
S=/tmp/paneless-scratch; TF=$S/tf; FULL=$TF/full; K=$S/sf
NAME=${NAME:-sf}; T=$K/run-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"
# End one sandbox completely. bwrap's inner process is PID 1 of its own namespace: only SIGKILL reaches it, and it takes
# every process of the session with it. Only processes that name this folder's tools and this run directory are touched.
mine() { local c; c=$( { tr '\0' ' ' < "/proc/$1/cmdline"; } 2>/dev/null) || return 1
  [ "$(cat "/proc/$1/comm" 2>/dev/null)" = bwrap ] && [[ $c == *"$FD/tools /tmp/k"* && $c == *"--bind $T /tmp/t"* ]]; }
endall() { local p; for p in $(pgrep -x -u "$(id -u)" bwrap); do mine "$p" && kill -KILL "$p" 2>/dev/null; done; true; }
send() { local n=$1; shift; printf '%s\n' "$*" > "$T/c/$n.sh"; timeout 5 bash -c "echo $n > '$T/fifo'"; }
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1280x1024}; "$0" stop; rm -rf "$T"; mkdir -p "$T/c" "$T/home"
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>"$T/dispno" >/dev/null 2>&1 & echo $! > "$T/xvfb.pid"
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo $D > "$T/display"; mkfifo "$T/fifo"; cp $TF/fonts.conf "$T/fonts.conf"
  cp "$FD/tools/session.sh" "$T/session.sh"
  bwrap --overlay-src $FULL --overlay-src $K/layer ${PATCHED:+--overlay-src $PATCHED} --tmp-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind "$T/home" /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --overlay-src $P/icons/theme/Win2K --overlay-src $K/layer/usr/share/icons/Win2K --ro-overlay /usr/share/icons/Win2K \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind "$T/fonts.conf" /tmp/x/fonts.conf \
    --bind "$T" /tmp/t --ro-bind "$FD/tools" /tmp/k --unshare-pid \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv SC $SC --setenv PANELESS_SCALE $SC --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /tmp/rt --setenv XDG_CURRENT_DESKTOP XFCE --setenv XDG_SESSION_TYPE x11 --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/local/share:/usr/share --setenv GTK_THEME PANELESS \
    --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --unsetenv GDK_SCALE --setenv GDK_BACKEND x11 --setenv GSETTINGS_BACKEND keyfile \
    --setenv GTK3_MODULES /usr/local/lib/paneless/branding/libpaneless-about.so:/usr/local/lib/paneless/theme-fixes/libpaneless-msgbox.so:/usr/local/lib/paneless/filedlg/libpaneless-filedlg.so:/usr/local/lib/paneless/combos/libpaneless-combos.so:/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_CONFIG_HOME --unsetenv XAUTHORITY \
    --unsetenv PULSE_SERVER --unsetenv SESSION_MANAGER \
    dbus-run-session -- bash /tmp/t/session.sh >"$T/bw.log" 2>&1 &
  echo $! > "$T/bw.pid"
  for i in $(seq 90); do [ -e "$T/ready" ] && break; sleep 0.5; done; echo "started $D ready=$([ -e "$T/ready" ] && echo yes || echo no)";;
in) shift; n=$(date +%s%N); send $n "$*"; for i in $(seq 200); do [ -e "$T/c/$n.done" ] && break; sleep 0.1; done; cat "$T/c/$n.out";;
bg) shift; n=$(date +%s%N); send $n "$*";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
shot) DISPLAY=$(cat "$T/display") import -window root "$2";;
stop) endall; [ -f "$T/xvfb.pid" ] && kill $(cat "$T/xvfb.pid") 2>/dev/null; rm -f "$T/bw.pid" "$T/xvfb.pid"; true;;
esac
