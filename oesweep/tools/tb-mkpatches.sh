#!/bin/bash
# makes patches/10-*.patch .. from work/ (edited copies) against the project; checks that they apply
cd "$(dirname "$0")/../.."; rm -f oesweep/patches/1[0-9]-oe-*.patch; n=10
mk() { local name=$1; shift; : > "oesweep/patches/$n-$name.patch"; for f in "$@"; do diff -u --label "a/$f" --label "b/$f" "$f" "oesweep/work/$f" >> "oesweep/patches/$n-$name.patch"; done
  patch -p1 --dry-run -s < "oesweep/patches/$n-$name.patch" && echo "$n-$name ok ($(grep -c '^@@' "oesweep/patches/$n-$name.patch") hunks)"; n=$((n+1)); }
mk oe-loader apps2/rootfs/usr/share/paneless/oe/install/paneless.cfg
R=rootfs/usr/share/paneless/oe; for f in $(cd oesweep/work && find $R -type f | sort); do mk "oe-$(basename "$f" | sed 's/\..*//')" "$f"; done
