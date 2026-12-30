#!/bin/bash
# Build the test tree: the project's current apps2 OE files + this folder's rootfs + this folder's edited copies (work/).
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P=$(dirname "$FD"); T=${1:-/var/tmp/paneless-oexpress/tree}
OE=$T/usr/share/paneless/oe
rm -rf "$T"; mkdir -p "$T/usr/share/paneless" "$T/opt/thunderbird"
cp -a "$P/apps2/rootfs/usr/share/paneless/oe" "$OE"
cp -a "$FD/rootfs/." "$T/"; [ -d "$FD/work" ] && cp -a "$FD/work/." "$T/"
for o in ${EXTRA:-}; do cp -a "$o/." "$T/"; done
cp -a "$OE/install/." "$T/opt/thunderbird/"
bash "$OE/oe-folder-names.sh" /var/tmp/paneless-oexpress/tbx/opt/thunderbird/omni.ja "$OE/locale/messenger.properties"
