#!/bin/bash
# push.sh     puts rootfs/ and the changed files of work/new/<module>/rootfs/ into the test machine
B=$(cd "$(dirname "$0")/.." && pwd); S=$B/work/push; rm -rf "$S"; mkdir -p "$S"
cp -a "$B/rootfs/." "$S/"; for d in "$B"/work/new/*/rootfs; do [ -d "$d" ] && cp -a "$d/." "$S/"; done
find "$S" -name __pycache__ -exec rm -r {} + ; tar -C "$S" --owner=0 --group=0 -czf "$B/work/srv/push.tgz" .
"$B/tools/vm.sh" 120 <<'P'
print(sh("cd / && curl -s http://10.0.2.2:8122/push.tgz | tar xzf - --no-same-permissions --keep-directory-symlink && systemctl reload polkit; echo pushed", False, 60))
P
