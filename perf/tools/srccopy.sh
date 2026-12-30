#!/bin/bash
# private copies (a = current tree, b = edited) of the files perf/ patches. usage: srccopy.sh [a|both]
P="$(cd "$(dirname "$0")/../.." && pwd)"; W=/tmp/paneless-scratch/perf/src
FILES="network/rootfs/usr/lib/paneless/network/panelessnet/tray.py everyday/rootfs/usr/local/bin/paneless-tray
everyday/rootfs/usr/local/bin/paneless-welcome screensavers/rootfs/usr/local/bin/paneless-screensaver-lockd
filedlg/rootfs/usr/local/lib/paneless/filedlg/paneless-balloon filedlg/rootfs/etc/xdg/autostart/paneless-balloon.desktop
fonts/rootfs/usr/local/bin/paneless-hidpi
shell2/rootfs/usr/lib/paneless-shell2/session-setup helpbtn/rootfs/usr/lib/python3/dist-packages/paneless_helpbtn.py keys/rootfs/usr/local/bin/paneless-utilman apps/rootfs/usr/local/bin/paneless-cpl build.sh chroot-setup.sh"
for d in $([ "$1" = a ] && echo a || echo a b); do for f in $FILES; do mkdir -p "$W/$d/$(dirname $f)"; cp -p "$P/$f" "$W/$d/$f"; done; done; ls $W
