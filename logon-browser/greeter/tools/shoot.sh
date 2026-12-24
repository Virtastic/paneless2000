#!/bin/bash
# Screenshot the greeter in --mock mode under Xvfb (no LightDM needed).
# Usage: tools/shoot.sh <WxH> <scale> <screen> <out.png> [extra greeter args]
# Env: MENT2K_FONTDIR (dir with tahoma.ttf/tahomabd.ttf), MENT2K_SHARE (dir containing themes/ and icons/)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
geom=$1 scale=$2 screen=$3 out=$4; shift 4
tmp=$(mktemp -d)
trap 'kill $XPID 2>/dev/null || true; rm -rf "$tmp"' EXIT
cat > "$tmp/fonts.conf" <<FC
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>
<dir>${MENT2K_FONTDIR:-/usr/share/fonts/truetype/wine}</dir><cachedir>$tmp/fc</cachedir></fontconfig>
FC
# let Xvfb pick a free display number (never draw on someone else's server)
Xvfb -displayfd 5 -screen 0 ${geom}x24 -nolisten tcp -dpi 96 5>"$tmp/dpy" >/dev/null 2>&1 & XPID=$!
for _ in $(seq 50); do [ -s "$tmp/dpy" ] && break; sleep 0.1; done
d=$(cat "$tmp/dpy"); [ -n "$d" ] || { echo "Xvfb failed" >&2; exit 1; }
unset WAYLAND_DISPLAY; export GDK_BACKEND=x11 DISPLAY=:$d FONTCONFIG_FILE=$tmp/fonts.conf MENT2K_GREETER_DATA=$here/rootfs/usr/share/ment2k-greeter
export MENT2K_NOBLINK=1 XDG_DATA_DIRS=${MENT2K_SHARE:-/usr/share}:/usr/share XDG_CACHE_HOME=$tmp/cache GTK_THEME=
python3 "$here/rootfs/usr/share/ment2k-greeter/ment2k-greeter.py" --mock --scale "$scale" --screen "$screen" --config /dev/null "$@" &
GP=$!
sleep "${MENT2K_WAIT:-3}"
import -window root "$out"
kill $GP 2>/dev/null || true
