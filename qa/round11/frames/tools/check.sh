#!/bin/bash
# applies every patch in order to a copy of the files they touch, then compares with rootfs/
cd "$(dirname "$0")/.."; H=$PWD; C=$(mktemp -d /tmp/paneless-scratch/r11-frames/chk.XXXX)
grep -h '^--- a/' patches/*.patch | cut -c7- | sort -u | while read -r f; do mkdir -p "$C/$(dirname "$f")"; cp -p "../../../$f" "$C/$f"; done
cd "$C" || exit; for p in "$H"/patches/*.patch; do patch -p1 --dry-run -s < "$p" && patch -p1 -s < "$p" && echo "ok $(basename "$p") $(grep -c '^+++ b/' "$p") files"; done
find . -type f | while read -r f; do cmp "$f" "$H/rootfs/$f"; done; rm -rf "$C"
# the changed files themselves: shell scripts through bash -n, Python files compiled in memory (no __pycache__)
cd "$H/rootfs" && find . -type f | while read -r f; do
  case "$(head -c 64 "$f" | head -1 | tr -d '\0')" in
    '#!'*bash*|'#!'*/sh*) bash -n "$f" || echo "BAD $f" ;;
    '#!'*python*) python3 -I -B -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' "$f" || echo "BAD $f" ;;
    *) case $f in *.py) python3 -I -B -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' "$f" || echo "BAD $f" ;; *.sh) bash -n "$f" || echo "BAD $f" ;; esac ;;
  esac; done; find . -name __pycache__; diff -rq rootfs/usr/share/paneless/ie5 oesweep/rootfs/usr/share/paneless/ie5 && echo "ie5 files in step"
