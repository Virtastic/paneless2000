#!/bin/bash
# whatsthis2 test harness = whatsthis/tools/run.sh for the merged tree: helpbtn/rootfs + whatsthis/rootfs with
# whatsthis2/patches applied, plus whatsthis2/rootfs data (BASE=1 for the tree without whatsthis2).
# helpbtn test harness (derived from dlgbuttons/tools/run.sh): Xvfb (-displayfd, never an existing
# display) + the extracted Ubuntu 26.04 userland (read-only, bwrap) + PANELESS / Redmond97 Millennium
# themes from the scratch build tree (+ metacity-theme-3.xml from make-theme3.py) + the project's
# app rootfs trees assembled into $T/root (with helpbtn/patches applied: PATCHED=1).
# marco: MARCO=patched (default: user-prefix build of the patched Ubuntu 1.26.2 source, $MB)
#        MARCO=stock   (the image's own marco from the build tree)
# usage: [PATCHED=1] [MARCO=stock] NAME=x tools/run.sh start [scale] | cmd 'shell line' | shot out.png | stop
S=/tmp/paneless-scratch
TF=$S/tf; FULL=$TF/full
NAME=${NAME:-main}
MARCO_LAYOUT=${MARCO_LAYOUT-menu:appmenu,minimize,maximize,close}
T=$S/wt2-$NAME
H=$S/hb; MB=${MB:-$H/src/marco-1.26.2/src/.libs}; TH=${TH:-$H/themes}
W2="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # whatsthis2/
P="$(dirname "$W2")"; DB=$P/helpbtn
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1000x720}; mkdir -p $T; echo $SC > $T/scale
  "$0" stop
  mkdir -p $T
  # assemble the app trees in chroot-setup.sh order (only the paths the dialogs need)
  rm -rf $T/root $T/src; mkdir -p $T/root $T/src
  for w in apps branding startmenu sounds theme-fixes everyday cpl2 shell2 explorer; do
    mkdir -p $T/src/$w; cp -a $P/$w/rootfs $T/src/$w/
  done
  # current tree (helpbtn/ + whatsthis/ already merged) + whatsthis2 patches/data (BASE=1: without them)
  rm -rf $T/pyroot $T/wtroot; mkdir -p $T/pyroot/x/helpbtn $T/pyroot/x/whatsthis; cp -a $DB/rootfs $T/pyroot/x/helpbtn/; cp -a $P/whatsthis/rootfs $T/pyroot/x/whatsthis/
  if [ -z "$BASE" ]; then
    for p in $W2/patches/*.patch; do (cd $T/pyroot/x && patch -s -p1 < $p) || echo "PATCH FAIL $p"; done
    cp -a $W2/rootfs/. $T/pyroot/x/whatsthis/rootfs/
  fi
  cp -a $T/pyroot/x/helpbtn/rootfs/. $T/pyroot/; cp -a $T/pyroot/x/whatsthis/rootfs/. $T/pyroot/; rm -rf $T/pyroot/x
  WT=$T/wtroot; mkdir -p $WT; cp -a $P/whatsthis/rootfs $WT/; [ -z "$BASE" ] && cp -a $W2/rootfs/. $WT/rootfs/
  mkdir -p $T/src/whatsthis; cp -a $WT/rootfs $T/src/whatsthis/
  for w in apps branding startmenu sounds theme-fixes everyday cpl2 shell2 explorer whatsthis; do
    for d in usr/local usr/lib/paneless usr/lib/paneless-shell2 usr/lib/paneless-explorer usr/share/paneless; do
      [ -d $T/src/$w/rootfs/$d ] && { mkdir -p $T/root/$d; cp -a $T/src/$w/rootfs/$d/. $T/root/$d/; }
    done
  done
  mkdir -p $T/root/usr/lib/paneless/cpl2 $T/root/usr/lib/paneless-shell2 $T/root/usr/lib/paneless-explorer $T/root/usr/share/paneless
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents" $T/home/.config/paneless
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\n' > $T/home/.config/gtk-3.0/settings.ini
  cp $TF/fonts.conf $T/fonts.conf
  bwrap --overlay-src $FULL --overlay-src $T/pyroot --ro-overlay / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $TH /usr/share/themes \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf \
    --ro-bind $T/root/usr/local /usr/local \
    --ro-bind $T/root/usr/lib/paneless/cpl2 /tmp/x/lib-cpl2 --setenv PANELESS_CPL2_LIB /tmp/x/lib-cpl2 \
    --ro-bind $T/root/usr/lib/paneless-shell2 /tmp/x/lib-shell2 --setenv PANELESS_SHELL2_LIB /tmp/x/lib-shell2 \
    --ro-bind $T/root/usr/share/paneless /usr/share/paneless \
    --ro-bind $MB /tmp/x/mbin --ro-bind $T/pyroot/usr/lib/python3/dist-packages /tmp/x/py \
    --ro-bind $T/root/usr/lib/paneless-explorer /tmp/x/lib-explorer \
    --ro-bind $P/dlgbuttons/tools /tmp/x/dlgb $EXTRA_BINDS \
    --bind $T /tmp/t --ro-bind $DB /tmp/db \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 --setenv GSETTINGS_BACKEND keyfile \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; ${MARCO_LAYOUT:+gsettings set org.mate.Marco.general button-layout '$MARCO_LAYOUT';} xsetroot -solid '#3a6ea5' 2>/dev/null; MB=/tmp/x/mbin/marco; LP=/tmp/x/mbin:/srv; [ \"$MARCO\" = stock ] && { MB=/tmp/x/bin/marco; LP=/srv; }; [ -z \"$NOMARCO\" ] && { LD_LIBRARY_PATH=\$LP \$MB --no-composite >/tmp/t/marco.log 2>&1 & }; while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 &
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
stop) for p in $(pgrep -f "wt2-$NAME/cmdfifo"); do kill $p; done 2>/dev/null; [ -f $T/bw.pid ] && kill $(cat $T/bw.pid) 2>/dev/null; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
# helpbtn extras
case "$1" in
geom) # geom TITLE -> "X Y W H L R T B" of the newest visible client whose title matches (client area + frame extents)
  DISPLAY=$(cat $T/display); export DISPLAY
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); f=$(xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null)
  eval $(xdotool getwindowgeometry --shell $id)
  echo $X $Y $WIDTH $HEIGHT $(echo "$f" | grep -o '[0-9]*' | tr '\n' ' ');;
help) # click the "?" of window TITLE: Close is 16px wide at right-6..; "?" sits 18px further left
  read X Y W H L R Tp B < <("$0" geom "$2")
  K=$(cat $T/scale 2>/dev/null || echo 1)
  DISPLAY=$(cat $T/display) xdotool mousemove $((X+W+R-(6+16+18-8)*K)) $((Y-Tp+11*K)) click 1;;
esac
