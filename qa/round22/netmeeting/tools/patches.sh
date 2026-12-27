#!/bin/bash
# patches.sh: a patch for every changed file that the tree has already
H=$(cd "$(dirname "$0")/.." && pwd); P=$(cd "$H/../../.." && pwd); mkdir -p "$H/patches"; rm -f "$H"/patches/*.patch; cd "$H/rootfs"
find . -type f -printf '%P\n' | sort | while read -r f; do [ -f "$P/$f" ] && ! cmp -s "$P/$f" "$f" && diff -u --label "a/$f" --label "b/$f" "$P/$f" "$f" > "$H/patches/$(basename "$f").patch"; done
cd "$P"; for p in "$H"/patches/*.patch; do patch -p1 --dry-run -s < "$p" && echo "ok $(basename "$p")"; done
