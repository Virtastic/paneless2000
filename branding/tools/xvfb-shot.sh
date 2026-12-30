#!/bin/bash
# xvfb-shot.sh <out.png> <seconds> <command...>  - run a GTK3 command on Xvfb :96 with the
# PANELESS theme + Win2K icons from the build layer and screenshot the root window.
out=$1; wait=$2; shift 2
L=/var/tmp/paneless-build/upper/usr/share
[ -e /tmp/.X11-unix/X96 ] || { Xvfb :96 -screen 0 1024x768x24 >/dev/null 2>&1 & sleep 1; }
unset WAYLAND_DISPLAY; export GDK_BACKEND=x11 DISPLAY=:96 GTK_THEME=PANELESS XDG_DATA_DIRS="$L:/usr/share" NO_AT_BRIDGE=1
mkdir -p /tmp/paneless-scratch/xcfg/gtk-3.0
printf '[Settings]\ngtk-icon-theme-name=Win2K\ngtk-font-name=Tahoma 8\ngtk-xft-antialias=0\n' > /tmp/paneless-scratch/xcfg/gtk-3.0/settings.ini
export XDG_CONFIG_HOME=/tmp/paneless-scratch/xcfg
"$@" 2>>/tmp/paneless-scratch/xvfb-stderr.log & pid=$!
sleep "$wait"
import -window root "$out"
kill $pid 2>/dev/null; wait $pid 2>/dev/null
