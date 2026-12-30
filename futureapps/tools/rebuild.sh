#!/bin/bash
# build the modules inside a running harness and copy them into rootfs
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; T=/tmp/paneless-scratch/fa/t-${NAME:-a}
rm -rf $T/so; "$FD/tools/run.sh" cmd "bash /tmp/fd/tools/build-so.sh"; for i in $(seq 40); do [ -s $T/so/gio/libpanelessapps4.so ] && break; sleep .25; done; sleep .5
cp -r $T/so/* "$FD/rootfs/usr/local/lib/paneless/futureapps/"; tail -4 $T/cmd.log
