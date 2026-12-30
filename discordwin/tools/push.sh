#!/bin/bash
# put the current rootfs/ + patched paneless.cfg into the running harness (never through the layer it has mounted: that breaks its folders)
cd "$(dirname "${BASH_SOURCE[0]}")/.."; N=/tmp/paneless-scratch/dcw/run-${NAME:-disc}
NEW=$N/push tools/mklayer.sh new >/dev/null; tools/run.sh in 'cp -a /tmp/t/push/. /; gtk-update-icon-cache -q -f /usr/share/icons/hicolor; echo pushed'
