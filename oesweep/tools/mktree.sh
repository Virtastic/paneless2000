#!/bin/bash
# "cur" layer = the project's current files of both programs (as chroot-setup.sh copies them) + our edited copies (work/) + our rootfs/
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P=$(dirname "$FD"); W=/var/tmp/paneless-oesweep; T=$W/cur-${APP:-ff}
rm -rf "$T.new"; mkdir -p "$T.new"; T=$T.new
one() { [ -d "$P/$1" ] && cp -a "$P/$1/." "$T/"; [ -d "$FD/work/$1" ] && cp -a "$FD/work/$1/." "$T/"; true; }
for r in rootfs apps2/rootfs logon-browser/firefox/rootfs iefonts/rootfs inetcpl/rootfs oexpress/rootfs oedialogs/rootfs filedlg/rootfs; do
  [ -n "$BASE_ONLY" ] && { cp -a "$P/$r/." "$T/"; continue; }; one $r; done
for d in "$FD"/work/*/rootfs "$FD"/work/*/*/rootfs "$FD/work/rootfs"; do [ -z "$BASE_ONLY" ] && [ -d "$d" ] && cp -a "$d/." "$T/"; done   # our edited copies win over the folders they were merged from
[ -n "$BASE_ONLY" ] || cp -a "$FD/rootfs/." "$T/"
OE=$T/usr/share/paneless/oe; mkdir -p "$T/opt/thunderbird"; cp -a "$OE/install/." "$T/opt/thunderbird/"
bash "$OE/oe-folder-names.sh" $W/layer/opt/thunderbird/omni.ja "$OE/locale/messenger.properties" >/dev/null
OUT=${1:-$W/cur-${APP:-ff}}; if [ -n "$SYNC" ]; then cp -a "$T/." "$OUT/"; rm -rf "$T"; else rm -rf "$OUT"; mv "$T" "$OUT"; fi
