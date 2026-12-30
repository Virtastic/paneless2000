#!/bin/bash
# verify.sh: current tree + tray/patches (really applied, in a scratch copy) must equal the files under test (tray/work/b)
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.."; pwd)"; C=/var/tmp/paneless-tray/combo/v; mkdir -p $C; find $C -mindepth 1 -delete; cd "$P"
for f in $(cat tray/patches/*.patch | grep -E '^\+\+\+ b/' | sed 's/^+++ b\///'); do mkdir -p $C/$(dirname $f); cp -p "$f" $C/$f; done
cd $C; for p in "$P"/tray/patches/*.patch; do patch -p1 --no-backup-if-mismatch < $p | grep -v '^patching'; done
n=0; for f in $(find . -type f); do cmp -s $f "$P/tray/work/b/$f" && n=$((n+1)) || echo "DIFFERS $f"; done; echo "$n files equal"
