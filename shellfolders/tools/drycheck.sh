#!/bin/bash
# dry-run our patches against the current tree: each alone, in sequence, and together with other waiting patches
# usage: tools/drycheck.sh [--ours-first] [other patches, relative to the project root ...]
# works in a new directory each time (printed at the end) and removes nothing
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; W=$(mktemp -d /tmp/paneless-scratch/sf/dry-XXXXXX); S=$W/tree; mkdir "$S"
FIRST=0; [ "$1" = --ours-first ] && { FIRST=1; shift; }
OURS=("$P"/shellfolders/patches/[01]*.patch); O=(); for f in "$@"; do O+=("$P/$f"); done
for f in "${OURS[@]}"; do (cd "$P" && patch -p1 --dry-run -f < "$f" >"$W/log" 2>&1) && echo "alone ok   ${f##*/}" || { echo "alone FAIL ${f##*/}"; cat "$W/log"; }; done
cat "${OURS[@]}" "${O[@]}" | sed -nE 's#^(---|\+\+\+) "?[ab]/([^	"]*).*#\2#p' | sort -u | while IFS= read -r x; do [ -f "$P/$x" ] && mkdir -p "$S/$(dirname "$x")" && cp -a "$P/$x" "$S/$x"; done
if [ $FIRST = 1 ]; then ALL=("${OURS[@]}" "${O[@]}"); else ALL=("${O[@]}" "${OURS[@]}"); fi
for f in "${ALL[@]}"; do patch -p1 -f --no-backup-if-mismatch -r - -d "$S" < "$f" >"$W/log" 2>&1 && echo "seq ok     ${f#$P/}" || { echo "seq FAIL   ${f#$P/}"; grep FAILED "$W/log"; }; done
echo "tree: $S"
