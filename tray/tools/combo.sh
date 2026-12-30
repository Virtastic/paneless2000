#!/bin/bash
# combo.sh PATCH...: for every patch that touches a file of mine, does it apply before / after tray/patches?
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.."; pwd)"; cd "$P"; C=/var/tmp/paneless-tray/combo
touches() { grep -E '^\+\+\+ ' "$1" | sed -E 's/^\+\+\+ (b\/)?//; s/[[:space:]].*//' | sort -u; }
fresh() { mkdir -p $C/t; find $C/t -mindepth 1 -delete; for f in $(cat tray/patches/*.patch | grep -E '^\+\+\+ ' | sed 's/^+++ b\///'; touches "$1"); do [ -f "$f" ] && mkdir -p $C/t/$(dirname $f) && cp "$f" $C/t/$f; done; }
app() { (cd $C/t && patch -p1 -f --no-backup-if-mismatch < "$P/$1" > $C/log 2>&1); }
fails() { grep -E '^patching|FAILED' $C/log | grep -B1 FAILED | grep -v '^--' | sed 's/patching file //' | tr '\n' ' ' | cut -c1-230; }
for p; do hit=; for t in $(touches $p); do grep -qxF -- "+++ b/$t" tray/patches/*.patch && hit="$hit ${t##*/}"; done; [ -z "$hit" ] && continue
  fresh $p; if app $p; then s=pending; else echo "$p:$hit: does not apply to the tree (merged or out of date)"; continue; fi
  a=ok; for m in tray/patches/*.patch; do app $m || a="$a; ${m##*/} FAILS: $(fails)"; done
  fresh $p; for m in tray/patches/*.patch; do app $m || echo "??? $m"; done; b=ok; app $p || b="FAILS: $(fails)"
  echo "$p:$hit"; echo "    theirs first, then mine: $a"; echo "    mine first, then theirs: $b"; done
