#!/bin/bash
# push.sh MACHINE: this folder's files into a test machine
Q=$(cd "$(dirname "$0")/.." && pwd); D=/var/tmp/ment2k-update/serve/r22/power2; mkdir -p "$D"
tar -C "$Q/rootfs/security/rootfs" --owner=0 --group=0 -cf "$D/all.tar" .
"$Q/../../../update/tests/vm/t.sh" "$1" r "curl -s http://10.0.2.2:8157/r22/power2/all.tar | tar -C / --no-overwrite-dir --keep-directory-symlink -xf - && echo pushed" 30
