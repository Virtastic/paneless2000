#!/bin/bash
# test-wine-look-deb.sh WBUILD NEW.deb OLD.deb...: wine-paneless-look over wine-ment2k-look, in a throw-away overlay of the build root with Ubuntu's real Wine packages.
# CUTS=n power cuts per OLD (default 12). The overlay (WBUILD/deb-test.*) stays. WBUILD = folder with base/, upper/ and debs/ (winelook/INTEGRATION.md, "Wine updates"). For every OLD: go over, cut off at every step, failed unpacking, remove.
set -eu; W=$(realpath "$1"); NEW=$(realpath "$2"); shift 2
T=$(mktemp -d "$W/deb-test.XXXX"); mkdir -p "$T/up" "$T/wk" "$T/debs"
cp "$NEW" "$T/debs/new.deb"; i=0; for o; do i=$((i+1)); cp "$o" "$T/debs/old$i.deb"; done
cp "$W"/debs/{libwine,wine64,wine,wine-common,fonts-wine}_*.deb "$T/debs/"; cp "$(dirname "$0")/test-wine-look-inside.py" "$T/debs/inside.py"
exec bwrap --unshare-user --uid 0 --gid 0 --unshare-ipc --unshare-pid --overlay-src "$W/base" --overlay-src "$W/upper" --overlay "$T/up" "$T/wk" / \
  --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --bind "$T/debs" /mnt --setenv PATH /usr/sbin:/usr/bin:/sbin:/bin --setenv HOME /root --setenv LC_ALL C.UTF-8 \
  --unsetenv LD_PRELOAD --setenv CUTS "${CUTS:-12}" python3 -I /mnt/inside.py
