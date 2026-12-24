#!/bin/bash
# cmdregress.sh OUTDIR: runs every tests/cmd-*.in again and compares with its .out (times, serial number, process ids left out)
cd "$(dirname "$0")/.."; norm() { sed -E 's/[0-9]{2}:[0-9]{2}[ap]?//g; s/Serial Number is .*//; s/\[1\] [0-9]+//' "$1"; }
for f in tests/cmd-*.in; do t=$(basename $f .in); bash tools/cmdrun.sh $f > "$1/$t.new" 2>&1
  if diff <(norm tests/$t.out) <(norm "$1/$t.new") > "$1/$t.diff"; then echo "$t same"; else echo "$t differs"; head -12 "$1/$t.diff"; fi; done
