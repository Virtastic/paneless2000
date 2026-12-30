#!/bin/bash
# keys/ harness: Xvfb (-displayfd, never an existing display) + the real Ubuntu 26.04 userland with the merged build
# tree overlaid on it (tools/mkroot.sh) + a full desktop session: xfsettingsd (xfce4-keyboard-shortcuts), patched marco,
# xfce4-panel, xfdesktop + deskmenu, Start menu, tray, and the real paneless-session-setup.
# usage: tools/run.sh start [scale] | in 'shell line' (output printed) | bg 'shell line' | x CMD... | shot out.png | stop | left
# At scale 2 this Xvfb keeps the pointer inside 1280x1024 whatever RES is: click only in that corner.
#   PATCHED=dir   extra lower dir laid over the build tree (used to test keys/patches)
S=/tmp/paneless-scratch; TF=$S/tf; FULL=$TF/full; K=$S/keys-t
NAME=${NAME:-keys}; T=$K/run-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"
send() { local n=$1; shift; printf '%s\n' "$*" > "$T/c/$n.sh"; timeout 5 bash -c "echo $n > '$T/fifo'"; }
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1280x1024}; "$0" stop; rm -rf "$T"; mkdir -p "$T/c" "$T/home"
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp $([ $SC = 1 ] || echo -extension RANDR) 5>"$T/dispno" >/dev/null 2>&1 & echo $! > "$T/xvfb.pid"
  for i in $(seq 50); do [ -s "$T/dispno" ] && break; sleep 0.1; done
  D=:$(cat "$T/dispno"); echo $D > "$T/display"; mkfifo "$T/fifo"; cp $TF/fonts.conf "$T/fonts.conf"
  cp "$FD/tools/session.sh" "$T/session.sh"
  bwrap --overlay-src $FULL --overlay-src $K/layer ${PATCHED:+--overlay-src $PATCHED} --tmp-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind "$T/home" /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind "$T/fonts.conf" /tmp/x/fonts.conf \
    --bind "$T" /tmp/t --ro-bind "$FD/tools" /tmp/k --unshare-pid \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv SC $SC --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /tmp/rt --setenv XDG_CURRENT_DESKTOP XFCE --setenv XDG_SESSION_TYPE x11 --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/local/share:/usr/share --setenv GTK_THEME PANELESS \
    --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv GSETTINGS_BACKEND keyfile \
    --setenv GTK3_MODULES /usr/local/lib/paneless/branding/libpaneless-about.so:/usr/local/lib/paneless/theme-fixes/libpaneless-msgbox.so:/usr/local/lib/paneless/filedlg/libpaneless-filedlg.so:/usr/local/lib/paneless/combos/libpaneless-combos.so:/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so${PATCHED:+:/usr/local/lib/paneless/keys/libpaneless-keys.so} \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_CONFIG_HOME --unsetenv XAUTHORITY \
    --unsetenv PULSE_SERVER --unsetenv SESSION_MANAGER \
    dbus-run-session -- bash /tmp/t/session.sh >"$T/bw.log" 2>&1 &
  echo $! > "$T/bw.pid"
  for i in $(seq 90); do [ -e "$T/ready" ] && break; sleep 0.5; done; echo "started $D ready=$([ -e "$T/ready" ] && echo yes || echo no)";;
in) shift; n=$(date +%s%N); send $n "$*"; for i in $(seq 200); do [ -e "$T/c/$n.done" ] && break; sleep 0.1; done; cat "$T/c/$n.out";;
bg) shift; n=$(date +%s%N); send $n "$*";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
shot) DISPLAY=$(cat "$T/display") import -window root "$2";;
stop) # The inner bwrap is the init of the sandbox's PID namespace: killing it ends every process in there. Killing only the
  # outer one (bw.pid) leaves the session running. Found by our own bind mount, so no other harness can match.
  for p in $(pgrep -x bwrap); do
    cat /proc/$p/cmdline 2>/dev/null | tr '\0' ' ' | grep -qF -- "--bind $T /tmp/t " && kill -KILL $p 2>/dev/null
  done
  x=$(cat "$T/xvfb.pid" 2>/dev/null); [ -n "$x" ] && [ "$(cat /proc/$x/comm 2>/dev/null)" = Xvfb ] && kill $x 2>/dev/null
  rm -f "$T/bw.pid" "$T/xvfb.pid" "$T/ready"
  for i in $(seq 30); do "$0" left >/dev/null && break; sleep 0.1; done; "$0" left;;
left) # what is still running from this harness (exit 0: nothing)
  n=0; for p in $(pgrep -x bwrap); do cat /proc/$p/cmdline 2>/dev/null | tr '\0' ' ' | grep -qF -- "--bind $T /tmp/t " && { echo "left: $p"; n=1; }; done; exit $n;;
esac
