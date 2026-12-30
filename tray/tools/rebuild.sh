#!/bin/bash
# rebuild.sh: patches from the source copy -> debs in /var/tmp/paneless-tray/debs -> test root ("b" state)
D="$(dirname "${BASH_SOURCE[0]}")"; "$D/genpanel.sh" >/dev/null
"$D/broot" env SKIP_APT=1 FAKEROOT=1 WORK=/w/pbuild bash /p/tray/xfce4-panel/build-xfce4-panel.sh /w/debs > /var/tmp/paneless-tray/build.out 2>&1
grep -nE "FAILED|undefined|error:|\.\./.*warning: (unused v|impl|incomp)" /var/tmp/paneless-tray/build.out | cut -c1-250 | head; tail -1 /var/tmp/paneless-tray/build.out | cut -c1-300
PANELDEBS=/var/tmp/paneless-tray/debs "$D/sync.sh" b
