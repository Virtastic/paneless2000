#!/bin/bash
# Try the IE5 skin on a copy of an installed Firefox under a private Xvfb (no root needed).
# Usage: tools/test_firefox.sh <WxH> <scale> <out.png> [url] [extra seconds]
# Env: FF_SRC (default /usr/lib/firefox), WORK (scratch dir), PANELESS_SHARE (themes/icons dir), FONTDIR
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
geom=$1 scale=$2 out=$3 url=${4:-} extra=${5:-0}
WORK=${WORK:-$(mktemp -d)}
FF=$WORK/ff; PROF=$WORK/profile
[ -x "$FF/firefox" ] || cp -a --reflink=auto "${FF_SRC:-/usr/lib/firefox}" "$FF"
install -Dm644 "$here/rootfs/usr/lib/firefox/defaults/pref/paneless-autoconfig.js" "$FF/defaults/pref/paneless-autoconfig.js"
install -Dm644 "$here/rootfs/usr/lib/firefox/paneless.cfg" "$FF/paneless.cfg"
install -Dm644 "$here/rootfs/etc/firefox/policies/policies.json" "$FF/distribution/policies.json"
sed -i "s|file:///usr/share/paneless|file://$here/rootfs/usr/share/paneless|g" "$FF/distribution/policies.json"
rm -rf "$PROF"; mkdir -p "$PROF"
Xvfb -displayfd 5 -screen 0 ${geom}x24 -nolisten tcp -dpi $((96 * scale)) 5>"$WORK/dpy" >/dev/null 2>&1 & XPID=$!
trap 'kill $FFPID 2>/dev/null; sleep 1; kill $XPID 2>/dev/null || true' EXIT
for _ in $(seq 50); do [ -s "$WORK/dpy" ] && break; sleep 0.1; done
cat > "$WORK/fonts.conf" <<FC
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>
<dir>${FONTDIR:-/usr/share/fonts/truetype/wine}</dir><cachedir>$WORK/fc</cachedir></fontconfig>
FC
(
  unset WAYLAND_DISPLAY
  export DISPLAY=:$(cat "$WORK/dpy") GDK_BACKEND=x11 MOZ_ENABLE_WAYLAND=0 GDK_SCALE=$scale
  export FONTCONFIG_FILE=$WORK/fonts.conf PANELESS_ROOT=$here/rootfs GTK_THEME=${GTK_THEME:-PANELESS}
  export XDG_DATA_DIRS=${PANELESS_SHARE:-/usr/share}:/usr/share XDG_CONFIG_HOME=$WORK/cfg XDG_CACHE_HOME=$WORK/cache
  export MOZ_CRASHREPORTER_DISABLE=1
  exec "$FF/firefox" --no-remote --profile "$PROF" --window-size "$(( ${geom%x*} / scale )),$(( ${geom#*x} / scale ))" ${url:+"$url"}
) >"$WORK/ff.log" 2>&1 & FFPID=$!
sleep $((12 + extra))
DISPLAY=:$(cat "$WORK/dpy") import -window root "$out"
for w in $(DISPLAY=:$(cat "$WORK/dpy") xdotool search --onlyvisible --class firefox 2>/dev/null); do
  echo "window title: $(DISPLAY=:$(cat "$WORK/dpy") xdotool getwindowname "$w")"; done
[ -n "${HOOK:-}" ] && DISPLAY=:$(cat "$WORK/dpy") bash -c "$HOOK"
echo "log: $WORK/ff.log"
