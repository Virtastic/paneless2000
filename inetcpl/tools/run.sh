#!/bin/bash
# inetcpl test harness (after deskmenu/tools/run.sh): private Xvfb + the real Ubuntu 26.04 userland, with the
# image's own Firefox, theme and PANELESS tools (read from the ISO into $W/stage) laid over it,
# the project's marco (helpbtn/debs, unpacked in $W/marcodeb), a private D-Bus session and a throwaway home. This folder's rootfs/ is bound live on top.
# usage: NAME=x RES=1024x768 tools/run.sh start [scale] | ex 'shell line' (waits, prints output) | bg 'shell line' | ff [args] | ffstop | ffkill
#        | shot out.png | x CMD... | stop        NET=1 keeps the network (default: none)
S=/tmp/paneless-scratch; W=$S/inetcpl; TF=$S/tf
NAME=${NAME:-ie}; T=$W/run-$NAME
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "$1" in
start)
  python3 $FD/tools/mkcfg.py $W/paneless.cfg $BASE_CFG   # BASE_CFG: test on top of other pending patches
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop; mkdir -p $T; rm -f $T/dispno $T/job.*
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/fifo; mkfifo $T/fifo; : > $T/cmd.log
  [ -n "$KEEP" ] || rm -rf $T/home
  mkdir -p $T/home/.config/gtk-3.0 "$T/home/Desktop" "$T/home/My Documents"
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n' > $T/home/.config/gtk-3.0/settings.ini
  UN=--unshare-net; [ -n "$NET" ] && UN=
  bwrap --unshare-pid $UN --overlay-src $TF/full/usr --overlay-src $W/stage/usr --ro-overlay /usr \
    --symlink usr/bin /bin --symlink usr/sbin /sbin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --overlay-src $TF/full/etc --overlay-src $W/stage/etc --ro-overlay /etc \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --tmpfs /var --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin --ro-bind $W/marcodeb/usr /tmp/x/marco \
    --ro-bind $TF/fonts.conf /tmp/x/fonts.conf --bind $T /tmp/t --ro-bind $FD/tools /tmp/tools \
    --ro-bind $FD/rootfs/usr/lib/paneless/inetcpl /usr/lib/paneless/inetcpl \
    --ro-bind $FD/rootfs/usr/share/paneless/inetcpl /usr/share/paneless/inetcpl \
    --ro-bind $FD/rootfs/usr/local/bin/paneless-inetcpl /usr/local/bin/paneless-inetcpl --ro-bind $W/paneless.cfg /usr/lib/firefox/paneless.cfg $EXTRA_BINDS \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /run/user --dir /run/user --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv MOZ_ENABLE_WAYLAND 0 --setenv MOZ_CRASHREPORTER_DISABLE 1 \
    --unsetenv DCONF_PROFILE --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    --unsetenv XDG_CONFIG_DIRS --unsetenv XDG_CACHE_HOME --unsetenv XDG_DATA_HOME --unsetenv XDG_SESSION_TYPE --chdir /home/User \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; gsettings set org.mate.Marco.general button-layout menu:appmenu,minimize,maximize,close; LD_LIBRARY_PATH=/tmp/x/marco/lib/x86_64-linux-gnu:/srv /tmp/x/marco/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & while true; do if read -r j < /tmp/t/fifo; then (bash /tmp/t/\$j.sh >/tmp/t/\$j.out 2>&1; echo \$? >/tmp/t/\$j.rc) & fi; done" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid; sleep 2; echo "started $D"; cat $T/bw.log;;
ex|bg) m=$1; shift; j=job.$$.$RANDOM; echo "$*" > $T/$j.sh; timeout 5 bash -c "echo $j > $T/fifo"
  [ $m = bg ] && { echo $j; exit; }
  for i in $(seq $(( ${TMO:-60} * 10 ))); do [ -f $T/$j.rc ] && break; sleep 0.1; done
  cat $T/$j.out; r=$(cat $T/$j.rc 2>/dev/null || echo 124); rm -f $T/$j.sh $T/$j.rc; exit $r;;
ff) shift; "$0" bg "$FFENV firefox $* & echo \$! > /tmp/t/ff.pid; wait";;          # start the browser, remember its PID (sandbox PID namespace)
ffstop) "$0" ex 'p=$(cat /tmp/t/ff.pid) && kill $p; for i in $(seq 50); do kill -0 $p 2>/dev/null || break; sleep 0.2; done; rm -f /tmp/t/ff.pid';;   # only the one we started
ffkill) "$0" ex 'p=$(cat /tmp/t/ff.pid) && kill -9 $p; sleep 1; rm -f /tmp/t/ff.pid';;                     # simulates a crash of our own instance
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
stop) desc() { local c; for c in $(ps -o pid= --ppid $1); do desc $c; echo $c; done; }   # only our own tree, by PID
  [ -f $T/bw.pid ] && { L="$(desc $(cat $T/bw.pid)) $(cat $T/bw.pid)"; kill $L 2>/dev/null; sleep 0.5; kill -9 $L 2>/dev/null; }; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
