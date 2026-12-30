#!/bin/bash
# rebuild.sh: patch from the working copy -> debs (in the private build root) -> animations/marco/debs
H="$(cd "$(dirname "$0")" && pwd)"; W=/var/tmp/paneless-anim; "$H/mkpatch.sh"
"$H/../tools/broot" env SKIP_APT=1 FAKEROOT=1 WORK=/w/mbuild bash /p/animations/marco/build-marco.sh /w/debs-marco6 > $W/build-marco.out 2>&1
grep -nE "FAILED|undefined|error:|(effects|window)\.c:.*warning:" $W/build-marco.out | cut -c1-250 | head; tail -4 $W/build-marco.out | cut -c1-300
mkdir -p "$H/debs"; rm -f "$H"/debs/*; cp $W/debs-marco6/*.deb "$H/debs/" && (cd "$H/debs" && sha256sum *.deb > SHA256SUMS)
