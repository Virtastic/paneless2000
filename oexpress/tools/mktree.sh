#!/bin/bash
# Build the test tree: the project's current apps2 OE files + this folder's rootfs + this folder's edited copies (work/).
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P=$(dirname "$FD"); T=${1:-/var/tmp/ment2k-oexpress/tree}
OE=$T/usr/share/ment2k/oe
rm -rf "$T"; mkdir -p "$T/usr/share/ment2k" "$T/opt/thunderbird"
cp -a "$P/apps2/rootfs/usr/share/ment2k/oe" "$OE"
cp -a "$FD/rootfs/." "$T/"; [ -d "$FD/work" ] && cp -a "$FD/work/." "$T/"
for o in ${EXTRA:-}; do cp -a "$o/." "$T/"; done
cp -a "$OE/install/." "$T/opt/thunderbird/"
bash "$OE/oe-folder-names.sh" /var/tmp/ment2k-oexpress/tbx/opt/thunderbird/omni.ja "$OE/locale/messenger.properties"
