#!/bin/bash
# unpack.sh: this folder's debs into the test root
P="$(cd "$(dirname "$0")/../.." && pwd)"; R=/var/tmp/paneless-tray/root
for d in $P/taskbar2/*/debs/*.deb; do bsdtar -xOf $d "data.tar*" | bsdtar -x --no-same-owner -f - -C $R; done; strings $R/usr/lib/x86_64-linux-gnu/xfce4/panel/plugins/libtasklist.so | grep -c GTK_SHOW_WINDOW_MENU
