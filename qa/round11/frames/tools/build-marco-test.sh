#!/bin/bash
# builds marco from this area's build-marco.sh and patches in the private build root (/w = scratch); result in bw/debs-marco and rootfs/animations/marco/debs
A="$(cd "$(dirname "$0")/.." && pwd)"; P="$(cd "$A/../../.." && pwd)"; export W=/tmp/paneless-scratch/r11-frames/bw; T=$W/tree
rm -rf "$T"; mkdir -p "$T/animations/marco"; for d in helpbtn wmpolish games2 hidpi2 taskbar2 keys; do ln -s /p/$d "$T/$d"; done
cp "$P"/animations/marco/10*.patch "$T/animations/marco/"; cp "$A"/rootfs/animations/marco/* "$T/animations/marco/" 2>/dev/null
"$P/animations/tools/broot" env SKIP_APT=1 FAKEROOT=1 WORK=/w/mbuild bash /w/tree/animations/marco/build-marco.sh /w/debs-marco > $W/build-marco.out 2>&1
grep -nE "FAILED|undefined|error:|fuzz|(frame|frames|theme|window)\.c:.*warning:" $W/build-marco.out | cut -c1-250 | head; tail -5 $W/build-marco.out | cut -c1-300
mkdir -p "$A/rootfs/animations/marco/debs"; cp $W/debs-marco/*.deb "$A/rootfs/animations/marco/debs/" && (cd "$A/rootfs/animations/marco/debs" && sha256sum *.deb > SHA256SUMS)
