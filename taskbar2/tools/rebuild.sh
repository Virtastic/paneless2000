#!/bin/bash
# rebuild.sh [marco|panel]: patches from the source copies -> debs in taskbar2/*/debs -> unpacked into the test root
P="$(cd "$(dirname "$0")/../.." && pwd)"; B=/var/tmp/paneless-tray; $P/taskbar2/tools/genpkg.sh >/dev/null
one() { # kind script-dir work out
  $P/tray/tools/broot env SKIP_APT=1 FAKEROOT=1 WORK=/w/$2 bash /p/taskbar2/$1/build-$1.sh /w/$3 > $B/build-$1.out 2>&1
  grep -nE "FAILED|undefined|error:|(menu|window|tasklist-widget)\.c:.*warning:" $B/build-$1.out | cut -c1-250 | head; tail -1 $B/build-$1.out | cut -c1-300
  mkdir -p $P/taskbar2/$1/debs; rm -f $P/taskbar2/$1/debs/*; cp $B/$3/*.deb $P/taskbar2/$1/debs/; (cd $P/taskbar2/$1/debs && sha256sum *.deb > SHA256SUMS)
}
[ "$1" = panel ] || one marco mbuild debs-marco5 & [ "$1" = marco ] || one xfce4-panel pbuild debs-panel3 & wait
