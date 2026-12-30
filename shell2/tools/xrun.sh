#!/bin/bash
# shell2 QA session: Xvfb (-displayfd, a free display; existing displays are never touched) +
# marco + the PANELESS theme/icons from the build tree, inside a bwrap over the extracted image root.
#   xrun.sh start [scale]   |  xrun.sh cmd 'shell line'  |  xrun.sh shot out.png  |  xrun.sh stop
# Reuses the sibling QA sandbox (image root, fonts, schemas, marco binary) from the scratch area.
S=/tmp/paneless-scratch; T=$S/sh2/x; TF=$S/tf; F=$TF/full; U=/var/tmp/paneless-build/upper
P=$(cd "$(dirname "$0")/../.." && pwd); SH=$P/shell2/rootfs
mkdir -p $T
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1000x720}
  $0 stop
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home; mkdir -p $T/home/.config/gtk-3.0 $T/home/Desktop "$T/home/My Documents/My Pictures" $T/home/.config/paneless
  printf "[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n" > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\n' > $T/home/.config/user-dirs.dirs
  # sample files for the search tests
  for n in readme.txt notes.txt setuplog.txt report.doc budget.xls; do echo "PANELESS sample $n budget" > "$T/home/My Documents/$n"; done
  cp $P/shell2/refs/gbg-search.png "$T/home/My Documents/My Pictures/Sample.png" 2>/dev/null
  # our commands + sibling commands under test go to /tmp/s/bin (first in PATH); libraries to /tmp/lib-*
  rm -rf $T/bin; mkdir -p $T/bin
  cp $SH/usr/local/bin/* $P/apps/rootfs/usr/local/bin/paneless-cpl $P/explorer/rootfs/usr/local/bin/paneless-explorer $T/bin/
  [ -n "$STARTMENU_BIN" ] && cp "$STARTMENU_BIN" $T/bin/paneless-startmenu
  bwrap --ro-bind $F / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $U/usr/share/themes /usr/share/themes \
    --ro-bind $U/usr/share/icons/Win2K /usr/share/icons/Win2K \
    --ro-bind $U/usr/local/bin /usr/local/bin \
    --ro-bind $U/usr/share/paneless /usr/share/paneless \
    --ro-bind $SH/usr/share/paneless/shell2 /tmp/shell2-share --setenv PANELESS_SHELL2_SHARE /tmp/shell2-share \
    --ro-bind $P/explorer/rootfs/usr/lib/paneless-explorer /tmp/lib-explorer --setenv PANELESS_EXPLORER_DIR /tmp/lib-explorer \
    --ro-bind $SH/usr/lib/paneless-shell2 /tmp/lib-shell2 --setenv PANELESS_SHELL2_LIB /tmp/lib-shell2 \
    --ro-bind /var/tmp/paneless-build/upper/usr/share/wine/fonts /usr/share/fonts/truetype/wine \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    $EXTRA_BINDS \
    --bind $TF /tmp/x --bind $T /tmp/s \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 --setenv GSETTINGS_BACKEND keyfile \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /tmp/s/bin:/usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; (xfconfd >/dev/null 2>&1 &); ${NOMARCO:+:} LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/s/marco.log 2>&1 & while true; do if read -r line < /tmp/s/cmdfifo; then bash -c \"\$line\" >>/tmp/s/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid; sleep 3; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
win) # win.sh NAME -> geometry x,y,w,h of the frame (client + marco decorations)
  export DISPLAY=$(cat $T/display); id=; for w in $(xdotool search --name "^$2\$"); do xprop -id $w _NET_FRAME_EXTENTS 2>/dev/null | grep -q = && id=$w; done; [ -z "$id" ] && id=$(xdotool search --onlyvisible --name "^$2\$" | tail -1); [ -z "$id" ] && { echo nowin; exit 1; }
  xdotool windowmove $id ${3:-20} ${4:-20}; sleep 0.5; xwininfo -id $id -frame 2>/dev/null | head -0
  eval $(xdotool getwindowgeometry --shell $id); echo $X,$Y,$WIDTH,$HEIGHT;;
winshot) # winshot NAME out.png : the window incl. marco frame
  export DISPLAY=$(cat $T/display); id=; for w in $(xdotool search --name "^$2\$"); do xprop -id $w _NET_FRAME_EXTENTS 2>/dev/null | grep -q = && id=$w; done; [ -z "$id" ] && id=$(xdotool search --onlyvisible --name "^$2\$" | tail -1); [ -z "$id" ] && { echo nowin; exit 1; }
  eval $(xdotool getwindowgeometry --shell $id)
  ext=$(xprop -id $id _NET_FRAME_EXTENTS | grep = | sed 's/.*= //; s/,//g'); set -- "$@" ; read l r t b <<< "$ext"
  [ -z "$l" ] && { l=0; r=0; t=0; b=0; }
  import -window root -crop $((WIDTH+l+r))x$((HEIGHT+t+b))+$((X-l))+$((Y-t)) +repage "$3";;
kill) pkill -f "^/usr/bin/python3 -I /tmp/s/bin/$2" ; true;;
open) # open NAME 'cmd args' : kill previous instance of NAME, run cmd in the session
  # marco sometimes exits when a focused client is killed: bring it back first
  DISPLAY=$(cat $T/display) xprop -root _NET_SUPPORTING_WM_CHECK | grep -q window || { timeout 5 bash -c "echo 'LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >>/tmp/s/marco.log 2>&1' > $T/cmdfifo"; sleep 1.5; }
  pkill -f "^/usr/bin/python3 -I /tmp/s/bin/$2"; sleep 0.3; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$3";;
key) export DISPLAY=$(cat $T/display); shift; xdotool "$@";;
stop) [ -f $T/bw.pid ] && kill $(cat $T/bw.pid) 2>/dev/null; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
