#!/bin/bash
# diff the private copies a/ and b/ (srccopy.sh) into perf/patches/, one patch per subject, then dry-run them on the tree
P="$(cd "$(dirname "$0")/../.." && pwd)"; W=/tmp/ment2k-scratch/perf/src; O=$P/perf/patches; mkdir -p $O; rm -f $O/*.diff
cd $W; find b -name __pycache__ -exec rm -r {} + 2>/dev/null
mk() { local o=$1; shift; for f in "$@"; do diff -uN "a/$f" "b/$f"; done > $O/$o; [ -s $O/$o ] || rm $O/$o; }
mk 01-build-perf-finalize.diff build.sh chroot-setup.sh
mk 02-nettray-adaptive-poll.diff network/rootfs/usr/lib/ment2k/network/ment2knet/tray.py
mk 03-tray-events-only.diff everyday/rootfs/usr/local/bin/ment2k-tray
mk 04-lockd-no-poll.diff screensavers/rootfs/usr/local/bin/ment2k-screensaver-lockd
mk 05-balloon-on-demand.diff filedlg/rootfs/usr/local/lib/ment2k/filedlg/ment2k-balloon filedlg/rootfs/etc/xdg/autostart/ment2k-balloon.desktop
mk 06-hidpi-apply-cheap.diff fonts/rootfs/usr/local/bin/ment2k-hidpi
mk 07-login-early-exits.diff everyday/rootfs/usr/local/bin/ment2k-welcome shell2/rootfs/usr/lib/ment2k-shell2/session-setup
mk 08-helpbtn-no-ldconfig.diff helpbtn/rootfs/usr/lib/python3/dist-packages/ment2k_helpbtn.py
mk 10-cpl-early-handover.diff apps/rootfs/usr/local/bin/ment2k-cpl
mk 11-smoke-test-knows-finalize.diff qa/smoke/static_check.py
mk 09-utilman-argv.diff keys/rootfs/usr/local/bin/ment2k-utilman
T=$(mktemp -d); for p in $O/*.diff; do
  patch -d "$P" -p1 --dry-run -s < $p && echo "alone ok     $(basename $p)"
  for f in $(grep -hE '^--- a/' $p | cut -f1 | sed 's#^--- a/##'); do [ -e $T/$f ] || { mkdir -p $T/$(dirname $f); cp -p "$P/$f" $T/$f; }; done
  patch -d $T -p1 -s < $p && echo "in order ok  $(basename $p)"; done; rm -r $T
