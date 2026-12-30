#!/bin/bash
# mk01.sh EDITED_DIR : patch 01 for both copies of the Internet Explorer files (rootfs/ ships, oesweep/rootfs/ must stay equal). Run from the project folder.
W=$1; for b in rootfs oesweep/rootfs; do (cd "$W" && find . -type f -not -path './skin/pdf/*') | sort | while read -r f; do f=${f#./}
diff -u --label "a/$b/usr/share/paneless/ie5/$f" --label "b/$b/usr/share/paneless/ie5/$f" "$b/usr/share/paneless/ie5/$f" "$W/$f"; done; done; true
