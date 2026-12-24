#!/bin/bash
# do other folders' pending patches (those that fit the current tree) still fit once perf/patches are applied, and the reverse?
shopt -s nullglob; P="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$P"; T=$(mktemp -d)
fl() { grep -hE '^--- a/' "$@" | sed 's/\t.*//; s#^--- a/##' | sort -u; }
mine=$(fl perf/patches/*.diff)
get() { for f in $2; do [ -e $1/$f ] || [ ! -e $f ] || { mkdir -p $1/$(dirname $f); cp -p $f $1/$f; }; done; }
for p in */patches/*.patch */patches/*.diff */*/patches/*.patch; do case $p in perf/*) continue;; esac
  common=$(comm -12 <(fl $p) <(echo "$mine")); [ -n "$common" ] || continue
  patch -p1 --dry-run -s -f < $p >/dev/null 2>&1 || continue
  rm -rf $T/m; mkdir $T/m; get $T/m "$mine $(fl $p)"; for q in perf/patches/*.diff; do patch -d $T/m -p1 -s -f --no-backup-if-mismatch < $q || echo "?? $q"; done
  patch -d $T/m -p1 --dry-run -s -f < $p >/dev/null 2>&1 && a=ok || a=CLASH
  rm -rf $T/m; mkdir $T/m; get $T/m "$mine $(fl $p)"; patch -d $T/m -p1 -s -f --no-backup-if-mismatch < $p; b=ok
  for q in perf/patches/*.diff; do patch -d $T/m -p1 -s -f --no-backup-if-mismatch < $q >/dev/null 2>&1 || b="CLASH($(basename $q))"; done
  echo "after mine: $a | before mine: $b | $p | $(echo $common | xargs -n1 basename | paste -sd,)"
done; rm -rf $T
