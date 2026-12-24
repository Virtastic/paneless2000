#!/bin/bash
# take.sh MODULE/rootfs/PATH... : copy project files into rootfs/ of this area (kept by module) for editing
cd "$(dirname "$0")/.."; for f in "$@"; do [ -e "rootfs/$f" ] || { mkdir -p "rootfs/$(dirname "$f")"; cp -p "../../../$f" "rootfs/$f"; }; echo "rootfs/$f"; done
