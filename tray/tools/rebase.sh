#!/bin/bash
# rebase.sh: the tree changed under tray/work/a: merge the change into tray/work/b (3-way), then rebuild and check the patches
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.."; pwd)"; cd "$P"; O=$(mktemp)
for f in $(cd tray/work/a; find . -type f); do cmp -s tray/work/a/$f $f && continue
  if diff3 -m tray/work/b/$f tray/work/a/$f $f > $O; then cat $O > tray/work/b/$f; cp $f tray/work/a/$f; echo "rebased $f"; else echo "CONFLICT $f"; grep -n -A12 '^<<<<<<<' $O; fi; done; rm $O
tray/tools/mkpatches.sh; tray/tools/verify.sh
