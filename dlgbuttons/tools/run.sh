#!/bin/bash
# dlgbuttons test harness (derived from filedlg/tools/run.sh): Xvfb (-displayfd, never an existing
# display) + the extracted Ubuntu 26.04 userland (read-only, bwrap) + marco + PANELESS / Redmond97
# Millennium themes from the scratch build tree + the project's app rootfs trees assembled into
# $T/root (optionally with dlgbuttons/patches applied: PATCHED=1).
# usage: [PATCHED=1] NAME=x tools/run.sh start [scale] | cmd 'shell line' | shot out.png | win TITLE out.png | stop
S=/tmp/paneless-scratch
TF=$S/tf; FULL=$TF/full
NAME=${NAME:-main}
T=$S/dlgb-$NAME
DB="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
P="$(dirname "$DB")"
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1000x720}
  "$0" stop
  mkdir -p $T
  # assemble the app trees in chroot-setup.sh order (only the paths the dialogs need)
  rm -rf $T/root $T/src; mkdir -p $T/root $T/src
  for w in apps branding startmenu sounds theme-fixes everyday cpl2 shell2 explorer; do
    mkdir -p $T/src/$w; cp -a $P/$w/rootfs $T/src/$w/
  done
  if [ -n "$PATCHED" ]; then
    for p in $DB/patches/*.patch; do (cd $T/src && patch -s -p1 < $p) || echo "PATCH FAIL $p"; done
  fi
  for w in apps branding startmenu sounds theme-fixes everyday cpl2 shell2; do
    for d in usr/local usr/lib/paneless usr/lib/paneless-shell2 usr/share/paneless; do
      [ -d $T/src/$w/rootfs/$d ] && { mkdir -p $T/root/$d; cp -a $T/src/$w/rootfs/$d/. $T/root/$d/; }
    done
  done
  mkdir -p $T/root/usr/lib/paneless/cpl2 $T/root/usr/lib/paneless-shell2 $T/root/usr/share/paneless
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents" $T/home/.config/paneless
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\n' > $T/home/.config/gtk-3.0/settings.ini
  cp $TF/fonts.conf $T/fonts.conf
  bwrap --ro-bind $FULL / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $TF/root/usr/share/themes /usr/share/themes \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf \
    --ro-bind $T/root/usr/local /usr/local \
    --ro-bind $T/root/usr/lib/paneless/cpl2 /tmp/x/lib-cpl2 --setenv PANELESS_CPL2_LIB /tmp/x/lib-cpl2 \
    --ro-bind $T/root/usr/lib/paneless-shell2 /tmp/x/lib-shell2 --setenv PANELESS_SHELL2_LIB /tmp/x/lib-shell2 \
    --ro-bind $T/root/usr/share/paneless /usr/share/paneless \
    $EXTRA_BINDS \
    --bind $T /tmp/t --ro-bind $DB /tmp/db \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 --setenv GSETTINGS_BACKEND keyfile \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; ${MARCO_LAYOUT:+gsettings set org.mate.Marco.general button-layout '$MARCO_LAYOUT';} xsetroot -solid '#3a6ea5' 2>/dev/null; ${NOMARCO:+:} LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid; sleep 3; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
win) # shot of the newest window whose title matches $2 (with marco frame)
  OUT=$3
  DISPLAY=$(cat $T/display); export DISPLAY
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); f=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null)
  eval $(xdotool getwindowgeometry --shell $id)
  set -- $(echo "$f" | grep -o '[0-9]*' ); L=${1:-0}; Rr=${2:-0}; Tp=${3:-0}; B=${4:-0}
  import -window root -crop $((WIDTH+L+Rr))x$((HEIGHT+Tp+B))+$((X-L))+$((Y-Tp)) +repage "$OUT";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
stop) for p in $(pgrep -f "dlgb-$NAME/cmdfifo"); do kill $p; done 2>/dev/null; [ -f $T/bw.pid ] && kill $(cat $T/bw.pid) 2>/dev/null; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
