#!/bin/bash
# working copies for keys/patches: wc.sh take FILE... | layer | diff NAME FILE...   (FILE = path relative to the project root)
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; K=/tmp/paneless-scratch/keys-t; W=$K/work
case "$1" in
take) shift; for f; do [ -e "$W/b/$f" ] && continue; mkdir -p "$W/a/$(dirname "$f")" "$W/b/$(dirname "$f")"; cp -a "$P/$f" "$W/a/$f"; cp -a "$P/$f" "$W/b/$f"; done;;
layer) # patched files + keys/rootfs as one overlay dir for run.sh PATCHED=
  L=$K/patched; rm -rf "$L"; mkdir -p "$L"; cp -a "$P/keys/rootfs/." "$L/"
  (cd "$W/b" && find . -type f) | while read -r f; do f=${f#./}; r=${f#*rootfs/}; [ "$r" = "$f" ] && continue; mkdir -p "$L/$(dirname "$r")"; cp -a "$W/b/$f" "$L/$r"; done; echo "$L";;
diff) n=$2; shift 2; (cd "$W" && for f; do diff -u --label "a/$f" --label "b/$f" "a/$f" "b/$f"; done) > "$P/keys/patches/$n"; echo "$n: $(grep -c '^[-+][^-+]' "$P/keys/patches/$n") lines"; patch -d "$P" -p1 --dry-run < "$P/keys/patches/$n";;
esac
