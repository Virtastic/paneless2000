#!/bin/bash
# builds xfdesktop from this area's build-xfdesktop.sh and patch in the private build root; result in rootfs/dragicons/xfdesktop/debs
A="$(cd "$(dirname "$0")/.." && pwd)"; P="$(cd "$A/../../.." && pwd)"; export W=/tmp/paneless-scratch/r11-frames/bw; T=$W/xtree
rm -rf "$T"; mkdir -p "$T"; ln -s /p/dragicons/xfdesktop/source "$T/source"; cp "$P"/dragicons/xfdesktop/3001*.patch "$A"/rootfs/dragicons/xfdesktop/{3002*.patch,build-xfdesktop.sh} "$T/"
"$P/animations/tools/broot" env SKIP_APT=1 FAKEROOT=1 WORK=/w/xbuild bash /w/xtree/build-xfdesktop.sh /w/debs-xfdesktop > $W/build-xfdesktop.out 2>&1
grep -nE "FAILED|error|fuzz" $W/build-xfdesktop.out | cut -c1-250 | head; tail -5 $W/build-xfdesktop.out | cut -c1-300; grep -n "icon-label.c.*warning" $W/xbuild/build.log
mkdir -p "$A/rootfs/dragicons/xfdesktop/debs"; cp $W/debs-xfdesktop/*.deb "$A/rootfs/dragicons/xfdesktop/debs/"; sha256sum "$A"/rootfs/dragicons/xfdesktop/debs/*.deb | sed "s,/.*/,,"
