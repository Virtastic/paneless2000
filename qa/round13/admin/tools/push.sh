#!/bin/bash
# push.sh: this round's files into the test machine
cd "$(dirname "$0")/.."
tar -C rootfs-changes/admintools/rootfs --owner=0 --group=0 -cf /var/tmp/paneless-winapps/serve13/admin/a.tar . ; tar -C rootfs-changes/toolsreal/rootfs --owner=0 --group=0 -cf /var/tmp/paneless-winapps/serve13/admin/b.tar .
tar -C rootfs-changes/cpl2/rootfs --owner=0 --group=0 -cf /var/tmp/paneless-winapps/serve13/admin/c.tar .
tools/g.sh r 'cd /tmp/n; for t in a b c; do curl -sO http://10.0.2.2:8160/admin/$t.tar; tar -C / --no-overwrite-dir -xf $t.tar && echo ok $t; done' 30
