#!/bin/bash
# discordwin harness, copied from discordwin/tools/run.sh (which came from deskmenu/tools/run.sh): Xvfb (-displayfd, never an existing display) + the image userland and PANELESS
# layer (tools/mklayer.sh) in bwrap, with a private session bus AND a private system bus for mocks (UPower, UDisks2, login1...).
# usage: tools/run.sh start [scale] | in 'shell line' (prints output) | bg 'shell line' | x CMD... | shot out.png | win TITLE out.png | stop
#   OLD=1 start      without popups/ (the "before" pictures)      MODE=bare  no panel/desktop, only marco + the balloon service
S=/tmp/paneless-scratch; TF=$S/tf; FULL=$TF/full; K=$S/dcw; IMG=$S/popups/img/paneless
NAME=${NAME:-disc}; T=$K/run-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
send() { local n=$1; shift; printf '%s\n' "$*" > "$T/c/$n.sh"; timeout 5 bash -c "echo $n > '$T/fifo'"; }
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1280x1024}; "$0" stop; rm -rf "$T"; mkdir -p "$T/c" "$T/home"
  # a number nobody answers on: -displayfd can pick one that another sandbox already uses, and our windows would land there
  for N in $(seq 141 199); do [ -e /tmp/.X11-unix/X$N ] || DISPLAY=:$N timeout 3 xdotool getdisplaygeometry >/dev/null 2>&1 || break; done
  Xvfb :$N -screen 0 ${RES}x24 -nolisten tcp -noreset >"$T/xvfb.log" 2>&1 & echo $! > "$T/xvfb.pid"; echo $N > "$T/dispno"
  for i in $(seq 50); do DISPLAY=:$N xdotool getdisplaygeometry >/dev/null 2>&1 && break; sleep 0.1; done
  kill -0 $(cat "$T/xvfb.pid") && [ "$(DISPLAY=:$N import -window root png:- | magick identify -format '%wx%h' png:-)" = "$RES" ] || { echo "display :$N is not ours"; "$0" stop; exit 1; }
  rm -rf $K/fonts; cp -r $TF/fonts $K/fonts; cp "$FD"/../fonts/rootfs/usr/share/fonts/truetype/paneless/*.ttf $K/fonts/     # the tree's own fonts, as the next image has them
  D=:$(cat "$T/dispno"); echo $D > "$T/display"; mkfifo "$T/fifo"; cp $TF/fonts.conf "$T/fonts.conf"
  cp "$FD/tools/session.sh" "$T/session.sh"
  NEWL=(--overlay-src $K/new); [ -n "$OLD" ] && NEWL=()
  M=/usr/local/lib/paneless
  # keeper: bwrap dies with its parent, and `run.sh start` itself returns; `stop` ends the keeper and everything goes with it
  setsid bash -c '"$@" & wait $!' keeper \
  bwrap --die-with-parent --overlay-src $FULL --overlay-src $IMG --overlay-src $K/cur "${NEWL[@]}" --tmp-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --dir /run/dbus --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind "$T/home" /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $K/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind "$T/fonts.conf" /tmp/x/fonts.conf \
    --bind "$T" /tmp/t --ro-bind "$FD/tools" /tmp/k --unshare-pid --ro-bind /etc/resolv.conf /run/systemd/resolve/stub-resolv.conf $EXTRA_BINDS \
    --clearenv --setenv TERM xterm --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv SC $SC --setenv RES $RES --setenv MODE "$MODE" \
    --setenv LANG en_US.UTF-8 \
    --setenv XDG_RUNTIME_DIR /tmp/rt --setenv XDG_CURRENT_DESKTOP XFCE --setenv XDG_SESSION_TYPE x11 --setenv XDG_SESSION_ID 1 \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/local/share:/usr/share --setenv GTK_THEME PANELESS \
    --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv GSETTINGS_BACKEND keyfile \
    --setenv GTK3_MODULES $M/branding/libpaneless-about.so:$M/theme-fixes/libpaneless-msgbox.so:$M/filedlg/libpaneless-filedlg.so:$M/combos/libpaneless-combos.so:$M/deskmenu/libpaneless-deskmenu.so${POPMOD:+:$POPMOD} \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv DBUS_SYSTEM_BUS_ADDRESS --unsetenv XDG_CONFIG_HOME --unsetenv XAUTHORITY \
    --unsetenv PULSE_SERVER --unsetenv SESSION_MANAGER --unsetenv SSH_AUTH_SOCK --unsetenv GNOME_KEYRING_CONTROL \
    dbus-run-session -- bash /tmp/t/session.sh >"$T/bw.log" 2>&1 &
  echo $! > "$T/bw.pid"
  for i in $(seq 90); do [ -e "$T/ready" ] && break; sleep 0.5; done; echo "started $D ready=$([ -e "$T/ready" ] && echo yes || echo no)";;
in) shift; n=$(date +%s%N); send $n "$*"; for i in $(seq ${WAIT:-300}); do [ -e "$T/c/$n.done" ] && break; sleep 0.1; done; cat "$T/c/$n.out";;
bg) shift; n=$(date +%s%N); send $n "$*"; echo "$T/c/$n.out";;
x) shift; DISPLAY=$(cat "$T/display") "$@";;
shot) DISPLAY=$(cat "$T/display") import -window root "$2";;
win) export DISPLAY=$(cat "$T/display"); id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -n "$id" ] || { echo "no window: $2"; exit 1; }
  eval $(xdotool getwindowgeometry --shell $id); f=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null | grep -o '[0-9]*' | tr '\n' ' '); set -- "$1" "$2" "$3" $f
  import -window root -crop $((WIDTH+${4:-0}+${5:-0}))x$((HEIGHT+${6:-0}+${7:-0}))+$((X-${4:-0}))+$((Y-${6:-0})) +repage "$3"; echo "$2: client ${WIDTH}x${HEIGHT}";;
stop) if [ -f "$T/bw.pid" ]; then b=$(cat "$T/bw.pid"); grep -qs "$K\|discordwin/tools" /proc/$b/cmdline && kill -9 $b 2>/dev/null; fi   # the keeper: bwrap and its pid namespace follow
  [ -f "$T/xvfb.pid" ] && kill $(cat "$T/xvfb.pid") 2>/dev/null; rm -f "$T/bw.pid" "$T/xvfb.pid"; true;;
esac
