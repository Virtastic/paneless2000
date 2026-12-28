#!/bin/bash
# take.sh FILE...: copies project files (paths from the project's top) to rootfs/ here, once, to be changed here
cd "$(dirname "$0")/../../.." || exit 1
for f in "$@"; do d="qa/round24/controls/rootfs/$f"; [ -e "$d" ] && continue; mkdir -p "$(dirname "$d")"; cp -a "$f" "$d"; done
