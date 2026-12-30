#!/bin/bash
# Try the Outlook Express skin on an unpacked Thunderbird tarball under a private Xvfb (no root needed).
# Usage: test_oe.sh <thunderbird-dir> <WxH> <scale> <out.png> [extra seconds]
# Env: WORK (scratch dir, kept between runs), PANELESS_SHARE (XDG data dir with the PANELESS theme + Win2K icons),
#      FONTCONF (fontconfig file), HOOK (shell run against the display before the screenshot)
set -euo pipefail
here=$(cd "$(dirname "$0")/../.." && pwd)          # apps2/
TBSRC=$1 geom=$2 scale=$3 out=$4 extra=${5:-0}
WORK=${WORK:-$(mktemp -d)}
TB=$WORK/tb; PROF=$WORK/profile; FAKE=$WORK/root
[ -x "$TB/thunderbird" ] || cp -a --reflink=auto "$TBSRC" "$TB"
cp -a "$here/rootfs/usr/share/paneless/oe/install/." "$TB/"
# fake root: shipped files with their absolute file:/// paths pointed at it
rm -rf "$FAKE"; mkdir -p "$FAKE/usr/share/paneless"
cp -a "$here/rootfs/usr/share/paneless/oe" "$FAKE/usr/share/paneless/oe"
bash "$here/rootfs/usr/share/paneless/oe/oe-folder-names.sh" "$TB/omni.ja" "$FAKE/usr/share/paneless/oe/locale/messenger.properties"
[ "${KEEP_PROFILE:-0}" = 1 ] || { rm -rf "$PROF"; mkdir -p "$PROF"; }
[ "${PREPARE_ONLY:-0}" = 1 ] && { echo "prepared: $TB (PANELESS_ROOT=$FAKE)"; exit 0; }
Xvfb -displayfd 5 -screen 0 ${geom}x24 -nolisten tcp -dpi $((96 * scale)) 5>"$WORK/dpy" >/dev/null 2>&1 & XPID=$!
trap 'kill $TBPID 2>/dev/null; kill $WMPID 2>/dev/null; sleep 1; kill $XPID 2>/dev/null || true' EXIT
for _ in $(seq 50); do [ -s "$WORK/dpy" ] && break; sleep 0.1; done
export DISPLAY=:$(cat "$WORK/dpy")
WMPID=
if [ -n "${WM:-}" ]; then (eval "$WM") >"$WORK/wm.log" 2>&1 & WMPID=$!; sleep 1; fi
(
  unset WAYLAND_DISPLAY
  export GDK_BACKEND=x11 MOZ_ENABLE_WAYLAND=0 GDK_SCALE=$scale
  [ -n "${FONTCONF:-}" ] && export FONTCONFIG_FILE=$FONTCONF
  export PANELESS_ROOT=$FAKE GTK_THEME=${GTK_THEME:-PANELESS}
  export XDG_DATA_DIRS=${PANELESS_SHARE:-/usr/share}:/usr/share XDG_CONFIG_HOME=$WORK/cfg XDG_CACHE_HOME=$WORK/cache
  export MOZ_CRASHREPORTER_DISABLE=1
  exec "$TB/thunderbird" --no-remote --profile "$PROF"
) >"$WORK/tb.log" 2>&1 & TBPID=$!
sleep $((15 + extra))
[ -n "${HOOK:-}" ] && bash -c "$HOOK"
import -window root "$out"
for w in $(xdotool search --onlyvisible --class thunderbird 2>/dev/null); do
  echo "window title: $(xdotool getwindowname "$w")"; done
echo "log: $WORK/tb.log"
