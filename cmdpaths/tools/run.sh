#!/bin/bash
# run.sh orig|new : cmd transcript with the project's explorer shellns + branding drive-c table
T=$(cd "$(dirname "$0")/.." && pwd); P=$(dirname "$T")
export PANELESS_EXPLORER_DIR=$P/explorer/rootfs/usr/lib/paneless-explorer
export PANELESS_DRIVE_C=$P/branding/rootfs/usr/share/paneless/drive-c
H=${TESTHOME:-$T/work/home}
rm -rf "$H"; mkdir -p "$H/.config" "$H/My Documents"
export HOME=$H USER=user XDG_CONFIG_HOME= 
unset XDG_CONFIG_HOME
cd "$H" && python3 "$T/tools/drive.py" "$T/work/$1" "$T/tools/cmds.txt"
