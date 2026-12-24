#!/bin/bash
# take.sh <tree path>...: private copy of a tree file into work/ (edited) and base/ (pristine, for the diff)
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"
for f; do [ -e "$FD/base/$f" ] && continue; mkdir -p "$FD/base/$(dirname "$f")" "$FD/work/$(dirname "$f")"; cp -a "$P/$f" "$FD/base/$f"; cp -a "$P/$f" "$FD/work/$f"; echo "took $f"; done
