#!/bin/bash
# push.sh MACHINE: this folder's files into a test machine
Q=$(cd "$(dirname "$0")/.." && pwd); D=/var/tmp/paneless-update/serve/r22/power2; mkdir -p "$D"
t=$(mktemp -d); for d in "$Q"/rootfs/*/rootfs; do cp -a "$d/." "$t/"; done; chmod 755 "$t"; tar -C "$t" --owner=0 --group=0 -cf "$D/all.tar" .; rm -rf "$t"
"$Q/../../../update/tests/vm/t.sh" "$1" r "curl -s http://10.0.2.2:8157/r22/power2/all.tar | tar -C / --no-overwrite-dir --keep-directory-symlink -xf - && echo pushed" 30
