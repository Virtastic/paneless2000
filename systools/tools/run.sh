#!/bin/bash
# systools test harness: Xvfb (-displayfd, never an existing display) + marco + PANELESS theme, apps run
# inside bwrap over the extracted image root (read-only), with a throw-away home and the MOCK backends.
# usage: run.sh start [scale] | cmd 'shell line' | shot out.png | stop
# env: SYSTOOLS_ENV (harness dir with root/themes, fonts, marco, sysroot, schemas), FULL (image root)
S=/tmp/paneless-scratch
E=${SYSTOOLS_ENV:-$S/systools/env}
F=${FULL:-$S/tf/full}
HERE=$(cd "$(dirname "$0")/.." && pwd)            # systools/
P=$(dirname "$HERE")                               # project root
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$E/dispno >/dev/null 2>&1 & echo $! > $E/xvfb.pid
  for i in $(seq 50); do [ -s $E/dispno ] && break; sleep 0.1; done
  D=:$(cat $E/dispno); echo $D > $E/display
  rm -f $E/cmdfifo; mkfifo $E/cmdfifo; : > $E/cmd.log
  rm -rf $E/home; mkdir -p $E/home/.config/gtk-3.0 $E/home/Desktop $E/home/.cache/thumbnails/normal \
      $E/home/.local/share/Trash/files $E/home/Documents $E/home/Pictures
  # some fake data so Disk Cleanup / Backup have something to show (all inside the throw-away home)
  head -c 3000000 /dev/urandom > $E/home/.cache/thumbnails/normal/a.png
  head -c 1200000 /dev/urandom > $E/home/.local/share/Trash/files/old-report.doc
  head -c 700000 /dev/urandom > $E/home/.cache/fontconfig-x.cache 2>/dev/null || true
  mkdir -p $E/home/.cache/mozilla/firefox/ab12cd34.default-release/cache2/entries
  for i in 1 2 3 4 5 6; do head -c 4000000 /dev/urandom > $E/home/.cache/mozilla/firefox/ab12cd34.default-release/cache2/entries/E$i; done
  head -c 900000 /dev/urandom > $E/home/.cache/old-session.tmp; touch -d '20 days ago' $E/home/.cache/old-session.tmp
  echo "hello" > $E/home/Documents/letter.txt; head -c 200000 /dev/urandom > $E/home/Pictures/photo.jpg
  printf "[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n" > $E/home/.config/gtk-3.0/settings.ini
  bwrap --unshare-pid --ro-bind $F / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --ro-bind /sys /sys \
    --tmpfs /home --bind $E/home /home/User --ro-bind $E/passwd /etc/passwd --ro-bind $E/group /etc/group \
    --ro-bind $E/root/usr/share/themes /usr/share/themes \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind /var/tmp/paneless-build/upper/usr/share/wine/fonts /usr/share/fonts/truetype/wine \
    --ro-bind $E/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $E/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $HERE/rootfs /tmp/sys --ro-bind $HERE/tools /tmp/sys-tools \
    $EXTRA_BINDS \
    --bind $E /tmp/x \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 --setenv GSETTINGS_BACKEND keyfile \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /tmp/sys/usr/local/bin:/usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 --setenv PANELESS_SYSTOOLS_MOCK 1 --setenv PANELESS_SYSTOOLS_LIB /tmp/sys/usr/lib/paneless-systools --setenv PANELESS_SYSTOOLS_HELPER /tmp/sys/usr/libexec/paneless-systools-helper \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/x/marco.log 2>&1 & while true; do if read -r line < /tmp/x/cmdfifo; then bash -c \"\$line\" >>/tmp/x/cmd.log 2>&1 & fi; done" >$E/bw.log 2>&1 &
  echo $! > $E/bw.pid; sleep 3; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $E/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $E/display) import -window root "$2";;
key) shift; DISPLAY=$(cat $E/display) xdotool "$@";;
stop) [ -f $E/bw.pid ] && pkill -P $(cat $E/bw.pid) 2>/dev/null; [ -f $E/bw.pid ] && kill $(cat $E/bw.pid) 2>/dev/null
      [ -f $E/xvfb.pid ] && kill $(cat $E/xvfb.pid) 2>/dev/null; rm -f $E/bw.pid $E/xvfb.pid; true;;
esac
