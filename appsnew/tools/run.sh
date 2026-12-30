#!/bin/bash
# appsnew harness (from accessories2/tools/run.sh): Xvfb on a free display + the real Ubuntu 26.04 userland + MERGED (mkmerged.sh:
# every workstream's rootfs in build order) + appsnew/rootfs on top, in bwrap overlays (nothing is written back), marco + PANELESS.
# Sound: a PRIVATE pipewire/wireplumber/pipewire-pulse inside the sandbox with null devices (test.conf). There is no /dev/snd and
# no host socket in there, so nothing can be heard on the host.
# usage: NAME=x [RES=WxH] [NOAUDIO=1] run.sh start [scale] | cmd 'shell' | in CMD.. | shot out.png | win TITLE out.png | x CMD.. | log | stop
S=/tmp/paneless-scratch; TF=$S/tf; FULL=$TF/full
NAME=${NAME:-an}; T=$S/appsnew/run-$NAME; M=${MERGED:-$S/appsnew/merged}
A="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$A")"
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1000x760}
  "$0" stop; rm -rf $T; mkdir -p $T/run; chmod 700 $T/run
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >$T/xvfb.log 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  mkfifo $T/cmdfifo; : > $T/cmd.log
  mkdir -p "$T/home/.config/gtk-3.0" "$T/home/.config/pipewire/pipewire.conf.d" "$T/home/Desktop" "$T/home/My Documents"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\n' > $T/home/.config/user-dirs.dirs
  cp $A/tools/test-pipewire.conf $T/home/.config/pipewire/pipewire.conf.d/test.conf
  cp $TF/fonts.conf $T/fonts.conf
  bwrap --unshare-net --unshare-pid --info-fd 6 --overlay-src $FULL --overlay-src $M --overlay-src $A/rootfs ${EXTRA_SRC:+--overlay-src $EXTRA_SRC} --tmp-overlay / \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /home --bind $T/home /home/User \
    --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --overlay-src $S/combos-t/themes --overlay-src $M/usr/share/themes --ro-overlay /usr/share/themes \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf --bind $T /tmp/t --bind $T/run /tmp/run --ro-bind $A /tmp/an $EXTRA_BINDS \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 \
    --setenv GSETTINGS_BACKEND keyfile --setenv XDG_RUNTIME_DIR /tmp/run --setenv XDG_CURRENT_DESKTOP XFCE \
    --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --setenv PYTHONDONTWRITEBYTECODE 1 --setenv GTK3_MODULES "$MODS" \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME --unsetenv PULSE_SERVER --unsetenv PIPEWIRE_REMOTE \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 &
      if [ -z '$NOAUDIO' ]; then pipewire >/tmp/t/pw.log 2>&1 & sleep .5; wireplumber >/tmp/t/wp.log 2>&1 & pipewire-pulse >/tmp/t/pp.log 2>&1 & fi
      echo \$DBUS_SESSION_BUS_ADDRESS > /tmp/t/bus
      while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 6>$T/bw.info &
  echo $! > $T/bw.pid; sleep 3; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
in)  # run in the sandbox and wait for the output
  shift; r=$RANDOM$RANDOM; printf '%s\n' "$*" > $T/in-$r.sh; "$0" cmd "bash /tmp/t/in-$r.sh > /tmp/t/in-$r.out 2>&1; touch /tmp/t/in-$r.done"
  for i in $(seq ${WAIT:-150}); do [ -e $T/in-$r.done ] && break; sleep 0.1; done; cat $T/in-$r.out; rm -f $T/in-$r.*;;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
win) OUT=$3; export DISPLAY=$(cat $T/display)
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -z "$id" ] && { echo "no window $2"; exit 1; }
  f=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null); eval $(xdotool getwindowgeometry --shell $id)
  set -- $(echo "$f" | grep -o '[0-9]*'); L=${1:-0}; R=${2:-0}; Tp=${3:-0}; B=${4:-0}
  import -window root -crop $((WIDTH+L+R))x$((HEIGHT+Tp+B))+$((X-L))+$((Y-Tp)) +repage "$OUT";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
log) cat $T/cmd.log;;
stop)  # only what this harness started, by recorded PID; the child is init of its own PID namespace, so all of it ends
  c=$(grep -o '"child-pid": *[0-9]*' $T/bw.info 2>/dev/null | grep -o '[0-9]*$')
  [ -n "$c" ] && [ -f $T/bw.pid ] && [ "$(ps -o ppid= -p $c | tr -d ' ')" = "$(cat $T/bw.pid)" ] && kill -9 $c 2>/dev/null
  [ -f $T/xvfb.pid ] && [ "$(ps -o comm= -p $(cat $T/xvfb.pid))" = Xvfb ] && kill $(cat $T/xvfb.pid) 2>/dev/null
  rm -f $T/bw.pid $T/bw.info $T/xvfb.pid; true;;
esac
