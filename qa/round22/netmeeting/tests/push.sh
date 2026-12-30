#!/bin/bash
# push.sh NAME: all of our files into the test machine NAME (tests only)
H=$(cd "$(dirname "$0")/.." && pwd); T=$(cd "$H/../../../update/tests/vm" && pwd); S=/var/tmp/paneless-update/serve/r22/netmeeting; mkdir -p "$S"
L=(); for d in "$H"/rootfs/*/rootfs; do L+=(-C "$d" .); done
tar -czf "$S/files.tgz" --exclude=__pycache__ --owner=0 --group=0 "${L[@]}"; tar -czf "$S/tests.tgz" -C "$H/tests" .
"$T/t.sh" "$1" r 'cd /; curl -sf http://10.0.2.2:8157/r22/netmeeting/files.tgz | tar -xzf - --no-same-owner --no-overwrite-dir && mkdir -p /opt/nmt && curl -sf http://10.0.2.2:8157/r22/netmeeting/tests.tgz | tar -xzf - -C /opt/nmt --no-same-owner && chmod 755 /usr/local/bin/* && gtk-update-icon-cache -qf /usr/share/icons/Win2K && update-mime-database /usr/share/mime && update-desktop-database -q && echo pushed' 60
