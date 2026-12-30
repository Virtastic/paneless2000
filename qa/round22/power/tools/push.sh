#!/bin/bash
# push.sh MACHINE: puts everything of this folder into a test machine, as the merge would
Q=$(cd "$(dirname "$0")/.." && pwd); T=$Q/../../../update/tests/vm/t.sh; D=/var/tmp/paneless-update/serve/r22/power; X=$(mktemp -d "${TMPDIR:-/tmp}/r22push.XXXX")
mkdir -p "$X/usr/share/plymouth/themes/paneless"
for d in "$Q"/rootfs/rootfs "$Q"/rootfs/*/rootfs; do cp -a "$d/." "$X/"; done     # the first is the part "rootfs" itself
cp "$Q"/plymouth/paneless.script "$Q"/plymouth/rendered/*.png "$X/usr/share/plymouth/themes/paneless/"
tar -C "$X" --owner=0 --group=0 --no-same-permissions -cf "$D/all.tar" . && rm -r "$X"
"$T" "$1" r "curl -s http://10.0.2.2:8157/r22/power/all.tar | tar -C / --no-overwrite-dir --keep-directory-symlink -xf - && systemctl daemon-reload && echo pushed" 60
