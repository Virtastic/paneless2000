#!/bin/bash
# AFTER layer = copy of BEFORE layer + perf/patches applied + perf/rootfs + finalize.py. usage: mkafter.sh BEFORE AFTER [nopatch]
set -e; S=/tmp/paneless-scratch; PF="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
rm -rf "$2"; cp -a "$1" "$2"
[ "$3" = nopatch ] || for p in "$PF"/patches/*.diff; do [ -f "$p" ] || continue
  case $p in *01-build*|*11-smoke*) continue ;; *09-utilman*) [ -e "$2/usr/local/bin/paneless-utilman" ] || continue ;; esac
  # patches are against the build tree (ws/rootfs/...); the layer has the rootfs contents at /
  sed -E 's#^(---|\+\+\+) ([ab])/([^/ ]+/)*rootfs/#\1 \2/#' "$p" | patch -d "$2" -p1 -s --no-backup-if-mismatch || echo "patch failed: $p"; done
cp -a "$PF/rootfs/." "$2/"
bwrap --ro-bind $S/tf/full / --dev /dev --proc /proc --bind "$2" /mnt python3 -B /mnt/usr/local/lib/paneless/perf/finalize.py --root /mnt
