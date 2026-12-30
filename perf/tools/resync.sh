#!/bin/bash
# fresh private copies of the current tree with perf/patches applied to b/. Run before editing or re-making patches.
P="$(cd "$(dirname "$0")/../.." && pwd)"; W=/tmp/paneless-scratch/perf/src; T=$(mktemp -d)
cp "$P"/perf/patches/*.diff $T/; rm -rf $W; mkdir -p $W/a $W/b
for f in $(grep -hE '^--- a/' $T/*.diff | cut -f1 | sed 's#^--- a/##' | sort -u); do for d in a b; do mkdir -p $W/$d/$(dirname $f); cp -p "$P/$f" $W/$d/$f; done; done
for p in $T/*.diff; do patch -d $W/b -p1 -s --no-backup-if-mismatch < $p || echo "FAILED $(basename $p)"; done; rm -r $T
