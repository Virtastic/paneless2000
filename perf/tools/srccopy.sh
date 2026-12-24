#!/bin/bash
# private copies (a = current tree, b = edited) of the files perf/ patches. usage: srccopy.sh [a|both]
P="$(cd "$(dirname "$0")/../.." && pwd)"; W=/tmp/ment2k-scratch/perf/src
FILES="network/rootfs/usr/lib/ment2k/network/ment2knet/tray.py everyday/rootfs/usr/local/bin/ment2k-tray
everyday/rootfs/usr/local/bin/ment2k-welcome screensavers/rootfs/usr/local/bin/ment2k-screensaver-lockd
filedlg/rootfs/usr/local/lib/ment2k/filedlg/ment2k-balloon filedlg/rootfs/etc/xdg/autostart/ment2k-balloon.desktop
fonts/rootfs/usr/local/bin/ment2k-hidpi
shell2/rootfs/usr/lib/ment2k-shell2/session-setup helpbtn/rootfs/usr/lib/python3/dist-packages/ment2k_helpbtn.py keys/rootfs/usr/local/bin/ment2k-utilman apps/rootfs/usr/local/bin/ment2k-cpl build.sh chroot-setup.sh"
for d in $([ "$1" = a ] && echo a || echo a b); do for f in $FILES; do mkdir -p "$W/$d/$(dirname $f)"; cp -p "$P/$f" "$W/$d/$f"; done; done; ls $W
