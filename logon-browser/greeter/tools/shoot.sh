#!/bin/bash
# Screenshot the greeter in --mock mode under Xvfb (no LightDM needed).
# Usage: tools/shoot.sh <WxH> <scale> <screen> <out.png> [extra greeter args]
# Env: PANELESS_FONTDIR (dir with tahoma.ttf/tahomabd.ttf), PANELESS_SHARE (dir containing themes/ and icons/)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
geom=$1 scale=$2 screen=$3 out=$4; shift 4
tmp=$(mktemp -d)
trap 'kill $XPID 2>/dev/null || true; rm -rf "$tmp"' EXIT
cat > "$tmp/fonts.conf" <<FC
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>
<dir>${PANELESS_FONTDIR:-/usr/share/fonts/truetype/wine}</dir><cachedir>$tmp/fc</cachedir></fontconfig>
FC
# let Xvfb pick a free display number (never draw on someone else's server)
Xvfb -displayfd 5 -screen 0 ${geom}x24 -nolisten tcp -dpi 96 5>"$tmp/dpy" >/dev/null 2>&1 & XPID=$!
for _ in $(seq 50); do [ -s "$tmp/dpy" ] && break; sleep 0.1; done
d=$(cat "$tmp/dpy"); [ -n "$d" ] || { echo "Xvfb failed" >&2; exit 1; }
unset WAYLAND_DISPLAY; export GDK_BACKEND=x11 DISPLAY=:$d FONTCONFIG_FILE=$tmp/fonts.conf PANELESS_GREETER_DATA=$here/rootfs/usr/share/paneless-greeter
export PANELESS_NOBLINK=1 XDG_DATA_DIRS=${PANELESS_SHARE:-/usr/share}:/usr/share XDG_CACHE_HOME=$tmp/cache GTK_THEME=
python3 "$here/rootfs/usr/share/paneless-greeter/paneless-greeter.py" --mock --scale "$scale" --screen "$screen" --config /dev/null "$@" &
GP=$!
sleep "${PANELESS_WAIT:-3}"
import -window root "$out"
kill $GP 2>/dev/null || true
