#!/bin/bash
# run-image.sh orig|new : like run.sh, but in a bwrap sandbox laid out like the image: the C:\ root
# folders exist at / as branding's symlinks (/WINNT, /Program Files, /Documents and Settings).
T=$(cd "$(dirname "$0")/.." && pwd); P=$(dirname "$T")
DC=/ment2k-drive-c                      # stands in for /usr/share/ment2k/drive-c (host /usr is read-only)
a=(--tmpfs /)
for e in /*; do
  [ "$e" = /tmp ] && continue
  if [ -L "$e" ]; then a+=(--symlink "$(readlink "$e")" "$e"); elif [ -d "$e" ]; then a+=(--dev-bind "$e" "$e"); fi
done
a+=(--dev-bind /tmp /tmp --ro-bind "$P/branding/rootfs/usr/share/ment2k/drive-c" $DC
    --symlink $DC/WINNT /WINNT --symlink "$DC/Program Files" "/Program Files"
    --symlink "$DC/Documents and Settings" "/Documents and Settings")
exec bwrap "${a[@]}" env MENT2K_DRIVE_C=$DC CMDS="${CMDS:-}" bash -c '
  export MENT2K_EXPLORER_DIR='"'$P/explorer/rootfs/usr/lib/ment2k-explorer'"'
  H='"'$T/work/home'"'; rm -rf "$H"; mkdir -p "$H/.config" "$H/My Documents"
  export HOME=$H USER=user; unset XDG_CONFIG_HOME
  cd "$H" && python3 '"'$T/tools/drive.py' '$T/work/$1' \"\${CMDS:-$T/tools/cmds-image.txt}\""
