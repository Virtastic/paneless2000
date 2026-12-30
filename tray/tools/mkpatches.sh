#!/bin/bash
# mkpatches.sh: tray/patches/*.patch from tray/work/{a,b}, then check that they apply to the current tree
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.."; pwd)"; cd "$P/tray/work"; O=../patches; TF=theme-fixes/rootfs; N=network/rootfs/usr/lib/paneless/network/panelessnet
for f in $(cd a; find . -type f); do cmp -s a/$f $P/$f || echo "BASE CHANGED: $f"; done
mk() { local o=$O/$1; shift; : > $o; for f; do diff -u --label a/$f --label b/$f a/$f b/$f >> $o; done; }
mk 01-theme-tray-geometry.patch $TF/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css $TF/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml
mk 02-paneless-tray.patch everyday/rootfs/usr/local/bin/paneless-tray
mk 03-network-tray.patch $N/tray.py $N/app.py
mk 04-show-clock.patch shell2/rootfs/usr/lib/paneless-shell2/taskbar.py
mk 05-icon-switches.patch cpl2/rootfs/usr/lib/paneless/cpl2/power.py cpl2/rootfs/usr/local/bin/paneless-cpl2 apps/rootfs/usr/local/bin/paneless-cpl $N/status.py
mk 06-build.patch build.sh chroot-setup.sh
cd "$P"; for p in tray/patches/*.patch; do patch -p1 --dry-run < $p > /tmp/dry.$$ 2>&1 && echo "ok   $p ($(grep -c '^@@' $p) hunks)" || { echo "FAIL $p"; cat /tmp/dry.$$; }; grep -i fuzz /tmp/dry.$$; done; rm -f /tmp/dry.$$
