#!/bin/bash
# push.sh NAME: lay everything below rootfs/ over my test machine
H=$(cd "$(dirname "$0")" && pwd); V=/var/tmp/paneless-update/serve/r24/controls; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
for r in "$H"/rootfs/*/; do [ -d "$r/rootfs" ] && cp -a "$r/rootfs/." "$T/"; done; [ -d "$H/rootfs/rootfs" ] && cp -a "$H/rootfs/rootfs/." "$T/"
find "$T" -name __pycache__ -prune -exec rm -rf {} +
(cd "$T" && find . \( -type f -o -type l \) -print0 | tar czf "$V/all.tgz" --owner=0 --group=0 --mode='u=rwX,go=rX' --null -T -)
"$H/../../../update/tests/vm/t.sh" "$1" r 'curl -s http://10.0.2.2:8157/r24/controls/all.tgz | tar xzf - -C / --no-overwrite-dir; echo pushed $?' 30
